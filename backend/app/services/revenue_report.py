"""Dịch vụ tổng hợp báo cáo tổng thu 3 luồng độc lập & xuất Excel/PDF (US-24, US-25, US-26)."""

from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Dict, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.rbac_middleware import AppAPIException
from app.models.billing import BillingPeriod, Invoice, InvoiceItem
from app.models.donation import Donation, DonationCampaign
from app.models.fee import FeeType
from app.models.payment import Payment, PaymentAllocation
from app.models.utility import UtilityBill, UtilityPayment, UtilityPaymentAllocation
from app.schemas.common import round_vnd
from app.schemas.fee import FeeGroup
from app.schemas.report import RevenueCategory, RevenueGroupBy, RevenueReport, RevenueRow
from app.services.credit_allocation import compute_item_credit_breakdowns
from app.services.receipt_pdf import format_vnd
from app.services.report_export import (
    ExportColumn,
    VN_TZ,
    build_tabular_pdf,
    build_tabular_xlsx,
    vn_date_range_to_utc_bounds,
    vn_now_str,
)


def _dt_to_vn_month(dt: Optional[datetime]) -> Optional[date]:
    if dt is None:
        return None
    aware = dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt
    return aware.astimezone(VN_TZ).date().replace(day=1)


def _vnd(val: Decimal | int | float | None) -> int:
    return int(round_vnd(val)) if val is not None else 0


@dataclass(frozen=True)
class PeriodCollectionStats:
    """Chỉ số tiến độ thu phí chuẩn AC-17.1 dùng chung giữa /reports/revenue & /dashboard."""

    period: BillingPeriod
    receivable: int
    collected: int
    total_debt: int
    paid_households_count: int
    partial_households_count: int
    unpaid_households_count: int
    collection_rate_pct: float


def compute_period_collection_stats(db: Session, period: BillingPeriod) -> PeriodCollectionStats:
    """Tính tổng phải thu, thực thu, công nợ, số hộ nộp và tỷ lệ hoàn thành của một kỳ thu (AC-17.1)."""
    invoices = db.scalars(
        select(Invoice).where(Invoice.billing_period_id == period.id)
    ).all()
    if not invoices:
        return PeriodCollectionStats(
            period=period,
            receivable=0,
            collected=0,
            total_debt=0,
            paid_households_count=0,
            partial_households_count=0,
            unpaid_households_count=0,
            collection_rate_pct=0.0,
        )

    hh_ids = [inv.household_id for inv in invoices]
    breakdowns = compute_item_credit_breakdowns(db, hh_ids)

    inv_receivable: Dict[int, Decimal] = {}
    inv_collected: Dict[int, Decimal] = {}
    inv_credit: Dict[int, Decimal] = {}
    inv_outstanding: Dict[int, Decimal] = {}

    for bd in breakdowns.values():
        if bd.billing_period_id != period.id:
            continue
        iid = bd.invoice_id
        inv_receivable[iid] = inv_receivable.get(iid, Decimal("0")) + max(
            Decimal("0"), bd.net_amount - bd.credit_covered_amount
        )
        inv_collected[iid] = inv_collected.get(iid, Decimal("0")) + bd.cash_paid_amount
        inv_credit[iid] = inv_credit.get(iid, Decimal("0")) + bd.credit_covered_amount
        inv_outstanding[iid] = inv_outstanding.get(iid, Decimal("0")) + bd.effective_outstanding

    total_rec = Decimal("0")
    total_col = Decimal("0")
    total_debt = Decimal("0")
    paid_cnt = 0
    partial_cnt = 0
    unpaid_cnt = 0

    for inv in invoices:
        rec = inv_receivable.get(inv.id, max(Decimal("0"), Decimal(str(inv.fee_amount or 0)) - Decimal(str(inv.discount_amount or 0))))
        col = inv_collected.get(inv.id, Decimal("0"))
        out = inv_outstanding.get(inv.id, Decimal("0"))
        cred = inv_credit.get(inv.id, Decimal("0"))
        total_rec += rec
        total_col += col
        total_debt += out
        if out <= Decimal("0"):
            paid_cnt += 1
        elif col > Decimal("0") or cred > Decimal("0"):
            partial_cnt += 1
        else:
            unpaid_cnt += 1

    rec_int = _vnd(total_rec)
    col_int = _vnd(total_col)
    debt_int = _vnd(total_debt)
    if rec_int > 0:
        rate = min(100.0, round((col_int * 100.0) / rec_int, 2))
    elif invoices and debt_int == 0:
        rate = 100.0
    else:
        rate = 0.0

    return PeriodCollectionStats(
        period=period,
        receivable=rec_int,
        collected=col_int,
        total_debt=debt_int,
        paid_households_count=paid_cnt,
        partial_households_count=partial_cnt,
        unpaid_households_count=unpaid_cnt,
        collection_rate_pct=rate,
    )


def _aggregate_period_mandatory_rows(
    db: Session,
    period: BillingPeriod,
    group_by: RevenueGroupBy,
) -> List[RevenueRow]:
    """Tổng hợp chi tiết MANDATORY_FEE cho kỳ thu đã chọn."""
    item_rows = db.execute(
        select(
            InvoiceItem.id,
            Invoice.household_id,
            FeeType.id.label("fee_type_id"),
            FeeType.code.label("fee_code"),
            FeeType.name.label("fee_name"),
            FeeType.fee_group.label("fee_group"),
        )
        .join(Invoice, Invoice.id == InvoiceItem.invoice_id)
        .join(FeeType, FeeType.id == InvoiceItem.fee_type_id)
        .where(Invoice.billing_period_id == period.id)
    ).all()
    if not item_rows:
        return []

    hh_ids = [r.household_id for r in item_rows]
    breakdowns = compute_item_credit_breakdowns(db, hh_ids)

    buckets: Dict[Tuple[Any, ...], List[Decimal]] = {}
    for row in item_rows:
        bd = breakdowns.get(row.id)
        rec = max(Decimal("0"), bd.net_amount - bd.credit_covered_amount) if bd else Decimal("0")
        col = bd.cash_paid_amount if bd else Decimal("0")

        if group_by == RevenueGroupBy.FEE_TYPE:
            key: Tuple[Any, ...] = (row.fee_type_id, row.fee_code, row.fee_name, row.fee_group)
        elif group_by == RevenueGroupBy.FEE_GROUP:
            key = (row.fee_group,)
        else:
            key = ("PERIOD",)

        if key not in buckets:
            buckets[key] = [Decimal("0"), Decimal("0")]
        buckets[key][0] += rec
        buckets[key][1] += col

    results: List[RevenueRow] = []
    for key, (rec_dec, col_dec) in buckets.items():
        if group_by == RevenueGroupBy.FEE_TYPE:
            ft_id, ft_code, ft_name, ft_grp = key
            results.append(
                RevenueRow(
                    period_month=period.period_month,
                    revenue_category=RevenueCategory.MANDATORY_FEE,
                    fee_type_id=ft_id,
                    fee_code=ft_code,
                    fee_name=ft_name,
                    fee_group=FeeGroup(ft_grp),
                    receivable=_vnd(rec_dec),
                    collected=_vnd(col_dec),
                )
            )
        elif group_by == RevenueGroupBy.FEE_GROUP:
            results.append(
                RevenueRow(
                    period_month=period.period_month,
                    revenue_category=RevenueCategory.MANDATORY_FEE,
                    fee_group=FeeGroup(key[0]),
                    receivable=_vnd(rec_dec),
                    collected=_vnd(col_dec),
                )
            )
        else:
            results.append(
                RevenueRow(
                    period_month=period.period_month if group_by == RevenueGroupBy.MONTH else None,
                    revenue_category=RevenueCategory.MANDATORY_FEE,
                    receivable=_vnd(rec_dec),
                    collected=_vnd(col_dec),
                )
            )
    results.sort(key=lambda r: (r.fee_group.value if r.fee_group else "", r.fee_code or ""))
    return results


def build_revenue_report(
    db: Session,
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
    group_by: RevenueGroupBy = RevenueGroupBy.MONTH,
    billing_period_id: Optional[int] = None,
) -> Tuple[RevenueReport, Optional[BillingPeriod]]:
    """Tổng hợp báo cáo doanh thu tách biệt 3 luồng thu (AC-24.1, AC-25.1)."""
    if from_date is not None and to_date is not None and from_date > to_date:
        raise AppAPIException(
            status_code=400,
            code="VALIDATION_ERROR",
            message="Khoảng thời gian báo cáo không hợp lệ: 'from' không được lớn hơn 'to'.",
            details=[{"field": "from", "message": "Ngày bắt đầu lớn hơn ngày kết thúc."}],
        )

    period_stats: Optional[PeriodCollectionStats] = None
    if billing_period_id is not None:
        period = db.get(BillingPeriod, billing_period_id)
        if period is None:
            raise AppAPIException(
                status_code=404,
                code="BILLING_PERIOD_NOT_FOUND",
                message=f"Không tìm thấy kỳ thu ID={billing_period_id}.",
            )
        period_stats = compute_period_collection_stats(db, period)
        rows = _aggregate_period_mandatory_rows(db, period, group_by)
        report = RevenueReport(
            rows=rows,
            total_receivable=period_stats.receivable,
            total_collected=period_stats.collected,
            management_collected=period_stats.collected,
            utility_collected=0,
            donation_collected=0,
            paid_households_count=period_stats.paid_households_count,
            partial_households_count=period_stats.partial_households_count,
            unpaid_households_count=period_stats.unpaid_households_count,
            total_debt=period_stats.total_debt,
            collection_rate_pct=period_stats.collection_rate_pct,
        )
        return report, period

    start_utc, end_utc = vn_date_range_to_utc_bounds(from_date, to_date)
    rows_out: List[RevenueRow] = []

    # 1. MANDATORY_FEE (Payments VALID)
    pay_filters = [Payment.status == "VALID"]
    if start_utc is not None:
        pay_filters.append(Payment.paid_at >= start_utc)
    if end_utc is not None:
        pay_filters.append(Payment.paid_at < end_utc)
    valid_payments = db.execute(
        select(Payment.id, Payment.paid_at, Payment.amount, Payment.credit_amount).where(*pay_filters)
    ).all()
    management_collected = _vnd(sum((Decimal(str(p.amount or 0)) for p in valid_payments), Decimal("0")))

    # Mandatory receivable theo tháng từ BillingPeriod trong khoảng lọc
    bp_filters = []
    if from_date is not None:
        bp_filters.append(BillingPeriod.period_month >= from_date.replace(day=1))
    if to_date is not None:
        bp_filters.append(BillingPeriod.period_month <= to_date.replace(day=1))
    inv_item_rows = db.execute(
        select(
            BillingPeriod.period_month,
            FeeType.id.label("fee_type_id"),
            FeeType.code.label("fee_code"),
            FeeType.name.label("fee_name"),
            FeeType.fee_group.label("fee_group"),
            InvoiceItem.net_amount,
            InvoiceItem.credit_applied,
        )
        .join(Invoice, Invoice.billing_period_id == BillingPeriod.id)
        .join(InvoiceItem, InvoiceItem.invoice_id == Invoice.id)
        .join(FeeType, FeeType.id == InvoiceItem.fee_type_id)
        .where(*bp_filters)
    ).all()

    mandatory_receivable_total = _vnd(
        sum(
            (max(Decimal("0"), Decimal(str(r.net_amount or 0)) - Decimal(str(r.credit_applied or 0))) for r in inv_item_rows),
            Decimal("0"),
        )
    )

    if group_by in (RevenueGroupBy.FEE_TYPE, RevenueGroupBy.FEE_GROUP):
        alloc_rows = db.execute(
            select(
                FeeType.id.label("fee_type_id"),
                FeeType.code.label("fee_code"),
                FeeType.name.label("fee_name"),
                FeeType.fee_group.label("fee_group"),
                PaymentAllocation.amount,
            )
            .join(Payment, Payment.id == PaymentAllocation.payment_id)
            .join(InvoiceItem, InvoiceItem.id == PaymentAllocation.invoice_item_id)
            .join(FeeType, FeeType.id == InvoiceItem.fee_type_id)
            .where(*pay_filters)
        ).all()

        rec_map: Dict[Any, Decimal] = {}
        col_map: Dict[Any, Decimal] = {}
        meta_map: Dict[Any, Tuple[Any, ...]] = {}
        for r in inv_item_rows:
            k = (r.fee_type_id,) if group_by == RevenueGroupBy.FEE_TYPE else (r.fee_group,)
            rec_map[k] = rec_map.get(k, Decimal("0")) + max(Decimal("0"), Decimal(str(r.net_amount or 0)) - Decimal(str(r.credit_applied or 0)))
            meta_map[k] = (r.fee_type_id, r.fee_code, r.fee_name, r.fee_group)
        for r in alloc_rows:
            k = (r.fee_type_id,) if group_by == RevenueGroupBy.FEE_TYPE else (r.fee_group,)
            col_map[k] = col_map.get(k, Decimal("0")) + Decimal(str(r.amount or 0))
            meta_map[k] = (r.fee_type_id, r.fee_code, r.fee_name, r.fee_group)

        for k in sorted(set(rec_map.keys()) | set(col_map.keys()), key=lambda x: str(x)):
            ft_id, ft_code, ft_name, ft_grp = meta_map[k]
            rows_out.append(
                RevenueRow(
                    revenue_category=RevenueCategory.MANDATORY_FEE,
                    fee_type_id=ft_id if group_by == RevenueGroupBy.FEE_TYPE else None,
                    fee_code=ft_code if group_by == RevenueGroupBy.FEE_TYPE else None,
                    fee_name=ft_name if group_by == RevenueGroupBy.FEE_TYPE else None,
                    fee_group=FeeGroup(ft_grp),
                    receivable=_vnd(rec_map.get(k, Decimal("0"))),
                    collected=_vnd(col_map.get(k, Decimal("0"))),
                )
            )
        credit_extra = _vnd(sum((Decimal(str(p.credit_amount or 0)) for p in valid_payments), Decimal("0")))
        if credit_extra > 0:
            rows_out.append(
                RevenueRow(
                    revenue_category=RevenueCategory.MANDATORY_FEE,
                    fee_name="Thu trước / Số dư có",
                    fee_group=FeeGroup.OTHER,
                    receivable=0,
                    collected=credit_extra,
                )
            )
    elif group_by == RevenueGroupBy.MONTH:
        m_rec: Dict[date, Decimal] = {}
        m_col: Dict[date, Decimal] = {}
        for r in inv_item_rows:
            m_rec[r.period_month] = m_rec.get(r.period_month, Decimal("0")) + max(
                Decimal("0"), Decimal(str(r.net_amount or 0)) - Decimal(str(r.credit_applied or 0))
            )
        for p in valid_payments:
            pm = _dt_to_vn_month(p.paid_at)
            if pm is not None:
                m_col[pm] = m_col.get(pm, Decimal("0")) + Decimal(str(p.amount or 0))
        for pm in sorted(set(m_rec.keys()) | set(m_col.keys())):
            rows_out.append(
                RevenueRow(
                    period_month=pm,
                    revenue_category=RevenueCategory.MANDATORY_FEE,
                    receivable=_vnd(m_rec.get(pm, Decimal("0"))),
                    collected=_vnd(m_col.get(pm, Decimal("0"))),
                )
            )
    else:
        if mandatory_receivable_total > 0 or management_collected > 0:
            rows_out.append(
                RevenueRow(
                    revenue_category=RevenueCategory.MANDATORY_FEE,
                    receivable=mandatory_receivable_total,
                    collected=management_collected,
                )
            )

    # 2. UTILITY_PASS_THROUGH (UtilityPayments VALID)
    upay_filters = [UtilityPayment.status == "VALID"]
    if start_utc is not None:
        upay_filters.append(UtilityPayment.paid_at >= start_utc)
    if end_utc is not None:
        upay_filters.append(UtilityPayment.paid_at < end_utc)
    valid_upays = db.execute(
        select(UtilityPayment.id, UtilityPayment.billing_month, UtilityPayment.paid_at, UtilityPayment.amount).where(*upay_filters)
    ).all()
    utility_collected = _vnd(sum((Decimal(str(u.amount or 0)) for u in valid_upays), Decimal("0")))

    ubill_filters = []
    if from_date is not None:
        ubill_filters.append(UtilityBill.billing_month >= from_date.replace(day=1))
    if to_date is not None:
        ubill_filters.append(UtilityBill.billing_month <= to_date.replace(day=1))
    ubill_rows = db.execute(
        select(
            UtilityBill.billing_month,
            FeeType.id.label("fee_type_id"),
            FeeType.code.label("fee_code"),
            FeeType.name.label("fee_name"),
            FeeType.fee_group.label("fee_group"),
            UtilityBill.amount,
        )
        .join(FeeType, FeeType.id == UtilityBill.fee_type_id)
        .where(*ubill_filters)
    ).all()
    utility_receivable_total = _vnd(sum((Decimal(str(b.amount or 0)) for b in ubill_rows), Decimal("0")))

    if group_by in (RevenueGroupBy.FEE_TYPE, RevenueGroupBy.FEE_GROUP):
        ualloc_rows = db.execute(
            select(
                FeeType.id.label("fee_type_id"),
                FeeType.code.label("fee_code"),
                FeeType.name.label("fee_name"),
                FeeType.fee_group.label("fee_group"),
                UtilityPaymentAllocation.amount,
            )
            .join(UtilityPayment, UtilityPayment.id == UtilityPaymentAllocation.utility_payment_id)
            .join(UtilityBill, UtilityBill.id == UtilityPaymentAllocation.utility_bill_id)
            .join(FeeType, FeeType.id == UtilityBill.fee_type_id)
            .where(*upay_filters)
        ).all()
        urec_map: Dict[Any, Decimal] = {}
        ucol_map: Dict[Any, Decimal] = {}
        umeta: Dict[Any, Tuple[Any, ...]] = {}
        for r in ubill_rows:
            k = (r.fee_type_id,) if group_by == RevenueGroupBy.FEE_TYPE else (r.fee_group,)
            urec_map[k] = urec_map.get(k, Decimal("0")) + Decimal(str(r.amount or 0))
            umeta[k] = (r.fee_type_id, r.fee_code, r.fee_name, r.fee_group)
        allocated_u_sum = Decimal("0")
        for r in ualloc_rows:
            k = (r.fee_type_id,) if group_by == RevenueGroupBy.FEE_TYPE else (r.fee_group,)
            amt = Decimal(str(r.amount or 0))
            ucol_map[k] = ucol_map.get(k, Decimal("0")) + amt
            allocated_u_sum += amt
            umeta[k] = (r.fee_type_id, r.fee_code, r.fee_name, r.fee_group)
        for k in sorted(set(urec_map.keys()) | set(ucol_map.keys()), key=lambda x: str(x)):
            ft_id, ft_code, ft_name, ft_grp = umeta[k]
            rows_out.append(
                RevenueRow(
                    revenue_category=RevenueCategory.UTILITY_PASS_THROUGH,
                    fee_type_id=ft_id if group_by == RevenueGroupBy.FEE_TYPE else None,
                    fee_code=ft_code if group_by == RevenueGroupBy.FEE_TYPE else None,
                    fee_name=ft_name if group_by == RevenueGroupBy.FEE_TYPE else None,
                    fee_group=FeeGroup(ft_grp),
                    receivable=_vnd(urec_map.get(k, Decimal("0"))),
                    collected=_vnd(ucol_map.get(k, Decimal("0"))),
                )
            )
        unalloc_u = max(0, utility_collected - _vnd(allocated_u_sum))
        if unalloc_u > 0:
            rows_out.append(
                RevenueRow(
                    revenue_category=RevenueCategory.UTILITY_PASS_THROUGH,
                    fee_name="Thu hộ tiện ích khác",
                    fee_group=FeeGroup.UTILITY,
                    receivable=0,
                    collected=unalloc_u,
                )
            )
    elif group_by == RevenueGroupBy.MONTH:
        um_rec: Dict[date, Decimal] = {}
        um_col: Dict[date, Decimal] = {}
        for r in ubill_rows:
            um_rec[r.billing_month] = um_rec.get(r.billing_month, Decimal("0")) + Decimal(str(r.amount or 0))
        for u in valid_upays:
            pm = u.billing_month or _dt_to_vn_month(u.paid_at)
            if pm is not None:
                um_col[pm] = um_col.get(pm, Decimal("0")) + Decimal(str(u.amount or 0))
        for pm in sorted(set(um_rec.keys()) | set(um_col.keys())):
            rows_out.append(
                RevenueRow(
                    period_month=pm,
                    revenue_category=RevenueCategory.UTILITY_PASS_THROUGH,
                    receivable=_vnd(um_rec.get(pm, Decimal("0"))),
                    collected=_vnd(um_col.get(pm, Decimal("0"))),
                )
            )
    else:
        if utility_receivable_total > 0 or utility_collected > 0:
            rows_out.append(
                RevenueRow(
                    revenue_category=RevenueCategory.UTILITY_PASS_THROUGH,
                    receivable=utility_receivable_total,
                    collected=utility_collected,
                )
            )

    # 3. VOLUNTARY_DONATION (Donations VALID; receivable always None)
    don_filters = [Donation.status == "VALID"]
    if start_utc is not None:
        don_filters.append(Donation.donated_at >= start_utc)
    if end_utc is not None:
        don_filters.append(Donation.donated_at < end_utc)
    valid_dons = db.execute(
        select(
            Donation.campaign_id,
            DonationCampaign.name.label("campaign_name"),
            Donation.donated_at,
            Donation.amount,
        )
        .join(DonationCampaign, DonationCampaign.id == Donation.campaign_id)
        .where(*don_filters)
    ).all()
    donation_collected = _vnd(sum((Decimal(str(d.amount or 0)) for d in valid_dons), Decimal("0")))

    if group_by == RevenueGroupBy.MONTH:
        dm_col: Dict[date, Decimal] = {}
        for d in valid_dons:
            pm = _dt_to_vn_month(d.donated_at)
            if pm is not None:
                dm_col[pm] = dm_col.get(pm, Decimal("0")) + Decimal(str(d.amount or 0))
        for pm in sorted(dm_col.keys()):
            rows_out.append(
                RevenueRow(
                    period_month=pm,
                    revenue_category=RevenueCategory.VOLUNTARY_DONATION,
                    receivable=None,
                    collected=_vnd(dm_col[pm]),
                )
            )
    elif group_by in (RevenueGroupBy.FEE_TYPE, RevenueGroupBy.FEE_GROUP):
        camp_col: Dict[Tuple[int, str], Decimal] = {}
        for d in valid_dons:
            ck = (d.campaign_id, d.campaign_name)
            camp_col[ck] = camp_col.get(ck, Decimal("0")) + Decimal(str(d.amount or 0))
        for (cid, cname), amt in sorted(camp_col.items(), key=lambda x: x[0][0]):
            rows_out.append(
                RevenueRow(
                    revenue_category=RevenueCategory.VOLUNTARY_DONATION,
                    campaign_id=cid,
                    campaign_name=cname,
                    receivable=None,
                    collected=_vnd(amt),
                )
            )
    else:
        if donation_collected > 0:
            rows_out.append(
                RevenueRow(
                    revenue_category=RevenueCategory.VOLUNTARY_DONATION,
                    receivable=None,
                    collected=donation_collected,
                )
            )

    rows_out.sort(key=lambda r: (r.period_month or date.min, r.revenue_category.value, r.fee_code or "", r.campaign_id or 0))
    total_receivable = mandatory_receivable_total + utility_receivable_total
    total_collected = management_collected + utility_collected + donation_collected

    return (
        RevenueReport(
            rows=rows_out,
            total_receivable=total_receivable,
            total_collected=total_collected,
            management_collected=management_collected,
            utility_collected=utility_collected,
            donation_collected=donation_collected,
        ),
        None,
    )


_REVENUE_COLUMNS = [
    ExportColumn("STT", 7, 10, "center"),
    ExportColumn("Tháng", 12, 20, "center"),
    ExportColumn("Luồng thu", 24, 34, "left"),
    ExportColumn("Khoản thu / Đợt quỹ", 30, 44, "left"),
    ExportColumn("Phải thu (VNĐ)", 18, 28, "right", is_currency=True),
    ExportColumn("Thực thu (VNĐ)", 18, 28, "right", is_currency=True),
]

_CATEGORY_LABELS = {
    RevenueCategory.MANDATORY_FEE: "Phí quản lý / Bắt buộc",
    RevenueCategory.UTILITY_PASS_THROUGH: "Thu hộ tiện ích",
    RevenueCategory.VOLUNTARY_DONATION: "Quỹ tự nguyện",
}


def _revenue_scope_subtitle(
    from_date: Optional[date],
    to_date: Optional[date],
    period: Optional[BillingPeriod],
) -> str:
    if period is not None:
        scope = f"Kỳ thu: {period.name} ({period.period_month.strftime('%m/%Y')})"
    elif from_date and to_date:
        scope = f"Từ {from_date.strftime('%d/%m/%Y')} đến {to_date.strftime('%d/%m/%Y')}"
    elif from_date:
        scope = f"Từ ngày {from_date.strftime('%d/%m/%Y')}"
    elif to_date:
        scope = f"Đến ngày {to_date.strftime('%d/%m/%Y')}"
    else:
        scope = "Phạm vi: Toàn bộ thời gian"
    return f"{scope}   |   Xuất lúc: {vn_now_str()} (Giờ Việt Nam)"


def _revenue_export_rows(report: RevenueReport) -> List[List[object]]:
    out: List[List[object]] = []
    for idx, r in enumerate(report.rows, start=1):
        label = r.campaign_name or r.fee_name or (r.fee_group.value if r.fee_group else "Tổng hợp")
        out.append([
            idx,
            r.period_month.strftime("%m/%Y") if r.period_month else "—",
            _CATEGORY_LABELS.get(r.revenue_category, r.revenue_category.value),
            label,
            r.receivable if r.receivable is not None else "—",
            r.collected,
        ])
    return out


def export_revenue_xlsx(
    report: RevenueReport,
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
    period: Optional[BillingPeriod] = None,
) -> bytes:
    """Xuất báo cáo tổng thu ra Excel (.xlsx) tiếng Việt có dấu (AC-26.1)."""
    summary = [
        f"Phí bắt buộc: {format_vnd(report.management_collected)}   |   "
        f"Thu hộ tiện ích: {format_vnd(report.utility_collected)}   |   "
        f"Quỹ tự nguyện: {format_vnd(report.donation_collected)}"
    ]
    if report.collection_rate_pct is not None:
        summary.append(
            f"Đã nộp đủ: {report.paid_households_count} hộ | Một phần: {report.partial_households_count} | "
            f"Chưa nộp: {report.unpaid_households_count} | Tỷ lệ thu: {report.collection_rate_pct}%"
        )
    footer = ["", "", "", "TỔNG CỘNG", report.total_receivable, report.total_collected]
    return build_tabular_xlsx(
        sheet_title="BaoCaoTongThu",
        banner_title="BÁO CÁO TỔNG THU TÀI CHÍNH 3 LUỒNG — CHUNG CƯ BLUEMOON",
        subtitle=_revenue_scope_subtitle(from_date, to_date, period),
        columns=_REVENUE_COLUMNS,
        rows=_revenue_export_rows(report),
        summary_lines=summary,
        footer_row=footer,
    )


def export_revenue_pdf(
    report: RevenueReport,
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
    period: Optional[BillingPeriod] = None,
) -> bytes:
    """Xuất báo cáo tổng thu ra PDF Unicode tiếng Việt (AC-26.1)."""
    summary = [
        f"Phí bắt buộc: <b>{format_vnd(report.management_collected)}</b>   |   "
        f"Thu hộ tiện ích: <b>{format_vnd(report.utility_collected)}</b>   |   "
        f"Quỹ tự nguyện: <b>{format_vnd(report.donation_collected)}</b>"
    ]
    if report.collection_rate_pct is not None:
        summary.append(
            f"Đã nộp đủ: <b>{report.paid_households_count}</b> hộ | "
            f"Một phần: <b>{report.partial_households_count}</b> | "
            f"Chưa nộp: <b>{report.unpaid_households_count}</b> | "
            f"Tỷ lệ thu: <b>{report.collection_rate_pct}%</b>"
        )
    footer = ["", "", "", "TỔNG CỘNG", report.total_receivable, report.total_collected]
    return build_tabular_pdf(
        doc_title="Báo cáo tổng thu tài chính - BlueMoon",
        banner_title="BÁO CÁO TỔNG THU TÀI CHÍNH 3 LUỒNG",
        subtitle=_revenue_scope_subtitle(from_date, to_date, period),
        columns=_REVENUE_COLUMNS,
        rows=_revenue_export_rows(report),
        summary_paragraphs=summary,
        footer_row=footer,
        signature_headers=["KẾ TOÁN TRƯỞNG", "BAN QUẢN TRỊ"],
    )
