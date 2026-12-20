"""Dịch vụ tổng hợp & kết xuất báo cáo quyết toán quỹ tự nguyện theo mẫu Phường/MTTQ (US-42)."""

from datetime import date
from typing import Dict, List, Optional, Tuple

from sqlalchemy import distinct, func, select
from sqlalchemy.orm import Session

from app.core.rbac_middleware import AppAPIException
from app.models.donation import Donation, DonationCampaign
from app.schemas.donation import DonationCampaignStatus
from app.schemas.report import DonationSettlementReport, DonationSettlementRow
from app.services.receipt_pdf import format_vnd
from app.services.report_export import (
    ExportColumn,
    build_tabular_pdf,
    build_tabular_xlsx,
    vn_date_range_to_utc_bounds,
    vn_now_str,
)


def build_donation_settlements(
    db: Session,
    campaign_id: Optional[int] = None,
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
) -> DonationSettlementReport:
    """Tổng hợp quyết toán quỹ tự nguyện theo đợt vận động chỉ tính phiếu VALID (AC-42.1)."""
    if from_date is not None and to_date is not None and from_date > to_date:
        raise AppAPIException(
            status_code=400,
            code="VALIDATION_ERROR",
            message="Khoảng thời gian quyết toán không hợp lệ: 'from' không được lớn hơn 'to'.",
            details=[{"field": "from", "message": "Ngày bắt đầu lớn hơn ngày kết thúc."}],
        )

    camp_stmt = select(DonationCampaign).order_by(DonationCampaign.start_date.desc(), DonationCampaign.id.desc())
    if campaign_id is not None:
        campaign = db.get(DonationCampaign, campaign_id)
        if campaign is None:
            raise AppAPIException(
                status_code=404,
                code="CAMPAIGN_NOT_FOUND",
                message=f"Không tìm thấy đợt vận động quỹ ID={campaign_id}.",
            )
        camp_stmt = camp_stmt.where(DonationCampaign.id == campaign_id)

    campaigns = db.scalars(camp_stmt).all()
    if not campaigns:
        return DonationSettlementReport(rows=[], grand_total_collected=0)

    start_utc, end_utc = vn_date_range_to_utc_bounds(from_date, to_date)
    don_filters = [Donation.status == "VALID"]
    if campaign_id is not None:
        don_filters.append(Donation.campaign_id == campaign_id)
    if start_utc is not None:
        don_filters.append(Donation.donated_at >= start_utc)
    if end_utc is not None:
        don_filters.append(Donation.donated_at < end_utc)

    agg_rows = db.execute(
        select(
            Donation.campaign_id,
            func.count(distinct(Donation.household_id)).label("hh_count"),
            func.count(Donation.id).label("voucher_count"),
            func.coalesce(func.sum(Donation.amount), 0).label("total_amount"),
        )
        .where(*don_filters)
        .group_by(Donation.campaign_id)
    ).all()

    agg_map: Dict[int, Tuple[int, int, int]] = {
        r.campaign_id: (int(r.hh_count or 0), int(r.voucher_count or 0), int(round(r.total_amount or 0)))
        for r in agg_rows
    }

    rows: List[DonationSettlementRow] = []
    grand_total = 0
    for c in campaigns:
        hh_cnt, voucher_cnt, total_col = agg_map.get(c.id, (0, 0, 0))
        rows.append(
            DonationSettlementRow(
                campaign_id=c.id,
                campaign_code=c.code,
                campaign_name=c.name,
                start_date=c.start_date,
                end_date=c.end_date,
                status=DonationCampaignStatus(c.status),
                contributing_households=hh_cnt,
                valid_voucher_count=voucher_cnt,
                total_collected=total_col,
            )
        )
        grand_total += total_col

    return DonationSettlementReport(rows=rows, grand_total_collected=grand_total)


_SETTLEMENT_COLUMNS = [
    ExportColumn("STT", 7, 10, "center"),
    ExportColumn("Mã đợt", 15, 22, "left"),
    ExportColumn("Tên đợt vận động quỹ", 30, 44, "left"),
    ExportColumn("Bắt đầu", 13, 21, "center"),
    ExportColumn("Kết thúc", 13, 21, "center"),
    ExportColumn("Trạng thái", 13, 18, "center"),
    ExportColumn("Số hộ góp", 12, 16, "right"),
    ExportColumn("Phiếu VALID", 12, 16, "right"),
    ExportColumn("Tổng thu (VNĐ)", 20, 28, "right", is_currency=True),
]


def _settlement_subtitle(from_date: Optional[date], to_date: Optional[date]) -> str:
    if from_date and to_date:
        scope = f"Từ {from_date.strftime('%d/%m/%Y')} đến {to_date.strftime('%d/%m/%Y')}"
    elif from_date:
        scope = f"Từ {from_date.strftime('%d/%m/%Y')}"
    elif to_date:
        scope = f"Đến {to_date.strftime('%d/%m/%Y')}"
    else:
        scope = "Phạm vi: Toàn bộ các đợt vận động"
    return f"Biểu mẫu quyết toán nộp UBND Phường / MTTQ   |   {scope}   |   Xuất lúc: {vn_now_str()}"


def _settlement_rows(report: DonationSettlementReport) -> List[List[object]]:
    out: List[List[object]] = []
    for idx, r in enumerate(report.rows, start=1):
        out.append([
            idx,
            r.campaign_code,
            r.campaign_name,
            r.start_date.strftime("%d/%m/%Y") if r.start_date else "—",
            r.end_date.strftime("%d/%m/%Y") if r.end_date else "—",
            r.status.value,
            r.contributing_households,
            r.valid_voucher_count,
            r.total_collected,
        ])
    return out


def export_settlement_xlsx(
    report: DonationSettlementReport,
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
) -> bytes:
    """Xuất báo cáo quyết toán quỹ tự nguyện mẫu Phường ra Excel (.xlsx)."""
    total_vouchers = sum(r.valid_voucher_count for r in report.rows)
    footer = ["", "", "TỔNG CỘNG QUYẾT TOÁN", "", "", "", "", total_vouchers, report.grand_total_collected]
    return build_tabular_xlsx(
        sheet_title="QuyetToanQuyPhuong",
        banner_title="BÁO CÁO QUYẾT TOÁN QUỸ VẬN ĐỘNG TỰ NGUYỆN (MẪU PHƯỜNG / MTTQ)",
        subtitle=_settlement_subtitle(from_date, to_date),
        columns=_SETTLEMENT_COLUMNS,
        rows=_settlement_rows(report),
        summary_lines=[f"Tổng số tiền quyết toán hợp lệ (VALID): {format_vnd(report.grand_total_collected)}"],
        footer_row=footer,
        signature_notes=["Lập biểu: Kế toán BlueMoon | Xác nhận: Ban Quản Trị & Đại diện UBND Phường"],
    )


def export_settlement_pdf(
    report: DonationSettlementReport,
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
) -> bytes:
    """Xuất báo cáo quyết toán quỹ tự nguyện mẫu Phường ra PDF Unicode (A4 ngang)."""
    total_vouchers = sum(r.valid_voucher_count for r in report.rows)
    footer = ["", "", "TỔNG CỘNG QUYẾT TOÁN", "", "", "", "", total_vouchers, report.grand_total_collected]
    return build_tabular_pdf(
        doc_title="Báo cáo quyết toán quỹ tự nguyện - BlueMoon",
        banner_title="BÁO CÁO QUYẾT TOÁN QUỸ VẬN ĐỘNG TỰ NGUYỆN (MẪU PHƯỜNG / MTTQ)",
        subtitle=_settlement_subtitle(from_date, to_date),
        columns=_SETTLEMENT_COLUMNS,
        rows=_settlement_rows(report),
        summary_paragraphs=[
            f"Tổng số tiền quyết toán hợp lệ (chỉ tính phiếu VALID): <b>{format_vnd(report.grand_total_collected)}</b>"
        ],
        footer_row=footer,
        landscape_mode=True,
        signature_headers=["NGƯỜI LẬP BIỂU (KẾ TOÁN)", "BAN QUẢN TRỊ BLUEMOON", "UBND PHƯỜNG / MTTQ"],
    )
