from datetime import date, datetime, timedelta, timezone
import random
from sqlalchemy.orm import Session
from app.models.models import (
    Branch, OfficeLocation, Department, Designation, User, Employee,
    LeaveType, LeaveBalance, LeaveRequest, Holiday, SalaryStructure,
    Attendance, BreakRecord, Payroll, SalarySlip, Notification, AuditLog
)
from app.core.security import hash_password
from app.services.payroll_svc import process_employee_payroll


def seed_database(db: Session):
    """Seed realistic initial data once if the database is empty."""
    if db.query(User).first() is not None:
        return

    # 1. Branches & GPS Office Locations
    hq = Branch(
        name="Tirupati HQ",
        code="TPT-HQ",
        address="Air Bypass Road, Tirupati",
        city="Tirupati",
        state="Andhra Pradesh",
        is_active=True,
    )
    blr = Branch(
        name="Bengaluru Tech Hub",
        code="BLR-01",
        address="HSR Layout Sector 2, Bengaluru",
        city="Bengaluru",
        state="Karnataka",
        is_active=True,
    )
    db.add_all([hq, blr])
    db.flush()

    db.add_all([
        OfficeLocation(
            branch_id=hq.id,
            office_name="Magic Salary Book Tirupati HQ",
            address="12-4-88, Air Bypass Road, Tirupati, AP 517501",
            latitude=13.6288,
            longitude=79.4192,
            radius_meters=100.0,
            work_start_time="09:00",
            work_end_time="18:00",
            grace_period_minutes=10,
            half_day_hours=4.5,
            full_day_hours=8.0,
            weekly_off_days="Sunday",
            timezone="Asia/Kolkata",
        ),
        OfficeLocation(
            branch_id=blr.id,
            office_name="Magic Salary Book Bengaluru Hub",
            address="27th Main, HSR Layout, Bengaluru, KA 560102",
            latitude=12.9121,
            longitude=77.6446,
            radius_meters=150.0,
            work_start_time="09:30",
            work_end_time="18:30",
            grace_period_minutes=15,
            half_day_hours=4.5,
            full_day_hours=8.0,
            weekly_off_days="Sunday",
            timezone="Asia/Kolkata",
        ),
    ])

    # 2. Departments & Designations
    dept_names = ["Engineering", "Human Resources", "Operations", "Finance", "Sales"]
    depts = {}
    for dn in dept_names:
        d = Department(name=dn, description=f"{dn} department")
        db.add(d)
        db.flush()
        depts[dn] = d

    desig_names = [
        "Software Engineer", "Senior Engineer", "HR Manager", "Branch Manager",
        "Accountant", "Operations Executive", "Sales Lead", "UI/UX Designer",
    ]
    desigs = {}
    for dg in desig_names:
        d = Designation(name=dg, description=f"{dg} role")
        db.add(d)
        db.flush()
        desigs[dg] = d

    # 3. Leave Types
    lt_cl = LeaveType(code="CL", name="Casual Leave", annual_quota=12, is_paid=True, description="Personal & short notice leaves")
    lt_sl = LeaveType(code="SL", name="Sick Leave", annual_quota=10, is_paid=True, description="Medical & recovery leaves")
    lt_el = LeaveType(code="EL", name="Earned Leave", annual_quota=15, is_paid=True, description="Privilege / annual accrued leaves")
    lt_ul = LeaveType(code="UL", name="Unpaid Leave", annual_quota=30, is_paid=False, description="Loss of pay leave")
    db.add_all([lt_cl, lt_sl, lt_el, lt_ul])
    db.flush()
    all_leave_types = [lt_cl, lt_sl, lt_el, lt_ul]

    # 4. Users & Employees
    admin_user = User(
        email="admin@magicsalarybook.in",
        full_name="Suresh Reddy",
        hashed_password=hash_password("Admin@123"),
        role="admin",
        branch_id=hq.id,
        fallback_pin_hash=hash_password("1234"),
        is_active=True,
    )
    mgr_user = User(
        email="manager@magicsalarybook.in",
        full_name="Priya Nair",
        hashed_password=hash_password("Manager@123"),
        role="manager",
        branch_id=hq.id,
        fallback_pin_hash=hash_password("1234"),
        is_active=True,
    )
    db.add_all([admin_user, mgr_user])
    db.flush()

    staff_seed = [
        ("EMP-0001", "Suresh Reddy", "admin@magicsalarybook.in", "+91 98480 11001", "Human Resources", "HR Manager", hq, 85000, date(2023, 1, 15), admin_user, "admin"),
        ("EMP-0002", "Priya Nair", "manager@magicsalarybook.in", "+91 98480 11002", "Operations", "Branch Manager", hq, 65000, date(2023, 4, 1), mgr_user, "manager"),
        ("EMP-0003", "Karthik Rao", "employee@magicsalarybook.in", "+91 98480 11003", "Engineering", "Senior Engineer", hq, 72000, date(2024, 2, 10), None, "employee"),
        ("EMP-0004", "Ananya Sharma", "ananya@magicsalarybook.in", "+91 98480 11004", "Engineering", "UI/UX Designer", hq, 54000, date(2024, 6, 1), None, "employee"),
        ("EMP-0005", "Ravi Kumar", "ravi@magicsalarybook.in", "+91 98480 11005", "Finance", "Accountant", hq, 48000, date(2024, 8, 12), None, "employee"),
        ("EMP-0006", "Meena Krishnan", "meena@magicsalarybook.in", "+91 98480 11006", "Sales", "Sales Lead", blr, 60000, date(2024, 3, 18), None, "employee"),
        ("EMP-0007", "Arjun Verma", "arjun@magicsalarybook.in", "+91 98480 11007", "Engineering", "Software Engineer", blr, 58000, date(2025, 1, 6), None, "employee"),
        ("EMP-0008", "Divya Menon", "divya@magicsalarybook.in", "+91 98480 11008", "Operations", "Operations Executive", hq, 36000, date(2025, 5, 12), None, "employee"),
    ]

    employees = []
    today = date.today()
    for code, name, email, phone, dept_n, desig_n, br, sal, jdate, u_obj, role in staff_seed:
        if u_obj is None:
            u_obj = User(
                email=email,
                full_name=name,
                hashed_password=hash_password("Employee@123"),
                role=role,
                branch_id=br.id,
                fallback_pin_hash=hash_password("1234"),
                is_active=True,
            )
            db.add(u_obj)
            db.flush()

        emp = Employee(
            emp_code=code,
            user_id=u_obj.id,
            full_name=name,
            phone=phone,
            email=email,
            department_id=depts[dept_n].id,
            designation_id=desigs[desig_n].id,
            branch_id=br.id,
            office_location_label=f"{br.name} Office",
            joining_date=jdate,
            status="Active",
            monthly_salary=float(sal),
            daily_wage=round(sal / 26.0, 2),
            address=f"{br.city}, {br.state}",
            emergency_contact="+91 98480 99900",
            location_consent_given=True,
            location_consent_at=datetime.utcnow(),
        )
        db.add(emp)
        db.flush()
        employees.append(emp)

        ss = SalaryStructure(
            employee_id=emp.id,
            basic_salary=round(sal * 0.60, 2),
            hra_allowance=round(sal * 0.25, 2),
            conveyance_allowance=round(sal * 0.10, 2),
            other_allowances=round(sal * 0.05, 2),
            daily_wage=round(sal / 26.0, 2),
            overtime_rate_per_hour=round((sal / 26.0 / 8.0) * 1.5, 2),
            pf_deduction=round(min(sal * 0.60 * 0.12, 1800.0), 2),
            esi_deduction=0.0 if sal > 21000 else round(sal * 0.0075, 2),
            tax_deduction=round(sal * 0.03, 2) if sal >= 60000 else 0.0,
            other_deductions=0.0,
            late_penalty_per_occurrence=150.0,
            enable_late_penalty=False,
            advance_salary=0.0,
            effective_from=jdate,
        )
        db.add(ss)

        for lt in all_leave_types:
            used = 2.0 if lt.code == "CL" else (1.0 if lt.code == "SL" else 0.0)
            db.add(LeaveBalance(
                employee_id=emp.id,
                leave_type_id=lt.id,
                year=today.year,
                allocated_days=lt.annual_quota,
                used_days=used,
            ))

    # 5. Holidays
    yr = today.year
    holidays_data = [
        ("New Year's Day", date(yr, 1, 1), "Company", "Annual company holiday"),
        ("Makar Sankranti / Pongal", date(yr, 1, 14), "Festival", "Harvest festival holiday"),
        ("Republic Day", date(yr, 1, 26), "National", "National holiday"),
        ("Ugadi", date(yr, 3, 29), "Festival", "Telugu & Kannada New Year"),
        ("Independence Day", date(yr, 8, 15), "National", "National holiday"),
        ("Gandhi Jayanti", date(yr, 10, 2), "National", "National holiday"),
        ("Diwali", date(yr, 11, 8), "Festival", "Festival of lights"),
        ("Christmas", date(yr, 12, 25), "Festival", "Christmas holiday"),
        ("New Year's Day (Next)", date(yr + 1, 1, 1), "Company", "Upcoming annual holiday"),
    ]
    for hname, hdate, hcat, hdesc in holidays_data:
        db.add(Holiday(name=hname, holiday_date=hdate, category=hcat, description=hdesc))

    # 6. Realistic Attendance for last 30 days (skipping Sundays)
    rng = random.Random(42)
    holiday_dates = {h[1] for h in holidays_data}
    for days_ago in range(30, 0, -1):
        d = today - timedelta(days=days_ago)
        if d.weekday() == 6 or d in holiday_dates:
            continue
        for emp in employees:
            roll = rng.random()
            if roll < 0.06:
                continue  # Absent
            # UTC times corresponding to IST 08:50..09:35
            is_late = roll < 0.24
            in_min = rng.randint(15, 42) if is_late else rng.randint(-10, 8)
            ist_hour_in = 9 + (in_min // 60)
            ist_min_in = in_min % 60
            # Convert IST to UTC (-5:30)
            local_in = datetime(d.year, d.month, d.day, ist_hour_in, ist_min_in, 0)
            utc_in = local_in - timedelta(hours=5, minutes=30)

            work_extra = rng.choice([0, 0, 0, 45, 90, 120])
            is_half = roll > 0.94
            if is_half:
                utc_out = utc_in + timedelta(hours=4, minutes=30)
                status = "Half-Day"
                ot_min = 0
                work_min = 270
                break_min = 0
            else:
                utc_out = utc_in + timedelta(hours=9, minutes=work_extra)
                status = "Present"
                break_min = 45
                work_min = (9 * 60 + work_extra) - break_min
                ot_min = max(0, work_min - 480)

            late_m = max(0, in_min) if is_late else 0
            att = Attendance(
                employee_id=emp.id,
                branch_id=emp.branch_id,
                attendance_date=d,
                check_in_time=utc_in,
                check_out_time=utc_out,
                total_work_minutes=work_min,
                total_break_minutes=break_min,
                overtime_minutes=ot_min,
                late_minutes=late_m,
                is_late=is_late,
                status=status,
                verification_method="webauthn_gps",
                check_in_lat=13.6288 if emp.branch_id == hq.id else 12.9121,
                check_in_lng=79.4192 if emp.branch_id == hq.id else 77.6446,
                check_in_accuracy_m=round(rng.uniform(8, 28), 1),
                check_in_distance_m=round(rng.uniform(5, 65), 1),
                check_in_gps_status="verified",
                check_out_lat=13.6288 if emp.branch_id == hq.id else 12.9121,
                check_out_lng=79.4192 if emp.branch_id == hq.id else 77.6446,
                check_out_accuracy_m=round(rng.uniform(8, 28), 1),
                check_out_distance_m=round(rng.uniform(5, 65), 1),
                check_out_gps_status="verified",
                biometric_verified=True,
            )
            db.add(att)
            db.flush()
            if not is_half:
                b_start = utc_in + timedelta(hours=4)
                db.add(BreakRecord(
                    attendance_id=att.id,
                    employee_id=emp.id,
                    break_type="Lunch",
                    is_paid=False,
                    start_time=b_start,
                    end_time=b_start + timedelta(minutes=45),
                    duration_minutes=45,
                ))

    # 7. Sample Leave Requests
    db.add_all([
        LeaveRequest(
            employee_id=employees[2].id,
            leave_type_id=lt_cl.id,
            start_date=today + timedelta(days=3),
            end_date=today + timedelta(days=4),
            num_days=2,
            reason="Family function in Vijayawada",
            status="Pending",
        ),
        LeaveRequest(
            employee_id=employees[3].id,
            leave_type_id=lt_sl.id,
            start_date=today - timedelta(days=5),
            end_date=today - timedelta(days=5),
            num_days=1,
            reason="Fever and medical rest",
            status="Approved",
            reviewed_by_id=mgr_user.id,
            reviewed_at=datetime.utcnow() - timedelta(days=4),
            review_comment="Take care",
        ),
        LeaveRequest(
            employee_id=employees[5].id,
            leave_type_id=lt_el.id,
            start_date=today + timedelta(days=8),
            end_date=today + timedelta(days=10),
            num_days=3,
            reason="Planned annual vacation",
            status="Pending",
        ),
    ])

    # 8. Welcome Notifications & Audit Log
    db.add_all([
        Notification(
            user_id=admin_user.id,
            title="Welcome to Magic Salary Book",
            message="2 branches configured with GPS geofencing and WebAuthn biometric attendance.",
            category="info",
        ),
        Notification(
            user_id=mgr_user.id,
            title="Pending Leave Approvals",
            message="There are 2 pending leave requests waiting for review.",
            category="warning",
        ),
        AuditLog(
            user_id=admin_user.id,
            action="SYSTEM_INITIALIZED",
            entity_type="System",
            entity_id="1",
            details="Initial branches, employees, leave types, and holidays configured.",
        ),
    ])
    db.commit()

    # 9. Process previous month payroll so charts & payroll reports have real DB data
    prev_month_date = today.replace(day=1) - timedelta(days=1)
    for emp in employees:
        try:
            pr = process_employee_payroll(
                db, emp, prev_month_date.month, prev_month_date.year, processed_by_id=admin_user.id
            )
            pr.status = "Approved"
            pr.approved_by_id = admin_user.id
            pr.approved_at = datetime.utcnow()
            db.commit()
        except Exception:
            db.rollback()
