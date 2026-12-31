from datetime import date, datetime
from typing import Optional, List
from pydantic import BaseModel, Field, ConfigDict


# ---- Auth ----
class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=150)
    password: str = Field(..., min_length=4, max_length=128)


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=6, max_length=128)


class SetFallbackPinRequest(BaseModel):
    pin: str = Field(..., min_length=4, max_length=8)


class WebAuthnChallengeRequest(BaseModel):
    purpose: str = Field(..., pattern="^(register|check_in|check_out)$")


class WebAuthnRegisterVerifyRequest(BaseModel):
    challenge: str
    credential_id: str
    public_key: str
    device_name: str = "My Smartphone"
    platform: Optional[str] = None
    browser: Optional[str] = None


class UserCreate(BaseModel):
    email: str
    full_name: str
    password: str = Field(..., min_length=6)
    role: str = Field(..., pattern="^(admin|manager|employee)$")
    branch_id: Optional[int] = None


# ---- Org & Settings ----
class BranchCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    code: str = Field(..., min_length=2, max_length=20)
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    office_name: str
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    radius_meters: float = Field(default=100.0, ge=20, le=5000)
    work_start_time: str = "09:00"
    work_end_time: str = "18:00"
    grace_period_minutes: int = Field(default=10, ge=0, le=120)
    half_day_hours: float = Field(default=4.5, ge=1, le=10)
    full_day_hours: float = Field(default=8.0, ge=2, le=16)
    weekly_off_days: str = "Sunday"


class OfficeLocationUpdate(BaseModel):
    office_name: Optional[str] = None
    address: Optional[str] = None
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    radius_meters: Optional[float] = Field(default=None, ge=20, le=5000)
    work_start_time: Optional[str] = None
    work_end_time: Optional[str] = None
    grace_period_minutes: Optional[int] = Field(default=None, ge=0, le=120)
    half_day_hours: Optional[float] = Field(default=None, ge=1, le=10)
    full_day_hours: Optional[float] = Field(default=None, ge=2, le=16)
    weekly_off_days: Optional[str] = None


class DeptDesigCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    description: Optional[str] = None


# ---- Employees ----
class EmployeeCreate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    phone: str = Field(..., min_length=7, max_length=30)
    email: str = Field(..., min_length=5, max_length=150)
    department_id: Optional[int] = None
    designation_id: Optional[int] = None
    branch_id: Optional[int] = None
    office_location_label: Optional[str] = None
    joining_date: date
    status: str = Field(default="Active", pattern="^(Active|Inactive)$")
    monthly_salary: float = Field(..., ge=0)
    daily_wage: Optional[float] = Field(default=None, ge=0)
    address: Optional[str] = None
    emergency_contact: Optional[str] = None
    role: str = Field(default="employee", pattern="^(admin|manager|employee)$")
    initial_password: str = Field(default="Welcome@123", min_length=6)


class EmployeeUpdate(BaseModel):
    full_name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    department_id: Optional[int] = None
    designation_id: Optional[int] = None
    branch_id: Optional[int] = None
    office_location_label: Optional[str] = None
    joining_date: Optional[date] = None
    status: Optional[str] = Field(default=None, pattern="^(Active|Inactive)$")
    monthly_salary: Optional[float] = Field(default=None, ge=0)
    daily_wage: Optional[float] = Field(default=None, ge=0)
    address: Optional[str] = None
    emergency_contact: Optional[str] = None


class SelfProfileUpdate(BaseModel):
    phone: Optional[str] = None
    address: Optional[str] = None
    emergency_contact: Optional[str] = None
    location_consent_given: Optional[bool] = None


# ---- Attendance ----
class BiometricPunchRequest(BaseModel):
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    accuracy_meters: float = Field(default=15.0, ge=0)
    verification_method: str = Field(default="webauthn_gps", pattern="^(webauthn_gps|pin_gps)$")
    challenge: Optional[str] = None
    credential_id: Optional[str] = None
    signature: Optional[str] = None
    authenticator_data: Optional[str] = None
    client_data_json: Optional[str] = None
    fallback_pin: Optional[str] = None
    notes: Optional[str] = None


class BreakStartRequest(BaseModel):
    break_type: str = Field(..., pattern="^(Lunch|Tea|Other)$")
    is_paid: bool = False
    notes: Optional[str] = None


class AttendanceCorrectionCreate(BaseModel):
    attendance_date: date
    requested_check_in: Optional[str] = None
    requested_check_out: Optional[str] = None
    reason: str = Field(..., min_length=5, max_length=500)


class ReviewActionRequest(BaseModel):
    status: str = Field(..., pattern="^(Approved|Rejected)$")
    review_comment: Optional[str] = None


# ---- Leaves ----
class LeaveRequestCreate(BaseModel):
    leave_type_id: int
    start_date: date
    end_date: date
    reason: str = Field(..., min_length=3, max_length=500)


# ---- Holidays ----
class HolidayCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    holiday_date: date
    category: str = Field(..., pattern="^(National|Festival|Company|Weekly Off)$")
    branch_id: Optional[int] = None
    description: Optional[str] = None


class HolidayUpdate(BaseModel):
    name: Optional[str] = None
    holiday_date: Optional[date] = None
    category: Optional[str] = Field(default=None, pattern="^(National|Festival|Company|Weekly Off)$")
    branch_id: Optional[int] = None
    description: Optional[str] = None


# ---- Payroll ----
class SalaryStructureUpdate(BaseModel):
    basic_salary: float = Field(..., ge=0)
    hra_allowance: float = Field(default=0.0, ge=0)
    conveyance_allowance: float = Field(default=0.0, ge=0)
    other_allowances: float = Field(default=0.0, ge=0)
    daily_wage: Optional[float] = Field(default=None, ge=0)
    overtime_rate_per_hour: float = Field(default=0.0, ge=0)
    pf_deduction: float = Field(default=0.0, ge=0)
    esi_deduction: float = Field(default=0.0, ge=0)
    tax_deduction: float = Field(default=0.0, ge=0)
    other_deductions: float = Field(default=0.0, ge=0)
    late_penalty_per_occurrence: float = Field(default=0.0, ge=0)
    enable_late_penalty: bool = False
    advance_salary: float = Field(default=0.0, ge=0)


class PayrollProcessRequest(BaseModel):
    month: int = Field(..., ge=1, le=12)
    year: int = Field(..., ge=2020, le=2035)
    employee_ids: Optional[List[int]] = None
    allow_revision: bool = False
    revision_reason: Optional[str] = None
