"""Property-based testing suite verifying financial and business invariants.

Uses Hypothesis to fuzz-test five core invariant families across thousands of
generated inputs:
1. Progressive tiered utility billing (`compute_tiered_utility_charge`, US-38, D-15).
2. FIFO credit deduction & effective debt conservation (`compute_item_credit_breakdowns`,
   `resolve_invoice_status_and_overdue`, US-17, US-19).
3. Billing discount bounds & period collection-rate bounds (`ExemptionCreate`,
   `compute_period_collection_stats`, US-15, US-17, US-21).
4. VND currency rounding & pagination ceiling invariants (`round_vnd`,
   `validate_positive_vnd`, `PageMeta`).
5. Vietnamese normalization idempotence, vehicle plate normalization, and D-08
   age-14 CCCD boundary invariants (`validators.py`).
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from types import SimpleNamespace
import unicodedata

from pydantic import ValidationError
import pytest

hypothesis = pytest.importorskip("hypothesis")
from hypothesis import HealthCheck, assume, given, settings, strategies as st

from app.core.rbac_middleware import AppAPIException
from app.models.billing import BillingPeriod, Invoice, InvoiceItem
from app.models.fee import FeeType
from app.models.property import Apartment, Household
from app.schemas.billing import InvoiceStatus
from app.schemas.common import PageMeta, round_vnd, validate_positive_vnd
from app.schemas.fee import ExemptionCreate
from app.services.credit_allocation import (
    compute_item_credit_breakdowns,
    resolve_invoice_status_and_overdue,
)
from app.services.revenue_report import compute_period_collection_stats
from app.services.utility_service import compute_tiered_utility_charge
from app.services.validators import (
    calculate_age,
    canonical_plate,
    normalize_cccd_or_raise,
    normalize_vietnamese_text,
    validate_d08_cccd,
)


# ---------------------------------------------------------------------
# Composite Hypothesis strategies
# ---------------------------------------------------------------------


@st.composite
def tiered_tariff_strategy(draw, *, discrete_bounds: bool = False):
    """Generates a valid 1..6-tier progressive utility tariff (contiguous or discrete)."""
    num_tiers = draw(st.integers(min_value=1, max_value=6))
    widths = [draw(st.integers(min_value=1, max_value=200)) for _ in range(num_tiers - 1)]
    prices = [draw(st.integers(min_value=0, max_value=50_000)) for _ in range(num_tiers)]

    tiers = []
    prev_upper = 0
    for idx in range(num_tiers):
        if idx == 0:
            from_qty = 0
        else:
            from_qty = prev_upper + 1 if discrete_bounds else prev_upper
        if idx == num_tiers - 1:
            to_qty = None
        else:
            to_qty = prev_upper + widths[idx]
            prev_upper = to_qty
        tiers.append(
            {
                "tier_order": idx + 1,
                "from_qty": from_qty,
                "to_qty": to_qty,
                "unit_price": prices[idx],
            }
        )
    return tiers


_DECIMAL_CONSUMPTION = st.decimals(
    min_value=Decimal("0"),
    max_value=Decimal("5000"),
    places=2,
    allow_nan=False,
    allow_infinity=False,
)


# =====================================================================
# 1. TIERED UTILITY BILLING INVARIANTS (US-38, D-15)
# =====================================================================


class TestTieredUtilityInvariants:
    """Proves conservation, monotonicity, order invariance, and bound equivalence."""

    @settings(max_examples=200, deadline=None)
    @given(
        consumption=_DECIMAL_CONSUMPTION,
        tiers=st.one_of(
            tiered_tariff_strategy(discrete_bounds=False),
            tiered_tariff_strategy(discrete_bounds=True),
        ),
    )
    def test_conservation_non_empty_and_zero_consumption(self, consumption, tiers):
        breakdown, total = compute_tiered_utility_charge(consumption, tiers)

        # DB CHECK invariant: tier_breakdown is always a non-empty JSON array
        assert len(breakdown) >= 1
        assert total >= Decimal("0")
        assert total == sum((Decimal(item["amount"]) for item in breakdown), Decimal("0"))

        qty_sum = sum(item["quantity"] for item in breakdown)
        if consumption == Decimal("0"):
            assert total == Decimal("0")
            assert len(breakdown) == 1
            assert qty_sum == pytest.approx(0.0, abs=1e-9)
        else:
            assert qty_sum == pytest.approx(float(consumption), abs=1e-6)
            assert all(item["quantity"] > 0 for item in breakdown)

    @settings(max_examples=200, deadline=None)
    @given(
        q1=_DECIMAL_CONSUMPTION,
        delta=st.decimals(
            min_value=Decimal("0"),
            max_value=Decimal("2000"),
            places=2,
            allow_nan=False,
            allow_infinity=False,
        ),
        tiers=tiered_tariff_strategy(discrete_bounds=False),
    )
    def test_monotonicity_non_decreasing_with_consumption(self, q1, delta, tiers):
        q2 = q1 + delta
        _, total1 = compute_tiered_utility_charge(q1, tiers)
        _, total2 = compute_tiered_utility_charge(q2, tiers)
        assert total1 <= total2

    @settings(max_examples=150, deadline=None)
    @given(
        consumption=_DECIMAL_CONSUMPTION,
        tiers=tiered_tariff_strategy(discrete_bounds=False),
        data=st.data(),
    )
    def test_permutation_invariance_of_tier_input_order(self, consumption, tiers, data):
        shuffled = data.draw(st.permutations(tiers))
        b_orig, t_orig = compute_tiered_utility_charge(consumption, tiers)
        b_shuf, t_shuf = compute_tiered_utility_charge(consumption, list(shuffled))
        assert t_orig == t_shuf
        assert b_orig == b_shuf

    @settings(max_examples=150, deadline=None)
    @given(
        consumption=_DECIMAL_CONSUMPTION,
        widths=st.lists(st.integers(min_value=1, max_value=200), min_size=1, max_size=5),
        data=st.data(),
    )
    def test_contiguous_and_discrete_tier_bounds_produce_identical_charge(self, consumption, widths, data):
        prices = [data.draw(st.integers(min_value=0, max_value=30_000)) for _ in range(len(widths) + 1)]
        contiguous, discrete = [], []
        prev = 0
        for idx in range(len(widths) + 1):
            to_q = None if idx == len(widths) else prev + widths[idx]
            contiguous.append(
                {"tier_order": idx + 1, "from_qty": 0 if idx == 0 else prev, "to_qty": to_q, "unit_price": prices[idx]}
            )
            discrete.append(
                {
                    "tier_order": idx + 1,
                    "from_qty": 0 if idx == 0 else prev + 1,
                    "to_qty": to_q,
                    "unit_price": prices[idx],
                }
            )
            if to_q is not None:
                prev = to_q

        _, t_cont = compute_tiered_utility_charge(consumption, contiguous)
        _, t_disc = compute_tiered_utility_charge(consumption, discrete)
        assert t_cont == t_disc


# =====================================================================
# 2. FIFO CREDIT ALLOCATION & OVERDUE STATUS INVARIANTS (US-17, US-19)
# =====================================================================


class TestFifoCreditAndOverdueInvariants:
    """Proves debt conservation, non-negative bounds, and FIFO ordering on real DB queries."""

    @settings(
        max_examples=50,
        deadline=None,
        suppress_health_check=[HealthCheck.function_scoped_fixture],
    )
    @given(
        period_specs=st.lists(
            st.tuples(
                st.lists(
                    st.tuples(
                        st.integers(min_value=0, max_value=2_000_000),  # net_amount
                        st.integers(min_value=0, max_value=2_000_000),  # raw_cash (clamped <= net)
                    ),
                    min_size=1,
                    max_size=3,
                ),
                st.integers(min_value=0, max_value=3_000_000),  # invoice credit_applied
            ),
            min_size=1,
            max_size=4,
        )
    )
    def test_fifo_credit_breakdown_conservation_and_ordering(self, db_session, period_specs):
        with db_session.begin_nested() as sp:
            apt = Apartment(
                code="PROP-A01",
                address="Tầng 1, Chung cư BlueMoon",
                floor=1,
                area_m2=Decimal("70.00"),
                status="ACTIVE",
            )
            hh = Household(household_code="H-PROP01", status="ACTIVE", contact_phone="0900111222")
            fee_types = [
                FeeType(
                    code=f"PROP_MGMT_{k}",
                    name=f"Phí quản lý Property {k}",
                    fee_group="MANAGEMENT",
                    calc_method="PER_HOUSEHOLD",
                    unit_label="tháng",
                    is_mandatory=True,
                    is_pass_through=False,
                    status="ACTIVE",
                )
                for k in range(3)
            ]
            db_session.add_all([apt, hh, *fee_types])
            db_session.flush()

            ordered_item_ids: list[int] = []
            total_invoice_credit = Decimal("0")
            item_expected_net: dict[int, Decimal] = {}
            item_expected_cash: dict[int, Decimal] = {}
            cumulative_unpaid = Decimal("0")

            for p_idx, (items_spec, inv_credit_int) in enumerate(period_specs):
                month_start = date(2026, p_idx + 1, 1)
                bp = BillingPeriod(
                    period_month=month_start,
                    name=f"Kỳ {p_idx + 1:02d}/2026",
                    cycle="MONTHLY",
                    due_date=date(2026, p_idx + 1, 15),
                    status="OPEN",
                    created_by=2,
                )
                db_session.add(bp)
                db_session.flush()

                inv_fee = sum((Decimal(n) for n, _ in items_spec), Decimal("0"))
                inv_cash = sum((Decimal(min(n, c)) for n, c in items_spec), Decimal("0"))
                prev_debt = cumulative_unpaid
                # Satisfy DB CHECK chk_invoices_credit_le_net_due: credit_applied <= fee - discount + previous_debt
                inv_credit = min(Decimal(inv_credit_int), inv_fee + prev_debt)
                total_invoice_credit += inv_credit
                inv = Invoice(
                    billing_period_id=bp.id,
                    household_id=hh.id,
                    apartment_id=apt.id,
                    apartment_area=Decimal("70.00"),
                    fee_amount=inv_fee,
                    discount_amount=Decimal("0"),
                    previous_debt=prev_debt,
                    credit_applied=inv_credit,
                    total_due=max(Decimal("0"), inv_fee + prev_debt - inv_credit),
                    paid_amount=Decimal("0"),
                    status="UNPAID",
                )
                cumulative_unpaid = max(Decimal("0"), prev_debt + (inv_fee - inv_cash) - inv_credit)
                db_session.add(inv)
                db_session.flush()

                for i_idx, (net_int, raw_cash_int) in enumerate(items_spec):
                    net_dec = Decimal(net_int)
                    cash_dec = Decimal(min(net_int, raw_cash_int))
                    item = InvoiceItem(
                        invoice_id=inv.id,
                        fee_type_id=fee_types[i_idx].id,
                        description="Khoản thu kiểm thử bất biến",
                        quantity=Decimal("1"),
                        unit_price=net_dec,
                        gross_amount=net_dec,
                        discount_amount=Decimal("0"),
                        net_amount=net_dec,
                        credit_applied=Decimal("0"),
                        paid_amount=cash_dec,
                    )
                    db_session.add(item)
                    db_session.flush()
                    ordered_item_ids.append(item.id)
                    item_expected_net[item.id] = net_dec
                    item_expected_cash[item.id] = cash_dec

            breakdowns = compute_item_credit_breakdowns(db_session, [hh.id])
            assert set(breakdowns.keys()) == set(ordered_item_ids)

            total_credit_covered = Decimal("0")
            for iid in ordered_item_ids:
                bd = breakdowns[iid]
                net = item_expected_net[iid]
                cash = item_expected_cash[iid]

                # Per-item accounting conservation invariants
                assert bd.net_amount == net
                assert bd.cash_paid_amount == cash
                assert Decimal("0") <= bd.credit_covered_amount <= (net - cash)
                assert bd.effective_paid_amount == cash + bd.credit_covered_amount
                assert bd.effective_outstanding == net - bd.effective_paid_amount
                assert bd.effective_outstanding >= Decimal("0")
                assert bd.effective_paid_amount + bd.effective_outstanding == net
                total_credit_covered += bd.credit_covered_amount

            # Global credit conservation: never allocates more credit than total invoice credits
            assert total_credit_covered <= total_invoice_credit

            # FIFO ordering invariant: if a later item received credit from a later/current
            # invoice, no earlier item can still have positive outstanding balance.
            seen_uncovered_earlier = False
            for iid in ordered_item_ids:
                bd = breakdowns[iid]
                if seen_uncovered_earlier:
                    assert bd.credit_covered_amount == Decimal("0")
                if bd.effective_outstanding > Decimal("0"):
                    seen_uncovered_earlier = True

            sp.rollback()

    @settings(max_examples=200, deadline=None)
    @given(
        raw_status=st.sampled_from(["UNPAID", "PARTIAL", "PAID"]),
        due_date=st.dates(min_value=date(2020, 1, 1), max_value=date(2030, 12, 31)),
        day_offset=st.integers(min_value=-365, max_value=365),
    )
    def test_resolve_invoice_status_and_overdue_invariants(self, raw_status, due_date, day_offset):
        today = due_date + timedelta(days=day_offset)
        fake_inv = SimpleNamespace(status=raw_status, billing_period=SimpleNamespace(due_date=due_date))
        st_out, dt_out, overdue_days = resolve_invoice_status_and_overdue(fake_inv, today=today)

        assert dt_out == due_date
        assert overdue_days >= 0
        if raw_status == "PAID":
            assert st_out == InvoiceStatus.PAID
            assert overdue_days == 0
        elif day_offset > 0:
            assert st_out == InvoiceStatus.OVERDUE
            assert overdue_days == day_offset
        else:
            assert st_out == InvoiceStatus(raw_status)
            assert overdue_days == 0


# =====================================================================
# 3. BILLING DISCOUNT & PERIOD COLLECTION-RATE INVARIANTS (US-15, US-17, US-21)
# =====================================================================


class TestBillingAndCollectionRateInvariants:
    """Proves US-15 discount bounds and US-17/21 collection-rate invariants."""

    @settings(max_examples=200, deadline=None)
    @given(
        gross=st.integers(min_value=0, max_value=50_000_000),
        discount_type=st.sampled_from(["PERCENT", "AMOUNT"]),
        pct_val=st.decimals(min_value=Decimal("0.01"), max_value=Decimal("100.00"), places=2),
        amt_val=st.integers(min_value=1, max_value=60_000_000),
    )
    def test_fee_exemption_schema_and_discount_bounds(self, gross, discount_type, pct_val, amt_val):
        val = pct_val if discount_type == "PERCENT" else Decimal(amt_val)
        payload = ExemptionCreate(
            household_id=1,
            fee_type_id=1,
            discount_type=discount_type,
            discount_value=val,
            decision_no="QD-PROP-01",
            valid_from=date(2026, 1, 1),
            reason="Miễn giảm kiểm thử bất biến",
        )
        gross_dec = Decimal(gross)
        if payload.discount_type.value == "PERCENT":
            raw_disc = (gross_dec * Decimal(str(payload.discount_value)) / Decimal("100")).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP
            )
        else:
            raw_disc = Decimal(str(payload.discount_value)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)

        discount = min(gross_dec, raw_disc)
        net = gross_dec - discount
        assert Decimal("0") <= discount <= gross_dec
        assert Decimal("0") <= net <= gross_dec
        assert discount + net == gross_dec

    @settings(
        max_examples=40,
        deadline=None,
        suppress_health_check=[HealthCheck.function_scoped_fixture],
    )
    @given(
        households_spec=st.lists(
            st.tuples(
                st.integers(min_value=0, max_value=5_000_000),  # net_amount
                st.integers(min_value=0, max_value=5_000_000),  # cash_paid (clamped <= net)
                st.integers(min_value=0, max_value=5_000_000),  # credit_applied
            ),
            min_size=0,
            max_size=5,
        )
    )
    def test_period_collection_stats_bounds_and_household_partition(self, db_session, households_spec):
        with db_session.begin_nested() as sp:
            ft = FeeType(
                code="PROP_STAT",
                name="Phí QL Stat",
                fee_group="MANAGEMENT",
                calc_method="PER_HOUSEHOLD",
                unit_label="tháng",
                is_mandatory=True,
                is_pass_through=False,
                status="ACTIVE",
            )
            bp = BillingPeriod(
                period_month=date(2026, 8, 1),
                name="Kỳ 08/2026 Prop",
                cycle="MONTHLY",
                due_date=date(2026, 8, 15),
                status="OPEN",
                created_by=2,
            )
            db_session.add_all([ft, bp])
            db_session.flush()

            for idx, (net_int, cash_raw, cred_int) in enumerate(households_spec):
                apt = Apartment(
                    code=f"PST-{idx:02d}",
                    address="Chung cư BlueMoon",
                    floor=1,
                    area_m2=Decimal("60.00"),
                    status="ACTIVE",
                )
                hh = Household(household_code=f"H-PST{idx:02d}", status="ACTIVE", contact_phone=f"09010000{idx:02d}")
                db_session.add_all([apt, hh])
                db_session.flush()

                net_dec = Decimal(net_int)
                cash_dec = Decimal(min(net_int, cash_raw))
                cred_dec = Decimal(min(net_int, cred_int))
                inv = Invoice(
                    billing_period_id=bp.id,
                    household_id=hh.id,
                    apartment_id=apt.id,
                    apartment_area=Decimal("60.00"),
                    fee_amount=net_dec,
                    discount_amount=Decimal("0"),
                    previous_debt=Decimal("0"),
                    credit_applied=cred_dec,
                    total_due=max(Decimal("0"), net_dec - cred_dec),
                    paid_amount=cash_dec,
                    status="UNPAID",
                )
                db_session.add(inv)
                db_session.flush()
                db_session.add(
                    InvoiceItem(
                        invoice_id=inv.id,
                        fee_type_id=ft.id,
                        description="QL",
                        quantity=Decimal("1"),
                        unit_price=net_dec,
                        gross_amount=net_dec,
                        discount_amount=Decimal("0"),
                        net_amount=net_dec,
                        credit_applied=Decimal("0"),
                        paid_amount=cash_dec,
                    )
                )
            db_session.flush()

            stats = compute_period_collection_stats(db_session, bp)
            assert 0.0 <= stats.collection_rate_pct <= 100.0
            assert stats.receivable >= 0
            assert stats.collected >= 0
            assert stats.total_debt >= 0
            assert (
                stats.paid_households_count + stats.partial_households_count + stats.unpaid_households_count
                == len(households_spec)
            )
            if len(households_spec) == 0:
                assert stats.collection_rate_pct == 0.0
                assert stats.total_debt == 0
            elif stats.total_debt == 0:
                assert stats.paid_households_count == len(households_spec)
                assert stats.collection_rate_pct == 100.0

            sp.rollback()


# =====================================================================
# 4. VND CURRENCY ROUNDING & PAGINATION INVARIANTS (schemas/common.py)
# =====================================================================


class TestVndRoundingAndPaginationInvariants:
    """Proves ROUND_HALF_UP accuracy, symmetry, validation guards, and PageMeta ceiling."""

    @settings(max_examples=250, deadline=None)
    @given(
        x=st.decimals(
            min_value=Decimal("-1000000000"),
            max_value=Decimal("1000000000"),
            places=4,
            allow_nan=False,
            allow_infinity=False,
        )
    )
    def test_round_vnd_accuracy_odd_symmetry_and_idempotence(self, x):
        r = round_vnd(x)
        assert isinstance(r, int)
        # Distance to original value is at most 0.5
        assert abs(Decimal(r) - x) <= Decimal("0.5")
        # ROUND_HALF_UP is odd-symmetric around 0: round_vnd(-x) == -round_vnd(x)
        assert round_vnd(-x) == -r
        # Idempotence on integer outputs
        assert round_vnd(r) == r

    @settings(max_examples=200, deadline=None)
    @given(
        a=st.decimals(min_value=Decimal("0"), max_value=Decimal("10000000"), places=3, allow_nan=False, allow_infinity=False),
        b=st.decimals(min_value=Decimal("0"), max_value=Decimal("10000000"), places=3, allow_nan=False, allow_infinity=False),
    )
    def test_round_vnd_monotonicity(self, a, b):
        lo, hi = (a, b) if a <= b else (b, a)
        assert round_vnd(lo) <= round_vnd(hi)

    @settings(max_examples=200, deadline=None)
    @given(
        pos=st.integers(min_value=1, max_value=10**12),
        non_pos=st.integers(min_value=-10**9, max_value=0),
        pad_left=st.text(alphabet=" \t", max_size=3),
        pad_right=st.text(alphabet=" \t", max_size=3),
    )
    def test_validate_positive_vnd_accepts_positive_and_rejects_non_positive(self, pos, non_pos, pad_left, pad_right):
        assert validate_positive_vnd(pos, "Số tiền") == pos
        assert validate_positive_vnd(f"{pad_left}{pos}{pad_right}", "Số tiền") == pos
        with pytest.raises(ValueError):
            validate_positive_vnd(non_pos, "Số tiền")

    @settings(max_examples=250, deadline=None)
    @given(
        total=st.integers(min_value=0, max_value=1_000_000),
        page_size=st.integers(min_value=1, max_value=100),
    )
    def test_page_meta_total_pages_exact_ceiling_invariant(self, total, page_size):
        meta = PageMeta(page=1, page_size=page_size, total=total)
        assert meta.total_pages is not None
        if total == 0:
            assert meta.total_pages == 0
        else:
            assert (meta.total_pages - 1) * page_size < total <= meta.total_pages * page_size


# =====================================================================
# 5. VIETNAMESE NORMALIZATION, PLATES & D-08 AGE-14 CCCD INVARIANTS
# =====================================================================


class TestValidatorsAndD08Invariants:
    """Proves idempotence of normalizers and exact age-14 D-08 boundary enforcement."""

    _VIETNAMESE_TEXT = st.text(
        alphabet=(
            "aàáảãạăằắẳẵặâầấẩẫậbcdđeèéẻẽẹêềếểễệghiìíỉĩịklmnoòóỏõọôồốổỗộơờớởỡợpqrstuùúủũụưừứửữựvxyỳýỷỹỵ"
            "AÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬBCDĐEÈÉẺẼẸÊỀẾỂỄỆGHIÌÍỈĨỊKLMNOÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢPQRSTUÙÚỦŨỤƯỪỨỬỮỰVXYỲÝỶỸỴ"
            "0123456789 -_/.,"
        ),
        max_size=80,
    )

    @settings(max_examples=250, deadline=None)
    @given(text=_VIETNAMESE_TEXT)
    def test_normalize_vietnamese_text_idempotence_and_diacritic_removal(self, text):
        norm = normalize_vietnamese_text(text)
        # Idempotence
        assert normalize_vietnamese_text(norm) == norm
        # Lowercase, trimmed, no 'đ'/'Đ', no combining diacritical marks
        assert norm == norm.lower()
        assert norm == norm.strip()
        assert "đ" not in norm and "Đ" not in norm
        assert all(unicodedata.category(ch) != "Mn" for ch in norm)
        # Case invariance across Vietnamese uppercase/lowercase
        assert normalize_vietnamese_text(text.upper()) == normalize_vietnamese_text(text.lower())

    @settings(max_examples=200, deadline=None)
    @given(
        raw_plate=st.text(
            alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 -. \t",
            min_size=1,
            max_size=25,
        )
    )
    def test_canonical_plate_idempotence_and_format(self, raw_plate):
        norm = canonical_plate(raw_plate)
        assert canonical_plate(norm) == norm
        if norm is not None:
            assert norm == norm.upper()
            assert " " not in norm and "-" not in norm and "." not in norm and "\t" not in norm

    @settings(max_examples=200, deadline=None)
    @given(
        ref=st.dates(min_value=date(2000, 1, 1), max_value=date(2040, 12, 31)),
        days_old_1=st.integers(min_value=0, max_value=365 * 100),
        days_old_2=st.integers(min_value=0, max_value=365 * 100),
    )
    def test_calculate_age_non_negative_and_antitone_in_dob(self, ref, days_old_1, days_old_2):
        dob1 = ref - timedelta(days=days_old_1)
        dob2 = ref - timedelta(days=days_old_2)
        age1 = calculate_age(dob1, ref_date=ref)
        age2 = calculate_age(dob2, ref_date=ref)
        assert age1 >= 0 and age2 >= 0
        if dob1 <= dob2:
            assert age1 >= age2
        else:
            assert age1 <= age2

    @settings(max_examples=200, deadline=None)
    @given(
        days_before_today=st.integers(min_value=0, max_value=365 * 90),
        cccd_digits=st.from_regex(r"[0-9]{9,12}", fullmatch=True),
        reason=st.text(alphabet="abcdeABCDE ", min_size=1, max_size=30).filter(lambda s: bool(s.strip())),
    )
    def test_validate_d08_cccd_exact_age_14_boundary(self, days_before_today, cccd_digits, reason):
        today = date.today()
        dob = today - timedelta(days=days_before_today)
        age = calculate_age(dob, ref_date=today)

        # With valid 9..12-digit CCCD, always accepted regardless of age
        c_out, r_out = validate_d08_cccd(dob, cccd_digits, None)
        assert c_out == cccd_digits
        assert r_out is None

        if age >= 14:
            # Missing CCCD for age >= 14 MUST always raise 400 even with a reason
            with pytest.raises(AppAPIException) as exc:
                validate_d08_cccd(dob, None, reason)
            assert exc.value.status_code == 400
        else:
            # Under 14: accepted when reason is provided, rejected when both are absent
            c_minor, r_minor = validate_d08_cccd(dob, None, reason)
            assert c_minor is None
            assert r_minor == reason.strip()
            with pytest.raises(AppAPIException) as exc_minor:
                validate_d08_cccd(dob, None, "   ")
            assert exc_minor.value.status_code == 400

    @settings(max_examples=200, deadline=None)
    @given(
        bad_cccd=st.one_of(
            st.from_regex(r"[0-9]{1,8}", fullmatch=True),
            st.from_regex(r"[0-9]{13,18}", fullmatch=True),
            st.from_regex(r"[0-9]{5}[A-Za-z][0-9]{4}", fullmatch=True),
        )
    )
    def test_normalize_cccd_rejects_invalid_length_or_non_digit(self, bad_cccd):
        with pytest.raises(AppAPIException) as exc:
            normalize_cccd_or_raise(bad_cccd)
        assert exc.value.status_code == 400
