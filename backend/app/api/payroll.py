import calendar
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import log_audit
from app.models.models import User, Employee, SalaryStructure, Payroll, SalarySlip
from app.schemas.schemas import SalaryStructureUpdate, PayrollProcessRequest
from app.services import payroll_svc, report_svc
from app.api.deps import get_current_user, require_roles

router = APIRouter(prefix="/api/payroll", tags=["Payroll"])


def _serialize_payroll(p: Payroll):
    return {
        "id": p.id,
        "employee_id": p.employee_id,
        "emp_code": p.employee.emp_code if p.employee else None,
        "employee_name": p.employee.full_name if p.employee else None,
        "department_name": p.employee.department.name if p.employee and p.employee.department else "—",
        "branch_name": p.employee.branch.name if p.employee and p.employee.branch else "—",
        "month": p.month,
        "month_name": calendar.month_name[p.month],
        "year": p.year,
        "revision": p.revision,
        "revision_reason": p.revision_reason,
        "total_working_days": p.total_working_days,
        "present_days": p.present_days,
        "half_days": p.half_days,
        "paid_leave_days": p.paid_leave_days,
        "unpaid_leave_days": p.unpaid_leave_days,
        "absent_days": p.absent_days,
        "holiday_days": p.holiday_days,
        "late_count": p.late_count,
        "overtime_hours": p.overtime_hours,
        "basic_earnings": p.basic_earnings,
        "allowances": p.allowances,
        "overtime_amount": p.overtime_amount,
        "gross_salary": p.gross_salary,
        "fixed_deductions": p.fixed_deductions,
        "late_penalty": p.late_penalty,
        "advance_deduction": p.advance_deduction,
        "unpaid_leave_deduction": p.unpaid_leave_deduction,
        "total_deductions": p.total_deductions,
        "net_salary": p.net_salary,
        "status": p.status,
        "slip_number": p.salary_slip.slip_number if p.salary_slip else None,
        "processed_at": p.processed_at.isoformat() if p.processed_at else None,
    }


@router.get("/structures/{emp_id}")
def get_salary_structure(
    emp_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager")),
):
    ss = db.query(SalaryStructure).filter(SalaryStructure.employee_id == emp_id).first()
    if not ss:
        raise HTTPException(status_code=404, detail="Salary structure not found.")
    return {
        "employee_id": ss.employee_id,
        "basic_salary": ss.basic_salary,
        "hra_allowance": ss.hra_allowance,
        "conveyance_allowance": ss.conveyance_allowance,
        "other_allowances": ss.other_allowances,
        "daily_wage": ss.daily_wage,
        "overtime_rate_per_hour": ss.overtime_rate_per_hour,
        "pf_deduction": ss.pf_deduction,
        "esi_deduction": ss.esi_deduction,
        "tax_deduction": ss.tax_deduction,
        "other_deductions": ss.other_deductions,
        "late_penalty_per_occurrence": ss.late_penalty_per_occurrence,
        "enable_late_penalty": ss.enable_late_penalty,
        "advance_salary": ss.advance_salary,
    }


@router.put("/structures/{emp_id}")
def update_salary_structure(
    emp_id: int,
    payload: SalaryStructureUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    emp = db.query(Employee).filter(Employee.id == emp_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found.")
    ss = db.query(SalaryStructure).filter(SalaryStructure.employee_id == emp_id).first()
    if not ss:
        ss = SalaryStructure(employee_id=emp_id, **payload.model_dump())
        db.add(ss)
    else:
        for k, v in payload.model_dump().items():
            setattr(ss, k, v)
    emp.monthly_salary = payload.basic_salary + payload.hra_allowance + payload.conveyance_allowance + payload.other_allowances
    db.commit()
    log_audit(db, current_user.id, "SALARY_STRUCTURE_UPDATED", "SalaryStructure", emp_id)
    return {"message": "Salary structure updated."}


@router.post("/process")
def process_payroll(
    payload: PayrollProcessRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    if payload.allow_revision and not (payload.revision_reason and payload.revision_reason.strip()):
        raise HTTPException(status_code=400, detail="Please provide a revision reason when re-processing an existing payroll period.")

    q = db.query(Employee).filter(Employee.status == "Active")
    if payload.employee_ids:
        q = q.filter(Employee.id.in_(payload.employee_ids))
    employees = q.all()

    processed = []
    skipped = []
    for emp in employees:
        try:
            pr = payroll_svc.process_employee_payroll(
                db, emp, payload.month, payload.year,
                processed_by_id=current_user.id,
                allow_revision=payload.allow_revision,
                revision_reason=payload.revision_reason,
            )
            processed.append(_serialize_payroll(pr))
        except ValueError as e:
            skipped.append({"employee": emp.emp_code, "reason": str(e)})

    log_audit(
        db, current_user.id, "PAYROLL_PROCESSED", "Payroll",
        f"{payload.year}-{payload.month:02d}",
        f"Processed {len(processed)}, Skipped {len(skipped)}, Revision={payload.allow_revision}",
    )
    return {
        "message": f"Processed payroll for {len(processed)} employee(s)." + (f" ({len(skipped)} skipped)" if skipped else ""),
        "processed_count": len(processed),
        "skipped": skipped,
        "records": processed,
    }


@router.get("")
def list_payroll(
    month: Optional[int] = Query(None),
    year: Optional[int] = Query(None),
    employee_id: Optional[int] = Query(None),
    branch_id: Optional[int] = Query(None),
    include_revisions: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Payroll).join(Employee, Payroll.employee_id == Employee.id)
    if not include_revisions:
        q = q.filter(Payroll.is_latest == True)

    if current_user.role == "employee":
        emp = db.query(Employee).filter(Employee.user_id == current_user.id).first()
        if not emp:
            return []
        q = q.filter(Payroll.employee_id == emp.id)
    elif current_user.role == "manager" and current_user.branch_id:
        q = q.filter(Employee.branch_id == current_user.branch_id)
    elif branch_id:
        q = q.filter(Employee.branch_id == branch_id)

    if employee_id and current_user.role in ("admin", "manager"):
        q = q.filter(Payroll.employee_id == employee_id)
    if month:
        q = q.filter(Payroll.month == month)
    if year:
        q = q.filter(Payroll.year == year)

    records = q.order_by(Payroll.year.desc(), Payroll.month.desc(), Employee.emp_code.asc()).all()
    return [_serialize_payroll(p) for p in records]


@router.put("/{payroll_id}/approve")
def approve_payroll(
    payroll_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    pr = db.query(Payroll).filter(Payroll.id == payroll_id).first()
    if not pr:
        raise HTTPException(status_code=404, detail="Payroll record not found.")
    pr.status = "Approved"
    pr.approved_by_id = current_user.id
    pr.approved_at = datetime.utcnow()
    db.commit()
    log_audit(db, current_user.id, "PAYROLL_APPROVED", "Payroll", pr.id)
    return {"message": "Payroll approved."}


@router.get("/{payroll_id}/slip-pdf")
def download_salary_slip_pdf(
    payroll_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    pr = db.query(Payroll).filter(Payroll.id == payroll_id).first()
    if not pr:
        raise HTTPException(status_code=404, detail="Payroll record not found.")
    emp = db.query(Employee).filter(Employee.id == pr.employee_id).first()
    if current_user.role == "employee" and emp.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="You can only download your own salary slips.")

    slip = pr.salary_slip
    slip_no = slip.slip_number if slip else f"SLIP-{pr.year}{pr.month:02d}-{emp.emp_code}"
    if slip:
        slip.download_count += 1
        db.commit()

    pdf_bytes = payroll_svc.generate_salary_slip_pdf(pr, emp, slip_no)
    filename = f"Salary_Slip_{emp.emp_code}_{pr.year}_{pr.month:02d}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/export/excel")
def export_payroll_excel(
    month: int = Query(...),
    year: int = Query(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager")),
):
    q = db.query(Payroll).join(Employee).filter(Payroll.month == month, Payroll.year == year, Payroll.is_latest == True)
    if current_user.role == "manager" and current_user.branch_id:
        q = q.filter(Employee.branch_id == current_user.branch_id)
    rows = []
    for p in q.all():
        rows.append([
            p.employee.emp_code, p.employee.full_name,
            p.employee.department.name if p.employee.department else "—",
            p.total_working_days, p.present_days, p.paid_leave_days, p.unpaid_leave_days,
            p.absent_days, p.overtime_hours, p.gross_salary, p.total_deductions, p.net_salary, p.status
        ])
    headers = ["Emp ID", "Name", "Department", "Work Days", "Present", "Paid Leave", "Unpaid Leave", "Absent", "OT Hrs", "Gross (INR)", "Deductions (INR)", "Net Salary (INR)", "Status"]
    data = report_svc.export_excel_bytes(f"Payroll_{calendar.month_name[month]}_{year}", headers, rows)
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="Payroll_{year}_{month:02d}.xlsx"'},
    )
