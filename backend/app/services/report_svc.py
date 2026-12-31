import csv
import io
from typing import List, Dict, Any
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer


def export_csv_bytes(headers: List[str], rows: List[List[Any]]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    for row in rows:
        writer.writerow(["" if v is None else v for v in row])
    return buf.getvalue().encode("utf-8-sig")


def export_excel_bytes(title: str, headers: List[str], rows: List[List[Any]]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = title[:31]

    navy_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    header_fill = PatternFill(start_color="2563EB", end_color="2563EB", fill_type="solid")
    zebra_fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
    thin_side = Side(style="thin", color="CBD5E1")
    border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

    # Title Banner
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max(1, len(headers)))
    tcell = ws.cell(row=1, column=1, value=f"Magic Salary Book — {title}")
    tcell.fill = navy_fill
    tcell.font = Font(color="FFFFFF", size=14, bold=True)
    tcell.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 28

    # Header Row
    ws.append(headers)
    ws.row_dimensions[2].height = 22
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=2, column=col_idx)
        cell.fill = header_fill
        cell.font = Font(color="FFFFFF", bold=True, size=10)
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = border

    # Data Rows
    for r_idx, row in enumerate(rows, start=3):
        ws.append(["" if v is None else v for v in row])
        for c_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=r_idx, column=c_idx)
            if r_idx % 2 == 0:
                cell.fill = zebra_fill
            cell.border = border
            cell.font = Font(size=9.5)
            if isinstance(cell.value, (int, float)):
                cell.alignment = Alignment(horizontal="right", vertical="center")
            else:
                cell.alignment = Alignment(horizontal="left", vertical="center")

    # Auto column widths
    for col_idx, header in enumerate(headers, start=1):
        max_len = len(str(header))
        for row in rows[:200]:
            if col_idx - 1 < len(row) and row[col_idx - 1] is not None:
                max_len = max(max_len, len(str(row[col_idx - 1])))
        ws.column_dimensions[ws.cell(row=2, column=col_idx).column_letter].width = min(40, max(12, max_len + 3))

    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def export_pdf_bytes(title: str, subtitle: str, headers: List[str], rows: List[List[Any]]) -> bytes:
    buf = io.BytesIO()
    pagesize = landscape(A4) if len(headers) >= 7 else A4
    doc = SimpleDocTemplate(
        buf, pagesize=pagesize, rightMargin=12 * mm, leftMargin=12 * mm, topMargin=12 * mm, bottomMargin=12 * mm
    )
    styles = getSampleStyleSheet()
    navy = colors.HexColor("#0F172A")
    blue = colors.HexColor("#2563EB")
    border_clr = colors.HexColor("#CBD5E1")

    elements = [
        Paragraph(
            f"<b>Magic Salary Book — {title}</b>",
            ParagraphStyle("Hdr", parent=styles["Heading2"], textColor=navy, fontSize=14, spaceAfter=2),
        ),
        Paragraph(
            subtitle,
            ParagraphStyle("Sub", parent=styles["Normal"], textColor=colors.HexColor("#475569"), fontSize=9, spaceAfter=10),
        ),
    ]

    data = [headers] + [["" if v is None else str(v) for v in r] for r in rows]
    avail_width = pagesize[0] - 24 * mm
    col_w = avail_width / max(1, len(headers))

    tbl = Table(data, colWidths=[col_w] * len(headers), repeatRows=1)
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), blue),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 8),
        ("FONTSIZE", (0, 1), (-1, -1), 7.5),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ("GRID", (0, 0), (-1, -1), 0.4, border_clr),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("PADDING", (0, 0), (-1, -1), 4),
    ]))
    elements.append(tbl)
    doc.build(elements)
    return buf.getvalue()
