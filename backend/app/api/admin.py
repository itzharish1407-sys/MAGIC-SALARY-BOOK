import os
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.config import DATABASE_URL
from app.core.security import log_audit
from app.models.models import (
    User, Branch, OfficeLocation, Department, Designation,
    AuditLog, Notification
)
from app.schemas.schemas import BranchCreate, OfficeLocationUpdate, DeptDesigCreate
from app.api.deps import get_current_user, require_roles

router = APIRouter(prefix="/api/admin", tags=["Admin & Settings"])


@router.get("/lookups")
def get_lookups(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    branches = db.query(Branch).order_by(Branch.name).all()
    depts = db.query(Department).order_by(Department.name).all()
    desigs = db.query(Designation).order_by(Designation.name).all()
    return {
        "branches": [
            {
                "id": b.id, "name": b.name, "code": b.code, "city": b.city, "state": b.state,
                "office": {
                    "id": b.office_location.id,
                    "office_name": b.office_location.office_name,
                    "address": b.office_location.address,
                    "latitude": b.office_location.latitude,
                    "longitude": b.office_location.longitude,
                    "radius_meters": b.office_location.radius_meters,
                    "work_start_time": b.office_location.work_start_time,
                    "work_end_time": b.office_location.work_end_time,
                    "grace_period_minutes": b.office_location.grace_period_minutes,
                    "half_day_hours": b.office_location.half_day_hours,
                    "full_day_hours": b.office_location.full_day_hours,
                    "weekly_off_days": b.office_location.weekly_off_days,
                } if b.office_location else None,
            }
            for b in branches
        ],
        "departments": [{"id": d.id, "name": d.name, "description": d.description} for d in depts],
        "designations": [{"id": d.id, "name": d.name, "description": d.description} for d in desigs],
    }


@router.post("/branches", status_code=201)
def create_branch(
    payload: BranchCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    if db.query(Branch).filter((Branch.name == payload.name) | (Branch.code == payload.code)).first():
        raise HTTPException(status_code=400, detail="Branch name or code already exists.")

    br = Branch(name=payload.name, code=payload.code, address=payload.address, city=payload.city, state=payload.state)
    db.add(br)
    db.flush()

    loc = OfficeLocation(
        branch_id=br.id,
        office_name=payload.office_name,
        address=payload.address,
        latitude=payload.latitude,
        longitude=payload.longitude,
        radius_meters=payload.radius_meters,
        work_start_time=payload.work_start_time,
        work_end_time=payload.work_end_time,
        grace_period_minutes=payload.grace_period_minutes,
        half_day_hours=payload.half_day_hours,
        full_day_hours=payload.full_day_hours,
        weekly_off_days=payload.weekly_off_days,
    )
    db.add(loc)
    db.commit()
    log_audit(db, current_user.id, "BRANCH_CREATED", "Branch", br.id, f"{br.name} ({payload.radius_meters}m)")
    return {"message": "Branch and GPS geofence created.", "id": br.id}


@router.put("/office-locations/{office_id}")
def update_office_location(
    office_id: int,
    payload: OfficeLocationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    loc = db.query(OfficeLocation).filter(OfficeLocation.id == office_id).first()
    if not loc:
        raise HTTPException(status_code=404, detail="Office location not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(loc, k, v)
    loc.updated_at = datetime.utcnow()
    db.commit()
    log_audit(db, current_user.id, "OFFICE_GPS_UPDATED", "OfficeLocation", loc.id, f"Lat={loc.latitude}, Lng={loc.longitude}, R={loc.radius_meters}m")
    return {"message": "Office GPS and timing settings saved."}


@router.post("/departments", status_code=201)
def add_department(payload: DeptDesigCreate, db: Session = Depends(get_db), current_user: User = Depends(require_roles("admin"))):
    if db.query(Department).filter(Department.name == payload.name).first():
        raise HTTPException(status_code=400, detail="Department already exists.")
    d = Department(name=payload.name, description=payload.description)
    db.add(d)
    db.commit()
    return {"message": "Department added.", "id": d.id}


@router.post("/designations", status_code=201)
def add_designation(payload: DeptDesigCreate, db: Session = Depends(get_db), current_user: User = Depends(require_roles("admin"))):
    if db.query(Designation).filter(Designation.name == payload.name).first():
        raise HTTPException(status_code=400, detail="Designation already exists.")
    d = Designation(name=payload.name, description=payload.description)
    db.add(d)
    db.commit()
    return {"message": "Designation added.", "id": d.id}


@router.get("/audit-logs")
def list_audit_logs(db: Session = Depends(get_db), current_user: User = Depends(require_roles("admin"))):
    logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(150).all()
    users = {u.id: u.full_name for u in db.query(User).all()}
    return [
        {
            "id": l.id,
            "user_name": users.get(l.user_id, "System"),
            "action": l.action,
            "entity_type": l.entity_type,
            "entity_id": l.entity_id,
            "details": l.details,
            "ip_address": l.ip_address,
            "created_at": l.created_at.isoformat() + "Z" if l.created_at else None,
        }
        for l in logs
    ]


@router.get("/notifications")
def my_notifications(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    rows = (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(30)
        .all()
    )
    return [
        {
            "id": n.id,
            "title": n.title,
            "message": n.message,
            "category": n.category,
            "is_read": n.is_read,
            "created_at": n.created_at.isoformat() + "Z" if n.created_at else None,
        }
        for n in rows
    ]


@router.put("/notifications/{notif_id}/read")
def mark_notification_read(notif_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    n = db.query(Notification).filter(Notification.id == notif_id, Notification.user_id == current_user.id).first()
    if n:
        n.is_read = True
        db.commit()
    return {"message": "Marked as read."}


@router.get("/backup")
def download_sqlite_backup(db: Session = Depends(get_db), current_user: User = Depends(require_roles("admin"))):
    """Download a snapshot of the SQLite database file (for PostgreSQL use pg_dump)."""
    if not DATABASE_URL.startswith("sqlite:///"):
        raise HTTPException(status_code=400, detail="Use pg_dump for PostgreSQL production backups.")
    db_path = DATABASE_URL.replace("sqlite:///", "", 1)
    if not os.path.exists(db_path):
        raise HTTPException(status_code=404, detail="Database file not found.")
    log_audit(db, current_user.id, "DATABASE_BACKUP_DOWNLOADED", "Database", "sqlite")
    return FileResponse(db_path, filename="magic_salary_book_backup.db", media_type="application/octet-stream")
