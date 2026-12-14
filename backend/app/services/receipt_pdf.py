"""Dịch vụ sinh biên lai thu tiền điện tử dạng PDF chuẩn tiếng Việt (US-20, DOC-02)."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal
import io
import os
import threading
from typing import Any, List, Optional, Tuple

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Flowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.models.payment import Payment

_VN_TZ = timezone(timedelta(hours=7))
_FONT_LOCK = threading.Lock()
_REGISTERED_FONTS: Optional[Tuple[str, str, str]] = None

_FONT_CANDIDATES: List[Tuple[str, str, str, str]] = [
    (
        "BlueMoonArial",
        r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\ariali.ttf",
    ),
    (
        "BlueMoonSegoe",
        r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\segoeuib.ttf",
        r"C:\Windows\Fonts\segoeuii.ttf",
    ),
    (
        "BlueMoonTimes",
        r"C:\Windows\Fonts\times.ttf",
        r"C:\Windows\Fonts\timesbd.ttf",
        r"C:\Windows\Fonts\timesi.ttf",
    ),
    (
        "BlueMoonDejaVu",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf",
    ),
    (
        "BlueMoonLiberation",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Italic.ttf",
    ),
]


def get_vietnamese_fonts() -> Tuple[str, str, str]:
    """
    Đăng ký và trả về bộ 3 tên font (regular, bold, italic) hỗ trợ đầy đủ Unicode tiếng Việt.
    Tự động dò tìm font hệ thống Windows/Linux và fallback an toàn sang Helvetica nếu môi trường thiếu TTF.
    """
    global _REGISTERED_FONTS
    if _REGISTERED_FONTS is not None:
        return _REGISTERED_FONTS

    with _FONT_LOCK:
        if _REGISTERED_FONTS is not None:
            return _REGISTERED_FONTS

        for base_name, reg_path, bold_path, italic_path in _FONT_CANDIDATES:
            if os.path.exists(reg_path):
                reg_name = f"{base_name}-Regular"
                pdfmetrics.registerFont(TTFont(reg_name, reg_path))

                if os.path.exists(bold_path):
                    bold_name = f"{base_name}-Bold"
                    pdfmetrics.registerFont(TTFont(bold_name, bold_path))
                else:
                    bold_name = reg_name

                if os.path.exists(italic_path):
                    italic_name = f"{base_name}-Italic"
                    pdfmetrics.registerFont(TTFont(italic_name, italic_path))
                else:
                    italic_name = reg_name

                _REGISTERED_FONTS = (reg_name, bold_name, italic_name)
                return _REGISTERED_FONTS

        _REGISTERED_FONTS = ("Helvetica", "Helvetica-Bold", "Helvetica-Oblique")
        return _REGISTERED_FONTS


def format_vnd(amount: int) -> str:
    """Định dạng số nguyên VNĐ có dấu chấm phân cách hàng nghìn (VD: 1.250.000 VNĐ)."""
    return f"{int(amount):,}".replace(",", ".") + " VNĐ"


def _read_three_digits(number: int, show_leading_zero_hundred: bool) -> str:
    digits = ["không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín"]
    hundreds = number // 100
    tens = (number % 100) // 10
    units = number % 10

    parts: List[str] = []
    if hundreds > 0 or show_leading_zero_hundred:
        parts.append(f"{digits[hundreds]} trăm")
        if tens == 0 and units > 0:
            parts.append("linh")

    if tens > 1:
        parts.append(f"{digits[tens]} mươi")
        if units == 1:
            parts.append("mốt")
        elif units == 5:
            parts.append("lăm")
        elif units > 0:
            parts.append(digits[units])
    elif tens == 1:
        parts.append("mười")
        if units == 5:
            parts.append("lăm")
        elif units > 0:
            parts.append(digits[units])
    elif units > 0:
        parts.append(digits[units])

    return " ".join(parts)


def amount_to_vietnamese_words(amount: int) -> str:
    """Chuyển số nguyên tiền tệ VNĐ sang chữ tiếng Việt chuẩn kế toán."""
    n = int(amount)
    if n <= 0:
        return "Không đồng"

    scales = ["", "nghìn", "triệu", "tỷ", "nghìn tỷ", "triệu tỷ"]
    groups: List[int] = []
    temp = n
    while temp > 0:
        groups.append(temp % 1000)
        temp //= 1000

    parts: List[str] = []
    highest_idx = len(groups) - 1
    for idx in range(highest_idx, -1, -1):
        val = groups[idx]
        if val == 0:
            continue
        show_zero_hundred = idx < highest_idx
        text = _read_three_digits(val, show_leading_zero_hundred=show_zero_hundred)
        scale = scales[idx] if idx < len(scales) else ""
        parts.append(f"{text} {scale}".strip())

    sentence = " ".join(parts).strip()
    return sentence[0].upper() + sentence[1:] + " đồng"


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


def _format_vn_datetime(dt: Optional[datetime]) -> str:
    if dt is None:
        return "—"
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    local_dt = dt.astimezone(_VN_TZ)
    return local_dt.strftime("%d/%m/%Y %H:%M")


def _method_label(method: str) -> str:
    if method == "BANK_TRANSFER":
        return "Chuyển khoản ngân hàng"
    return "Tiền mặt"


def render_payment_receipt_pdf(
    payment: Payment,
    print_count_override: Optional[int] = None,
) -> bytes:
    """
    Kết xuất biên lai thu tiền điện tử (DOC-02) thành bytes PDF.
    - Từ lần in thứ 2 trở đi (`payment.print_count >= 2`): tự động đóng dấu chìm `BẢN SAO` (AC-20.2).
    - Nếu biên lai đã bị hủy (`payment.status == 'CANCELLED'`): đóng dấu chìm `ĐÃ HỦY`.
    """
    font_regular, font_bold, font_italic = get_vietnamese_fonts()
    raw_print_count = print_count_override if print_count_override is not None else payment.print_count
    print_count = int(raw_print_count or 1)
    is_copy = print_count >= 2
    is_cancelled = payment.status == "CANCELLED"

    amount_vnd = _to_vnd_int(payment.amount)
    credit_vnd = _to_vnd_int(payment.credit_amount)
    paid_dt_str = _format_vn_datetime(payment.paid_at)

    pdf_title = f"Biên lai thu tiền {payment.receipt_no}"
    if is_copy:
        pdf_title += " - BẢN SAO"
    if is_cancelled:
        pdf_title += " - ĐÃ HỦY"

    pdf_subject = (
        f"DOC-02 | receipt_no={payment.receipt_no} | "
        f"print_count={print_count} | copy={'YES' if is_copy else 'NO'} | status={payment.status}"
    )

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=pdf_title,
        author="Ban Quản Lý Chung Cư BlueMoon",
        subject=pdf_subject,
    )

    # Styles
    style_org = ParagraphStyle(
        "OrgName",
        fontName=font_bold,
        fontSize=11,
        leading=15,
        textColor=colors.HexColor("#1E3A5F"),
    )
    style_meta_right = ParagraphStyle(
        "MetaRight",
        fontName=font_regular,
        fontSize=9,
        leading=13,
        alignment=TA_RIGHT,
        textColor=colors.HexColor("#334155"),
    )
    style_title = ParagraphStyle(
        "ReceiptTitle",
        fontName=font_bold,
        fontSize=16,
        leading=22,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#0F172A"),
    )
    style_subtitle = ParagraphStyle(
        "ReceiptSubtitle",
        fontName=font_italic,
        fontSize=10,
        leading=14,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#475569"),
    )
    style_badge_copy = ParagraphStyle(
        "BadgeCopy",
        fontName=font_bold,
        fontSize=10,
        leading=14,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#B91C1C"),
    )
    style_label = ParagraphStyle(
        "FieldLabel",
        fontName=font_bold,
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor("#334155"),
    )
    style_val = ParagraphStyle(
        "FieldVal",
        fontName=font_regular,
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor("#0F172A"),
    )
    style_th = ParagraphStyle(
        "TableHead",
        fontName=font_bold,
        fontSize=9.5,
        leading=13,
        textColor=colors.white,
    )
    style_th_right = ParagraphStyle(
        "TableHeadRight",
        parent=style_th,
        alignment=TA_RIGHT,
    )
    style_th_center = ParagraphStyle(
        "TableHeadCenter",
        parent=style_th,
        alignment=TA_CENTER,
    )
    style_td = ParagraphStyle(
        "TableCell",
        fontName=font_regular,
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor("#0F172A"),
    )
    style_td_center = ParagraphStyle(
        "TableCellCenter",
        parent=style_td,
        alignment=TA_CENTER,
    )
    style_td_right = ParagraphStyle(
        "TableCellRight",
        parent=style_td,
        alignment=TA_RIGHT,
    )
    style_td_bold_right = ParagraphStyle(
        "TableCellBoldRight",
        fontName=font_bold,
        fontSize=10,
        leading=14,
        alignment=TA_RIGHT,
        textColor=colors.HexColor("#0F172A"),
    )
    style_words = ParagraphStyle(
        "Words",
        fontName=font_italic,
        fontSize=9.5,
        leading=14,
        textColor=colors.HexColor("#1E293B"),
    )
    style_sign_title = ParagraphStyle(
        "SignTitle",
        fontName=font_bold,
        fontSize=10,
        leading=14,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#0F172A"),
    )
    style_sign_note = ParagraphStyle(
        "SignNote",
        fontName=font_italic,
        fontSize=8.5,
        leading=12,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#64748B"),
    )

    story: List[Flowable] = []

    # 1. Header banner
    copy_meta = (
        f"<b>BẢN SAO</b> (Lần in thứ {print_count})"
        if is_copy
        else f"Bản gốc (Lần in thứ {print_count})"
    )
    header_table = Table(
        [
            [
                Paragraph(
                    "BAN QUẢN LÝ CHUNG CƯ BLUEMOON<br/>"
                    "<font size='8.5' color='#475569'>Hệ thống quản lý thu phí &amp; cư dân BlueMoon</font>",
                    style_org,
                ),
                Paragraph(
                    f"<b>Mẫu số: DOC-02</b><br/>"
                    f"Số biên lai: <b>{_escape_xml(payment.receipt_no)}</b><br/>"
                    f"{copy_meta}",
                    style_meta_right,
                ),
            ]
        ],
        colWidths=[102 * mm, 72 * mm],
    )
    header_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEBELOW", (0, 0), (-1, 0), 1.2, colors.HexColor("#1E3A5F")),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    story.append(header_table)
    story.append(Spacer(1, 7 * mm))

    # 2. Title & badges
    story.append(Paragraph("BIÊN LAI THU TIỀN", style_title))
    story.append(Paragraph(f"Ngày lập: {paid_dt_str} (Giờ Việt Nam)", style_subtitle))
    if is_copy:
        story.append(Spacer(1, 2 * mm))
        story.append(Paragraph(f"[ BẢN SAO — LẦN IN THỨ {print_count} ]", style_badge_copy))
    if is_cancelled:
        story.append(Spacer(1, 2 * mm))
        story.append(
            Paragraph(
                f"[ BIÊN LAI ĐÃ BỊ HỦY — Lý do: {_escape_xml(payment.cancel_reason or 'Không ghi rõ')} ]",
                style_badge_copy,
            )
        )
    story.append(Spacer(1, 6 * mm))

    # 3. Household & payment metadata block
    info_rows = [
        [
            Paragraph("Mã căn hộ:", style_label),
            Paragraph(_escape_xml(payment.apartment_code or "—"), style_val),
            Paragraph("Mã hộ gia đình:", style_label),
            Paragraph(_escape_xml(payment.household_code or f"#{payment.household_id}"), style_val),
        ],
        [
            Paragraph("Chủ hộ:", style_label),
            Paragraph(_escape_xml(payment.head_name or "—"), style_val),
            Paragraph("Hình thức thu:", style_label),
            Paragraph(_escape_xml(_method_label(payment.method)), style_val),
        ],
        [
            Paragraph("Người thu tiền:", style_label),
            Paragraph(_escape_xml(payment.collector_name or f"User #{payment.collected_by}"), style_val),
            Paragraph("Mã tham chiếu:", style_label),
            Paragraph(_escape_xml(payment.reference_no or "—"), style_val),
        ],
    ]
    info_table = Table(info_rows, colWidths=[30 * mm, 57 * mm, 32 * mm, 55 * mm])
    info_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
                ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#CBD5E1")),
                ("INNERGRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#E2E8F0")),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    story.append(info_table)
    story.append(Spacer(1, 6 * mm))

    # 4. Allocations table
    table_data: List[List[Any]] = [
        [
            Paragraph("STT", style_th_center),
            Paragraph("Kỳ thu", style_th_center),
            Paragraph("Nội dung khoản phí", style_th),
            Paragraph("Số tiền (VNĐ)", style_th_right),
        ]
    ]

    row_idx = 0
    for alloc in payment.allocations or []:
        row_idx += 1
        item = alloc.invoice_item
        fee_name = item.fee_name if item else f"Khoản phí #{alloc.invoice_item_id}"
        period_label = "—"
        if item and item.invoice and item.invoice.billing_period:
            period_label = item.invoice.billing_period.name
        desc_suffix = ""
        if item and item.description:
            desc_suffix = f"<br/><font size='8' color='#64748B'>{_escape_xml(item.description)}</font>"
        table_data.append(
            [
                Paragraph(str(row_idx), style_td_center),
                Paragraph(_escape_xml(period_label), style_td_center),
                Paragraph(f"{_escape_xml(fee_name)}{desc_suffix}", style_td),
                Paragraph(format_vnd(_to_vnd_int(alloc.amount)), style_td_right),
            ]
        )

    if credit_vnd > 0:
        row_idx += 1
        table_data.append(
            [
                Paragraph(str(row_idx), style_td_center),
                Paragraph("Số dư có", style_td_center),
                Paragraph("Khoản nộp thừa ghi nhận vào số dư có của hộ gia đình", style_td),
                Paragraph(format_vnd(credit_vnd), style_td_right),
            ]
        )

    # Grand total row: đặt nhãn ở cột 0 vì ReportLab SPAN (0, -1)-(2, -1) chỉ hiển thị ô góc trên-trái
    table_data.append(
        [
            Paragraph("<b>TỔNG SỐ TIỀN ĐÃ THU</b>", style_td_bold_right),
            Paragraph("", style_td),
            Paragraph("", style_td),
            Paragraph(f"<b>{format_vnd(amount_vnd)}</b>", style_td_bold_right),
        ]
    )

    alloc_table = Table(
        table_data,
        colWidths=[14 * mm, 34 * mm, 88 * mm, 38 * mm],
        repeatRows=1,
    )
    alloc_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A5F")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#EFF6FF")),
                ("BOX", (0, 0), (-1, -1), 0.7, colors.HexColor("#94A3B8")),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("SPAN", (0, -1), (2, -1)),
            ]
        )
    )
    story.append(alloc_table)
    story.append(Spacer(1, 4 * mm))

    # 5. Amount in words & note
    words = amount_to_vietnamese_words(amount_vnd)
    story.append(Paragraph(f"<b>Số tiền bằng chữ:</b> {_escape_xml(words)}.", style_words))
    if payment.note:
        story.append(Spacer(1, 2 * mm))
        story.append(Paragraph(f"<b>Ghi chú:</b> {_escape_xml(payment.note)}", style_val))

    story.append(Spacer(1, 14 * mm))

    # 6. Signature block
    sig_table = Table(
        [
            [
                Paragraph("Người nộp tiền", style_sign_title),
                Paragraph("Người thu tiền", style_sign_title),
            ],
            [
                Paragraph("(Ký, ghi rõ họ tên)", style_sign_note),
                Paragraph("(Ký, ghi rõ họ tên)", style_sign_note),
            ],
            [Spacer(1, 18 * mm), Spacer(1, 18 * mm)],
            [
                Paragraph(_escape_xml(payment.head_name or ""), style_sign_title),
                Paragraph(_escape_xml(payment.collector_name or ""), style_sign_title),
            ],
        ],
        colWidths=[87 * mm, 87 * mm],
    )
    sig_table.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(sig_table)

    # Watermark & page footer callback
    def _draw_overlay(canvas_obj, _doc_obj):
        canvas_obj.saveState()
        page_w, page_h = A4

        if is_cancelled:
            canvas_obj.translate(page_w / 2.0, page_h / 2.0)
            canvas_obj.rotate(35)
            canvas_obj.setFillColor(colors.Color(0.80, 0.08, 0.08, alpha=0.22))
            canvas_obj.setFont(font_bold, 66)
            canvas_obj.drawCentredString(0, 0, "ĐÃ HỦY")
            if is_copy:
                canvas_obj.setFont(font_bold, 28)
                canvas_obj.drawCentredString(0, -42, "BẢN SAO")
        elif is_copy:
            canvas_obj.translate(page_w / 2.0, page_h / 2.0)
            canvas_obj.rotate(35)
            canvas_obj.setFillColor(colors.Color(0.82, 0.12, 0.12, alpha=0.18))
            canvas_obj.setFont(font_bold, 64)
            canvas_obj.drawCentredString(0, 0, "BẢN SAO")

        canvas_obj.restoreState()

        # Subtle page footer
        canvas_obj.saveState()
        canvas_obj.setFont(font_italic, 8)
        canvas_obj.setFillColor(colors.HexColor("#64748B"))
        footer_text = (
            f"Biên lai điện tử BlueMoon — {payment.receipt_no} — "
            f"In lúc {_format_vn_datetime(datetime.now(timezone.utc))}"
        )
        canvas_obj.drawCentredString(page_w / 2.0, 10 * mm, footer_text)
        canvas_obj.restoreState()

    doc.build(story, onFirstPage=_draw_overlay, onLaterPages=_draw_overlay)
    return buffer.getvalue()

