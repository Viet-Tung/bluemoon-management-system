"""Tiện ích dùng chung cho kết xuất báo cáo Excel (.xlsx) & PDF (.pdf) hỗ trợ Unicode tiếng Việt."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
import io
from typing import Any, List, Literal, Optional, Sequence
from xml.sax.saxutils import escape as _xml_escape

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Flowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.services.receipt_pdf import format_vnd, get_vietnamese_fonts

VN_TZ = timezone(timedelta(hours=7))


def vn_now_str() -> str:
    """Thời điểm hiện tại theo múi giờ Việt Nam (UTC+7)."""
    return datetime.now(timezone.utc).astimezone(VN_TZ).strftime("%d/%m/%Y %H:%M")


def escape_pdf_text(text: Optional[Any]) -> str:
    """Escape HTML/XML entities trước khi truyền vào ReportLab Paragraph."""
    if text is None:
        return ""
    return _xml_escape(str(text))


def vn_date_range_to_utc_bounds(
    from_date: Optional[date],
    to_date: Optional[date],
) -> tuple[Optional[datetime], Optional[datetime]]:
    """Chuyển đổi [from_date, to_date] theo giờ VN (UTC+7) sang khoảng [start_utc, end_utc_exclusive)."""
    start_utc = (
        datetime.combine(from_date, time.min, tzinfo=VN_TZ).astimezone(timezone.utc)
        if from_date is not None
        else None
    )
    end_utc = (
        datetime.combine(to_date + timedelta(days=1), time.min, tzinfo=VN_TZ).astimezone(timezone.utc)
        if to_date is not None
        else None
    )
    return start_utc, end_utc


@dataclass(frozen=True)
class ExportColumn:
    """Cấu hình cột cho trình xuất bảng Excel/PDF dùng chung."""

    header: str
    xlsx_width: float
    pdf_width_mm: float
    align: Literal["left", "center", "right"] = "left"
    is_currency: bool = False


def build_tabular_xlsx(
    sheet_title: str,
    banner_title: str,
    subtitle: str,
    columns: Sequence[ExportColumn],
    rows: Sequence[Sequence[Any]],
    summary_lines: Optional[Sequence[str]] = None,
    footer_row: Optional[Sequence[Any]] = None,
    signature_notes: Optional[Sequence[str]] = None,
) -> bytes:
    """Kết xuất bảng tổng hợp sang định dạng Excel (.xlsx) chuẩn tiếng Việt."""
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = sheet_title[:31]

    col_count = max(1, len(columns))
    last_col_letter = get_column_letter(col_count)
    thin_side = Side(style="thin", color="CBD5E1")
    cell_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

    ws.merge_cells(f"A1:{last_col_letter}1")
    ws["A1"] = banner_title
    ws["A1"].font = Font(name="Arial", size=13, bold=True, color="1E3A5F")
    ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 26

    ws.merge_cells(f"A2:{last_col_letter}2")
    ws["A2"] = subtitle
    ws["A2"].font = Font(name="Arial", size=10, italic=True, color="475569")
    ws["A2"].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[2].height = 20

    row_cursor = 3
    if summary_lines:
        for line in summary_lines:
            ws.merge_cells(f"A{row_cursor}:{last_col_letter}{row_cursor}")
            ws.cell(row=row_cursor, column=1, value=line).font = Font(
                name="Arial", size=10, bold=True, color="0F172A"
            )
            ws.cell(row=row_cursor, column=1).alignment = Alignment(horizontal="left", vertical="center")
            ws.row_dimensions[row_cursor].height = 20
            row_cursor += 1

    header_row = row_cursor + 1
    ws.row_dimensions[header_row].height = 24
    header_fill = PatternFill(start_color="1E3A5F", end_color="1E3A5F", fill_type="solid")
    header_font = Font(name="Arial", size=10, bold=True, color="FFFFFF")

    for col_idx, col_def in enumerate(columns, start=1):
        cell = ws.cell(row=header_row, column=col_idx, value=col_def.header)
        cell.fill = header_fill
        cell.font = header_font
        cell.border = cell_border
        cell.alignment = Alignment(horizontal=col_def.align, vertical="center", wrap_text=True)

    data_font = Font(name="Arial", size=10, color="0F172A")
    row_cursor = header_row + 1
    for data_row in rows:
        for col_idx, col_def in enumerate(columns, start=1):
            val = data_row[col_idx - 1] if col_idx - 1 < len(data_row) else ""
            cell = ws.cell(row=row_cursor, column=col_idx, value=val)
            cell.font = data_font
            cell.border = cell_border
            if col_def.is_currency and isinstance(val, (int, float)):
                cell.number_format = "#,##0"
            cell.alignment = Alignment(horizontal=col_def.align, vertical="center", wrap_text=True)
        ws.row_dimensions[row_cursor].height = 20
        row_cursor += 1

    if footer_row is not None:
        total_fill = PatternFill(start_color="EFF6FF", end_color="EFF6FF", fill_type="solid")
        total_font = Font(name="Arial", size=10, bold=True, color="0F172A")
        for col_idx, col_def in enumerate(columns, start=1):
            val = footer_row[col_idx - 1] if col_idx - 1 < len(footer_row) else ""
            cell = ws.cell(row=row_cursor, column=col_idx, value=val)
            cell.fill = total_fill
            cell.font = total_font
            cell.border = cell_border
            if col_def.is_currency and isinstance(val, (int, float)):
                cell.number_format = "#,##0"
            cell.alignment = Alignment(horizontal=col_def.align, vertical="center")
        ws.row_dimensions[row_cursor].height = 23
        row_cursor += 1

    if signature_notes:
        row_cursor += 1
        for note in signature_notes:
            ws.merge_cells(f"A{row_cursor}:{last_col_letter}{row_cursor}")
            cell = ws.cell(row=row_cursor, column=1, value=note)
            cell.font = Font(name="Arial", size=10, italic=True, color="334155")
            cell.alignment = Alignment(horizontal="right", vertical="center")
            row_cursor += 1

    for col_idx, col_def in enumerate(columns, start=1):
        ws.column_dimensions[get_column_letter(col_idx)].width = col_def.xlsx_width

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def build_tabular_pdf(
    doc_title: str,
    banner_title: str,
    subtitle: str,
    columns: Sequence[ExportColumn],
    rows: Sequence[Sequence[Any]],
    summary_paragraphs: Optional[Sequence[str]] = None,
    footer_row: Optional[Sequence[Any]] = None,
    empty_message: str = "Không có dữ liệu phù hợp trong phạm vi báo cáo.",
    landscape_mode: bool = False,
    signature_headers: Optional[Sequence[str]] = None,
    subject_meta: Optional[str] = None,
) -> bytes:
    """Kết xuất bảng tổng hợp sang PDF chuẩn Unicode tiếng Việt (A4 dọc/ngang)."""
    font_regular, font_bold, font_italic = get_vietnamese_fonts()
    page_size = landscape(A4) if landscape_mode else A4

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=page_size,
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title=doc_title,
        author="Ban Quản Trị Chung Cư BlueMoon",
        subject=subject_meta or doc_title,
    )

    style_title = ParagraphStyle(
        "RptTitle", fontName=font_bold, fontSize=13, leading=18, alignment=TA_CENTER,
        textColor=colors.HexColor("#1E3A5F"),
    )
    style_sub = ParagraphStyle(
        "RptSub", fontName=font_italic, fontSize=9, leading=13, alignment=TA_CENTER,
        textColor=colors.HexColor("#475569"),
    )
    style_kpi = ParagraphStyle(
        "RptKpi", fontName=font_regular, fontSize=9.5, leading=14,
        textColor=colors.HexColor("#0F172A"),
    )
    style_th = {
        "left": ParagraphStyle("RptTHL", fontName=font_bold, fontSize=8.5, leading=11, alignment=TA_LEFT, textColor=colors.white),
        "center": ParagraphStyle("RptTHC", fontName=font_bold, fontSize=8.5, leading=11, alignment=TA_CENTER, textColor=colors.white),
        "right": ParagraphStyle("RptTHR", fontName=font_bold, fontSize=8.5, leading=11, alignment=TA_RIGHT, textColor=colors.white),
    }
    style_td = {
        "left": ParagraphStyle("RptTDL", fontName=font_regular, fontSize=8.2, leading=11, alignment=TA_LEFT, textColor=colors.HexColor("#0F172A")),
        "center": ParagraphStyle("RptTDC", fontName=font_regular, fontSize=8.2, leading=11, alignment=TA_CENTER, textColor=colors.HexColor("#0F172A")),
        "right": ParagraphStyle("RptTDR", fontName=font_regular, fontSize=8.2, leading=11, alignment=TA_RIGHT, textColor=colors.HexColor("#0F172A")),
    }
    style_total = {
        "left": ParagraphStyle("RptTotL", fontName=font_bold, fontSize=8.5, leading=12, alignment=TA_LEFT, textColor=colors.HexColor("#0F172A")),
        "center": ParagraphStyle("RptTotC", fontName=font_bold, fontSize=8.5, leading=12, alignment=TA_CENTER, textColor=colors.HexColor("#0F172A")),
        "right": ParagraphStyle("RptTotR", fontName=font_bold, fontSize=8.5, leading=12, alignment=TA_RIGHT, textColor=colors.HexColor("#0F172A")),
    }

    story: List[Flowable] = [
        Paragraph(escape_pdf_text(banner_title), style_title),
        Paragraph(escape_pdf_text(subtitle), style_sub),
        Spacer(1, 4 * mm),
    ]
    if summary_paragraphs:
        for line in summary_paragraphs:
            story.append(Paragraph(line, style_kpi))
        story.append(Spacer(1, 3 * mm))

    table_data: List[List[Any]] = [
        [Paragraph(escape_pdf_text(col.header), style_th[col.align]) for col in columns]
    ]

    if rows:
        for data_row in rows:
            rendered_row: List[Any] = []
            for col_idx, col_def in enumerate(columns):
                raw_val = data_row[col_idx] if col_idx < len(data_row) else ""
                if col_def.is_currency and isinstance(raw_val, (int, float)):
                    text_val = format_vnd(raw_val)
                else:
                    text_val = "—" if raw_val is None or raw_val == "" else str(raw_val)
                rendered_row.append(Paragraph(escape_pdf_text(text_val), style_td[col_def.align]))
            table_data.append(rendered_row)
    else:
        empty_row: List[Any] = [Paragraph(escape_pdf_text(empty_message), style_td["center"])]
        empty_row.extend("" for _ in range(max(0, len(columns) - 1)))
        table_data.append(empty_row)

    has_footer = footer_row is not None
    if footer_row is not None:
        footer_cells: List[Any] = []
        for col_idx, col_def in enumerate(columns):
            raw_val = footer_row[col_idx] if col_idx < len(footer_row) else ""
            if col_def.is_currency and isinstance(raw_val, (int, float)):
                text_val = format_vnd(raw_val)
            else:
                text_val = "" if raw_val is None else str(raw_val)
            footer_cells.append(Paragraph(escape_pdf_text(text_val), style_total[col_def.align]))
        table_data.append(footer_cells)

    col_widths = [c.pdf_width_mm * mm for c in columns]
    tbl = Table(table_data, colWidths=col_widths, repeatRows=1)

    style_cmds: List[Any] = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A5F")),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]
    if not rows:
        style_cmds.append(("SPAN", (0, 1), (-1, 1)))
    if has_footer:
        last_row_idx = len(table_data) - 1
        style_cmds.extend([
            ("BACKGROUND", (0, last_row_idx), (-1, last_row_idx), colors.HexColor("#EFF6FF")),
        ])

    tbl.setStyle(TableStyle(style_cmds))
    story.append(tbl)

    if signature_headers:
        story.append(Spacer(1, 8 * mm))
        sig_style = ParagraphStyle(
            "RptSig", fontName=font_bold, fontSize=9, leading=13, alignment=TA_CENTER,
            textColor=colors.HexColor("#0F172A"),
        )
        sig_note = ParagraphStyle(
            "RptSigNote", fontName=font_italic, fontSize=8, leading=11, alignment=TA_CENTER,
            textColor=colors.HexColor("#475569"),
        )
        total_w = sum(col_widths)
        sig_w = total_w / max(1, len(signature_headers))
        sig_tbl = Table(
            [
                [Paragraph(escape_pdf_text(h), sig_style) for h in signature_headers],
                [Paragraph("(Ký, ghi rõ họ tên)", sig_note) for _ in signature_headers],
            ],
            colWidths=[sig_w] * len(signature_headers),
        )
        sig_tbl.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER")]))
        story.append(sig_tbl)

    doc.build(story)
    return buf.getvalue()
