import calendar
from datetime import date, timedelta
from typing import Optional, List, Any, Tuple
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import to_ist, now_ist
from app.models.models import User, Employee, Attendance, LeaveRequest, LeaveType, Holiday, Payroll
from app.services import report_svc
from app.api.deps import require_roles

router = APIRouter(prefix="/api/reports", tags=["Reports"])


def _build_report_data(
    db: Session,
    report_type: str,
    user: User,
    start_date: Optional[date],
    end_date: Optional[date],
    employee_id: Optional[int],
    department_id: Optional[int],
    branch_id: Optional[int],
) -> Tuple[str, List[str], List[List[Any]]]:
    today = now_ist().date()
    sd = start_date or today.replace(day=1)
    ed = end_date or today

    def _scope_emp(q):
        if user.role == "manager" and user.branch_id:
            q = q.filter(Employee.branch_id == user.branch_id)
        elif branch_id:
            q = q.filter(Employee.branch_id == branch_id)
        if department_id:
            q = q.filter(Employee.department_id == department_id)
        if employee_id:
            q = q.filter(Employee.id == employee_id)
        return q

    if report_type == "daily_attendance":
        target_d = start_date or today
        emps = _scope_emp(db.query(Employee).filter(Employee.status == "Active")).all()
        headers = ["Emp ID", "Employee", "Department", "Branch", "Date", "Check-In (IST)", "Check-Out (IST)", "Work Hrs", "Late (min)", "Status"]
        rows = []
        for e in emps:
            att = db.query(Attendance).filter(Attendance.employee_id == e.id, Attendance.attendance_date == target_d).first()
            if att:
                rows.append([
                    e.emp_code, e.full_name, e.department.name if e.department else "—",
                    e.branch.name if e.branch else "—", str(target_d),
                    to_ist(att.check_in_time).strftime("%I:%M %p") if att.check_in_time else "—",
                    to_ist(att.check_out_time).strftime("%I:%M %p") if att.check_out_time else "—",
                    round((att.total_work_minutes or 0) / 60.0, 2),
                    att.late_minutes, att.status,
                ])
            else:
                rows.append([e.emp_code, e.full_name, e.department.name if e.department else "—", e.branch.name if e.branch else "—", str(target_d), "—", "—", 0, 0, "Absent"])
        return f"Daily Attendance Report ({target_d})", headers, rows

    if report_type in ("monthly_attendance", "employee_history"):
        q = _scope_emp(db.query(Attendance).join(Employee, Attendance.employee_id == Employee.id))
        q = q.filter(Attendance.attendance_date >= sd, Attendance.attendance_date <= ed)
        headers = ["Emp ID", "Employee", "Department", "Date", "Check-In", "Check-Out", "Work Hrs", "Break (m)", "OT Hrs", "Late (m)", "Status", "GPS"]
        rows = []
        for a in q.order_by(Attendance.attendance_date.desc()).all():
            rows.append([
                a.employee.emp_code, a.employee.full_name,
                a.employee.department.name if a.employee.department else "—",
                str(a.attendance_date),
                to_ist(a.check_in_time).strftime("%I:%M %p") if a.check_in_time else "—",
                to_ist(a.check_out_time).strftime("%I:%M %p") if a.check_out_time else "—",
                round((a.total_work_minutes or 0) / 60.0, 2),
                a.total_break_minutes,
                round((a.overtime_minutes or 0) / 60.0, 2),
                a.late_minutes, a.status, a.check_in_gps_status or "—",
            ])
        label = "Monthly Attendance Report" if report_type == "monthly_attendance" else "Employee Attendance History"
        return f"{label} ({sd} to {ed})", headers, rows

    if report_type == "late_login":
        q = _scope_emp(db.query(Attendance).join(Employee, Attendance.employee_id == Employee.id))
        q = q.filter(Attendance.attendance_date >= sd, Attendance.attendance_date <= ed, Attendance.is_late == True)
        headers = ["Emp ID", "Employee", "Department", "Branch", "Date", "Check-In (IST)", "Late Duration (min)"]
        rows = [
            [
                a.employee.emp_code, a.employee.full_name,
                a.employee.department.name if a.employee.department else "—",
                a.employee.branch.name if a.employee.branch else "—",
                str(a.attendance_date),
                to_ist(a.check_in_time).strftime("%I:%M %p") if a.check_in_time else "—",
                a.late_minutes,
            ]
            for a in q.order_by(Attendance.attendance_date.desc()).all()
        ]
        return f"Late Login Report ({sd} to {ed})", headers, rows

    if report_type == "leave":
        q = _scope_emp(db.query(LeaveRequest).join(Employee, LeaveRequest.employee_id == Employee.id))
        q = q.filter(LeaveRequest.start_date >= sd, LeaveRequest.start_date <= ed)
        headers = ["Emp ID", "Employee", "Department", "Leave Type", "From", "To", "Days", "Reason", "Status"]
        rows = [
            [
                lr.employee.emp_code, lr.employee.full_name,
                lr.employee.department.name if lr.employee.department else "—",
                lr.leave_type.name, str(lr.start_date), str(lr.end_date),
                lr.num_days, lr.reason, lr.status,
            ]
            for lr in q.order_by(LeaveRequest.start_date.desc()).all()
        ]
        return f"Leave Report ({sd} to {ed})", headers, rows

    if report_type == "holiday_calendar":
        hs = db.query(Holiday).order_by(Holiday.holiday_date.asc()).all()
        headers = ["Date", "Day", "Holiday Name", "Category", "Description"]
        rows = [[str(h.holiday_date), h.holiday_date.strftime("%A"), h.name, h.category, h.description or "—"] for h in hs]
        return "Holiday Calendar", headers, rows

    if report_type in ("monthly_payroll", "employee_salary"):
        q = _scope_emp(db.query(Payroll).join(Employee, Payroll.employee_id == Employee.id)).filter(Payroll.is_latest == True)
        headers = ["Emp ID", "Employee", "Period", "Work Days", "Present", "Paid Lv", "Absent", "OT Hrs", "Gross (INR)", "Deductions", "Net Salary (INR)", "Status"]
        rows = [
            [
                p.employee.emp_code, p.employee.full_name,
                f"{calendar.month_abbr[p.month]} {p.year}",
                p.total_working_days, p.present_days, p.paid_leave_days, p.absent_days,
                p.overtime_hours, p.gross_salary, p.total_deductions, p.net_salary, p.status,
            ]
            for p in q.order_by(Payroll.year.desc(), Payroll.month.desc()).all()
        ]
        label = "Monthly Payroll Report" if report_type == "monthly_payroll" else "Employee Salary Report"
        return label, headers, rows

    if report_type == "overtime":
        q = _scope_emp(db.query(Attendance).join(Employee, Attendance.employee_id == Employee.id))
        q = q.filter(Attendance.attendance_date >= sd, Attendance.attendance_date <= ed, Attendance.overtime_minutes > 0)
        headers = ["Emp ID", "Employee", "Department", "Date", "Work Hrs", "Overtime (min)", "Overtime (hrs)"]
        rows = [
            [
                a.employee.emp_code, a.employee.full_name,
                a.employee.department.name if a.employee.department else "—",
                str(a.attendance_date),
                round((a.total_work_minutes or 0) / 60.0, 2),
                a.overtime_minutes,
                round((a.overtime_minutes or 0) / 60.0, 2),
            ]
            for a in q.order_by(Attendance.attendance_date.desc()).all()
        ]
        return f"Overtime Report ({sd} to {ed})", headers, rows

    raise HTTPException(status_code=400, detail=f"Unknown report type: {report_type}")


@router.get("/{report_type}")
def get_report(
    report_type: str,
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    employee_id: Optional[int] = Query(None),
    department_id: Optional[int] = Query(None),
    branch_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager")),
):
    title, headers, rows = _build_report_data(db, report_type, current_user, start_date, end_date, employee_id, department_id, branch_id)
    return {"title": title, "headers": headers, "rows": rows, "total_rows": len(rows)}


@router.get("/{report_type}/export")
def export_report(
    report_type: str,
    fmt: str = Query("csv", pattern="^(csv|excel|pdf)$"),
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    employee_id: Optional[int] = Query(None),
    department_id: Optional[int] = Query(None),
    branch_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager")),
):
    title, headers, rows = _build_report_data(db, report_type, current_user, start_date, end_date, employee_id, department_id, branch_id)
    safe_name = report_type.replace("/", "_")

    if fmt == "csv":
        data = report_svc.export_csv_bytes(headers, rows)
        return Response(content=data, media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{safe_name}.csv"'})
    if fmt == "excel":
        data = report_svc.export_excel_bytes(title, headers, rows)
        return Response(
            content=data,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{safe_name}.xlsx"'},
        )
    data = report_svc.export_pdf_bytes(title, f"Generated on {now_ist().strftime('%d %b %Y, %I:%M %p')} IST | Total Records: {len(rows)}", headers, rows)
    return Response(content=data, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{safe_name}.pdf"'})
