from datetime import date, datetime, timedelta
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import now_utc, now_ist, to_ist, verify_password, log_audit, create_notification
from app.models.models import (
    User, Employee, Attendance, BreakRecord, OfficeLocation,
    AttendanceCorrection, Holiday
)
from app.schemas.schemas import (
    BiometricPunchRequest, BreakStartRequest, AttendanceCorrectionCreate, ReviewActionRequest
)
from app.services import geo, webauthn_svc, attendance_svc
from app.api.deps import get_current_user, require_roles

router = APIRouter(prefix="/api/attendance", tags=["Attendance"])


def _get_user_employee(db: Session, user: User) -> Employee:
    emp = db.query(Employee).filter(Employee.user_id == user.id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="No employee record linked to this account.")
    return emp


def _get_office_for_emp(db: Session, emp: Employee) -> OfficeLocation:
    office = None
    if emp.branch_id:
        office = db.query(OfficeLocation).filter(OfficeLocation.branch_id == emp.branch_id).first()
    if not office:
        office = db.query(OfficeLocation).first()
    if not office:
        raise HTTPException(status_code=400, detail="No office GPS location configured by Admin.")
    return office


def _serialize_att(a: Attendance):
    cin = to_ist(a.check_in_time) if a.check_in_time else None
    cout = to_ist(a.check_out_time) if a.check_out_time else None
    return {
        "id": a.id,
        "employee_id": a.employee_id,
        "emp_code": a.employee.emp_code if a.employee else None,
        "employee_name": a.employee.full_name if a.employee else None,
        "department_name": a.employee.department.name if a.employee and a.employee.department else "—",
        "branch_name": a.employee.branch.name if a.employee and a.employee.branch else "—",
        "attendance_date": str(a.attendance_date),
        "check_in_time": cin.strftime("%I:%M %p") if cin else None,
        "check_out_time": cout.strftime("%I:%M %p") if cout else None,
        "check_in_iso": a.check_in_time.isoformat() + "Z" if a.check_in_time else None,
        "check_out_iso": a.check_out_time.isoformat() + "Z" if a.check_out_time else None,
        "total_work_minutes": a.total_work_minutes,
        "total_work_hours": round((a.total_work_minutes or 0) / 60.0, 2),
        "total_break_minutes": a.total_break_minutes,
        "overtime_minutes": a.overtime_minutes,
        "overtime_hours": round((a.overtime_minutes or 0) / 60.0, 2),
        "late_minutes": a.late_minutes,
        "is_late": a.is_late,
        "status": a.status,
        "verification_method": a.verification_method,
        "biometric_verified": a.biometric_verified,
        "check_in_distance_m": a.check_in_distance_m,
        "check_in_accuracy_m": a.check_in_accuracy_m,
        "check_in_gps_status": a.check_in_gps_status,
        "check_out_distance_m": a.check_out_distance_m,
        "check_out_gps_status": a.check_out_gps_status,
        "breaks": [
            {
                "id": b.id,
                "break_type": b.break_type,
                "is_paid": b.is_paid,
                "start_time": to_ist(b.start_time).strftime("%I:%M %p") if b.start_time else None,
                "end_time": to_ist(b.end_time).strftime("%I:%M %p") if b.end_time else None,
                "duration_minutes": b.duration_minutes,
                "is_active": b.end_time is None,
            }
            for b in a.breaks
        ],
    }


def _verify_identity(db: Session, user: User, payload: BiometricPunchRequest, purpose: str) -> bool:
    if payload.verification_method == "webauthn_gps":
        if not payload.challenge or not payload.credential_id:
            raise HTTPException(
                status_code=400,
                detail="Biometric WebAuthn challenge and credential are required.",
            )
        ok = webauthn_svc.verify_assertion(
            db,
            user_id=user.id,
            purpose=purpose,
            challenge=payload.challenge,
            credential_id=payload.credential_id,
            client_data_json=payload.client_data_json,
            signature=payload.signature,
        )
        if not ok:
            raise HTTPException(status_code=401, detail="Biometric authentication verification failed or challenge expired.")
        return True
    else:
        # Secure fallback PIN verification for unsupported WebAuthn devices
        if not payload.fallback_pin:
            raise HTTPException(status_code=400, detail="Fallback attendance PIN is required.")
        if not user.fallback_pin_hash or not verify_password(payload.fallback_pin, user.fallback_pin_hash):
            raise HTTPException(status_code=401, detail="Invalid fallback attendance PIN.")
        return False


@router.get("/today")
def get_my_today_attendance(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    emp = _get_user_employee(db, current_user)
    office = _get_office_for_emp(db, emp)
    today_ist = now_ist().date()

    att = (
        db.query(Attendance)
        .filter(Attendance.employee_id == emp.id, Attendance.attendance_date == today_ist)
        .first()
    )
    active_break = None
    if att:
        active_break = (
            db.query(BreakRecord)
            .filter(BreakRecord.attendance_id == att.id, BreakRecord.end_time == None)
            .first()
        )

    return {
        "server_time_ist": now_ist().strftime("%Y-%m-%d %H:%M:%S IST"),
        "today_date": str(today_ist),
        "office": {
            "office_name": office.office_name,
            "address": office.address,
            "latitude": office.latitude,
            "longitude": office.longitude,
            "radius_meters": office.radius_meters,
            "work_start_time": office.work_start_time,
            "work_end_time": office.work_end_time,
            "grace_period_minutes": office.grace_period_minutes,
        },
        "attendance": _serialize_att(att) if att else None,
        "has_active_break": active_break is not None,
        "active_break_id": active_break.id if active_break else None,
        "active_break_type": active_break.break_type if active_break else None,
    }


@router.post("/check-in")
def biometric_check_in(
    payload: BiometricPunchRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    emp = _get_user_employee(db, current_user)
    office = _get_office_for_emp(db, emp)
    today_ist = now_ist().date()

    # Prevent duplicate check-ins
    existing = (
        db.query(Attendance)
        .filter(Attendance.employee_id == emp.id, Attendance.attendance_date == today_ist)
        .first()
    )
    if existing and existing.check_in_time:
        raise HTTPException(status_code=409, detail="You have already checked in today.")

    # Verify GPS geofence
    geo_res = geo.verify_geofence(
        payload.latitude, payload.longitude,
        office.latitude, office.longitude,
        office.radius_meters, payload.accuracy_meters,
    )
    if not geo_res["within_radius"]:
        raise HTTPException(
            status_code=403,
            detail=f"Outside office geofence ({geo_res['distance_meters']}m away; allowed radius: {office.radius_meters}m).",
        )

    # Verify biometric WebAuthn (or fallback PIN)
    bio_verified = _verify_identity(db, current_user, payload, "check_in")

    server_utc = now_utc().replace(tzinfo=None)
    is_late, late_min = attendance_svc.calculate_late_minutes(server_utc, office)

    att = Attendance(
        employee_id=emp.id,
        branch_id=emp.branch_id,
        attendance_date=today_ist,
        check_in_time=server_utc,
        is_late=is_late,
        late_minutes=late_min,
        status="Present",
        verification_method=payload.verification_method,
        biometric_verified=bio_verified,
        check_in_lat=payload.latitude,
        check_in_lng=payload.longitude,
        check_in_accuracy_m=payload.accuracy_meters,
        check_in_distance_m=geo_res["distance_meters"],
        check_in_gps_status=geo_res["gps_status"],
        notes=payload.notes,
    )
    db.add(att)
    db.commit()
    db.refresh(att)

    if is_late:
        create_notification(
            db, current_user.id,
            "Late Arrival Recorded",
            f"You checked in {late_min} minutes after scheduled start time ({office.work_start_time}).",
            category="warning",
        )

    log_audit(db, current_user.id, "CHECK_IN", "Attendance", att.id, f"Method={payload.verification_method}, Dist={geo_res['distance_meters']}m, Late={late_min}m")
    return {
        "message": f"Check-in confirmed at {to_ist(server_utc).strftime('%I:%M %p')} IST." + (f" (Late by {late_min} mins)" if is_late else ""),
        "gps": geo_res,
        "attendance": _serialize_att(att),
    }


@router.post("/check-out")
def biometric_check_out(
    payload: BiometricPunchRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    emp = _get_user_employee(db, current_user)
    office = _get_office_for_emp(db, emp)
    today_ist = now_ist().date()

    att = (
        db.query(Attendance)
        .filter(Attendance.employee_id == emp.id, Attendance.attendance_date == today_ist)
        .first()
    )
    if not att or not att.check_in_time:
        raise HTTPException(status_code=400, detail="No check-in found for today. Please check in first.")
    if att.check_out_time:
        raise HTTPException(status_code=409, detail="You have already checked out today.")

    elapsed_min = max(0.1, (now_utc().replace(tzinfo=None) - att.check_in_time).total_seconds() / 60.0)
    geo_res = geo.verify_geofence(
        payload.latitude, payload.longitude,
        office.latitude, office.longitude,
        office.radius_meters, payload.accuracy_meters,
        prev_lat=att.check_in_lat, prev_lng=att.check_in_lng, prev_minutes_ago=elapsed_min,
    )
    if not geo_res["within_radius"]:
        raise HTTPException(
            status_code=403,
            detail=f"Outside office geofence ({geo_res['distance_meters']}m away; allowed radius: {office.radius_meters}m).",
        )

    _verify_identity(db, current_user, payload, "check_out")

    server_utc = now_utc().replace(tzinfo=None)
    # Close any open break automatically at check-out
    open_breaks = db.query(BreakRecord).filter(BreakRecord.attendance_id == att.id, BreakRecord.end_time == None).all()
    for b in open_breaks:
        b.end_time = server_utc

    att.check_out_time = server_utc
    att.check_out_lat = payload.latitude
    att.check_out_lng = payload.longitude
    att.check_out_accuracy_m = payload.accuracy_meters
    att.check_out_distance_m = geo_res["distance_meters"]
    att.check_out_gps_status = geo_res["gps_status"]

    attendance_svc.recalculate_attendance_metrics(db, att, office)
    log_audit(db, current_user.id, "CHECK_OUT", "Attendance", att.id, f"Work={att.total_work_minutes}m, OT={att.overtime_minutes}m")

    return {
        "message": f"Check-out confirmed at {to_ist(server_utc).strftime('%I:%M %p')} IST. Total worked: {round(att.total_work_minutes / 60.0, 2)} hrs.",
        "gps": geo_res,
        "attendance": _serialize_att(att),
    }


@router.post("/breaks/start")
def start_break(
    payload: BreakStartRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    emp = _get_user_employee(db, current_user)
    today_ist = now_ist().date()
    att = db.query(Attendance).filter(Attendance.employee_id == emp.id, Attendance.attendance_date == today_ist).first()
    if not att or not att.check_in_time:
        raise HTTPException(status_code=400, detail="Please check in before starting a break.")
    if att.check_out_time:
        raise HTTPException(status_code=400, detail="Cannot start a break after check-out.")

    open_b = db.query(BreakRecord).filter(BreakRecord.attendance_id == att.id, BreakRecord.end_time == None).first()
    if open_b:
        raise HTTPException(status_code=409, detail=f"You already have an active {open_b.break_type} break.")

    br = BreakRecord(
        attendance_id=att.id,
        employee_id=emp.id,
        break_type=payload.break_type,
        is_paid=payload.is_paid,
        start_time=now_utc().replace(tzinfo=None),
        notes=payload.notes,
    )
    db.add(br)
    db.commit()
    return {"message": f"{payload.break_type} break started.", "break_id": br.id}


@router.post("/breaks/{break_id}/end")
def end_break(
    break_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    emp = _get_user_employee(db, current_user)
    br = db.query(BreakRecord).filter(BreakRecord.id == break_id, BreakRecord.employee_id == emp.id).first()
    if not br:
        raise HTTPException(status_code=404, detail="Break record not found.")
    if br.end_time is not None:
        raise HTTPException(status_code=409, detail="This break has already ended.")

    br.end_time = now_utc().replace(tzinfo=None)
    br.duration_minutes = max(0, int((br.end_time - br.start_time).total_seconds() // 60))
    db.commit()

    office = _get_office_for_emp(db, emp)
    att = db.query(Attendance).filter(Attendance.id == br.attendance_id).first()
    if att:
        attendance_svc.recalculate_attendance_metrics(db, att, office)

    return {"message": f"{br.break_type} break ended ({br.duration_minutes} min).", "duration_minutes": br.duration_minutes}


@router.get("/history")
def list_attendance_history(
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    employee_id: Optional[int] = Query(None),
    department_id: Optional[int] = Query(None),
    branch_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Attendance).join(Employee, Attendance.employee_id == Employee.id)
    if current_user.role == "employee":
        emp = _get_user_employee(db, current_user)
        q = q.filter(Attendance.employee_id == emp.id)
    elif current_user.role == "manager" and current_user.branch_id:
        q = q.filter(Employee.branch_id == current_user.branch_id)
    elif branch_id:
        q = q.filter(Employee.branch_id == branch_id)

    if employee_id and current_user.role in ("admin", "manager"):
        q = q.filter(Attendance.employee_id == employee_id)
    if department_id and current_user.role in ("admin", "manager"):
        q = q.filter(Employee.department_id == department_id)
    if start_date:
        q = q.filter(Attendance.attendance_date >= start_date)
    if end_date:
        q = q.filter(Attendance.attendance_date <= end_date)

    records = q.order_by(Attendance.attendance_date.desc(), Attendance.id.desc()).limit(300).all()
    return [_serialize_att(r) for r in records]


@router.post("/corrections", status_code=201)
def request_correction(
    payload: AttendanceCorrectionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    emp = _get_user_employee(db, current_user)
    att = (
        db.query(Attendance)
        .filter(Attendance.employee_id == emp.id, Attendance.attendance_date == payload.attendance_date)
        .first()
    )
    corr = AttendanceCorrection(
        attendance_id=att.id if att else None,
        employee_id=emp.id,
        attendance_date=payload.attendance_date,
        requested_check_in=payload.requested_check_in,
        requested_check_out=payload.requested_check_out,
        reason=payload.reason,
        status="Pending",
    )
    db.add(corr)
    db.commit()
    return {"message": "Attendance correction request submitted.", "id": corr.id}


@router.get("/corrections")
def list_corrections(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(AttendanceCorrection, Employee).join(Employee, AttendanceCorrection.employee_id == Employee.id)
    if current_user.role == "employee":
        emp = _get_user_employee(db, current_user)
        q = q.filter(AttendanceCorrection.employee_id == emp.id)
    elif current_user.role == "manager" and current_user.branch_id:
        q = q.filter(Employee.branch_id == current_user.branch_id)

    rows = q.order_by(AttendanceCorrection.created_at.desc()).all()
    return [
        {
            "id": c.id,
            "employee_id": c.employee_id,
            "emp_code": e.emp_code,
            "employee_name": e.full_name,
            "attendance_date": str(c.attendance_date),
            "requested_check_in": c.requested_check_in,
            "requested_check_out": c.requested_check_out,
            "reason": c.reason,
            "status": c.status,
            "review_comment": c.review_comment,
        }
        for c, e in rows
    ]


@router.put("/corrections/{corr_id}/review")
def review_correction(
    corr_id: int,
    payload: ReviewActionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager")),
):
    corr = db.query(AttendanceCorrection).filter(AttendanceCorrection.id == corr_id).first()
    if not corr:
        raise HTTPException(status_code=404, detail="Correction request not found.")
    if corr.status != "Pending":
        raise HTTPException(status_code=400, detail="Correction request already reviewed.")

    corr.status = payload.status
    corr.reviewed_by_id = current_user.id
    corr.reviewed_at = datetime.utcnow()
    corr.review_comment = payload.review_comment

    emp = db.query(Employee).filter(Employee.id == corr.employee_id).first()
    if payload.status == "Approved" and emp:
        office = _get_office_for_emp(db, emp)
        att = (
            db.query(Attendance)
            .filter(Attendance.employee_id == emp.id, Attendance.attendance_date == corr.attendance_date)
            .first()
        )
        if not att:
            att = Attendance(
                employee_id=emp.id,
                branch_id=emp.branch_id,
                attendance_date=corr.attendance_date,
                status="Present",
                verification_method="admin_manual",
            )
            db.add(att)
            db.flush()
        d = corr.attendance_date
        if corr.requested_check_in:
            hh, mm = map(int, corr.requested_check_in.split(":"))
            att.check_in_time = datetime(d.year, d.month, d.day, hh, mm) - timedelta(hours=5, minutes=30)
            is_late, late_min = attendance_svc.calculate_late_minutes(att.check_in_time, office)
            att.is_late = is_late
            att.late_minutes = late_min
        if corr.requested_check_out:
            hh, mm = map(int, corr.requested_check_out.split(":"))
            att.check_out_time = datetime(d.year, d.month, d.day, hh, mm) - timedelta(hours=5, minutes=30)
        attendance_svc.recalculate_attendance_metrics(db, att, office)

    db.commit()
    log_audit(db, current_user.id, f"CORRECTION_{payload.status.upper()}", "AttendanceCorrection", corr.id)
    return {"message": f"Correction {payload.status.lower()}."}
