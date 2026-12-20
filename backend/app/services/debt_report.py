"""Dịch vụ tổng hợp & xuất báo cáo danh sách hộ nợ đọng (US-21, US-26: JSON, XLSX, PDF)."""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import io
from typing import Any, Dict, List, Optional, Set, Tuple

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Flowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.billing import BillingPeriod, Invoice, InvoiceItem
from app.models.property import ApartmentOccupancy, Household
from app.schemas.report import DebtReport, DebtRow, DebtStatus
from app.services.credit_allocation import compute_item_credit_breakdowns
from app.services.receipt_pdf import format_vnd, get_vietnamese_fonts

_VN_TZ = timezone(timedelta(hours=7))
_ACTIVE_RESIDENT_STATUSES = ("THUONG_TRU", "TAM_VANG")


def _to_vnd_int(value) -> int:
    if value is None:
        return 0
    return int(round(Decimal(str(value))))


def _escape_xml(text: Optional[str]) -> str:
    if not text:
        return ""
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def _extract_household_info(household: Household) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    apartment_code: Optional[str] = None
    occupancies = household.occupancies or []
    active_occ = next((occ for occ in occupancies if occ.end_date is None), None)
    if active_occ and active_occ.apartment:
        apartment_code = active_occ.apartment.code
    elif occupancies:
        latest_occ = max(occupancies, key=lambda occ: (occ.start_date, occ.id))
        if latest_occ.apartment:
            apartment_code = latest_occ.apartment.code

    head = next(
        (
            r
            for r in (household.residents or [])
            if r.is_head and not r.is_deleted and r.residence_status in _ACTIVE_RESIDENT_STATUSES
        ),
        None,
    )
    head_name = head.full_name if head else None
    head_phone = (head.phone if head and head.phone else None) or household.contact_phone
    return apartment_code, head_name, head_phone


def build_debt_report(
    db: Session,
    billing_period_id: Optional[int] = None,
    fee_type_id: Optional[int] = None,
    overdue_only: bool = False,
    status_filter: Optional[DebtStatus] = None,
) -> Tuple[DebtReport, Optional[BillingPeriod]]:
    """
    Tổng hợp danh sách hộ gia đình còn công nợ (> 0) không gây N+1 query (US-21).
    Hỗ trợ lọc theo kỳ thu, khoản thu, quá hạn và trạng thái; sắp xếp giảm dần theo tổng nợ.
    """
    period: Optional[BillingPeriod] = None
    if billing_period_id is not None:
        period = db.get(BillingPeriod, billing_period_id)
        if period is None:
            return DebtReport(rows=[], total_debt=0), None

    cand_stmt = (
        select(Invoice.household_id)
        .join(InvoiceItem, Invoice.id == InvoiceItem.invoice_id)
        .where(InvoiceItem.net_amount > InvoiceItem.paid_amount)
    )
    if billing_period_id is not None:
        cand_stmt = cand_stmt.where(Invoice.billing_period_id == billing_period_id)
    if fee_type_id is not None:
        cand_stmt = cand_stmt.where(InvoiceItem.fee_type_id == fee_type_id)

    candidate_hh_ids = list(db.scalars(cand_stmt.distinct()).all())
    if not candidate_hh_ids:
        return DebtReport(rows=[], total_debt=0), period

    breakdowns = compute_item_credit_breakdowns(db, candidate_hh_ids)
    debt_by_hh: Dict[int, Decimal] = {}
    paid_by_inv: Dict[Tuple[int, int], Decimal] = {}
    due_by_inv: Dict[int, Optional[date]] = {}
    unpaid_invoices_by_hh: Dict[int, Set[int]] = {}
    periods_by_hh: Dict[int, Set[int]] = {}

    for bd in breakdowns.values():
        if billing_period_id is not None and bd.billing_period_id != billing_period_id:
            continue
        if fee_type_id is not None and bd.fee_type_id != fee_type_id:
            continue
        key = (bd.household_id, bd.invoice_id)
        paid_by_inv[key] = paid_by_inv.get(key, Decimal("0")) + bd.effective_paid_amount
        if bd.invoice_id not in due_by_inv and bd.due_date is not None:
            due_by_inv[bd.invoice_id] = bd.due_date
        if bd.effective_outstanding <= Decimal("0"):
            continue
        debt_by_hh[bd.household_id] = debt_by_hh.get(bd.household_id, Decimal("0")) + bd.effective_outstanding
        unpaid_invoices_by_hh.setdefault(bd.household_id, set()).add(bd.invoice_id)
        if bd.billing_period_id is not None:
            periods_by_hh.setdefault(bd.household_id, set()).add(bd.billing_period_id)

    today = date.today()
    filtered_meta: Dict[int, Tuple[int, int, int, Optional[date], int, bool, DebtStatus]] = {}
    ranked_rows: List[Tuple[int, int, int]] = []
    for hh_id, debt_dec in debt_by_hh.items():
        debt_val = _to_vnd_int(debt_dec)
        if debt_val <= 0:
            continue
        inv_ids = unpaid_invoices_by_hh.get(hh_id, set())
        paid_val = _to_vnd_int(sum((paid_by_inv.get((hh_id, iid), Decimal("0")) for iid in inv_ids), Decimal("0")))
        due_dates = [due_by_inv[iid] for iid in inv_ids if due_by_inv.get(iid) is not None]
        earliest_due = min(due_dates) if due_dates else None
        is_overdue = earliest_due is not None and today > earliest_due
        days_overdue = (today - earliest_due).days if is_overdue and earliest_due is not None else 0
        row_status = (
            DebtStatus.OVERDUE
            if is_overdue
            else (DebtStatus.PARTIAL if paid_val > 0 else DebtStatus.UNPAID)
        )
        if overdue_only and not is_overdue:
            continue
        if status_filter is not None and row_status != status_filter:
            continue
        unpaid_periods_cnt = len(periods_by_hh.get(hh_id, set()))
        ranked_rows.append((hh_id, debt_val, unpaid_periods_cnt))
        filtered_meta[hh_id] = (debt_val, unpaid_periods_cnt, paid_val, earliest_due, days_overdue, is_overdue, row_status)

    if not ranked_rows:
        return DebtReport(rows=[], total_debt=0), period

    ranked_rows.sort(key=lambda item: (-item[1], item[0]))
    hh_ids = [item[0] for item in ranked_rows]
    households = db.scalars(
        select(Household)
        .options(
            selectinload(Household.occupancies).joinedload(ApartmentOccupancy.apartment),
            selectinload(Household.residents),
        )
        .where(Household.id.in_(hh_ids))
    ).all()
    hh_map: Dict[int, Household] = {hh.id: hh for hh in households}

    rows: List[DebtRow] = []
    grand_total = 0
    for hh_id, debt_val, unpaid_periods in ranked_rows:
        hh = hh_map.get(hh_id)
        if hh is None:
            continue
        _, _, paid_val, earliest_due, days_overdue, is_overdue, row_status = filtered_meta[hh_id]
        apt_code, head_name, head_phone = _extract_household_info(hh)
        rows.append(
            DebtRow(
                household_id=hh.id,
                household_code=hh.household_code,
                apartment_code=apt_code,
                head_name=head_name,
                head_phone=head_phone,
                total_debt=debt_val,
                unpaid_periods=unpaid_periods,
                paid_amount=paid_val,
                due_date=earliest_due,
                days_overdue=days_overdue,
                is_overdue=is_overdue,
                status=row_status,
            )
        )
        grand_total += debt_val

    return DebtReport(rows=rows, total_debt=grand_total), period


def export_debt_report_xlsx(
    report: DebtReport,
    period_name: Optional[str] = None,
) -> bytes:
    """Xuất báo cáo công nợ ra file Excel (.xlsx) với định dạng kế toán chuẩn (US-21, US-26)."""
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "BaoCaoCongNo"

    now_vn = datetime.now(timezone.utc).astimezone(_VN_TZ).strftime("%d/%m/%Y %H:%M")
    scope_text = f"Kỳ thu: {period_name}" if period_name else "Phạm vi: Toàn bộ các kỳ thu"

    # Title banner
    ws.merge_cells("A1:G1")
    ws["A1"] = "BÁO CÁO DANH SÁCH HỘ GIA ĐÌNH NỢ ĐỌNG — CHUNG CƯ BLUEMOON"
    ws["A1"].font = Font(name="Arial", size=13, bold=True, color="1E3A5F")
    ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 26

    ws.merge_cells("A2:G2")
    ws["A2"] = f"{scope_text}   |   Xuất lúc: {now_vn} (Giờ Việt Nam)"
    ws["A2"].font = Font(name="Arial", size=10, italic=True, color="475569")
    ws["A2"].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[2].height = 20

    # Table headers
    headers = [
        "STT",
        "Mã căn hộ",
        "Mã hộ gia đình",
        "Chủ hộ",
        "Số điện thoại",
        "Số kỳ nợ",
        "Tổng công nợ (VNĐ)",
    ]
    header_fill = PatternFill(start_color="1E3A5F", end_color="1E3A5F", fill_type="solid")
    header_font = Font(name="Arial", size=10, bold=True, color="FFFFFF")
    thin_side = Side(style="thin", color="CBD5E1")
    cell_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

    header_row = 4
    ws.row_dimensions[header_row].height = 24
    for col_idx, title in enumerate(headers, start=1):
        cell = ws.cell(row=header_row, column=col_idx, value=title)
        cell.fill = header_fill
        cell.font = header_font
        cell.border = cell_border
        cell.alignment = Alignment(
            horizontal="right" if col_idx == 7 else ("center" if col_idx in (1, 2, 6) else "left"),
            vertical="center",
        )

    # Data rows
    data_font = Font(name="Arial", size=10, color="0F172A")
    row_cursor = header_row + 1
    for idx, item in enumerate(report.rows, start=1):
        values = [
            idx,
            item.apartment_code or "—",
            item.household_code,
            item.head_name or "—",
            item.head_phone or "—",
            item.unpaid_periods,
            item.total_debt,
        ]
        for col_idx, val in enumerate(values, start=1):
            cell = ws.cell(row=row_cursor, column=col_idx, value=val)
            cell.font = data_font
            cell.border = cell_border
            if col_idx == 7:
                cell.number_format = "#,##0"
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif col_idx in (1, 2, 6):
                cell.alignment = Alignment(horizontal="center", vertical="center")
            else:
                cell.alignment = Alignment(horizontal="left", vertical="center")
        ws.row_dimensions[row_cursor].height = 20
        row_cursor += 1

    # Total footer row
    total_fill = PatternFill(start_color="EFF6FF", end_color="EFF6FF", fill_type="solid")
    total_font = Font(name="Arial", size=10, bold=True, color="0F172A")
    ws.merge_cells(start_row=row_cursor, start_column=1, end_row=row_cursor, end_column=5)
    ws.cell(row=row_cursor, column=1, value=f"TỔNG CỘNG ({len(report.rows)} hộ đang nợ)")
    ws.cell(row=row_cursor, column=6, value="")
    ws.cell(row=row_cursor, column=7, value=report.total_debt)

    for col_idx in range(1, 8):
        cell = ws.cell(row=row_cursor, column=col_idx)
        cell.fill = total_fill
        cell.font = total_font
        cell.border = cell_border
        if col_idx == 7:
            cell.number_format = "#,##0"
            cell.alignment = Alignment(horizontal="right", vertical="center")
        elif col_idx == 1:
            cell.alignment = Alignment(horizontal="right", vertical="center")
        else:
            cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[row_cursor].height = 23

    # Column widths
    col_widths = {
        "A": 8,
        "B": 15,
        "C": 20,
        "D": 28,
        "E": 18,
        "F": 12,
        "G": 22,
    }
    for col_letter, width in col_widths.items():
        ws.column_dimensions[col_letter].width = width

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def export_debt_report_pdf(
    report: DebtReport,
    period_name: Optional[str] = None,
) -> bytes:
    """Xuất báo cáo công nợ ra file PDF chuẩn tiếng Việt Unicode (US-21, US-26)."""
    font_regular, font_bold, font_italic = get_vietnamese_fonts()
    now_vn = datetime.now(timezone.utc).astimezone(_VN_TZ).strftime("%d/%m/%Y %H:%M")
    scope_text = f"Kỳ thu: {period_name}" if period_name else "Phạm vi: Toàn bộ các kỳ thu"

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title="Báo cáo danh sách hộ nợ đọng - BlueMoon",
        author="Ban Quản Trị Chung Cư BlueMoon",
        subject=f"DebtReport | rows={len(report.rows)} | total_debt={report.total_debt}",
    )

    style_title = ParagraphStyle(
        "DebtTitle",
        fontName=font_bold,
        fontSize=14,
        leading=19,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#1E3A5F"),
    )
    style_sub = ParagraphStyle(
        "DebtSub",
        fontName=font_italic,
        fontSize=9.5,
        leading=13,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#475569"),
    )
    style_kpi = ParagraphStyle(
        "DebtKpi",
        fontName=font_bold,
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#0F172A"),
    )
    style_th = ParagraphStyle(
        "DebtTH",
        fontName=font_bold,
        fontSize=9,
        leading=12,
        textColor=colors.white,
    )
    style_th_c = ParagraphStyle("DebtTHC", parent=style_th, alignment=TA_CENTER)
    style_th_r = ParagraphStyle("DebtTHR", parent=style_th, alignment=TA_RIGHT)
    style_td = ParagraphStyle(
        "DebtTD",
        fontName=font_regular,
        fontSize=9,
        leading=12,
        textColor=colors.HexColor("#0F172A"),
    )
    style_td_c = ParagraphStyle("DebtTDC", parent=style_td, alignment=TA_CENTER)
    style_td_r = ParagraphStyle("DebtTDR", parent=style_td, alignment=TA_RIGHT)
    style_td_br = ParagraphStyle(
        "DebtTDBR",
        fontName=font_bold,
        fontSize=9.5,
        leading=13,
        alignment=TA_RIGHT,
        textColor=colors.HexColor("#0F172A"),
    )

    story: List[Flowable] = [
        Paragraph("BÁO CÁO DANH SÁCH HỘ GIA ĐÌNH NỢ ĐỌNG", style_title),
        Paragraph(f"Chung cư BlueMoon — {_escape_xml(scope_text)} — Xuất lúc: {now_vn}", style_sub),
        Spacer(1, 5 * mm),
        Paragraph(
            f"Tổng số hộ còn nợ: <b>{len(report.rows)}</b> hộ   |   "
            f"Tổng công nợ: <b>{format_vnd(report.total_debt)}</b>",
            style_kpi,
        ),
        Spacer(1, 4 * mm),
    ]

    table_rows: List[List[Any]] = [
        [
            Paragraph("STT", style_th_c),
            Paragraph("Căn hộ", style_th_c),
            Paragraph("Mã hộ", style_th),
            Paragraph("Chủ hộ", style_th),
            Paragraph("Điện thoại", style_th_c),
            Paragraph("Số kỳ", style_th_c),
            Paragraph("Tổng nợ (VNĐ)", style_th_r),
        ]
    ]

    if report.rows:
        for idx, item in enumerate(report.rows, start=1):
            table_rows.append(
                [
                    Paragraph(str(idx), style_td_c),
                    Paragraph(_escape_xml(item.apartment_code or "—"), style_td_c),
                    Paragraph(_escape_xml(item.household_code), style_td),
                    Paragraph(_escape_xml(item.head_name or "—"), style_td),
                    Paragraph(_escape_xml(item.head_phone or "—"), style_td_c),
                    Paragraph(str(item.unpaid_periods), style_td_c),
                    Paragraph(format_vnd(item.total_debt), style_td_r),
                ]
            )
    else:
        table_rows.append(
            [
                Paragraph("Không có hộ gia đình nào còn nợ đọng trong phạm vi báo cáo.", style_td_c),
                "",
                "",
                "",
                "",
                "",
                "",
            ]
        )

    # Đặt nhãn ở cột 0 vì ReportLab SPAN (0, -1)-(5, -1) chỉ hiển thị ô góc trên-trái
    table_rows.append(
        [
            Paragraph("<b>TỔNG CỘNG</b>", style_td_br),
            Paragraph("", style_td),
            Paragraph("", style_td),
            Paragraph("", style_td),
            Paragraph("", style_td),
            Paragraph("", style_td),
            Paragraph(f"<b>{format_vnd(report.total_debt)}</b>", style_td_br),
        ]
    )

    col_widths = [11 * mm, 20 * mm, 28 * mm, 46 * mm, 27 * mm, 15 * mm, 35 * mm]
    tbl = Table(table_rows, colWidths=col_widths, repeatRows=1)

    style_cmds: List[Any] = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A5F")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#EFF6FF")),
        ("BOX", (0, 0), (-1, -1), 0.7, colors.HexColor("#94A3B8")),
        ("INNERGRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
        ("TOPPADDING", (0, 0), (-1, -1), 4.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("SPAN", (0, -1), (5, -1)),
    ]
    if not report.rows:
        style_cmds.append(("SPAN", (0, 1), (6, 1)))
    else:
        for r_i in range(1, len(report.rows) + 1):
            if r_i % 2 == 0:
                style_cmds.append(("BACKGROUND", (0, r_i), (-1, r_i), colors.HexColor("#F8FAFC")))

    tbl.setStyle(TableStyle(style_cmds))
    story.append(tbl)

    def _draw_footer(canvas_obj, _doc_obj):
        canvas_obj.saveState()
        canvas_obj.setFont(font_italic, 8)
        canvas_obj.setFillColor(colors.HexColor("#64748B"))
        page_w, _ = A4
        canvas_obj.drawCentredString(
            page_w / 2.0,
            10 * mm,
            f"Báo cáo công nợ BlueMoon — Trang {canvas_obj.getPageNumber()}",
        )
        canvas_obj.restoreState()

    doc.build(story, onFirstPage=_draw_footer, onLaterPages=_draw_footer)
    return buf.getvalue()
