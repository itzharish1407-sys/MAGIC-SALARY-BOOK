import os
import shutil
import uuid
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from sqlalchemy.orm import Session
from sqlalchemy import or_
from app.core.database import get_db
from app.core.config import UPLOAD_DIR
from app.core.security import hash_password, log_audit
from app.models.models import (
    User, Employee, Department, Designation, Branch,
    SalaryStructure, Attendance, Payroll, LeaveBalance, LeaveType
)
from app.schemas.schemas import EmployeeCreate, EmployeeUpdate
from app.api.deps import get_current_user, require_roles
from datetime import date

router = APIRouter(prefix="/api/employees", tags=["Employees"])


def _next_emp_code(db: Session) -> str:
    last = db.query(Employee).order_by(Employee.id.desc()).first()
    next_num = (last.id + 1) if last else 1
    while db.query(Employee).filter(Employee.emp_code == f"EMP-{next_num:04d}").first():
        next_num += 1
    return f"EMP-{next_num:04d}"


def _serialize_emp(e: Employee):
    return {
        "id": e.id,
        "emp_code": e.emp_code,
        "user_id": e.user_id,
        "photo_url": e.photo_url,
        "full_name": e.full_name,
        "phone": e.phone,
        "email": e.email,
        "department_id": e.department_id,
        "department_name": e.department.name if e.department else "—",
        "designation_id": e.designation_id,
        "designation_name": e.designation.name if e.designation else "—",
        "branch_id": e.branch_id,
        "branch_name": e.branch.name if e.branch else "—",
        "office_location_label": e.office_location_label,
        "joining_date": str(e.joining_date),
        "status": e.status,
        "monthly_salary": e.monthly_salary,
        "daily_wage": e.daily_wage,
        "address": e.address,
        "emergency_contact": e.emergency_contact,
        "role": e.user.role if e.user else "employee",
    }


@router.get("")
def list_employees(
    search: Optional[str] = Query(None),
    department_id: Optional[int] = Query(None),
    designation_id: Optional[int] = Query(None),
    branch_id: Optional[int] = Query(None),
    status: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager")),
):
    q = db.query(Employee)
    # Manager sees only their assigned branch
    if current_user.role == "manager" and current_user.branch_id:
        q = q.filter(Employee.branch_id == current_user.branch_id)
    elif branch_id:
        q = q.filter(Employee.branch_id == branch_id)

    if department_id:
        q = q.filter(Employee.department_id == department_id)
    if designation_id:
        q = q.filter(Employee.designation_id == designation_id)
    if status:
        q = q.filter(Employee.status == status)
    if search:
        s = f"%{search.strip()}%"
        q = q.filter(or_(Employee.full_name.ilike(s), Employee.emp_code.ilike(s), Employee.email.ilike(s), Employee.phone.ilike(s)))

    employees = q.order_by(Employee.id.desc()).all()
    return [_serialize_emp(e) for e in employees]


@router.post("", status_code=201)
def create_employee(
    payload: EmployeeCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    email_norm = payload.email.strip().lower()
    if db.query(Employee).filter(Employee.email == email_norm).first() or db.query(User).filter(User.email == email_norm).first():
        raise HTTPException(status_code=400, detail="An employee or user with this email already exists.")

    emp_code = _next_emp_code(db)
    user = User(
        email=email_norm,
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.initial_password),
        role=payload.role,
        branch_id=payload.branch_id,
        fallback_pin_hash=hash_password("1234"),
        is_active=(payload.status == "Active"),
    )
    db.add(user)
    db.flush()

    emp = Employee(
        emp_code=emp_code,
        user_id=user.id,
        full_name=payload.full_name.strip(),
        phone=payload.phone.strip(),
        email=email_norm,
        department_id=payload.department_id,
        designation_id=payload.designation_id,
        branch_id=payload.branch_id,
        office_location_label=payload.office_location_label,
        joining_date=payload.joining_date,
        status=payload.status,
        monthly_salary=payload.monthly_salary,
        daily_wage=payload.daily_wage or round(payload.monthly_salary / 26.0, 2),
        address=payload.address,
        emergency_contact=payload.emergency_contact,
    )
    db.add(emp)
    db.flush()

    sal = payload.monthly_salary
    db.add(SalaryStructure(
        employee_id=emp.id,
        basic_salary=round(sal * 0.60, 2),
        hra_allowance=round(sal * 0.25, 2),
        conveyance_allowance=round(sal * 0.10, 2),
        other_allowances=round(sal * 0.05, 2),
        daily_wage=emp.daily_wage,
        overtime_rate_per_hour=round((sal / 26.0 / 8.0) * 1.5, 2) if sal > 0 else 0.0,
        pf_deduction=round(min(sal * 0.60 * 0.12, 1800.0), 2) if sal > 0 else 0.0,
        effective_from=payload.joining_date,
    ))

    curr_year = date.today().year
    for lt in db.query(LeaveType).all():
        db.add(LeaveBalance(
            employee_id=emp.id,
            leave_type_id=lt.id,
            year=curr_year,
            allocated_days=lt.annual_quota,
            used_days=0.0,
        ))

    db.commit()
    db.refresh(emp)
    log_audit(db, current_user.id, "EMPLOYEE_CREATED", "Employee", emp.id, f"Created {emp.emp_code} ({emp.full_name})")
    return _serialize_emp(emp)


@router.get("/{emp_id}")
def get_employee_detail(
    emp_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    emp = db.query(Employee).filter(Employee.id == emp_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found.")

    if current_user.role == "employee" and emp.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied.")
    if current_user.role == "manager" and current_user.branch_id and emp.branch_id != current_user.branch_id:
        raise HTTPException(status_code=403, detail="Access denied for other branches.")

    data = _serialize_emp(emp)
    att_history = (
        db.query(Attendance)
        .filter(Attendance.employee_id == emp.id)
        .order_by(Attendance.attendance_date.desc())
        .limit(30)
        .all()
    )
    data["attendance_history"] = [
        {
            "id": a.id,
            "date": str(a.attendance_date),
            "status": a.status,
            "check_in": a.check_in_time.isoformat() + "Z" if a.check_in_time else None,
            "check_out": a.check_out_time.isoformat() + "Z" if a.check_out_time else None,
            "work_hours": round((a.total_work_minutes or 0) / 60.0, 2),
            "break_minutes": a.total_break_minutes,
            "late_minutes": a.late_minutes,
            "is_late": a.is_late,
            "overtime_hours": round((a.overtime_minutes or 0) / 60.0, 2),
            "gps_status": a.check_in_gps_status,
        }
        for a in att_history
    ]

    payrolls = (
        db.query(Payroll)
        .filter(Payroll.employee_id == emp.id, Payroll.is_latest == True)
        .order_by(Payroll.year.desc(), Payroll.month.desc())
        .limit(12)
        .all()
    )
    data["salary_history"] = [
        {
            "id": p.id,
            "month": p.month,
            "year": p.year,
            "gross_salary": p.gross_salary,
            "total_deductions": p.total_deductions,
            "net_salary": p.net_salary,
            "status": p.status,
            "revision": p.revision,
        }
        for p in payrolls
    ]
    return data


@router.put("/{emp_id}")
def update_employee(
    emp_id: int,
    payload: EmployeeUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    emp = db.query(Employee).filter(Employee.id == emp_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found.")

    update_data = payload.model_dump(exclude_unset=True)
    for k, v in update_data.items():
        setattr(emp, k, v)

    if emp.user:
        if "full_name" in update_data:
            emp.user.full_name = emp.full_name
        if "status" in update_data:
            emp.user.is_active = (emp.status == "Active")
        if "branch_id" in update_data:
            emp.user.branch_id = emp.branch_id

    if "monthly_salary" in update_data and emp.salary_structure:
        sal = emp.monthly_salary
        emp.salary_structure.basic_salary = round(sal * 0.60, 2)
        emp.salary_structure.hra_allowance = round(sal * 0.25, 2)
        emp.salary_structure.conveyance_allowance = round(sal * 0.10, 2)
        emp.salary_structure.other_allowances = round(sal * 0.05, 2)

    db.commit()
    db.refresh(emp)
    log_audit(db, current_user.id, "EMPLOYEE_UPDATED", "Employee", emp.id, f"Updated {emp.emp_code}")
    return _serialize_emp(emp)


@router.delete("/{emp_id}")
def deactivate_employee(
    emp_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    """Soft-deactivate employee to preserve attendance & payroll history."""
    emp = db.query(Employee).filter(Employee.id == emp_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found.")
    emp.status = "Inactive"
    if emp.user:
        emp.user.is_active = False
    db.commit()
    log_audit(db, current_user.id, "EMPLOYEE_DEACTIVATED", "Employee", emp.id, f"Deactivated {emp.emp_code}")
    return {"message": f"Employee {emp.emp_code} deactivated successfully."}


@router.post("/{emp_id}/photo")
def upload_employee_photo(
    emp_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager")),
):
    emp = db.query(Employee).filter(Employee.id == emp_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found.")
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in (".jpg", ".jpeg", ".png", ".webp"):
        raise HTTPException(status_code=400, detail="Only JPG, PNG, or WEBP images are allowed.")
    filename = f"{emp.emp_code}_{uuid.uuid4().hex[:8]}{ext}"
    path = os.path.join(UPLOAD_DIR, filename)
    with open(path, "wb") as out:
        shutil.copyfileobj(file.file, out)
    emp.photo_url = f"/uploads/{filename}"
    db.commit()
    return {"photo_url": emp.photo_url}
