from datetime import datetime, date
from sqlalchemy import (
    Column, Integer, String, Float, Boolean, Date, DateTime, Text,
    ForeignKey, UniqueConstraint, Index
)
from sqlalchemy.orm import relationship
from app.core.database import Base


class Branch(Base):
    __tablename__ = "branches"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), unique=True, nullable=False)
    code = Column(String(20), unique=True, nullable=False)
    address = Column(Text, nullable=True)
    city = Column(String(80), nullable=True)
    state = Column(String(80), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    office_location = relationship("OfficeLocation", back_populates="branch", uselist=False, cascade="all, delete-orphan")
    employees = relationship("Employee", back_populates="branch")


class OfficeLocation(Base):
    __tablename__ = "office_locations"

    id = Column(Integer, primary_key=True, index=True)
    branch_id = Column(Integer, ForeignKey("branches.id", ondelete="CASCADE"), unique=True, nullable=False)
    office_name = Column(String(150), nullable=False)
    address = Column(Text, nullable=True)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    radius_meters = Column(Float, default=100.0, nullable=False)
    work_start_time = Column(String(10), default="09:00", nullable=False)  # HH:MM
    work_end_time = Column(String(10), default="18:00", nullable=False)    # HH:MM
    grace_period_minutes = Column(Integer, default=10, nullable=False)
    half_day_hours = Column(Float, default=4.5, nullable=False)
    full_day_hours = Column(Float, default=8.0, nullable=False)
    weekly_off_days = Column(String(50), default="Sunday", nullable=False)  # Comma-separated weekday names
    timezone = Column(String(50), default="Asia/Kolkata", nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    branch = relationship("Branch", back_populates="office_location")


class Department(Base):
    __tablename__ = "departments"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)
    description = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    employees = relationship("Employee", back_populates="department")


class Designation(Base):
    __tablename__ = "designations"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)
    description = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    employees = relationship("Employee", back_populates="designation")


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(150), unique=True, index=True, nullable=False)
    full_name = Column(String(150), nullable=False)
    hashed_password = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False, default="employee", index=True)  # admin | manager | employee
    is_active = Column(Boolean, default=True, nullable=False)
    branch_id = Column(Integer, ForeignKey("branches.id", ondelete="SET NULL"), nullable=True)
    fallback_pin_hash = Column(String(255), nullable=True)  # For unsupported WebAuthn devices
    last_login_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    employee = relationship("Employee", back_populates="user", uselist=False)
    biometric_credentials = relationship("BiometricCredential", back_populates="user", cascade="all, delete-orphan")
    devices = relationship("RegisteredDevice", back_populates="user", cascade="all, delete-orphan")
    notifications = relationship("Notification", back_populates="user", cascade="all, delete-orphan")


class Employee(Base):
    __tablename__ = "employees"

    id = Column(Integer, primary_key=True, index=True)
    emp_code = Column(String(30), unique=True, index=True, nullable=False)  # Auto-generated e.g. EMP-0001
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), unique=True, nullable=True)
    photo_url = Column(String(255), nullable=True)
    full_name = Column(String(150), nullable=False, index=True)
    phone = Column(String(30), nullable=False)
    email = Column(String(150), unique=True, index=True, nullable=False)
    department_id = Column(Integer, ForeignKey("departments.id", ondelete="SET NULL"), nullable=True, index=True)
    designation_id = Column(Integer, ForeignKey("designations.id", ondelete="SET NULL"), nullable=True, index=True)
    branch_id = Column(Integer, ForeignKey("branches.id", ondelete="SET NULL"), nullable=True, index=True)
    office_location_label = Column(String(150), nullable=True)
    joining_date = Column(Date, nullable=False)
    status = Column(String(20), default="Active", nullable=False, index=True)  # Active | Inactive
    monthly_salary = Column(Float, default=0.0, nullable=False)
    daily_wage = Column(Float, nullable=True)
    address = Column(Text, nullable=True)
    emergency_contact = Column(String(80), nullable=True)
    location_consent_given = Column(Boolean, default=False, nullable=False)
    location_consent_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", back_populates="employee")
    department = relationship("Department", back_populates="employees")
    designation = relationship("Designation", back_populates="employees")
    branch = relationship("Branch", back_populates="employees")
    salary_structure = relationship("SalaryStructure", back_populates="employee", uselist=False, cascade="all, delete-orphan")
    attendances = relationship("Attendance", back_populates="employee", cascade="all, delete-orphan")
    leave_requests = relationship("LeaveRequest", back_populates="employee", cascade="all, delete-orphan")
    leave_balances = relationship("LeaveBalance", back_populates="employee", cascade="all, delete-orphan")
    payrolls = relationship("Payroll", back_populates="employee", cascade="all, delete-orphan")


class Attendance(Base):
    __tablename__ = "attendances"
    __table_args__ = (
        UniqueConstraint("employee_id", "attendance_date", name="uq_employee_attendance_date"),
        Index("ix_attendance_date_status", "attendance_date", "status"),
    )

    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    branch_id = Column(Integer, ForeignKey("branches.id", ondelete="SET NULL"), nullable=True)
    attendance_date = Column(Date, nullable=False, index=True)

    check_in_time = Column(DateTime, nullable=True)
    check_out_time = Column(DateTime, nullable=True)
    total_work_minutes = Column(Integer, default=0, nullable=False)
    total_break_minutes = Column(Integer, default=0, nullable=False)
    overtime_minutes = Column(Integer, default=0, nullable=False)
    late_minutes = Column(Integer, default=0, nullable=False)
    is_late = Column(Boolean, default=False, nullable=False)

    status = Column(String(20), default="Present", nullable=False)  # Present | Absent | Half-Day | Leave | Holiday
    verification_method = Column(String(30), default="webauthn_gps", nullable=False)  # webauthn_gps | pin_gps | admin_manual

    # GPS verification metadata (collected only at punch time)
    check_in_lat = Column(Float, nullable=True)
    check_in_lng = Column(Float, nullable=True)
    check_in_accuracy_m = Column(Float, nullable=True)
    check_in_distance_m = Column(Float, nullable=True)
    check_in_gps_status = Column(String(30), nullable=True)  # verified | suspicious | fallback | outside

    check_out_lat = Column(Float, nullable=True)
    check_out_lng = Column(Float, nullable=True)
    check_out_accuracy_m = Column(Float, nullable=True)
    check_out_distance_m = Column(Float, nullable=True)
    check_out_gps_status = Column(String(30), nullable=True)

    biometric_verified = Column(Boolean, default=False, nullable=False)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    employee = relationship("Employee", back_populates="attendances")
    breaks = relationship("BreakRecord", back_populates="attendance", cascade="all, delete-orphan")


class BreakRecord(Base):
    __tablename__ = "breaks"

    id = Column(Integer, primary_key=True, index=True)
    attendance_id = Column(Integer, ForeignKey("attendances.id", ondelete="CASCADE"), nullable=False, index=True)
    employee_id = Column(Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    break_type = Column(String(30), nullable=False)  # Lunch | Tea | Other
    is_paid = Column(Boolean, default=False, nullable=False)
    start_time = Column(DateTime, nullable=False)
    end_time = Column(DateTime, nullable=True)
    duration_minutes = Column(Integer, default=0, nullable=False)
    notes = Column(String(255), nullable=True)

    attendance = relationship("Attendance", back_populates="breaks")


class AttendanceCorrection(Base):
    __tablename__ = "attendance_corrections"

    id = Column(Integer, primary_key=True, index=True)
    attendance_id = Column(Integer, ForeignKey("attendances.id", ondelete="CASCADE"), nullable=True)
    employee_id = Column(Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    attendance_date = Column(Date, nullable=False)
    requested_check_in = Column(String(10), nullable=True)   # HH:MM
    requested_check_out = Column(String(10), nullable=True)  # HH:MM
    reason = Column(Text, nullable=False)
    status = Column(String(20), default="Pending", nullable=False)  # Pending | Approved | Rejected
    reviewed_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    review_comment = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class LeaveType(Base):
    __tablename__ = "leave_types"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(10), unique=True, nullable=False)  # CL | SL | EL | UL
    name = Column(String(80), nullable=False)
    annual_quota = Column(Float, default=12.0, nullable=False)
    is_paid = Column(Boolean, default=True, nullable=False)
    description = Column(String(255), nullable=True)


class LeaveBalance(Base):
    __tablename__ = "leave_balances"
    __table_args__ = (
        UniqueConstraint("employee_id", "leave_type_id", "year", name="uq_emp_leave_year"),
    )

    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    leave_type_id = Column(Integer, ForeignKey("leave_types.id", ondelete="CASCADE"), nullable=False)
    year = Column(Integer, nullable=False)
    allocated_days = Column(Float, default=0.0, nullable=False)
    used_days = Column(Float, default=0.0, nullable=False)

    employee = relationship("Employee", back_populates="leave_balances")
    leave_type = relationship("LeaveType")


class LeaveRequest(Base):
    __tablename__ = "leave_requests"

    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    leave_type_id = Column(Integer, ForeignKey("leave_types.id", ondelete="CASCADE"), nullable=False)
    start_date = Column(Date, nullable=False, index=True)
    end_date = Column(Date, nullable=False)
    num_days = Column(Float, nullable=False)
    reason = Column(Text, nullable=False)
    status = Column(String(20), default="Pending", nullable=False, index=True)  # Pending | Approved | Rejected
    reviewed_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    review_comment = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    employee = relationship("Employee", back_populates="leave_requests")
    leave_type = relationship("LeaveType")


class Holiday(Base):
    __tablename__ = "holidays"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    holiday_date = Column(Date, nullable=False, index=True)
    category = Column(String(40), nullable=False)  # National | Festival | Company | Weekly Off
    branch_id = Column(Integer, ForeignKey("branches.id", ondelete="SET NULL"), nullable=True)
    description = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class SalaryStructure(Base):
    __tablename__ = "salary_structures"

    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(Integer, ForeignKey("employees.id", ondelete="CASCADE"), unique=True, nullable=False)
    basic_salary = Column(Float, default=0.0, nullable=False)
    hra_allowance = Column(Float, default=0.0, nullable=False)
    conveyance_allowance = Column(Float, default=0.0, nullable=False)
    other_allowances = Column(Float, default=0.0, nullable=False)
    daily_wage = Column(Float, nullable=True)
    overtime_rate_per_hour = Column(Float, default=0.0, nullable=False)
    pf_deduction = Column(Float, default=0.0, nullable=False)
    esi_deduction = Column(Float, default=0.0, nullable=False)
    tax_deduction = Column(Float, default=0.0, nullable=False)
    other_deductions = Column(Float, default=0.0, nullable=False)
    late_penalty_per_occurrence = Column(Float, default=0.0, nullable=False)
    enable_late_penalty = Column(Boolean, default=False, nullable=False)
    advance_salary = Column(Float, default=0.0, nullable=False)
    effective_from = Column(Date, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    employee = relationship("Employee", back_populates="salary_structure")


class Payroll(Base):
    __tablename__ = "payrolls"
    __table_args__ = (
        UniqueConstraint("employee_id", "month", "year", "revision", name="uq_emp_payroll_period_rev"),
        Index("ix_payroll_period", "year", "month"),
    )

    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    month = Column(Integer, nullable=False)  # 1..12
    year = Column(Integer, nullable=False)
    revision = Column(Integer, default=1, nullable=False)
    is_latest = Column(Boolean, default=True, nullable=False)
    revision_reason = Column(String(255), nullable=True)

    total_working_days = Column(Float, default=0.0, nullable=False)
    present_days = Column(Float, default=0.0, nullable=False)
    half_days = Column(Float, default=0.0, nullable=False)
    paid_leave_days = Column(Float, default=0.0, nullable=False)
    unpaid_leave_days = Column(Float, default=0.0, nullable=False)
    absent_days = Column(Float, default=0.0, nullable=False)
    holiday_days = Column(Float, default=0.0, nullable=False)
    late_count = Column(Integer, default=0, nullable=False)
    overtime_hours = Column(Float, default=0.0, nullable=False)

    basic_earnings = Column(Float, default=0.0, nullable=False)
    allowances = Column(Float, default=0.0, nullable=False)
    overtime_amount = Column(Float, default=0.0, nullable=False)
    gross_salary = Column(Float, default=0.0, nullable=False)
    fixed_deductions = Column(Float, default=0.0, nullable=False)
    late_penalty = Column(Float, default=0.0, nullable=False)
    advance_deduction = Column(Float, default=0.0, nullable=False)
    unpaid_leave_deduction = Column(Float, default=0.0, nullable=False)
    total_deductions = Column(Float, default=0.0, nullable=False)
    net_salary = Column(Float, default=0.0, nullable=False)

    status = Column(String(20), default="Processed", nullable=False)  # Processed | Approved | Revised | Paid
    processed_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    approved_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    approved_at = Column(DateTime, nullable=True)
    processed_at = Column(DateTime, default=datetime.utcnow)

    employee = relationship("Employee", back_populates="payrolls")
    salary_slip = relationship("SalarySlip", back_populates="payroll", uselist=False, cascade="all, delete-orphan")


class SalarySlip(Base):
    __tablename__ = "salary_slips"

    id = Column(Integer, primary_key=True, index=True)
    payroll_id = Column(Integer, ForeignKey("payrolls.id", ondelete="CASCADE"), unique=True, nullable=False)
    slip_number = Column(String(50), unique=True, nullable=False)
    generated_at = Column(DateTime, default=datetime.utcnow)
    download_count = Column(Integer, default=0, nullable=False)

    payroll = relationship("Payroll", back_populates="salary_slip")


class BiometricCredential(Base):
    """Stores ONLY public WebAuthn credential metadata — never fingerprints, face templates, or raw biometric data."""
    __tablename__ = "biometric_credentials"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    credential_id = Column(String(512), unique=True, nullable=False, index=True)
    public_key = Column(Text, nullable=False)  # PEM / base64url encoded SPKI or attestation object metadata
    sign_count = Column(Integer, default=0, nullable=False)
    authenticator_type = Column(String(40), default="platform", nullable=False)  # platform (TouchID/FaceID/Android Bio)
    device_name = Column(String(120), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    last_used_at = Column(DateTime, nullable=True)

    user = relationship("User", back_populates="biometric_credentials")


class RegisteredDevice(Base):
    __tablename__ = "registered_devices"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    device_fingerprint = Column(String(255), nullable=False)
    device_name = Column(String(120), nullable=False)
    platform = Column(String(60), nullable=True)  # Android / iOS / Desktop
    browser = Column(String(80), nullable=True)
    is_trusted = Column(Boolean, default=True, nullable=False)
    registered_at = Column(DateTime, default=datetime.utcnow)
    last_seen_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="devices")


class WebAuthnChallenge(Base):
    __tablename__ = "webauthn_challenges"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    challenge = Column(String(255), unique=True, nullable=False, index=True)
    purpose = Column(String(30), nullable=False)  # register | check_in | check_out
    expires_at = Column(DateTime, nullable=False)
    is_used = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    action = Column(String(80), nullable=False, index=True)
    entity_type = Column(String(60), nullable=False)
    entity_id = Column(String(60), nullable=True)
    details = Column(Text, nullable=True)
    ip_address = Column(String(60), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(150), nullable=False)
    message = Column(Text, nullable=False)
    category = Column(String(30), default="info", nullable=False)  # info | warning | success | error
    is_read = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    user = relationship("User", back_populates="notifications")
