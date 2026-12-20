"""Unit tests cô lập & white-box CFG cho dịch vụ credit_allocation và debt_report."""

from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace

from app.models.billing import BillingPeriod, Invoice, InvoiceItem
from app.models.fee import FeeType
from app.models.property import Apartment, ApartmentOccupancy, Household, Resident
from app.schemas.billing import InvoiceStatus
from app.schemas.report import DebtStatus
from app.services.credit_allocation import compute_item_credit_breakdowns, resolve_invoice_status_and_overdue
from app.services.debt_report import build_debt_report


def _seed_household_with_fees(db_session):
    apt = Apartment(code="UNIT_A1", address="101 BlueMoon", floor=1, area_m2=Decimal("70.00"), status="ACTIVE")
    hh = Household(household_code="HH_UNIT_01", contact_phone="0900001111", status="ACTIVE")
    db_session.add_all([apt, hh])
    db_session.flush()
    db_session.add(ApartmentOccupancy(apartment_id=apt.id, household_id=hh.id, start_date=date(2025, 1, 1)))
    db_session.add(
        Resident(
            household_id=hh.id,
            full_name="Chủ Hộ Unit",
            date_of_birth=date(1990, 1, 1),
            gender="NAM",
            cccd="090900000001",
            relationship_to_head="CHỦ HỘ",
            is_head=True,
            residence_status="THUONG_TRU",
            is_deleted=False,
        )
    )
    ft_mgmt = FeeType(
        code="UNIT_MGMT",
        name="Phí QL Unit",
        fee_group="MANAGEMENT",
        calc_method="PER_HOUSEHOLD",
        unit_label="hộ",
        is_mandatory=True,
        is_pass_through=False,
        status="ACTIVE",
    )
    ft_park = FeeType(
        code="UNIT_PARK",
        name="Phí Gửi Xe Unit",
        fee_group="PARKING",
        calc_method="PER_HOUSEHOLD",
        unit_label="xe",
        is_mandatory=True,
        is_pass_through=False,
        status="ACTIVE",
    )
    db_session.add_all([ft_mgmt, ft_park])
    db_session.flush()
    return hh, ft_mgmt, ft_park


class TestCreditAllocationAndDebtUnit:
    def test_empty_households_returns_empty_dict(self, db_session) -> None:
        assert compute_item_credit_breakdowns(db_session, []) == {}

    def test_persisted_item_credit_not_double_counted_and_fifo_remainder_applied(self, db_session) -> None:
        hh, ft_mgmt, ft_park = _seed_household_with_fees(db_session)
        today = date.today()
        bp_old = BillingPeriod(
            period_month=date(2026, 1, 1),
            name="Kỳ 01/2026",
            cycle="MONTHLY",
            due_date=today - timedelta(days=20),
            status="CLOSED",
        )
        bp_new = BillingPeriod(
            period_month=date(2026, 2, 1),
            name="Kỳ 02/2026",
            cycle="MONTHLY",
            due_date=today + timedelta(days=10),
            status="OPEN",
        )
        db_session.add_all([bp_old, bp_new])
        db_session.flush()

        # Kỳ cũ nợ 300k; Kỳ mới phí 500k + prev_debt 300k, credit_applied=450k (150k ghi vào item kỳ mới, 300k bù nợ cũ)
        inv_old = Invoice(
            billing_period_id=bp_old.id,
            household_id=hh.id,
            apartment_area=Decimal("70"),
            fee_amount=Decimal("300000"),
            discount_amount=Decimal("0"),
            previous_debt=Decimal("0"),
            credit_applied=Decimal("0"),
            total_due=Decimal("300000"),
            paid_amount=Decimal("0"),
            status="UNPAID",
        )
        inv_new = Invoice(
            billing_period_id=bp_new.id,
            household_id=hh.id,
            apartment_area=Decimal("70"),
            fee_amount=Decimal("500000"),
            discount_amount=Decimal("0"),
            previous_debt=Decimal("300000"),
            credit_applied=Decimal("450000"),
            total_due=Decimal("350000"),
            paid_amount=Decimal("100000"),
            status="PARTIAL",
        )
        db_session.add_all([inv_old, inv_new])
        db_session.flush()

        item_old = InvoiceItem(
            invoice_id=inv_old.id,
            fee_type_id=ft_mgmt.id,
            quantity=Decimal("1"),
            unit_price=Decimal("300000"),
            gross_amount=Decimal("300000"),
            discount_amount=Decimal("0"),
            net_amount=Decimal("300000"),
            credit_applied=Decimal("0"),
            paid_amount=Decimal("0"),
        )
        item_new_mgmt = InvoiceItem(
            invoice_id=inv_new.id,
            fee_type_id=ft_mgmt.id,
            quantity=Decimal("1"),
            unit_price=Decimal("400000"),
            gross_amount=Decimal("400000"),
            discount_amount=Decimal("0"),
            net_amount=Decimal("400000"),
            credit_applied=Decimal("150000"),
            paid_amount=Decimal("100000"),
        )
        item_new_park = InvoiceItem(
            invoice_id=inv_new.id,
            fee_type_id=ft_park.id,
            quantity=Decimal("1"),
            unit_price=Decimal("100000"),
            gross_amount=Decimal("100000"),
            discount_amount=Decimal("0"),
            net_amount=Decimal("100000"),
            credit_applied=Decimal("0"),
            paid_amount=Decimal("0"),
        )
        db_session.add_all([item_old, item_new_mgmt, item_new_park])
        db_session.commit()

        bd = compute_item_credit_breakdowns(db_session, [hh.id])
        # Phần dư 300k (450k - 150k persisted) bù sạch item_old theo FIFO; item_new_mgmt không bị trừ lặp 450k
        assert bd[item_old.id].effective_outstanding == Decimal("0")
        assert bd[item_new_mgmt.id].credit_covered_amount == Decimal("150000")
        assert bd[item_new_mgmt.id].effective_outstanding == Decimal("150000")
        assert bd[item_new_park.id].effective_outstanding == Decimal("100000")

        # build_debt_report lọc kỳ mới còn 250k (150k + 100k), status PARTIAL, không overdue
        rpt, _ = build_debt_report(db_session, billing_period_id=bp_new.id)
        assert rpt.total_debt == 250000
        assert len(rpt.rows) == 1
        row = rpt.rows[0]
        assert row.paid_amount == 250000  # 100k cash + 150k credit_covered
        assert row.status == DebtStatus.PARTIAL
        assert row.is_overdue is False

        # Lọc theo fee_type_id riêng item_park -> 100k, status UNPAID
        rpt_park, _ = build_debt_report(db_session, billing_period_id=bp_new.id, fee_type_id=ft_park.id)
        assert rpt_park.total_debt == 100000
        assert rpt_park.rows[0].status == DebtStatus.UNPAID

    def test_resolve_invoice_status_and_overdue_branches(self) -> None:
        today = date(2026, 5, 20)
        past_bp = SimpleNamespace(due_date=date(2026, 5, 10))
        future_bp = SimpleNamespace(due_date=date(2026, 5, 25))

        assert resolve_invoice_status_and_overdue(
            SimpleNamespace(status="PAID", billing_period=past_bp), today=today
        ) == (InvoiceStatus.PAID, date(2026, 5, 10), 0)

        assert resolve_invoice_status_and_overdue(
            SimpleNamespace(status="UNPAID", billing_period=past_bp), today=today
        ) == (InvoiceStatus.OVERDUE, date(2026, 5, 10), 10)

        assert resolve_invoice_status_and_overdue(
            SimpleNamespace(status="PARTIAL", billing_period=future_bp), today=today
        ) == (InvoiceStatus.PARTIAL, date(2026, 5, 25), 0)
