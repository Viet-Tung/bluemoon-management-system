"""Dịch vụ sinh biên lai thu tiền điện tử dạng PDF chuẩn tiếng Việt (US-20, DOC-02)."""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import io
import os
import threading
from typing import Any, List, Optional, Sequence, Tuple

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Flowable, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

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
        author="Ban Quản Trị Chung Cư BlueMoon",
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


def _make_pdf_styles(font_regular: str, font_bold: str, font_italic: str) -> dict[str, ParagraphStyle]:
    """Tạo bộ style ReportLab dùng chung cho các biểu mẫu DOC-02 / Giấy báo / Thu hộ."""
    style_td = ParagraphStyle("SharedTd", fontName=font_regular, fontSize=9, leading=12.5, textColor=colors.HexColor("#0F172A"))
    style_th = ParagraphStyle("SharedTh", fontName=font_bold, fontSize=9, leading=12.5, textColor=colors.white)
    return {
        "org": ParagraphStyle("SharedOrg", fontName=font_bold, fontSize=11, leading=15, textColor=colors.HexColor("#1E3A5F")),
        "meta_right": ParagraphStyle("SharedMeta", fontName=font_regular, fontSize=9, leading=13, alignment=TA_RIGHT, textColor=colors.HexColor("#334155")),
        "title": ParagraphStyle("SharedTitle", fontName=font_bold, fontSize=15, leading=20, alignment=TA_CENTER, textColor=colors.HexColor("#0F172A")),
        "subtitle": ParagraphStyle("SharedSub", fontName=font_italic, fontSize=9.5, leading=13, alignment=TA_CENTER, textColor=colors.HexColor("#475569")),
        "badge_copy": ParagraphStyle("SharedCopy", fontName=font_bold, fontSize=10, leading=14, alignment=TA_CENTER, textColor=colors.HexColor("#B91C1C")),
        "label": ParagraphStyle("SharedLabel", fontName=font_bold, fontSize=9, leading=12.5, textColor=colors.HexColor("#334155")),
        "val": ParagraphStyle("SharedVal", fontName=font_regular, fontSize=9, leading=12.5, textColor=colors.HexColor("#0F172A")),
        "th": style_th,
        "th_center": ParagraphStyle("SharedThC", parent=style_th, alignment=TA_CENTER),
        "th_right": ParagraphStyle("SharedThR", parent=style_th, alignment=TA_RIGHT),
        "td": style_td,
        "td_center": ParagraphStyle("SharedTdC", parent=style_td, alignment=TA_CENTER),
        "td_right": ParagraphStyle("SharedTdR", parent=style_td, alignment=TA_RIGHT),
        "td_bold_right": ParagraphStyle("SharedTdBR", fontName=font_bold, fontSize=9.5, leading=13, alignment=TA_RIGHT, textColor=colors.HexColor("#0F172A")),
        "words": ParagraphStyle("SharedWords", fontName=font_italic, fontSize=9.5, leading=13.5, textColor=colors.HexColor("#1E293B")),
        "sign_title": ParagraphStyle("SharedSignT", fontName=font_bold, fontSize=10, leading=14, alignment=TA_CENTER, textColor=colors.HexColor("#0F172A")),
        "sign_note": ParagraphStyle("SharedSignN", fontName=font_italic, fontSize=8.5, leading=12, alignment=TA_CENTER, textColor=colors.HexColor("#64748B")),
    }


def _make_watermark_overlay(
    font_bold: str,
    font_italic: str,
    *,
    footer_prefix: str,
    doc_no: str,
    is_copy: bool = False,
    is_cancelled: bool = False,
):
    """Tạo callback đóng dấu chìm ĐÃ HỦY / BẢN SAO và footer thống nhất."""
    def _overlay(canvas_obj, _doc_obj):
        page_w, page_h = A4
        canvas_obj.saveState()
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

        canvas_obj.saveState()
        canvas_obj.setFont(font_italic, 8)
        canvas_obj.setFillColor(colors.HexColor("#64748B"))
        footer_text = f"{footer_prefix} — {doc_no} — In lúc {_format_vn_datetime(datetime.now(timezone.utc))}"
        canvas_obj.drawCentredString(page_w / 2.0, 10 * mm, footer_text)
        canvas_obj.restoreState()

    return _overlay


def _build_invoice_notice_story(inv: Any, period: Any, st: dict[str, ParagraphStyle]) -> List[Flowable]:
    """Tạo khối nội dung giấy báo nộp phí cho một hộ gia đình (AC-47.1)."""
    story: List[Flowable] = []
    due_str = period.due_date.strftime("%d/%m/%Y") if getattr(period, "due_date", None) else "—"
    period_label = getattr(period, "name", None) or (
        period.period_month.strftime("%m/%Y") if getattr(period, "period_month", None) else "—"
    )

    head_name = "—"
    if getattr(inv, "household", None) and getattr(inv.household, "residents", None):
        head_res = next(
            (r for r in inv.household.residents if r.is_head and not r.is_deleted and r.residence_status in ("THUONG_TRU", "TAM_VANG")),
            None,
        )
        if head_res:
            head_name = head_res.full_name

    header_table = Table(
        [[
            Paragraph(
                "BAN QUẢN LÝ CHUNG CƯ BLUEMOON<br/>"
                "<font size='8.5' color='#475569'>Hệ thống quản lý thu phí &amp; cư dân BlueMoon</font>",
                st["org"],
            ),
            Paragraph(
                f"<b>GIẤY BÁO NỘP PHÍ</b><br/>Kỳ thu: <b>{_escape_xml(period_label)}</b><br/>Hạn nộp: <b>{due_str}</b>",
                st["meta_right"],
            ),
        ]],
        colWidths=[102 * mm, 72 * mm],
    )
    header_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, 0), 1.2, colors.HexColor("#1E3A5F")),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(header_table)
    story.append(Spacer(1, 5 * mm))

    story.append(Paragraph(f"THÔNG BÁO NỘP PHÍ DỊCH VỤ CHUNG CƯ", st["title"]))
    story.append(Paragraph(f"{_escape_xml(period_label)} — Hạn nộp trước ngày {due_str}", st["subtitle"]))
    story.append(Spacer(1, 4 * mm))

    area_val = float(inv.apartment_area or 0)
    info_table = Table(
        [
            [
                Paragraph("Mã căn hộ:", st["label"]),
                Paragraph(_escape_xml(getattr(inv, "apartment_code", None) or "—"), st["val"]),
                Paragraph("Mã hộ gia đình:", st["label"]),
                Paragraph(_escape_xml(getattr(inv, "household_code", None) or f"#{inv.household_id}"), st["val"]),
            ],
            [
                Paragraph("Chủ hộ đại diện:", st["label"]),
                Paragraph(_escape_xml(head_name), st["val"]),
                Paragraph("Diện tích căn hộ:", st["label"]),
                Paragraph(f"{area_val:g} m²", st["val"]),
            ],
        ],
        colWidths=[32 * mm, 55 * mm, 34 * mm, 53 * mm],
    )
    info_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
        ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#CBD5E1")),
        ("INNERGRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#E2E8F0")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(info_table)
    story.append(Spacer(1, 5 * mm))

    rows: List[List[Any]] = [[
        Paragraph("STT", st["th_center"]),
        Paragraph("Khoản thu &amp; Diễn giải (SL × Đơn giá)", st["th"]),
        Paragraph("Thành tiền", st["th_right"]),
        Paragraph("Miễn giảm", st["th_right"]),
        Paragraph("Thực thu dòng", st["th_right"]),
    ]]
    for idx, item in enumerate(getattr(inv, "items", []) or [], start=1):
        desc_parts: List[str] = []
        if getattr(item, "description", None):
            desc_parts.append(_escape_xml(item.description))
        if getattr(item, "exemption_reason", None):
            desc_parts.append(f"<i>Miễn giảm: {_escape_xml(item.exemption_reason)}</i>")
        desc_html = f"<br/><font size='7.5' color='#475569'>{' — '.join(desc_parts)}</font>" if desc_parts else ""
        rows.append([
            Paragraph(str(idx), st["td_center"]),
            Paragraph(f"{_escape_xml(getattr(item, 'fee_name', ''))}{desc_html}", st["td"]),
            Paragraph(format_vnd(_to_vnd_int(item.gross_amount)), st["td_right"]),
            Paragraph(format_vnd(_to_vnd_int(item.discount_amount)), st["td_right"]),
            Paragraph(format_vnd(_to_vnd_int(item.net_amount)), st["td_right"]),
        ])

    fee_vnd = _to_vnd_int(inv.fee_amount)
    disc_vnd = _to_vnd_int(inv.discount_amount)
    prev_vnd = _to_vnd_int(inv.previous_debt)
    cred_vnd = _to_vnd_int(inv.credit_applied)
    paid_vnd = _to_vnd_int(inv.paid_amount)
    total_due_vnd = _to_vnd_int(inv.total_due)
    remaining_vnd = max(0, total_due_vnd - paid_vnd)

    summary_lines = [
        ("Cộng tiền phí phát sinh kỳ này:", fee_vnd),
        ("Trừ tổng miễn giảm:", -disc_vnd),
        ("Cộng nợ cũ lũy kế các kỳ trước:", prev_vnd),
        ("Trừ Số dư có được bù trừ:", -cred_vnd),
        ("Đã nộp kỳ này:", -paid_vnd),
        ("TỔNG SỐ TIỀN PHẢI NỘP CÒN LẠI:", remaining_vnd),
    ]
    for label_text, val_num in summary_lines:
        is_final = label_text.startswith("TỔNG")
        cell_style = st["td_bold_right"] if is_final else st["td_right"]
        formatted = f"-{format_vnd(abs(val_num))}" if val_num < 0 else format_vnd(val_num)
        rows.append([
            Paragraph(f"<b>{_escape_xml(label_text)}</b>" if is_final else _escape_xml(label_text), cell_style),
            Paragraph("", st["td"]),
            Paragraph("", st["td"]),
            Paragraph("", st["td"]),
            Paragraph(f"<b>{formatted}</b>" if is_final else formatted, cell_style),
        ])

    notice_table = Table(rows, colWidths=[12 * mm, 76 * mm, 29 * mm, 27 * mm, 30 * mm], repeatRows=1)
    item_count = len(getattr(inv, "items", []) or [])
    style_cmds: List[Any] = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A5F")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("BOX", (0, 0), (-1, -1), 0.7, colors.HexColor("#94A3B8")),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#EFF6FF")),
    ]
    for s_idx in range(1 + item_count, len(rows)):
        style_cmds.append(("SPAN", (0, s_idx), (3, s_idx)))
    notice_table.setStyle(TableStyle(style_cmds))
    story.append(notice_table)
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph(f"<b>Số tiền còn phải nộp bằng chữ:</b> {_escape_xml(amount_to_vietnamese_words(remaining_vnd))}.", st["words"]))
    story.append(Spacer(1, 2 * mm))
    story.append(Paragraph(
        f"Nội dung chuyển khoản đề nghị: <b>{_escape_xml(getattr(inv, 'apartment_code', None) or '')} {_escape_xml(getattr(inv, 'household_code', None) or '')}</b>",
        st["val"],
    ))
    return story


def render_invoice_notice_pdf(invoices: Sequence[Any], period: Any) -> bytes:
    """Xuất PDF giấy báo nộp phí đơn lẻ hoặc hàng loạt (AC-47.1)."""
    font_regular, font_bold, font_italic = get_vietnamese_fonts()
    st = _make_pdf_styles(font_regular, font_bold, font_italic)
    buffer = io.BytesIO()
    period_tag = period.period_month.strftime("%Y-%m") if getattr(period, "period_month", None) else "ky-thu"
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"Giấy báo nộp phí {period_tag}",
        author="Ban Quản Trị Chung Cư BlueMoon",
    )
    story: List[Flowable] = []
    if not invoices:
        story.append(Paragraph(f"Chưa có giấy báo nộp phí nào cho kỳ {_escape_xml(getattr(period, 'name', period_tag))}.", st["val"]))
    else:
        for idx, inv in enumerate(invoices):
            if idx > 0:
                story.append(PageBreak())
            story.extend(_build_invoice_notice_story(inv, period, st))

    overlay = _make_watermark_overlay(
        font_bold,
        font_italic,
        footer_prefix="Giấy báo nộp phí BlueMoon",
        doc_no=period_tag,
    )
    doc.build(story, onFirstPage=overlay, onLaterPages=overlay)
    return buffer.getvalue()


def render_donation_receipt_pdf(donation: Any, print_count_override: Optional[int] = None) -> bytes:
    """Xuất PDF phiếu xác nhận đóng góp quỹ tự nguyện (DOC-02, US-41)."""
    font_regular, font_bold, font_italic = get_vietnamese_fonts()
    st = _make_pdf_styles(font_regular, font_bold, font_italic)
    raw_print_count = print_count_override if print_count_override is not None else getattr(donation, "print_count", 1)
    print_count = int(raw_print_count or 1)
    is_copy = print_count >= 2
    is_cancelled = donation.status == "CANCELLED"
    amount_vnd = _to_vnd_int(donation.amount)

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"Phiếu xác nhận đóng góp {donation.voucher_no}",
        author="Ban Quản Trị Chung Cư BlueMoon",
    )
    copy_meta = f"<b>BẢN SAO</b> (Lần in thứ {print_count})" if is_copy else f"Bản gốc (Lần in thứ {print_count})"
    story: List[Flowable] = [
        Table(
            [[
                Paragraph("BAN QUẢN LÝ CHUNG CƯ BLUEMOON<br/><font size='8.5' color='#475569'>Quỹ vận động đóng góp tự nguyện</font>", st["org"]),
                Paragraph(f"<b>Mẫu số: DOC-02</b><br/>Số phiếu: <b>{_escape_xml(donation.voucher_no)}</b><br/>{copy_meta}", st["meta_right"]),
            ]],
            colWidths=[102 * mm, 72 * mm],
            style=TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEBELOW", (0, 0), (-1, 0), 1.2, colors.HexColor("#1E3A5F")),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ]),
        ),
        Spacer(1, 7 * mm),
        Paragraph("PHIẾU XÁC NHẬN ĐÓNG GÓP TỰ NGUYỆN", st["title"]),
        Paragraph(f"Ngày lập: {_format_vn_datetime(donation.donated_at)} (Giờ Việt Nam)", st["subtitle"]),
    ]
    if is_copy:
        story.extend([Spacer(1, 2 * mm), Paragraph(f"[ BẢN SAO — LẦN IN THỨ {print_count} ]", st["badge_copy"])])
    if is_cancelled:
        story.extend([Spacer(1, 2 * mm), Paragraph(f"[ PHIẾU ĐÃ HỦY — {_escape_xml(donation.cancel_reason or '')} ]", st["badge_copy"])])
    story.append(Spacer(1, 6 * mm))

    info_table = Table(
        [
            [
                Paragraph("Đợt vận động:", st["label"]),
                Paragraph(_escape_xml(getattr(donation, "campaign_name", None) or f"Đợt #{donation.campaign_id}"), st["val"]),
                Paragraph("Hình thức:", st["label"]),
                Paragraph(_escape_xml(_method_label(donation.method)), st["val"]),
            ],
            [
                Paragraph("Mã hộ gia đình:", st["label"]),
                Paragraph(_escape_xml(getattr(donation, "household_code", None) or f"#{donation.household_id}"), st["val"]),
                Paragraph("Mã căn hộ:", st["label"]),
                Paragraph(_escape_xml(getattr(donation, "apartment_code", None) or "—"), st["val"]),
            ],
            [
                Paragraph("Người tiếp nhận:", st["label"]),
                Paragraph(_escape_xml(getattr(donation, "collector_name", None) or f"User #{donation.collected_by}"), st["val"]),
                Paragraph("Mã giao dịch:", st["label"]),
                Paragraph(_escape_xml(getattr(donation, "reference_no", None) or "—"), st["val"]),
            ],
        ],
        colWidths=[30 * mm, 57 * mm, 30 * mm, 57 * mm],
    )
    info_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
        ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#CBD5E1")),
        ("INNERGRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#E2E8F0")),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(info_table)
    story.append(Spacer(1, 6 * mm))

    amount_table = Table(
        [
            [Paragraph("STT", st["th_center"]), Paragraph("Nội dung đóng góp", st["th"]), Paragraph("Số tiền (VNĐ)", st["th_right"])],
            [
                Paragraph("1", st["td_center"]),
                Paragraph(_escape_xml(getattr(donation, "campaign_name", None) or "Đóng góp quỹ tự nguyện"), st["td"]),
                Paragraph(format_vnd(amount_vnd), st["td_right"]),
            ],
            [Paragraph("<b>TỔNG SỐ TIỀN ĐÓNG GÓP</b>", st["td_bold_right"]), Paragraph("", st["td"]), Paragraph(f"<b>{format_vnd(amount_vnd)}</b>", st["td_bold_right"])],
        ],
        colWidths=[16 * mm, 116 * mm, 42 * mm],
    )
    amount_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A5F")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#EFF6FF")),
        ("BOX", (0, 0), (-1, -1), 0.7, colors.HexColor("#94A3B8")),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("SPAN", (0, -1), (1, -1)),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(amount_table)
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph(f"<b>Số tiền bằng chữ:</b> {_escape_xml(amount_to_vietnamese_words(amount_vnd))}.", st["words"]))
    if getattr(donation, "note", None):
        story.extend([Spacer(1, 2 * mm), Paragraph(f"<b>Ghi chú:</b> {_escape_xml(donation.note)}", st["val"])])

    overlay = _make_watermark_overlay(
        font_bold,
        font_italic,
        footer_prefix="Phiếu xác nhận đóng góp BlueMoon",
        doc_no=donation.voucher_no,
        is_copy=is_copy,
        is_cancelled=is_cancelled,
    )
    doc.build(story, onFirstPage=overlay, onLaterPages=overlay)
    return buffer.getvalue()


def render_utility_payment_receipt_pdf(utility_payment: Any, print_count_override: Optional[int] = None) -> bytes:
    """Xuất PDF biên lai thu hộ tiện ích (đầu số TH, DOC-02, US-39)."""
    font_regular, font_bold, font_italic = get_vietnamese_fonts()
    st = _make_pdf_styles(font_regular, font_bold, font_italic)
    raw_print_count = print_count_override if print_count_override is not None else getattr(utility_payment, "print_count", 1)
    print_count = int(raw_print_count or 1)
    is_copy = print_count >= 2
    is_cancelled = utility_payment.status == "CANCELLED"
    amount_vnd = _to_vnd_int(utility_payment.amount)

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"Biên lai thu hộ {utility_payment.receipt_no}",
        author="Ban Quản Trị Chung Cư BlueMoon",
    )
    copy_meta = f"<b>BẢN SAO</b> (Lần in thứ {print_count})" if is_copy else f"Bản gốc (Lần in thứ {print_count})"
    story: List[Flowable] = [
        Table(
            [[
                Paragraph("BAN QUẢN LÝ CHUNG CƯ BLUEMOON<br/><font size='8.5' color='#475569'>Biên lai thu hộ tiện ích (Độc lập kỳ thu bắt buộc)</font>", st["org"]),
                Paragraph(f"<b>Mẫu số: DOC-02</b><br/>Số biên lai: <b>{_escape_xml(utility_payment.receipt_no)}</b><br/>{copy_meta}", st["meta_right"]),
            ]],
            colWidths=[102 * mm, 72 * mm],
            style=TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEBELOW", (0, 0), (-1, 0), 1.2, colors.HexColor("#1E3A5F")),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ]),
        ),
        Spacer(1, 7 * mm),
        Paragraph("BIÊN LAI THU HỘ DỊCH VỤ TIỆN ÍCH", st["title"]),
        Paragraph(f"Ngày lập: {_format_vn_datetime(utility_payment.paid_at)} (Giờ Việt Nam)", st["subtitle"]),
    ]
    if is_copy:
        story.extend([Spacer(1, 2 * mm), Paragraph(f"[ BẢN SAO — LẦN IN THỨ {print_count} ]", st["badge_copy"])])
    if is_cancelled:
        story.extend([Spacer(1, 2 * mm), Paragraph(f"[ BIÊN LAI ĐÃ HỦY — {_escape_xml(utility_payment.cancel_reason or '')} ]", st["badge_copy"])])
    story.append(Spacer(1, 6 * mm))

    info_table = Table(
        [
            [
                Paragraph("Nhà cung cấp:", st["label"]),
                Paragraph(_escape_xml(getattr(utility_payment, "provider_name", None) or f"NCC #{utility_payment.provider_id}"), st["val"]),
                Paragraph("Mã hộ gia đình:", st["label"]),
                Paragraph(_escape_xml(getattr(utility_payment, "household_code", None) or f"#{utility_payment.household_id}"), st["val"]),
            ],
            [
                Paragraph("Mã căn hộ:", st["label"]),
                Paragraph(_escape_xml(getattr(utility_payment, "apartment_code", None) or "—"), st["val"]),
                Paragraph("Hình thức:", st["label"]),
                Paragraph(_escape_xml(_method_label(utility_payment.method)), st["val"]),
            ],
            [
                Paragraph("Người thu tiền:", st["label"]),
                Paragraph(_escape_xml(getattr(utility_payment, "collector_name", None) or f"User #{utility_payment.collected_by}"), st["val"]),
                Paragraph("Mã giao dịch:", st["label"]),
                Paragraph(_escape_xml(getattr(utility_payment, "reference_no", None) or "—"), st["val"]),
            ],
        ],
        colWidths=[30 * mm, 57 * mm, 30 * mm, 57 * mm],
    )
    info_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
        ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#CBD5E1")),
        ("INNERGRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#E2E8F0")),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(info_table)
    story.append(Spacer(1, 6 * mm))

    rows: List[List[Any]] = [[Paragraph("STT", st["th_center"]), Paragraph("Tháng", st["th_center"]), Paragraph("Khoản thu hộ", st["th"]), Paragraph("Số tiền (VNĐ)", st["th_right"])]]
    for idx, alloc in enumerate(getattr(utility_payment, "allocations", []) or [], start=1):
        bill = getattr(alloc, "utility_bill", None)
        month_lbl = bill.billing_month.strftime("%m/%Y") if (bill and bill.billing_month) else "—"
        fee_lbl = getattr(bill, "fee_name", None) or f"Hóa đơn #{alloc.utility_bill_id}"
        if bill and getattr(bill, "package_name", None):
            fee_lbl += f" ({bill.package_name})"
        rows.append([
            Paragraph(str(idx), st["td_center"]),
            Paragraph(_escape_xml(month_lbl), st["td_center"]),
            Paragraph(_escape_xml(fee_lbl), st["td"]),
            Paragraph(format_vnd(_to_vnd_int(alloc.amount)), st["td_right"]),
        ])
    rows.append([Paragraph("<b>TỔNG SỐ TIỀN ĐÃ THU</b>", st["td_bold_right"]), Paragraph("", st["td"]), Paragraph("", st["td"]), Paragraph(f"<b>{format_vnd(amount_vnd)}</b>", st["td_bold_right"])])
    alloc_table = Table(rows, colWidths=[14 * mm, 26 * mm, 94 * mm, 40 * mm], repeatRows=1)
    alloc_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A5F")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#EFF6FF")),
        ("BOX", (0, 0), (-1, -1), 0.7, colors.HexColor("#94A3B8")),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("SPAN", (0, -1), (2, -1)),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(alloc_table)
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph(f"<b>Số tiền bằng chữ:</b> {_escape_xml(amount_to_vietnamese_words(amount_vnd))}.", st["words"]))
    if getattr(utility_payment, "note", None):
        story.extend([Spacer(1, 2 * mm), Paragraph(f"<b>Ghi chú:</b> {_escape_xml(utility_payment.note)}", st["val"])])

    overlay = _make_watermark_overlay(
        font_bold,
        font_italic,
        footer_prefix="Biên lai thu hộ BlueMoon",
        doc_no=utility_payment.receipt_no,
        is_copy=is_copy,
        is_cancelled=is_cancelled,
    )
    doc.build(story, onFirstPage=overlay, onLaterPages=overlay)
    return buffer.getvalue()

