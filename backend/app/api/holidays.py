from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import log_audit
from app.models.models import User, Holiday
from app.schemas.schemas import HolidayCreate, HolidayUpdate
from app.api.deps import get_current_user, require_roles

router = APIRouter(prefix="/api/holidays", tags=["Holidays"])


@router.get("")
def list_holidays(
    year: Optional[int] = Query(None),
    month: Optional[int] = Query(None),
    upcoming_only: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Holiday)
    if upcoming_only:
        q = q.filter(Holiday.holiday_date >= date.today())
    rows = q.order_by(Holiday.holiday_date.asc()).all()

    result = []
    for h in rows:
        if year and h.holiday_date.year != year:
            continue
        if month and h.holiday_date.month != month:
            continue
        result.append({
            "id": h.id,
            "name": h.name,
            "holiday_date": str(h.holiday_date),
            "day_name": h.holiday_date.strftime("%A"),
            "category": h.category,
            "branch_id": h.branch_id,
            "description": h.description,
        })
    return result


@router.post("", status_code=201)
def create_holiday(
    payload: HolidayCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    h = Holiday(**payload.model_dump())
    db.add(h)
    db.commit()
    db.refresh(h)
    log_audit(db, current_user.id, "HOLIDAY_CREATED", "Holiday", h.id, f"{h.name} on {h.holiday_date}")
    return {"message": "Holiday added.", "id": h.id}


@router.put("/{holiday_id}")
def update_holiday(
    holiday_id: int,
    payload: HolidayUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    h = db.query(Holiday).filter(Holiday.id == holiday_id).first()
    if not h:
        raise HTTPException(status_code=404, detail="Holiday not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(h, k, v)
    db.commit()
    log_audit(db, current_user.id, "HOLIDAY_UPDATED", "Holiday", h.id)
    return {"message": "Holiday updated."}


@router.delete("/{holiday_id}")
def delete_holiday(
    holiday_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    h = db.query(Holiday).filter(Holiday.id == holiday_id).first()
    if not h:
        raise HTTPException(status_code=404, detail="Holiday not found.")
    db.delete(h)
    db.commit()
    log_audit(db, current_user.id, "HOLIDAY_DELETED", "Holiday", holiday_id)
    return {"message": "Holiday deleted."}
