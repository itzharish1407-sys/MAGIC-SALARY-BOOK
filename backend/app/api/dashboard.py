import calendar
from datetime import date, timedelta
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.core.database import get_db
from app.core.security import now_ist
from app.models.models import (
    User, Employee, Department, Attendance, LeaveRequest,
    LeaveBalance, LeaveType, Holiday, Payroll
)
from app.api.deps import get_current_user, require_roles

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("/admin")
def admin_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager")),
):
    today = now_ist().date()
    month_start = today.replace(day=1)

    emp_q = db.query(Employee)
    if current_user.role == "manager" and current_user.branch_id:
        emp_q = emp_q.filter(Employee.branch_id == current_user.branch_id)
    all_emps = emp_q.all()
    emp_ids = [e.id for e in all_emps]
    active_emps = [e for e in all_emps if e.status == "Active"]
    active_ids = [e.id for e in active_emps]

    # Today stats
    today_atts = (
        db.query(Attendance)
        .filter(Attendance.attendance_date == today, Attendance.employee_id.in_(active_ids))
        .all()
        if active_ids else []
    )
    present_today = len(today_atts)
    late_today = sum(1 for a in today_atts if a.is_late)
    currently_working = sum(1 for a in today_atts if a.check_in_time and not a.check_out_time)

    on_leave_today = (
        db.query(LeaveRequest)
        .filter(
            LeaveRequest.employee_id.in_(active_ids),
            LeaveRequest.status == "Approved",
            LeaveRequest.start_date <= today,
            LeaveRequest.end_date >= today,
        )
        .count()
        if active_ids else 0
    )
    absent_today = max(0, len(active_emps) - present_today - on_leave_today)
    pending_leaves = (
        db.query(LeaveRequest)
        .filter(LeaveRequest.employee_id.in_(emp_ids), LeaveRequest.status == "Pending")
        .count()
        if emp_ids else 0
    )

    # Monthly attendance %
    month_atts = (
        db.query(Attendance)
        .filter(Attendance.attendance_date >= month_start, Attendance.attendance_date <= today, Attendance.employee_id.in_(active_ids))
        .all()
        if active_ids else []
    )
    elapsed_workdays = max(1, sum(1 for i in range((today - month_start).days + 1) if (month_start + timedelta(days=i)).weekday() != 6))
    expected_records = max(1, len(active_emps) * elapsed_workdays)
    monthly_att_pct = min(100.0, round((len(month_atts) / expected_records) * 100.0, 1))

    # Payroll summary (latest processed period)
    latest_pr = (
        db.query(Payroll.year, Payroll.month)
        .filter(Payroll.is_latest == True)
        .order_by(Payroll.year.desc(), Payroll.month.desc())
        .first()
    )
    payroll_summary = {"period": "Not processed", "total_net": 0.0, "total_gross": 0.0, "employee_count": 0}
    if latest_pr and emp_ids:
        prs = (
            db.query(Payroll)
            .filter(Payroll.year == latest_pr[0], Payroll.month == latest_pr[1], Payroll.is_latest == True, Payroll.employee_id.in_(emp_ids))
            .all()
        )
        payroll_summary = {
            "period": f"{calendar.month_name[latest_pr[1]]} {latest_pr[0]}",
            "total_net": round(sum(p.net_salary for p in prs), 2),
            "total_gross": round(sum(p.gross_salary for p in prs), 2),
            "employee_count": len(prs),
        }

    # Weekly attendance chart (last 7 days)
    weekly_chart = []
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        day_atts = [a for a in db.query(Attendance).filter(Attendance.attendance_date == d, Attendance.employee_id.in_(active_ids)).all()] if active_ids else []
        weekly_chart.append({
            "date": d.strftime("%a %d"),
            "present": len(day_atts),
            "late": sum(1 for a in day_atts if a.is_late),
            "absent": 0 if d.weekday() == 6 else max(0, len(active_emps) - len(day_atts)),
        })

    # Monthly attendance chart (by week of last 30 days)
    monthly_chart = []
    for w in range(3, -1, -1):
        ws = today - timedelta(days=(w + 1) * 7 - 1)
        we = today - timedelta(days=w * 7)
        cnt = db.query(Attendance).filter(Attendance.attendance_date >= ws, Attendance.attendance_date <= we, Attendance.employee_id.in_(active_ids)).count() if active_ids else 0
        late_cnt = db.query(Attendance).filter(Attendance.attendance_date >= ws, Attendance.attendance_date <= we, Attendance.employee_id.in_(active_ids), Attendance.is_late == True).count() if active_ids else 0
        monthly_chart.append({"week": f"{ws.strftime('%d %b')}-{we.strftime('%d %b')}", "present": cnt, "late": late_cnt})

    # Department-wise employees chart
    dept_counts = {}
    for e in active_emps:
        dn = e.department.name if e.department else "Unassigned"
        dept_counts[dn] = dept_counts.get(dn, 0) + 1
    dept_chart = [{"department": k, "count": v} for k, v in dept_counts.items()]

    # Monthly salary expenditure chart
    sal_rows = (
        db.query(Payroll.year, Payroll.month, func.sum(Payroll.net_salary))
        .filter(Payroll.is_latest == True, Payroll.employee_id.in_(emp_ids))
        .group_by(Payroll.year, Payroll.month)
        .order_by(Payroll.year.asc(), Payroll.month.asc())
        .all()
        if emp_ids else []
    )
    expenditure_chart = [
        {"period": f"{calendar.month_abbr[m]} {y}", "amount": round(float(total or 0), 2)}
        for y, m, total in sal_rows
    ]

    # Upcoming holidays
    holidays = (
        db.query(Holiday)
        .filter(Holiday.holiday_date >= today)
        .order_by(Holiday.holiday_date.asc())
        .limit(4)
        .all()
    )
    upcoming_holidays = [
        {"id": h.id, "name": h.name, "date": str(h.holiday_date), "day": h.holiday_date.strftime("%A"), "category": h.category}
        for h in holidays
    ]

    return {
        "kpis": {
            "total_employees": len(all_emps),
            "active_employees": len(active_emps),
            "present_today": present_today,
            "absent_today": absent_today,
            "on_leave_today": on_leave_today,
            "late_today": late_today,
            "currently_working": currently_working,
            "pending_leaves": pending_leaves,
            "monthly_attendance_pct": monthly_att_pct,
        },
        "payroll_summary": payroll_summary,
        "upcoming_holidays": upcoming_holidays,
        "charts": {
            "weekly_attendance": weekly_chart,
            "monthly_attendance": monthly_chart,
            "department_employees": dept_chart,
            "salary_expenditure": expenditure_chart,
        },
    }


@router.get("/employee")
def employee_dashboard(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    emp = db.query(Employee).filter(Employee.user_id == current_user.id).first()
    if not emp:
        return {"has_employee": False}

    today = now_ist().date()
    month_start = today.replace(day=1)

    month_atts = (
        db.query(Attendance)
        .filter(Attendance.employee_id == emp.id, Attendance.attendance_date >= month_start, Attendance.attendance_date <= today)
        .all()
    )
    total_hours = round(sum((a.total_work_minutes or 0) for a in month_atts) / 60.0, 1)
    late_count = sum(1 for a in month_atts if a.is_late)
    ot_hours = round(sum((a.overtime_minutes or 0) for a in month_atts) / 60.0, 1)

    balances = (
        db.query(LeaveBalance, LeaveType)
        .join(LeaveType, LeaveBalance.leave_type_id == LeaveType.id)
        .filter(LeaveBalance.employee_id == emp.id, LeaveBalance.year == today.year)
        .all()
    )
    leave_bal = [
        {"code": lt.code, "name": lt.name, "remaining": max(0.0, round(lb.allocated_days - lb.used_days, 1)), "allocated": lb.allocated_days}
        for lb, lt in balances
    ]

    latest_slip = (
        db.query(Payroll)
        .filter(Payroll.employee_id == emp.id, Payroll.is_latest == True)
        .order_by(Payroll.year.desc(), Payroll.month.desc())
        .first()
    )
    holidays = db.query(Holiday).filter(Holiday.holiday_date >= today).order_by(Holiday.holiday_date.asc()).limit(3).all()

    return {
        "has_employee": True,
        "this_month": {
            "days_present": len(month_atts),
            "total_hours": total_hours,
            "late_count": late_count,
            "overtime_hours": ot_hours,
        },
        "leave_balances": leave_bal,
        "latest_payroll": {
            "id": latest_slip.id,
            "period": f"{calendar.month_name[latest_slip.month]} {latest_slip.year}",
            "net_salary": latest_slip.net_salary,
            "status": latest_slip.status,
        } if latest_slip else None,
        "upcoming_holidays": [
            {"name": h.name, "date": str(h.holiday_date), "category": h.category}
            for h in holidays
        ],
    }
