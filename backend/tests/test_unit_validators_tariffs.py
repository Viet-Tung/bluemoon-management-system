"""Unit tests cô lập & white-box CFG cho validators và biểu giá bậc thang (không dùng FastAPI/DB)."""

from datetime import date, timedelta
from decimal import Decimal
import pytest

from app.core.rbac_middleware import AppAPIException
from app.services.utility_service import compute_tiered_utility_charge
from app.services.validators import (
    calculate_age,
    canonical_plate,
    clean_optional_str,
    normalize_vietnamese_text,
    validate_d08_cccd,
)


class TestValidatorsUnit:
    def test_calculate_age_boundaries(self) -> None:
        ref = date(2026, 6, 15)
        assert calculate_age(date(2012, 6, 15), ref_date=ref) == 14
        assert calculate_age(date(2012, 6, 16), ref_date=ref) == 13
        assert calculate_age(date(2026, 6, 15), ref_date=ref) == 0
        # Leap-year birthday
        assert calculate_age(date(2012, 2, 29), ref_date=date(2026, 2, 28)) == 13
        assert calculate_age(date(2012, 2, 29), ref_date=date(2026, 3, 1)) == 14

    def test_clean_and_normalize_helpers(self) -> None:
        assert clean_optional_str(None) is None
        assert clean_optional_str("   \t ") is None
        assert clean_optional_str("  Hộ 101  ") == "Hộ 101"

        assert normalize_vietnamese_text("Đặng Hoàng Đại") == "dang hoang dai"
        assert normalize_vietnamese_text("   Nguyễn Thanh Hải  ") == "nguyen thanh hai"

        assert canonical_plate(None) is None
        assert canonical_plate("   ") is None
        assert canonical_plate("29a - 123.45 ") == "29A12345"

    def test_validate_d08_cccd_branches(self) -> None:
        today = date.today()
        adult_dob = today.replace(year=today.year - 20)
        minor_dob = today.replace(year=today.year - 8)

        # Future DOB -> 400
        with pytest.raises(AppAPIException) as exc:
            validate_d08_cccd(today + timedelta(days=1), "001200000001", None)
        assert exc.value.code == "VALIDATION_ERROR"

        # Invalid CCCD digits
        with pytest.raises(AppAPIException):
            validate_d08_cccd(adult_dob, "1234", None)

        # >= 14 missing CCCD even with reason -> 400
        with pytest.raises(AppAPIException):
            validate_d08_cccd(adult_dob, None, "Chưa làm")

        # >= 14 with valid 12-digit CCCD
        cccd, reason = validate_d08_cccd(adult_dob, " 001200000001 ", None)
        assert cccd == "001200000001" and reason is None

        # < 14 missing both when required -> 400
        with pytest.raises(AppAPIException):
            validate_d08_cccd(minor_dob, None, "  ", require_reason_for_minor=True)

        # < 14 with no_cccd_reason -> accepted
        cccd_m, reason_m = validate_d08_cccd(minor_dob, None, "Trẻ em dưới 14 tuổi", require_reason_for_minor=True)
        assert cccd_m is None and reason_m == "Trẻ em dưới 14 tuổi"

        # < 14 with require_reason_for_minor=False -> accepted without reason
        cccd_m2, reason_m2 = validate_d08_cccd(minor_dob, None, None, require_reason_for_minor=False)
        assert cccd_m2 is None and reason_m2 is None

        # dob=None + valid reason
        cccd_n, reason_n = validate_d08_cccd(None, None, "Đang cấp lại", require_reason_for_minor=True)
        assert cccd_n is None and reason_n == "Đang cấp lại"


class TestTieredUtilityTariffUnit:
    def test_zero_consumption_emits_non_empty_tier_breakdown(self) -> None:
        tiers = [
            {"tier_order": 1, "from_qty": 0, "to_qty": 50, "unit_price": 1800},
            {"tier_order": 2, "from_qty": 50, "to_qty": 100, "unit_price": 2000},
            {"tier_order": 3, "from_qty": 100, "to_qty": None, "unit_price": 2500},
        ]
        breakdown, total = compute_tiered_utility_charge(Decimal("0"), tiers)
        assert len(breakdown) == 1
        assert breakdown[0]["quantity"] == 0.0
        assert breakdown[0]["amount"] == 0
        assert total == Decimal("0")

    def test_contiguous_tiers_exact_calculation(self) -> None:
        tiers = [
            {"tier_order": 1, "from_qty": 0, "to_qty": 50, "unit_price": 1800},
            {"tier_order": 2, "from_qty": 50, "to_qty": 100, "unit_price": 2000},
            {"tier_order": 3, "from_qty": 100, "to_qty": None, "unit_price": 2500},
        ]
        # 120 kWh = 50*1800 (90k) + 50*2000 (100k) + 20*2500 (50k) = 240,000
        breakdown, total = compute_tiered_utility_charge(Decimal("120"), tiers)
        assert len(breakdown) == 3
        assert [b["amount"] for b in breakdown] == [90000, 100000, 50000]
        assert total == Decimal("240000")

    def test_one_based_inclusive_tiers_no_gap_dropped(self) -> None:
        # OpenAPI / EVN style [0..50, 51..100, 101..None]
        tiers = [
            {"tier_order": 1, "from_qty": 0, "to_qty": 50, "unit_price": 1800},
            {"tier_order": 2, "from_qty": 51, "to_qty": 100, "unit_price": 2000},
            {"tier_order": 3, "from_qty": 101, "to_qty": None, "unit_price": 3000},
        ]
        # 101 kWh -> must allocate 50 + 50 + 1, not skip kWh 50..51
        breakdown, total = compute_tiered_utility_charge(Decimal("101"), tiers)
        assert sum(b["quantity"] for b in breakdown) == pytest.approx(101.0)
        assert total == Decimal("90000") + Decimal("100000") + Decimal("3000")

    def test_empty_tiers_raises_tariff_not_configured(self) -> None:
        with pytest.raises(AppAPIException) as exc:
            compute_tiered_utility_charge(Decimal("10"), [])
        assert exc.value.code == "TARIFF_NOT_CONFIGURED"
