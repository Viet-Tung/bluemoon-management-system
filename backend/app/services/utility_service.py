"""Dịch vụ nghiệp vụ cho phân hệ thu hộ tiện ích (US-38, US-39, D-14, D-15)."""

from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional, Tuple

from fastapi import status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.rbac_middleware import AppAPIException
from app.models.fee import FeeRate, ServiceProvider
from app.models.utility import UtilityPayment, UtilityPaymentAllocation, UtilityBill


def compute_tiered_utility_charge(
    consumption: Decimal,
    tier_rates: List[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], Decimal]:
    """
    Tính tiền tiện ích theo biểu giá bậc thang (AC-38.3, D-15).
    Hỗ trợ cả kiểu ngưỡng liên tiếp ([0..50], [50..100]) và ngưỡng rời rạc ([0..50], [51..100]).
    Luôn trả tối thiểu 1 phần tử trong tier_breakdown để khớp ràng buộc JSON array không rỗng ở DB.
    """
    ordered = sorted(tier_rates, key=lambda t: (int(t.get("tier_order", 0)), int(t.get("from_qty", 0))))
    if not ordered:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="TARIFF_NOT_CONFIGURED",
            message="Biểu giá bậc thang chưa có cấu hình bậc nào.",
        )

    breakdown: List[Dict[str, Any]] = []
    total_amount = Decimal("0")
    prev_upper = Decimal("0")

    for idx, tier in enumerate(ordered):
        raw_from = int(tier["from_qty"])
        raw_to = tier.get("to_qty")
        unit_price = int(tier["unit_price"])
        tier_order = int(tier["tier_order"])

        effective_start = (
            prev_upper
            if (idx > 0 and Decimal(str(raw_from)) == prev_upper + Decimal("1"))
            else Decimal(str(raw_from))
        )

        if raw_to is not None:
            band_upper = Decimal(str(raw_to))
            qty_in_tier = max(Decimal("0"), min(consumption, band_upper) - effective_start)
            prev_upper = band_upper
        else:
            qty_in_tier = max(Decimal("0"), consumption - effective_start)

        tier_amt = (qty_in_tier * Decimal(str(unit_price))).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        if qty_in_tier > Decimal("0") or (idx == 0 and consumption == Decimal("0")):
            breakdown.append(
                {
                    "tier_order": tier_order,
                    "from_qty": raw_from,
                    "to_qty": int(raw_to) if raw_to is not None else None,
                    "quantity": float(qty_in_tier),
                    "unit_price": unit_price,
                    "amount": int(tier_amt),
                }
            )
            total_amount += tier_amt

    if not breakdown:
        first = ordered[0]
        breakdown.append(
            {
                "tier_order": int(first["tier_order"]),
                "from_qty": int(first["from_qty"]),
                "to_qty": int(first["to_qty"]) if first.get("to_qty") is not None else None,
                "quantity": 0.0,
                "unit_price": int(first["unit_price"]),
                "amount": 0,
            }
        )

    return breakdown, total_amount


def resolve_utility_reading_charge(
    db: Session,
    *,
    fee_type_id: int,
    billing_month: date,
    consumption: Decimal,
    override_unit_price: Optional[int] = None,
) -> Tuple[Optional[Decimal], Optional[List[Dict[str, Any]]], Decimal]:
    """
    Xác định đơn giá đồng giá hoặc biểu giá bậc thang cho chỉ số điện/nước tại `billing_month`.
    Trả về `(unit_price, tier_breakdown, amount)`.
    """
    if override_unit_price is not None:
        price_dec = Decimal(str(override_unit_price))
        amount_dec = (consumption * price_dec).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        return price_dec, None, amount_dec

    rate = db.scalar(
        select(FeeRate)
        .where(
            FeeRate.fee_type_id == fee_type_id,
            FeeRate.effective_from <= billing_month,
            or_(FeeRate.effective_to.is_(None), FeeRate.effective_to >= billing_month),
        )
        .order_by(FeeRate.effective_from.desc(), FeeRate.id.desc())
        .limit(1)
    )
    if rate is None:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="TARIFF_NOT_CONFIGURED",
            message=f"Khoản thu ID {fee_type_id} chưa cấu hình biểu giá hoặc đơn giá hiệu lực tại tháng {billing_month.strftime('%m/%Y')}.",
        )

    if rate.tier_rates:
        breakdown, total_amt = compute_tiered_utility_charge(consumption, rate.tier_rates)
        return None, breakdown, total_amt

    if rate.unit_price is None:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="TARIFF_NOT_CONFIGURED",
            message=f"Khoản thu ID {fee_type_id} chưa có đơn giá hợp lệ.",
        )

    price_dec = Decimal(str(rate.unit_price))
    amount_dec = (consumption * price_dec).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return price_dec, None, amount_dec


def compute_utility_collections(
    db: Session,
    *,
    provider_id: Optional[int] = None,
    billing_month: Optional[date] = None,
) -> Dict[Tuple[int, date], Decimal]:
    """
    Tổng hợp số tiền đã thu hộ hợp lệ (UtilityPayment.status == 'VALID') theo `(provider_id, billing_month)`.
    Tách biệt hoàn toàn khỏi kỳ thu bắt buộc (`invoices`/`payments`).
    """
    stmt = (
        select(
            UtilityPayment.provider_id,
            UtilityBill.billing_month,
            UtilityPaymentAllocation.amount,
        )
        .join(UtilityPayment, UtilityPayment.id == UtilityPaymentAllocation.utility_payment_id)
        .join(UtilityBill, UtilityBill.id == UtilityPaymentAllocation.utility_bill_id)
        .where(UtilityPayment.status == "VALID")
    )
    if provider_id is not None:
        stmt = stmt.where(UtilityPayment.provider_id == provider_id)
    if billing_month is not None:
        stmt = stmt.where(UtilityBill.billing_month == billing_month)

    rows = db.execute(stmt).all()
    totals: Dict[Tuple[int, date], Decimal] = {}
    for prov_id, b_month, amt in rows:
        if prov_id is None or b_month is None:
            continue
        key = (int(prov_id), b_month)
        totals[key] = totals.get(key, Decimal("0")) + Decimal(str(amt or 0))
    return totals
