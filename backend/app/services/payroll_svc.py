import calendar
import io
from datetime import date, datetime
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer

from app.models.models import (
    Employee, Attendance, LeaveRequest, LeaveType, Holiday,
    SalaryStructure, Payroll, SalarySlip, OfficeLocation
)
from app.core.security import create_notification


def get_working_days_in_month(db: Session, year: int, month: int, branch_id: Optional[int]) -> Dict[str, Any]:
    num_days = calendar.monthrange(year, month)[1]
    start_d = date(year, month, 1)
    end_d = date(year, month, num_days)

    office = None
    if branch_id:
        office = db.query(OfficeLocation).filter(OfficeLocation.branch_id == branch_id).first()
    weekly_offs = set(
        d.strip().lower() for d in (office.weekly_off_days if office else "Sunday").split(",") if d.strip()
    )

    holidays = (
        db.query(Holiday)
        .filter(Holiday.holiday_date >= start_d, Holiday.holiday_date <= end_d)
        .filter((Holiday.branch_id == None) | (Holiday.branch_id == branch_id))
        .all()
    )
    holiday_dates = {h.holiday_date for h in holidays}

    working_days = 0
    weekly_off_count = 0
    holiday_count = 0
    for day_num in range(1, num_days + 1):
        d = date(year, month, day_num)
        if d.strftime("%A").lower() in weekly_offs:
            weekly_off_count += 1
        elif d in holiday_dates:
            holiday_count += 1
        else:
            working_days += 1

    return {
        "total_calendar_days": num_days,
        "working_days": working_days,
        "weekly_off_days": weekly_off_count,
        "holiday_days": holiday_count,
        "holiday_dates": holiday_dates,
    }


def process_employee_payroll(
    db: Session,
    employee: Employee,
    month: int,
    year: int,
    processed_by_id: Optional[int] = None,
    allow_revision: bool = False,
    revision_reason: Optional[str] = None,
) -> Payroll:
    existing_latest = (
        db.query(Payroll)
        .filter(
            Payroll.employee_id == employee.id,
            Payroll.month == month,
            Payroll.year == year,
            Payroll.is_latest == True,
        )
        .first()
    )

    if existing_latest and not allow_revision:
        raise ValueError(
            f"Payroll for {employee.emp_code} ({month:02d}/{year}) is already processed. "
            "Enable revision workflow with a reason to re-process."
        )

    revision = 1
    if existing_latest:
        existing_latest.is_latest = False
        existing_latest.status = "Revised"
        revision = existing_latest.revision + 1

    # Ensure salary structure exists
    ss = employee.salary_structure
    if not ss:
        base_sal = employee.monthly_salary or 0.0
        ss = SalaryStructure(
            employee_id=employee.id,
            basic_salary=round(base_sal * 0.60, 2),
            hra_allowance=round(base_sal * 0.25, 2),
            conveyance_allowance=round(base_sal * 0.10, 2),
            other_allowances=round(base_sal * 0.05, 2),
            daily_wage=employee.daily_wage,
            overtime_rate_per_hour=round((base_sal / 26.0 / 8.0) * 1.5, 2) if base_sal > 0 else 0.0,
            pf_deduction=round(min(base_sal * 0.60 * 0.12, 1800.0), 2) if base_sal > 0 else 0.0,
            esi_deduction=0.0,
            tax_deduction=0.0,
            other_deductions=0.0,
            late_penalty_per_occurrence=100.0,
            enable_late_penalty=False,
            advance_salary=0.0,
        )
        db.add(ss)
        db.flush()

    cal_info = get_working_days_in_month(db, year, month, employee.branch_id)
    working_days = max(1, cal_info["working_days"])
    start_d = date(year, month, 1)
    end_d = date(year, month, cal_info["total_calendar_days"])

    # Gather attendance for month
    records = (
        db.query(Attendance)
        .filter(
            Attendance.employee_id == employee.id,
            Attendance.attendance_date >= start_d,
            Attendance.attendance_date <= end_d,
        )
        .all()
    )

    present_days = 0.0
    half_days = 0.0
    late_count = 0
    overtime_minutes = 0
    for r in records:
        if r.status == "Present":
            present_days += 1.0
        elif r.status == "Half-Day":
            half_days += 1.0
            present_days += 0.5
        if r.is_late:
            late_count += 1
        overtime_minutes += r.overtime_minutes or 0

    # Approved leaves overlapping month
    leaves = (
        db.query(LeaveRequest, LeaveType)
        .join(LeaveType, LeaveRequest.leave_type_id == LeaveType.id)
        .filter(
            LeaveRequest.employee_id == employee.id,
            LeaveRequest.status == "Approved",
            LeaveRequest.end_date >= start_d,
            LeaveRequest.start_date <= end_d,
        )
        .all()
    )
    paid_leave_days = 0.0
    unpaid_leave_days = 0.0
    for lr, lt in leaves:
        eff_start = max(lr.start_date, start_d)
        eff_end = min(lr.end_date, end_d)
        overlap_days = max(0, (eff_end - eff_start).days + 1)
        if lt.is_paid:
            paid_leave_days += overlap_days
        else:
            unpaid_leave_days += overlap_days

    accounted_days = present_days + paid_leave_days + unpaid_leave_days
    absent_days = max(0.0, round(working_days - accounted_days, 2))
    # Limit unpaid deduction strictly to unpaid leave + absent days
    loss_of_pay_days = round(unpaid_leave_days + absent_days, 2)

    monthly_basic = ss.basic_salary
    allowances = ss.hra_allowance + ss.conveyance_allowance + ss.other_allowances
    monthly_total = monthly_basic + allowances

    per_day_rate = ss.daily_wage if (ss.daily_wage and ss.daily_wage > 0) else (monthly_total / working_days)
    overtime_hours = round(overtime_minutes / 60.0, 2)
    overtime_amount = round(overtime_hours * ss.overtime_rate_per_hour, 2)

    fixed_deductions = round(ss.pf_deduction + ss.esi_deduction + ss.tax_deduction + ss.other_deductions, 2)
    late_penalty = round(late_count * ss.late_penalty_per_occurrence, 2) if ss.enable_late_penalty else 0.0
    advance_deduction = round(ss.advance_salary, 2)
    unpaid_leave_deduction = round(loss_of_pay_days * per_day_rate, 2)

    # Net Salary = Basic Earnings + Allowances + Overtime - Deductions - Unpaid Leave Deduction
    gross_salary = round(monthly_basic + allowances + overtime_amount, 2)
    total_deductions = round(fixed_deductions + late_penalty + advance_deduction + unpaid_leave_deduction, 2)
    net_salary = max(0.0, round(gross_salary - total_deductions, 2))

    payroll = Payroll(
        employee_id=employee.id,
        month=month,
        year=year,
        revision=revision,
        is_latest=True,
        revision_reason=revision_reason,
        total_working_days=float(working_days),
        present_days=present_days,
        half_days=half_days,
        paid_leave_days=paid_leave_days,
        unpaid_leave_days=unpaid_leave_days,
        absent_days=absent_days,
        holiday_days=float(cal_info["holiday_days"]),
        late_count=late_count,
        overtime_hours=overtime_hours,
        basic_earnings=round(monthly_basic, 2),
        allowances=round(allowances, 2),
        overtime_amount=overtime_amount,
        gross_salary=gross_salary,
        fixed_deductions=fixed_deductions,
        late_penalty=late_penalty,
        advance_deduction=advance_deduction,
        unpaid_leave_deduction=unpaid_leave_deduction,
        total_deductions=total_deductions,
        net_salary=net_salary,
        status="Processed",
        processed_by_id=processed_by_id,
        processed_at=datetime.utcnow(),
    )
    db.add(payroll)
    db.flush()

    slip_no = f"SLIP-{year}{month:02d}-{employee.emp_code}-R{revision}"
    slip = SalarySlip(payroll_id=payroll.id, slip_number=slip_no)
    db.add(slip)
    db.commit()
    db.refresh(payroll)

    if employee.user_id:
        month_name = calendar.month_name[month]
        create_notification(
            db,
            employee.user_id,
            f"Salary Processed — {month_name} {year}",
            f"Your payroll for {month_name} {year} has been processed. Net salary: ₹{net_salary:,.2f}.",
            category="success",
        )

    return payroll


def generate_salary_slip_pdf(payroll: Payroll, employee: Employee, slip_number: str) -> bytes:
    """Generate a professional PDF salary slip using ReportLab."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, rightMargin=18 * mm, leftMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm
    )
    styles = getSampleStyleSheet()
    navy = colors.HexColor("#0F172A")
    blue = colors.HexColor("#2563EB")
    light_bg = colors.HexColor("#F1F5F9")
    border_clr = colors.HexColor("#CBD5E1")

    title_style = ParagraphStyle("Title", parent=styles["Heading1"], textColor=colors.white, fontSize=16, spaceAfter=2)
    sub_style = ParagraphStyle("Sub", parent=styles["Normal"], textColor=colors.HexColor("#CBD5E1"), fontSize=9)
    label_style = ParagraphStyle("Label", parent=styles["Normal"], textColor=navy, fontSize=9, leading=12)

    elements = []
    month_name = calendar.month_name[payroll.month]

    # Header Banner
    header_tbl = Table(
        [[
            Paragraph("Magic Salary Book HR & Payroll", title_style),
            Paragraph(f"SALARY SLIP — {month_name.upper()} {payroll.year}<br/>Slip No: {slip_number}", sub_style),
        ]],
        colWidths=[105 * mm, 69 * mm],
    )
    header_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), navy),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ("RIGHTPADDING", (0, 0), (-1, -1), 12),
        ("TOPPADDING", (0, 0), (-1, -1), 12),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
        ("ALIGN", (1, 0), (1, 0), "RIGHT"),
    ]))
    elements.append(header_tbl)
    elements.append(Spacer(1, 10))

    # Employee Metadata Grid
    emp_data = [
        ["Employee Name", employee.full_name, "Employee ID", employee.emp_code],
        ["Department", employee.department.name if employee.department else "—", "Designation", employee.designation.name if employee.designation else "—"],
        ["Branch", employee.branch.name if employee.branch else "—", "Joining Date", str(employee.joining_date)],
        ["Email", employee.email, "Payroll Status", f"{payroll.status} (Rev {payroll.revision})"],
    ]
    emp_tbl = Table(emp_data, colWidths=[34 * mm, 53 * mm, 34 * mm, 53 * mm])
    emp_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), light_bg),
        ("BACKGROUND", (2, 0), (2, -1), light_bg),
        ("GRID", (0, 0), (-1, -1), 0.5, border_clr),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    elements.append(emp_tbl)
    elements.append(Spacer(1, 10))

    # Attendance Summary Row
    att_data = [
        ["Working Days", "Present Days", "Half Days", "Paid Leave", "Unpaid Leave", "Absent", "Late Count", "OT Hours"],
        [
            f"{payroll.total_working_days:.1f}",
            f"{payroll.present_days:.1f}",
            f"{payroll.half_days:.1f}",
            f"{payroll.paid_leave_days:.1f}",
            f"{payroll.unpaid_leave_days:.1f}",
            f"{payroll.absent_days:.1f}",
            str(payroll.late_count),
            f"{payroll.overtime_hours:.2f}",
        ],
    ]
    att_tbl = Table(att_data, colWidths=[21.75 * mm] * 8)
    att_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), blue),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("GRID", (0, 0), (-1, -1), 0.5, border_clr),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    elements.append(att_tbl)
    elements.append(Spacer(1, 12))

    # Earnings vs Deductions Table
    ed_data = [
        ["EARNINGS", "AMOUNT (INR)", "DEDUCTIONS", "AMOUNT (INR)"],
        ["Basic Earnings", f"{payroll.basic_earnings:,.2f}", "Fixed Deductions (PF/ESI/Tax)", f"{payroll.fixed_deductions:,.2f}"],
        ["Allowances (HRA/Conv/Other)", f"{payroll.allowances:,.2f}", "Late Login Penalties", f"{payroll.late_penalty:,.2f}"],
        ["Overtime Amount", f"{payroll.overtime_amount:,.2f}", "Advance Salary Deduction", f"{payroll.advance_deduction:,.2f}"],
        ["", "", "Unpaid Leave / Absent Deduction", f"{payroll.unpaid_leave_deduction:,.2f}"],
        ["Gross Earnings", f"{payroll.gross_salary:,.2f}", "Total Deductions", f"{payroll.total_deductions:,.2f}"],
    ]
    ed_tbl = Table(ed_data, colWidths=[58 * mm, 29 * mm, 58 * mm, 29 * mm])
    ed_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), navy),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("BACKGROUND", (0, -1), (-1, -1), light_bg),
        ("GRID", (0, 0), (-1, -1), 0.5, border_clr),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ALIGN", (1, 1), (1, -1), "RIGHT"),
        ("ALIGN", (3, 1), (3, -1), "RIGHT"),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    elements.append(ed_tbl)
    elements.append(Spacer(1, 14))

    # Net Pay Box
    net_tbl = Table(
        [[
            Paragraph("<b>NET PAYABLE SALARY</b>", ParagraphStyle("NetL", textColor=navy, fontSize=11)),
            Paragraph(f"<b>INR {payroll.net_salary:,.2f}</b>", ParagraphStyle("NetR", textColor=blue, fontSize=14, alignment=2)),
        ]],
        colWidths=[110 * mm, 64 * mm],
    )
    net_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#EFF6FF")),
        ("BOX", (0, 0), (-1, -1), 1.2, blue),
        ("PADDING", (0, 0), (-1, -1), 10),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    elements.append(net_tbl)
    elements.append(Spacer(1, 18))

    elements.append(Paragraph(
        "This is a computer-generated salary slip issued by Magic Salary Book and does not require a physical signature. "
        "Net Salary = Basic Earnings + Allowances + Overtime - Deductions - Unpaid Leave Deduction.",
        ParagraphStyle("Footer", textColor=colors.HexColor("#64748B"), fontSize=8, leading=11),
    ))

    doc.build(elements)
    return buffer.getvalue()
