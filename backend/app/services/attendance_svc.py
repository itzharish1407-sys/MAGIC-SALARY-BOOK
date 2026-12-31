from datetime import datetime, time, date
from typing import Tuple
from sqlalchemy.orm import Session
from app.models.models import Attendance, BreakRecord, OfficeLocation
from app.core.security import to_ist


def parse_hhmm(value: str) -> time:
    parts = value.strip().split(":")
    return time(hour=int(parts[0]), minute=int(parts[1]))


def calculate_late_minutes(check_in_utc: datetime, office: OfficeLocation) -> Tuple[bool, int]:
    """
    Compare check-in time (converted to business timezone IST) against office start time.
    Example: office=09:00, grace=10m, check-in=09:20 -> is_late=True, late_minutes=20.
    """
    local_in = to_ist(check_in_utc)
    start_t = parse_hhmm(office.work_start_time if office else "09:00")
    grace = office.grace_period_minutes if office else 10

    scheduled = local_in.replace(hour=start_t.hour, minute=start_t.minute, second=0, microsecond=0)
    diff_minutes = int((local_in - scheduled).total_seconds() // 60)

    if diff_minutes > grace:
        return True, diff_minutes
    return False, 0


def recalculate_attendance_metrics(db: Session, attendance: Attendance, office: OfficeLocation):
    """Recalculate break minutes, net working hours, overtime, and status."""
    breaks = db.query(BreakRecord).filter(BreakRecord.attendance_id == attendance.id).all()
    total_break = 0
    unpaid_break = 0
    for b in breaks:
        if b.end_time and b.start_time:
            b.duration_minutes = max(0, int((b.end_time - b.start_time).total_seconds() // 60))
            total_break += b.duration_minutes
            if not b.is_paid:
                unpaid_break += b.duration_minutes

    attendance.total_break_minutes = total_break

    if attendance.check_in_time and attendance.check_out_time:
        gross_minutes = max(0, int((attendance.check_out_time - attendance.check_in_time).total_seconds() // 60))
        net_minutes = max(0, gross_minutes - unpaid_break)
        attendance.total_work_minutes = net_minutes

        full_day_min = int((office.full_day_hours if office else 8.0) * 60)
        half_day_min = int((office.half_day_hours if office else 4.5) * 60)

        if net_minutes > full_day_min:
            attendance.overtime_minutes = net_minutes - full_day_min
        else:
            attendance.overtime_minutes = 0

        if attendance.status not in ("Leave", "Holiday"):
            if net_minutes >= full_day_min - 60:
                attendance.status = "Present"
            elif net_minutes >= half_day_min - 30:
                attendance.status = "Half-Day"
            else:
                attendance.status = "Half-Day"
    db.commit()
    db.refresh(attendance)
