"""Unit Tests thuần (White-box CFG & BVA) cho động cơ tính phí, bậc thang tiện ích và trạng thái quá hạn."""

from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.core.rbac_middleware import AppAPIException
from app.routers.billing import _is_fee_applicable_for_period
from app.schemas.billing import InvoiceStatus
from app.services.credit_allocation import resolve_invoice_status_and_overdue
from app.services.utility_service import compute_tiered_utility_charge


class TestFeeCycleApplicabilityCFG:
    """Phủ nhánh quyết định cho _is_fee_applicable_for_period (MONTHLY / QUARTERLY / YEARLY)."""

    @pytest.mark.parametrize("month", range(1, 13))
    def test_monthly_fee_applies_every_month(self, month: int) -> None:
        assert _is_fee_applicable_for_period("MONTHLY", date(2026, month, 1)) is True

    @pytest.mark.parametrize("month,expected", [
        (1, True), (2, False), (3, False),
        (4, True), (5, False), (6, False),
        (7, True), (8, False), (9, False),
        (10, True), (11, False), (12, False),
    ])
    def test_quarterly_fee_applies_only_quarter_start_months(self, month: int, expected: bool) -> None:
        assert _is_fee_applicable_for_period("QUARTERLY", date(2026, month, 1)) is expected

    @pytest.mark.parametrize("month,expected", [(m, m == 1) for m in range(1, 13)])
    def test_yearly_fee_applies_only_in_january(self, month: int, expected: bool) -> None:
        assert _is_fee_applicable_for_period("YEARLY", date(2026, month, 1)) is expected


class TestTieredUtilityChargeCFGAndBVA:
    """White-box CFG + BVA cho hàm tính bậc thang lũy tiến compute_tiered_utility_charge (AC-38.3, D-15)."""

    CONTIGUOUS_TIERS = [
        {"tier_order": 1, "from_qty": 0, "to_qty": 50, "unit_price": 1800},
        {"tier_order": 2, "from_qty": 50, "to_qty": 100, "unit_price": 2000},
        {"tier_order": 3, "from_qty": 100, "to_qty": None, "unit_price": 2500},
    ]

    DISCRETE_TIERS = [
        {"tier_order": 1, "from_qty": 0, "to_qty": 50, "unit_price": 1800},
        {"tier_order": 2, "from_qty": 51, "to_qty": 100, "unit_price": 2000},
        {"tier_order": 3, "from_qty": 101, "to_qty": None, "unit_price": 2500},
    ]

    def test_empty_tiers_raises_tariff_not_configured(self) -> None:
        with pytest.raises(AppAPIException) as exc:
            compute_tiered_utility_charge(Decimal("10"), [])
        assert exc.value.status_code == 409
        assert exc.value.code == "TARIFF_NOT_CONFIGURED"

    def test_zero_consumption_returns_single_zero_tier_entry(self) -> None:
        breakdown, total = compute_tiered_utility_charge(Decimal("0"), self.CONTIGUOUS_TIERS)
        assert len(breakdown) == 1
        assert breakdown[0]["tier_order"] == 1
        assert breakdown[0]["quantity"] == 0.0
        assert breakdown[0]["amount"] == 0
        assert total == Decimal("0")

    def test_bva_exact_tier_boundary_50_units(self) -> None:
        breakdown, total = compute_tiered_utility_charge(Decimal("50"), self.CONTIGUOUS_TIERS)
        assert len(breakdown) == 1
        assert breakdown[0]["quantity"] == 50.0
        assert breakdown[0]["amount"] == 90000
        assert total == Decimal("90000")

    @pytest.mark.parametrize("tiers", [CONTIGUOUS_TIERS, DISCRETE_TIERS])
    def test_multi_tier_125_units_matches_contiguous_and_discrete_thresholds(self, tiers) -> None:
        # 50 * 1800 (90,000) + 50 * 2000 (100,000) + 25 * 2500 (62,500) = 252,500
        breakdown, total = compute_tiered_utility_charge(Decimal("125"), tiers)
        assert [row["tier_order"] for row in breakdown] == [1, 2, 3]
        assert [row["quantity"] for row in breakdown] == [50.0, 50.0, 25.0]
        assert [row["amount"] for row in breakdown] == [90000, 100000, 62500]
        assert total == Decimal("252500")

    def test_fractional_consumption_round_half_up_to_vnd(self) -> None:
        # 50.5 * 1801? Test 10.5 * 1005 = 10552.5 -> ROUND_HALF_UP -> 10553
        tiers = [{"tier_order": 1, "from_qty": 0, "to_qty": None, "unit_price": 1005}]
        breakdown, total = compute_tiered_utility_charge(Decimal("10.5"), tiers)
        assert breakdown[0]["amount"] == 10553
        assert total == Decimal("10553")

    def test_unordered_input_tiers_sorted_before_calculation(self) -> None:
        reversed_tiers = list(reversed(self.CONTIGUOUS_TIERS))
        breakdown, total = compute_tiered_utility_charge(Decimal("60"), reversed_tiers)
        assert [b["tier_order"] for b in breakdown] == [1, 2]
        assert total == Decimal("110000")  # 50*1800 + 10*2000


class TestInvoiceOverdueResolutionCFG:
    """White-box CFG cho resolve_invoice_status_and_overdue (UNPAID/PARTIAL/PAID vs due_date)."""

    @staticmethod
    def _mock_invoice(status_val: str, due_dt: date | None) -> SimpleNamespace:
        bp = SimpleNamespace(due_date=due_dt) if due_dt is not None else None
        return SimpleNamespace(status=status_val, billing_period=bp)

    def test_paid_invoice_never_marked_overdue_even_after_due_date(self) -> None:
        inv = self._mock_invoice("PAID", date(2026, 11, 10))
        eff_status, due_dt, days = resolve_invoice_status_and_overdue(inv, today=date(2026, 12, 1))
        assert eff_status == InvoiceStatus.PAID
        assert due_dt == date(2026, 11, 10)
        assert days == 0

    @pytest.mark.parametrize("raw_status", ["UNPAID", "PARTIAL"])
    @pytest.mark.parametrize("today,expected_status,expected_days", [
        (date(2026, 11, 19), None, 0),    # Trước hạn 1 ngày
        (date(2026, 11, 20), None, 0),    # Đúng ngày hạn nộp -> chưa quá hạn
        (date(2026, 11, 21), InvoiceStatus.OVERDUE, 1),   # Quá hạn đúng 1 ngày (BVA)
        (date(2026, 12, 5), InvoiceStatus.OVERDUE, 15),   # Quá hạn 15 ngày
    ])
    def test_due_date_boundary_transitions(self, raw_status, today, expected_status, expected_days) -> None:
        inv = self._mock_invoice(raw_status, date(2026, 11, 20))
        eff_status, due_dt, days = resolve_invoice_status_and_overdue(inv, today=today)
        want = InvoiceStatus(raw_status) if expected_status is None else expected_status
        assert eff_status == want
        assert due_dt == date(2026, 11, 20)
        assert days == expected_days

    def test_missing_billing_period_preserves_raw_status(self) -> None:
        inv = self._mock_invoice("UNPAID", None)
        eff_status, due_dt, days = resolve_invoice_status_and_overdue(inv, today=date(2026, 12, 1))
        assert eff_status == InvoiceStatus.UNPAID
        assert due_dt is None
        assert days == 0
