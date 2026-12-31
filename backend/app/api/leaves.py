from datetime import date, datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import log_audit, create_notification
from app.models.models import User, Employee, LeaveType, LeaveBalance, LeaveRequest
from app.schemas.schemas import LeaveRequestCreate, ReviewActionRequest
from app.api.deps import get_current_user, require_roles

router = APIRouter(prefix="/api/leaves", tags=["Leaves"])


def _get_emp(db: Session, user: User) -> Employee:
    emp = db.query(Employee).filter(Employee.user_id == user.id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="No employee profile linked.")
    return emp


@router.get("/types")
def list_leave_types(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return [
        {"id": lt.id, "code": lt.code, "name": lt.name, "annual_quota": lt.annual_quota, "is_paid": lt.is_paid, "description": lt.description}
        for lt in db.query(LeaveType).all()
    ]


@router.get("/balances")
def get_leave_balances(
    employee_id: int = None,
    year: int = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    yr = year or date.today().year
    if current_user.role == "employee" or employee_id is None:
        emp = _get_emp(db, current_user)
        target_id = emp.id
    else:
        target_id = employee_id

    rows = (
        db.query(LeaveBalance, LeaveType)
        .join(LeaveType, LeaveBalance.leave_type_id == LeaveType.id)
        .filter(LeaveBalance.employee_id == target_id, LeaveBalance.year == yr)
        .all()
    )
    return [
        {
            "leave_type_id": lt.id,
            "code": lt.code,
            "name": lt.name,
            "is_paid": lt.is_paid,
            "year": lb.year,
            "allocated_days": lb.allocated_days,
            "used_days": lb.used_days,
            "remaining_days": max(0.0, round(lb.allocated_days - lb.used_days, 1)),
        }
        for lb, lt in rows
    ]


@router.get("/requests")
def list_leave_requests(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    q = (
        db.query(LeaveRequest, Employee, LeaveType)
        .join(Employee, LeaveRequest.employee_id == Employee.id)
        .join(LeaveType, LeaveRequest.leave_type_id == LeaveType.id)
    )
    if current_user.role == "employee":
        emp = _get_emp(db, current_user)
        q = q.filter(LeaveRequest.employee_id == emp.id)
    elif current_user.role == "manager" and current_user.branch_id:
        q = q.filter(Employee.branch_id == current_user.branch_id)

    rows = q.order_by(LeaveRequest.created_at.desc()).all()
    return [
        {
            "id": lr.id,
            "employee_id": emp.id,
            "emp_code": emp.emp_code,
            "employee_name": emp.full_name,
            "department_name": emp.department.name if emp.department else "—",
            "leave_type_id": lt.id,
            "leave_type_code": lt.code,
            "leave_type_name": lt.name,
            "is_paid": lt.is_paid,
            "start_date": str(lr.start_date),
            "end_date": str(lr.end_date),
            "num_days": lr.num_days,
            "reason": lr.reason,
            "status": lr.status,
            "review_comment": lr.review_comment,
            "created_at": lr.created_at.isoformat() if lr.created_at else None,
        }
        for lr, emp, lt in rows
    ]


@router.post("/requests", status_code=201)
def apply_leave(
    payload: LeaveRequestCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    emp = _get_emp(db, current_user)
    if payload.end_date < payload.start_date:
        raise HTTPException(status_code=400, detail="End date cannot be earlier than start date.")

    lt = db.query(LeaveType).filter(LeaveType.id == payload.leave_type_id).first()
    if not lt:
        raise HTTPException(status_code=404, detail="Leave type not found.")

    num_days = float((payload.end_date - payload.start_date).days + 1)

    # Check overlapping pending/approved leave
    overlap = (
        db.query(LeaveRequest)
        .filter(
            LeaveRequest.employee_id == emp.id,
            LeaveRequest.status.in_(["Pending", "Approved"]),
            LeaveRequest.start_date <= payload.end_date,
            LeaveRequest.end_date >= payload.start_date,
        )
        .first()
    )
    if overlap:
        raise HTTPException(status_code=409, detail="You already have a pending or approved leave overlapping those dates.")

    # Check balance for paid leave
    bal = (
        db.query(LeaveBalance)
        .filter(
            LeaveBalance.employee_id == emp.id,
            LeaveBalance.leave_type_id == lt.id,
            LeaveBalance.year == payload.start_date.year,
        )
        .first()
    )
    if lt.is_paid and bal and (bal.allocated_days - bal.used_days) < num_days:
        raise HTTPException(
            status_code=400,
            detail=f"Insufficient {lt.code} balance. Remaining: {bal.allocated_days - bal.used_days:.1f} days.",
        )

    lr = LeaveRequest(
        employee_id=emp.id,
        leave_type_id=lt.id,
        start_date=payload.start_date,
        end_date=payload.end_date,
        num_days=num_days,
        reason=payload.reason.strip(),
        status="Pending",
    )
    db.add(lr)
    db.commit()
    log_audit(db, current_user.id, "LEAVE_APPLIED", "LeaveRequest", lr.id, f"{lt.code} {num_days}d")
    return {"message": f"Leave request for {int(num_days)} day(s) submitted.", "id": lr.id}


@router.put("/requests/{req_id}/review")
def review_leave(
    req_id: int,
    payload: ReviewActionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager")),
):
    lr = db.query(LeaveRequest).filter(LeaveRequest.id == req_id).first()
    if not lr:
        raise HTTPException(status_code=404, detail="Leave request not found.")
    if lr.status != "Pending":
        raise HTTPException(status_code=400, detail="Leave request has already been reviewed.")

    emp = db.query(Employee).filter(Employee.id == lr.employee_id).first()
    if current_user.role == "manager" and current_user.branch_id and emp and emp.branch_id != current_user.branch_id:
        raise HTTPException(status_code=403, detail="Cannot review leave requests from other branches.")

    lr.status = payload.status
    lr.reviewed_by_id = current_user.id
    lr.reviewed_at = datetime.utcnow()
    lr.review_comment = payload.review_comment

    if payload.status == "Approved":
        bal = (
            db.query(LeaveBalance)
            .filter(
                LeaveBalance.employee_id == lr.employee_id,
                LeaveBalance.leave_type_id == lr.leave_type_id,
                LeaveBalance.year == lr.start_date.year,
            )
            .first()
        )
        if bal:
            bal.used_days += lr.num_days

    db.commit()
    if emp and emp.user_id:
        create_notification(
            db, emp.user_id,
            f"Leave {payload.status}",
            f"Your leave request ({lr.start_date} to {lr.end_date}) was {payload.status.lower()}."
            + (f" Note: {payload.review_comment}" if payload.review_comment else ""),
            category="success" if payload.status == "Approved" else "error",
        )
    log_audit(db, current_user.id, f"LEAVE_{payload.status.upper()}", "LeaveRequest", lr.id)
    return {"message": f"Leave request {payload.status.lower()}."}
