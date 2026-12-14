"""
Test Suite for Sprint 3 (US-18, US-19, US-22):
Quầy thu ngân — Tra cứu công nợ nhanh, Ghi nhận thu tiền & gạch nợ ACID,
Số dư có (credit ledger), Idempotency-Key và Hủy biên lai hoàn nợ.

Specification & Standards:
- docs/openapi.yaml:
  - GET  /cashier/search           (cashierSearch, US-18: TREASURER, ACCOUNTANT)
  - GET  /households/{id}/credit   (getHouseholdCredit, US-19: ADMIN, ACCOUNTANT, TREASURER)
  - GET  /payments                 (listPayments, US-19: ADMIN, ACCOUNTANT, TREASURER)
  - POST /payments                 (createPayment, US-19: TREASURER, ACCOUNTANT)
  - GET  /payments/{id}            (getPayment, US-19: ADMIN, ACCOUNTANT, TREASURER)
  - POST /payments/{id}/cancel     (cancelPayment, US-22: ADMIN, ACCOUNTANT)
- database/01_schema.sql (document_counters, payments, payment_allocations, household_credit_ledger)
- docs/PRODUCT_BACKLOG.md (US-18, US-19, US-22)
"""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import re
import time
import uuid
import pytest
from sqlalchemy import delete, event, select

from app.core.security import create_access_token, get_password_hash
from app.models.billing import BillingPeriod, HouseholdCreditLedger, Invoice, InvoiceItem
from app.models.fee import FeeRate, FeeType, ProviderSettlement, ServiceProvider
from app.models.payment import Payment, PaymentAllocation
from app.models.property import Apartment, ApartmentOccupancy, Household, Resident
from app.models.user import AuditLog, Role, User


_RECEIPT_NO_RE = re.compile(r"^BL\d{8}$")


def _with_idem(headers: dict, key: str | None = None) -> dict:
    return {**headers, "Idempotency-Key": key or f"csh-{uuid.uuid4().hex[:12]}"}


# ==============================================================================
# Auth Helpers & Fixtures
# ==============================================================================

def make_headers(
    role: str,
    sub: str,
    username: str,
    must_change_password: bool = False,
):
    token = create_access_token({
        "sub": str(sub),
        "username": username,
        "role": role,
        "must_change_password": must_change_password,
    })
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def admin_headers():
    return make_headers(role="ADMIN", sub="1", username="admin_test")


@pytest.fixture
def accountant_headers():
    return make_headers(role="ACCOUNTANT", sub="2", username="accountant_test")


@pytest.fixture
def resident_headers():
    return make_headers(role="RESIDENT", sub="3", username="resident_101")


@pytest.fixture
def treasurer_user(db_session):
    role = db_session.scalar(select(Role).where(Role.code == "TREASURER"))
    if not role:
        role = Role(id=3, code="TREASURER", name="Thủ quỹ")
        db_session.add(role)
        db_session.commit()

    user = db_session.scalar(select(User).where(User.username == "treasurer_cashier_test"))
    if not user:
        user = User(
            username="treasurer_cashier_test",
            password_hash=get_password_hash("TreasurerPass123!"),
            full_name="Thủ Quỹ Quầy Thu",
            email="treasurer_cashier@bluemoon.local",
            role_id=role.id,
            is_active=True,
            must_change_password=False,
        )
        db_session.add(user)
        db_session.commit()
    return user


@pytest.fixture
def treasurer_headers(treasurer_user):
    return make_headers(role="TREASURER", sub=str(treasurer_user.id), username=treasurer_user.username)


@pytest.fixture
def must_change_headers(db_session):
    user = db_session.scalar(select(User).where(User.username == "must_change_cashier_test"))
    if not user:
        user = User(
            username="must_change_cashier_test",
            password_hash=get_password_hash("ChangePass123!"),
            full_name="Đổi Mật Khẩu Cashier",
            email="must_change_cashier@bluemoon.local",
            role_id=3,
            is_active=True,
            must_change_password=True,
        )
        db_session.add(user)
        db_session.commit()
    return make_headers(
        role="TREASURER",
        sub=str(user.id),
        username=user.username,
        must_change_password=True,
    )


# ==============================================================================
# Isolated Data Fixture with Strict FK-Ordered Cleanup
# ==============================================================================

@pytest.fixture
def cashier_env(db_session):
    """Seed isolated apartments, households, residents, billing periods, invoices, items, and pass-through provider."""
    prov_elec = ServiceProvider(
        name="EVN Cashier Test",
        service_type="ELECTRIC",
        contact="19001288",
        is_active=True,
    )
    db_session.add(prov_elec)
    db_session.flush()

    ft_mgmt = FeeType(
        code="PQL_CSH_T",
        name="Phí quản lý (Cashier Test)",
        fee_group="MANDATORY",
        calc_method="PER_M2",
        unit_label="m2",
        cycle="MONTHLY",
        is_pass_through=False,
        status="ACTIVE",
    )
    ft_park = FeeType(
        code="PGX_CSH_T",
        name="Phí gửi xe (Cashier Test)",
        fee_group="MANDATORY",
        calc_method="PER_VEHICLE",
        vehicle_type="MOTORBIKE",
        unit_label="xe",
        cycle="MONTHLY",
        is_pass_through=False,
        status="ACTIVE",
    )
    ft_elec = FeeType(
        code="DIEN_CSH_T",
        name="Tiền điện thu hộ (Cashier Test)",
        fee_group="MANDATORY",
        calc_method="UTILITY_METER",
        unit_label="kWh",
        cycle="MONTHLY",
        is_pass_through=True,
        provider_id=prov_elec.id,
        status="ACTIVE",
    )
    db_session.add_all([ft_mgmt, ft_park, ft_elec])
    db_session.flush()

    rate_mgmt = FeeRate(
        fee_type_id=ft_mgmt.id,
        unit_price=Decimal("4000"),
        effective_from=date(2030, 1, 1),
        created_by=1,
    )
    db_session.add(rate_mgmt)
    db_session.flush()

    # Create periods out of chronological order to ensure FIFO sorting uses period_month ASC
    bp_mar = BillingPeriod(
        name="Kỳ 03/2031 (Cashier)",
        period_month=date(2031, 3, 1),
        due_date=date(2031, 3, 25),
        status="OPEN",
        created_by=2,
    )
    bp_jan = BillingPeriod(
        name="Kỳ 01/2031 (Cashier)",
        period_month=date(2031, 1, 1),
        due_date=date(2031, 1, 25),
        status="OPEN",
        created_by=2,
    )
    bp_feb = BillingPeriod(
        name="Kỳ 02/2031 (Cashier)",
        period_month=date(2031, 2, 1),
        due_date=date(2031, 2, 25),
        status="OPEN",
        created_by=2,
    )
    bp_apr = BillingPeriod(
        name="Kỳ 04/2031 (Cashier Draft)",
        period_month=date(2031, 4, 1),
        due_date=date(2031, 4, 25),
        status="DRAFT",
        created_by=2,
    )
    db_session.add_all([bp_mar, bp_jan, bp_feb, bp_apr])
    db_session.flush()

    # Household 1 (CSH-A101): multi-period unpaid + paid invoice
    apt1 = Apartment(code="CSH-A101", floor=1, area_m2=Decimal("75.00"), status="ACTIVE")
    apt2 = Apartment(code="CSH-A102", floor=1, area_m2=Decimal("80.00"), status="ACTIVE")
    hh1 = Household(household_code="HH-CSH-A101", status="ACTIVE", contact_phone="0901000101")
    hh2 = Household(household_code="HH-CSH-A102", status="ACTIVE", contact_phone="0901000102")
    db_session.add_all([apt1, apt2, hh1, hh2])
    db_session.flush()

    occ1 = ApartmentOccupancy(apartment_id=apt1.id, household_id=hh1.id, start_date=date(2030, 1, 1))
    occ2 = ApartmentOccupancy(apartment_id=apt2.id, household_id=hh2.id, start_date=date(2030, 1, 1))
    res1_head = Resident(
        household_id=hh1.id,
        full_name="Nguyễn Quang Hùng Cashier",
        date_of_birth=date(1985, 5, 10),
        gender="NAM",
        is_head=True,
        phone="0912345101",
        residence_status="THUONG_TRU",
        is_deleted=False,
    )
    res1_member = Resident(
        household_id=hh1.id,
        full_name="Trần Thành Viên Phụ Cashier",
        date_of_birth=date(1990, 8, 20),
        gender="NU",
        is_head=False,
        residence_status="THUONG_TRU",
        is_deleted=False,
    )
    res2_head = Resident(
        household_id=hh2.id,
        full_name="Lê Thị Mai Cashier",
        date_of_birth=date(1988, 3, 15),
        gender="NU",
        is_head=True,
        phone="0912345102",
        residence_status="THUONG_TRU",
        is_deleted=False,
    )
    db_session.add_all([occ1, occ2, res1_head, res1_member, res2_head])
    db_session.flush()

    # Invoices for HH1:
    # - Jan: mgmt 300k (unpaid) + park 200k (unpaid) + elec 250k (unpaid) = 750k
    # - Feb: mgmt 300k (already PAID -> excluded from search unpaid_items)
    # - Mar: mgmt 300k (unpaid)
    inv1_mar = Invoice(
        billing_period_id=bp_mar.id,
        household_id=hh1.id,
        apartment_id=apt1.id,
        apartment_area=Decimal("75.00"),
        fee_amount=Decimal("300000"),
        total_due=Decimal("300000"),
        paid_amount=Decimal("0"),
        status="UNPAID",
    )
    inv1_jan = Invoice(
        billing_period_id=bp_jan.id,
        household_id=hh1.id,
        apartment_id=apt1.id,
        apartment_area=Decimal("75.00"),
        fee_amount=Decimal("750000"),
        total_due=Decimal("750000"),
        paid_amount=Decimal("0"),
        status="UNPAID",
    )
    inv1_feb = Invoice(
        billing_period_id=bp_feb.id,
        household_id=hh1.id,
        apartment_id=apt1.id,
        apartment_area=Decimal("75.00"),
        fee_amount=Decimal("300000"),
        total_due=Decimal("300000"),
        paid_amount=Decimal("300000"),
        status="PAID",
    )
    # Invoice for HH2:
    # - Jan: mgmt 320k + elec 200k = 520k
    inv2_jan = Invoice(
        billing_period_id=bp_jan.id,
        household_id=hh2.id,
        apartment_id=apt2.id,
        apartment_area=Decimal("80.00"),
        fee_amount=Decimal("520000"),
        total_due=Decimal("520000"),
        paid_amount=Decimal("0"),
        status="UNPAID",
    )
    db_session.add_all([inv1_mar, inv1_jan, inv1_feb, inv2_jan])
    db_session.flush()

    it1_mar_mgmt = InvoiceItem(
        invoice_id=inv1_mar.id,
        fee_type_id=ft_mgmt.id,
        quantity=Decimal("75"),
        unit_price=Decimal("4000"),
        gross_amount=Decimal("300000"),
        discount_amount=Decimal("0"),
        net_amount=Decimal("300000"),
        paid_amount=Decimal("0"),
    )
    it1_jan_mgmt = InvoiceItem(
        invoice_id=inv1_jan.id,
        fee_type_id=ft_mgmt.id,
        quantity=Decimal("75"),
        unit_price=Decimal("4000"),
        gross_amount=Decimal("300000"),
        discount_amount=Decimal("0"),
        net_amount=Decimal("300000"),
        paid_amount=Decimal("0"),
    )
    it1_jan_park = InvoiceItem(
        invoice_id=inv1_jan.id,
        fee_type_id=ft_park.id,
        quantity=Decimal("2"),
        unit_price=Decimal("100000"),
        gross_amount=Decimal("200000"),
        discount_amount=Decimal("0"),
        net_amount=Decimal("200000"),
        paid_amount=Decimal("0"),
    )
    it1_jan_elec = InvoiceItem(
        invoice_id=inv1_jan.id,
        fee_type_id=ft_elec.id,
        quantity=Decimal("100"),
        unit_price=Decimal("2500"),
        gross_amount=Decimal("250000"),
        discount_amount=Decimal("0"),
        net_amount=Decimal("250000"),
        paid_amount=Decimal("0"),
    )
    it1_feb_mgmt = InvoiceItem(
        invoice_id=inv1_feb.id,
        fee_type_id=ft_mgmt.id,
        quantity=Decimal("75"),
        unit_price=Decimal("4000"),
        gross_amount=Decimal("300000"),
        discount_amount=Decimal("0"),
        net_amount=Decimal("300000"),
        paid_amount=Decimal("300000"),
    )
    it2_jan_mgmt = InvoiceItem(
        invoice_id=inv2_jan.id,
        fee_type_id=ft_mgmt.id,
        quantity=Decimal("80"),
        unit_price=Decimal("4000"),
        gross_amount=Decimal("320000"),
        discount_amount=Decimal("0"),
        net_amount=Decimal("320000"),
        paid_amount=Decimal("0"),
    )
    it2_jan_elec = InvoiceItem(
        invoice_id=inv2_jan.id,
        fee_type_id=ft_elec.id,
        quantity=Decimal("80"),
        unit_price=Decimal("2500"),
        gross_amount=Decimal("200000"),
        discount_amount=Decimal("0"),
        net_amount=Decimal("200000"),
        paid_amount=Decimal("0"),
    )
    db_session.add_all([
        it1_mar_mgmt,
        it1_jan_mgmt,
        it1_jan_park,
        it1_jan_elec,
        it1_feb_mgmt,
        it2_jan_mgmt,
        it2_jan_elec,
    ])
    db_session.commit()

    env = {
        "prov_elec_id": prov_elec.id,
        "ft_mgmt_id": ft_mgmt.id,
        "ft_park_id": ft_park.id,
        "ft_elec_id": ft_elec.id,
        "bp_jan_id": bp_jan.id,
        "bp_feb_id": bp_feb.id,
        "bp_mar_id": bp_mar.id,
        "bp_apr_id": bp_apr.id,
        "apt1_id": apt1.id,
        "apt2_id": apt2.id,
        "hh1_id": hh1.id,
        "hh2_id": hh2.id,
        "inv1_jan_id": inv1_jan.id,
        "inv1_feb_id": inv1_feb.id,
        "inv1_mar_id": inv1_mar.id,
        "inv2_jan_id": inv2_jan.id,
        "it1_jan_mgmt_id": it1_jan_mgmt.id,
        "it1_jan_park_id": it1_jan_park.id,
        "it1_jan_elec_id": it1_jan_elec.id,
        "it1_feb_mgmt_id": it1_feb_mgmt.id,
        "it1_mar_mgmt_id": it1_mar_mgmt.id,
        "it2_jan_mgmt_id": it2_jan_mgmt.id,
        "it2_jan_elec_id": it2_jan_elec.id,
        "extra_hh_ids": [],
        "extra_apt_ids": [],
    }

    yield env

    # Strict FK-ordered cleanup so shared test DB stays completely clean
    db_session.rollback()
    all_hh_ids = [hh1.id, hh2.id] + env["extra_hh_ids"]
    all_apt_ids = [apt1.id, apt2.id] + env["extra_apt_ids"]
    all_bp_ids = [bp_jan.id, bp_feb.id, bp_mar.id, bp_apr.id]
    all_ft_ids = [ft_mgmt.id, ft_park.id, ft_elec.id]

    pay_ids = list(
        db_session.scalars(select(Payment.id).where(Payment.household_id.in_(all_hh_ids))).all()
    )
    inv_ids = list(
        db_session.scalars(
            select(Invoice.id).where(
                (Invoice.household_id.in_(all_hh_ids)) | (Invoice.billing_period_id.in_(all_bp_ids))
            )
        ).all()
    )

    if pay_ids:
        db_session.execute(
            delete(AuditLog).where(
                AuditLog.entity_type == "PAYMENT",
                AuditLog.entity_id.in_([str(pid) for pid in pay_ids]),
            )
        )
        db_session.execute(delete(PaymentAllocation).where(PaymentAllocation.payment_id.in_(pay_ids)))

    db_session.execute(
        delete(HouseholdCreditLedger).where(HouseholdCreditLedger.household_id.in_(all_hh_ids))
    )
    if pay_ids:
        db_session.execute(delete(Payment).where(Payment.id.in_(pay_ids)))

    db_session.execute(
        delete(ProviderSettlement).where(
            (ProviderSettlement.provider_id == prov_elec.id)
            | (ProviderSettlement.billing_period_id.in_(all_bp_ids))
        )
    )
    if inv_ids:
        db_session.execute(delete(InvoiceItem).where(InvoiceItem.invoice_id.in_(inv_ids)))
        db_session.execute(delete(Invoice).where(Invoice.id.in_(inv_ids)))

    db_session.execute(delete(BillingPeriod).where(BillingPeriod.id.in_(all_bp_ids)))
    db_session.execute(delete(FeeRate).where(FeeRate.fee_type_id.in_(all_ft_ids)))
    db_session.execute(delete(FeeType).where(FeeType.id.in_(all_ft_ids)))
    db_session.execute(delete(ServiceProvider).where(ServiceProvider.id == prov_elec.id))
    db_session.execute(delete(Resident).where(Resident.household_id.in_(all_hh_ids)))
    db_session.execute(delete(ApartmentOccupancy).where(ApartmentOccupancy.household_id.in_(all_hh_ids)))
    db_session.execute(delete(Household).where(Household.id.in_(all_hh_ids)))
    db_session.execute(delete(Apartment).where(Apartment.id.in_(all_apt_ids)))
    db_session.commit()


# ==============================================================================
# 1. US-18: GET /cashier/search
# ==============================================================================

class TestCashierSearchUS18:
    def test_rbac_and_auth_guards(
        self,
        client,
        cashier_env,
        admin_headers,
        accountant_headers,
        treasurer_headers,
        resident_headers,
        must_change_headers,
    ):
        assert client.get("/api/v1/cashier/search?q=CSH-A101").status_code == 401
        assert client.get("/api/v1/cashier/search?q=CSH-A101", headers=admin_headers).status_code == 403
        assert client.get("/api/v1/cashier/search?q=CSH-A101", headers=resident_headers).status_code == 403

        r_pwd = client.get("/api/v1/cashier/search?q=CSH-A101", headers=must_change_headers)
        assert r_pwd.status_code == 403
        assert r_pwd.json()["code"] == "PASSWORD_CHANGE_REQUIRED"

        assert client.get("/api/v1/cashier/search?q=CSH-A101", headers=treasurer_headers).status_code == 200
        assert client.get("/api/v1/cashier/search?q=CSH-A101", headers=accountant_headers).status_code == 200

    def test_validation_and_wildcard_escape(self, client, cashier_env, treasurer_headers):
        r_empty = client.get("/api/v1/cashier/search?q=", headers=treasurer_headers)
        assert r_empty.status_code == 400 and r_empty.json()["code"] == "VALIDATION_ERROR"

        r_blank = client.get("/api/v1/cashier/search", params={"q": "   "}, headers=treasurer_headers)
        assert r_blank.status_code == 400 and r_blank.json()["code"] == "VALIDATION_ERROR"

        for wildcard in ("%", "_", "\\"):
            r_wild = client.get("/api/v1/cashier/search", params={"q": wildcard}, headers=treasurer_headers)
            assert r_wild.status_code == 200
            assert r_wild.json() == []

    def test_search_matching_debt_math_and_fifo_order(self, client, db_session, cashier_env, treasurer_headers):
        # Seed credit balance (150k - 50k = 100k) on HH1
        db_session.add_all([
            HouseholdCreditLedger(household_id=cashier_env["hh1_id"], entry_type="OVERPAYMENT", amount=Decimal("150000"), note="Over"),
            HouseholdCreditLedger(household_id=cashier_env["hh1_id"], entry_type="APPLIED", amount=Decimal("-50000"), note="Used"),
        ])
        db_session.commit()

        # Case-insensitive apartment code search
        r_apt = client.get("/api/v1/cashier/search", params={"q": "csh-a101"}, headers=treasurer_headers)
        assert r_apt.status_code == 200
        rows = r_apt.json()
        assert len(rows) == 1
        hh = rows[0]
        assert hh["household_id"] == cashier_env["hh1_id"]
        assert hh["household_code"] == "HH-CSH-A101"
        assert hh["apartment_code"] == "CSH-A101"
        assert hh["head_name"] == "Nguyễn Quang Hùng Cashier"
        assert hh["head_phone"] == "0912345101"
        assert hh["credit_balance"] == 100000
        # Total debt = Jan (300k + 200k + 250k) + Mar (300k) = 1,050,000 (Feb PAID excluded)
        assert hh["total_debt"] == 1050000
        unpaid = hh["unpaid_items"]
        assert len(unpaid) == 4
        assert [it["period_month"] for it in unpaid] == [
            "2031-01-01",
            "2031-01-01",
            "2031-01-01",
            "2031-03-01",
        ]
        assert [it["outstanding"] for it in unpaid] == [300000, 200000, 250000, 300000]

        # Match by household_code
        r_hh = client.get("/api/v1/cashier/search", params={"q": "HH-CSH-A102"}, headers=treasurer_headers)
        assert len(r_hh.json()) == 1 and r_hh.json()[0]["apartment_code"] == "CSH-A102"

        # Match by head resident name
        r_head = client.get("/api/v1/cashier/search", params={"q": "Quang Hùng Cashier"}, headers=treasurer_headers)
        assert len(r_head.json()) == 1 and r_head.json()[0]["apartment_code"] == "CSH-A101"

        # Non-head resident name must not match
        r_nonhead = client.get("/api/v1/cashier/search", params={"q": "Thành Viên Phụ Cashier"}, headers=treasurer_headers)
        assert r_nonhead.json() == []

    def test_zero_n_plus_one_and_latency_under_1s(self, client, db_session, cashier_env, treasurer_headers):
        # Seed 8 extra matching households to detect any N+1 query scaling
        for idx in range(1, 9):
            apt = Apartment(code=f"CSH-PERF-{idx:02d}", floor=5, area_m2=Decimal("60"), status="ACTIVE")
            hh = Household(household_code=f"HH-CSH-PERF-{idx:02d}", status="ACTIVE")
            db_session.add_all([apt, hh])
            db_session.flush()
            cashier_env["extra_apt_ids"].append(apt.id)
            cashier_env["extra_hh_ids"].append(hh.id)
            db_session.add(ApartmentOccupancy(apartment_id=apt.id, household_id=hh.id, start_date=date(2030, 1, 1)))
            db_session.add(
                Resident(
                    household_id=hh.id,
                    full_name=f"Chủ Hộ Perf {idx:02d}",
                    date_of_birth=date(1986, 1, 1),
                    gender="NAM",
                    is_head=True,
                    residence_status="THUONG_TRU",
                    is_deleted=False,
                )
            )
            inv = Invoice(
                billing_period_id=cashier_env["bp_jan_id"],
                household_id=hh.id,
                apartment_id=apt.id,
                apartment_area=Decimal("60"),
                fee_amount=Decimal("240000"),
                total_due=Decimal("240000"),
                paid_amount=Decimal("0"),
                status="UNPAID",
            )
            db_session.add(inv)
            db_session.flush()
            db_session.add(
                InvoiceItem(
                    invoice_id=inv.id,
                    fee_type_id=cashier_env["ft_mgmt_id"],
                    quantity=Decimal("60"),
                    unit_price=Decimal("4000"),
                    gross_amount=Decimal("240000"),
                    discount_amount=Decimal("0"),
                    net_amount=Decimal("240000"),
                    paid_amount=Decimal("0"),
                )
            )
        db_session.commit()

        engine = db_session.get_bind()
        queries = []

        def _capture(conn, cursor, statement, parameters, context, executemany):
            queries.append(statement)

        event.listen(engine, "before_cursor_execute", _capture)
        try:
            t0 = time.perf_counter()
            resp = client.get("/api/v1/cashier/search", params={"q": "CSH-PERF-"}, headers=treasurer_headers)
            elapsed = time.perf_counter() - t0
        finally:
            event.remove(engine, "before_cursor_execute", _capture)

        assert resp.status_code == 200
        assert len(resp.json()) == 8
        assert len(queries) <= 7, f"N+1 detected: {len(queries)} queries for 8 households"
        assert elapsed < 1.0, f"Cashier search exceeded 1s SLA: {elapsed:.3f}s"


# ==============================================================================
# 2. US-19: POST /payments (ACID, Manual vs FIFO, Overpayment, Idempotency)
# ==============================================================================

class TestCreatePaymentUS19:
    def test_rbac_on_create_payment(
        self,
        client,
        cashier_env,
        admin_headers,
        resident_headers,
    ):
        body = {"household_id": cashier_env["hh1_id"], "amount": 100000, "method": "CASH"}
        assert client.post("/api/v1/payments", json=body).status_code == 401
        assert client.post("/api/v1/payments", json=body, headers=admin_headers).status_code == 403
        assert client.post("/api/v1/payments", json=body, headers=resident_headers).status_code == 403

    def test_validation_and_conflict_guards_without_receipt_gap(
        self,
        client,
        cashier_env,
        treasurer_headers,
    ):
        hh1_id = cashier_env["hh1_id"]
        it1_m = cashier_env["it1_jan_mgmt_id"]
        it2_m = cashier_env["it2_jan_mgmt_id"]

        # Create baseline payment first to record current counter sequence
        r0 = client.post(
            "/api/v1/payments",
            json={
                "household_id": hh1_id,
                "amount": 50000,
                "method": "CASH",
                "allocations": [{"invoice_item_id": it1_m, "amount": 50000}],
            },
            headers=_with_idem(treasurer_headers),
        )
        assert r0.status_code == 201
        seq0 = int(r0.json()["receipt_no"][2:])

        # Invalid payloads (amount <= 0, float, bool, blank/missing Idempotency-Key, duplicate item, cross-household)
        assert client.post("/api/v1/payments", json={"household_id": hh1_id, "amount": 0, "method": "CASH"}, headers=_with_idem(treasurer_headers)).status_code == 400
        assert client.post("/api/v1/payments", json={"household_id": hh1_id, "amount": 100.5, "method": "CASH"}, headers=_with_idem(treasurer_headers)).status_code == 400
        assert client.post("/api/v1/payments", json={"household_id": hh1_id, "amount": True, "method": "CASH"}, headers=_with_idem(treasurer_headers)).status_code == 400
        assert client.post("/api/v1/payments", json={"household_id": hh1_id, "amount": 100000, "method": "CASH"}, headers={**treasurer_headers, "Idempotency-Key": "   "}).status_code == 400
        assert client.post("/api/v1/payments", json={"household_id": hh1_id, "amount": 100000, "method": "CASH"}, headers=treasurer_headers).status_code == 400
        assert client.post("/api/v1/payments", json={"household_id": 99999999, "amount": 100000, "method": "CASH"}, headers=_with_idem(treasurer_headers)).status_code == 404

        r_dup = client.post(
            "/api/v1/payments",
            json={
                "household_id": hh1_id,
                "amount": 100000,
                "method": "CASH",
                "allocations": [
                    {"invoice_item_id": it1_m, "amount": 50000},
                    {"invoice_item_id": it1_m, "amount": 50000},
                ],
            },
            headers=_with_idem(treasurer_headers),
        )
        assert r_dup.status_code == 400 and r_dup.json()["code"] == "VALIDATION_ERROR"

        r_cross = client.post(
            "/api/v1/payments",
            json={
                "household_id": hh1_id,
                "amount": 100000,
                "method": "CASH",
                "allocations": [{"invoice_item_id": it2_m, "amount": 100000}],
            },
            headers=_with_idem(treasurer_headers),
        )
        assert r_cross.status_code == 400 and r_cross.json()["code"] == "VALIDATION_ERROR"

        r_over_amt = client.post(
            "/api/v1/payments",
            json={
                "household_id": hh1_id,
                "amount": 100000,
                "method": "CASH",
                "allocations": [{"invoice_item_id": it1_m, "amount": 120000}],
            },
            headers=_with_idem(treasurer_headers),
        )
        assert r_over_amt.status_code == 409 and r_over_amt.json()["code"] == "ALLOCATION_EXCEEDS_AMOUNT"

        # Remaining debt on it1_m is 250k (300k - 50k)
        r_over_debt = client.post(
            "/api/v1/payments",
            json={
                "household_id": hh1_id,
                "amount": 400000,
                "method": "CASH",
                "allocations": [{"invoice_item_id": it1_m, "amount": 260000}],
            },
            headers=_with_idem(treasurer_headers),
        )
        assert r_over_debt.status_code == 409 and r_over_debt.json()["code"] == "ALLOCATION_EXCEEDS_DEBT"

        # Next valid payment must increment sequence by exactly +1 (no gaps)
        r1 = client.post(
            "/api/v1/payments",
            json={
                "household_id": hh1_id,
                "amount": 50000,
                "method": "CASH",
                "allocations": [{"invoice_item_id": it1_m, "amount": 50000}],
            },
            headers=_with_idem(treasurer_headers),
        )
        assert r1.status_code == 201
        assert int(r1.json()["receipt_no"][2:]) == seq0 + 1

    def test_manual_partial_then_fifo_overpayment_and_idempotency(
        self,
        client,
        db_session,
        cashier_env,
        treasurer_user,
        treasurer_headers,
        accountant_headers,
        admin_headers,
    ):
        hh1_id = cashier_env["hh1_id"]
        it1_m = cashier_env["it1_jan_mgmt_id"]
        it1_p = cashier_env["it1_jan_park_id"]
        it1_e = cashier_env["it1_jan_elec_id"]
        it1_mar = cashier_env["it1_mar_mgmt_id"]

        # Step 1: Manual partial payment 150k on Jan mgmt (AC-19.2)
        r1 = client.post(
            "/api/v1/payments",
            json={
                "household_id": hh1_id,
                "amount": 150000,
                "method": "CASH",
                "note": "Thu đợt 1",
                "allocations": [{"invoice_item_id": it1_m, "amount": 150000}],
            },
            headers={**treasurer_headers, "Idempotency-Key": "csh-idem-manual-1"},
        )
        assert r1.status_code == 201
        p1 = r1.json()
        assert _RECEIPT_NO_RE.match(p1["receipt_no"])
        assert p1["collected_by"] == treasurer_user.id
        assert p1["collector_name"] == treasurer_user.full_name
        assert p1["apartment_code"] == "CSH-A101"
        assert p1["head_name"] == "Nguyễn Quang Hùng Cashier"
        assert p1["allocated_amount"] == 150000 and p1["credit_amount"] == 0
        assert p1["allocations"] == [{"invoice_item_id": it1_m, "amount": 150000}]

        db_session.expire_all()
        inv_jan = db_session.get(Invoice, cashier_env["inv1_jan_id"])
        assert inv_jan.status == "PARTIAL"
        assert inv_jan.paid_amount == Decimal("150000")
        audit_p1 = db_session.scalar(
            select(AuditLog).where(AuditLog.action == "CREATE_PAYMENT", AuditLog.entity_id == str(p1["id"]))
        )
        assert audit_p1 is not None

        # Step 2: Auto FIFO payment 1,050,000 when remaining debt is 900,000 -> 150,000 credit (AC-19.5)
        fifo_payload = {
            "household_id": hh1_id,
            "amount": 1050000,
            "method": "BANK_TRANSFER",
            "reference_no": "VCB-CSH-2031",
            "note": "Chuyển khoản tất toán + nộp dư",
        }
        r2 = client.post(
            "/api/v1/payments",
            json=fifo_payload,
            headers={**accountant_headers, "Idempotency-Key": "csh-idem-fifo-2"},
        )
        assert r2.status_code == 201
        p2 = r2.json()
        assert int(p2["receipt_no"][2:]) == int(p1["receipt_no"][2:]) + 1
        assert p2["allocated_amount"] == 900000
        assert p2["credit_amount"] == 150000
        assert p2["allocations"] == [
            {"invoice_item_id": it1_m, "amount": 150000},
            {"invoice_item_id": it1_p, "amount": 200000},
            {"invoice_item_id": it1_e, "amount": 250000},
            {"invoice_item_id": it1_mar, "amount": 300000},
        ]

        db_session.expire_all()
        assert db_session.get(Invoice, cashier_env["inv1_jan_id"]).status == "PAID"
        assert db_session.get(Invoice, cashier_env["inv1_mar_id"]).status == "PAID"

        # Step 3: Idempotency replay (200) vs payload mismatch (409 IDEMPOTENCY_KEY_REUSED)
        r_replay = client.post(
            "/api/v1/payments",
            json=fifo_payload,
            headers={**accountant_headers, "Idempotency-Key": "csh-idem-fifo-2"},
        )
        assert r_replay.status_code == 200
        assert r_replay.json()["id"] == p2["id"]
        assert r_replay.json()["receipt_no"] == p2["receipt_no"]

        r_conflict = client.post(
            "/api/v1/payments",
            json={**fifo_payload, "amount": 1100000},
            headers={**accountant_headers, "Idempotency-Key": "csh-idem-fifo-2"},
        )
        assert r_conflict.status_code == 409
        assert r_conflict.json()["code"] == "IDEMPOTENCY_KEY_REUSED"

        # Step 4: Pure overpayment on zero-debt household -> 100% credit
        r3 = client.post(
            "/api/v1/payments",
            json={"household_id": hh1_id, "amount": 100000, "method": "CASH"},
            headers=_with_idem(treasurer_headers),
        )
        assert r3.status_code == 201
        p3 = r3.json()
        assert int(p3["receipt_no"][2:]) == int(p2["receipt_no"][2:]) + 1
        assert p3["allocated_amount"] == 0 and p3["credit_amount"] == 100000 and p3["allocations"] == []

        r_credit = client.get(f"/api/v1/households/{hh1_id}/credit", headers=admin_headers)
        assert r_credit.status_code == 200
        cred = r_credit.json()
        assert cred["credit_balance"] == 250000
        assert len(cred["entries"]) == 2
        assert cred["entries"][0]["amount"] == 100000
        assert cred["entries"][1]["amount"] == 150000


# ==============================================================================
# 3. US-19: GET /payments, GET /payments/{id}, GET /households/{id}/credit
# ==============================================================================

class TestPaymentsListingAndCreditUS19:
    def test_credit_and_payments_read_endpoints(
        self,
        client,
        db_session,
        cashier_env,
        admin_headers,
        accountant_headers,
        treasurer_headers,
        resident_headers,
    ):
        hh1_id = cashier_env["hh1_id"]

        # RBAC & 404 on credit
        assert client.get(f"/api/v1/households/{hh1_id}/credit", headers=resident_headers).status_code == 403
        assert client.get("/api/v1/households/99999999/credit", headers=admin_headers).status_code == 404
        assert client.get(f"/api/v1/households/{hh1_id}/credit", headers=treasurer_headers).status_code == 200

        # Create 3 payments for HH1
        created = []
        for idx in range(3):
            r = client.post(
                "/api/v1/payments",
                json={"household_id": hh1_id, "amount": 100000, "method": "CASH", "note": f"Thu lần {idx + 1}"},
                headers=_with_idem(treasurer_headers),
            )
            assert r.status_code == 201
            created.append(r.json())

        # Pagination + filters (múi giờ UTC+7 chuẩn BE-07)
        vn_today = datetime.now(timezone(timedelta(hours=7))).date()
        r_pg1 = client.get(
            "/api/v1/payments",
            params={
                "household_id": hh1_id,
                "status": "VALID",
                "from": vn_today.isoformat(),
                "to": vn_today.isoformat(),
                "page": 1,
                "page_size": 2,
            },
            headers=admin_headers,
        )
        assert r_pg1.status_code == 200
        pg1 = r_pg1.json()
        assert pg1["total"] == 3 and pg1["page"] == 1 and pg1["page_size"] == 2
        assert len(pg1["items"]) == 2
        assert pg1["items"][0]["id"] == created[2]["id"]

        r_pg2 = client.get(
            "/api/v1/payments",
            params={"household_id": hh1_id, "page": 2, "page_size": 2},
            headers=accountant_headers,
        )
        assert r_pg2.status_code == 200
        assert len(r_pg2.json()["items"]) == 1
        assert r_pg2.json()["items"][0]["id"] == created[0]["id"]

        # Invalid filter guards
        assert client.get("/api/v1/payments", params={"status": "WRONG"}, headers=admin_headers).status_code == 400
        assert client.get(
            "/api/v1/payments",
            params={"from": (vn_today + timedelta(days=1)).isoformat(), "to": vn_today.isoformat()},
            headers=admin_headers,
        ).status_code == 400
        assert client.get("/api/v1/payments", headers=resident_headers).status_code == 403

        # Detail endpoint + 404
        r_det = client.get(f"/api/v1/payments/{created[0]['id']}", headers=treasurer_headers)
        assert r_det.status_code == 200
        assert r_det.json()["receipt_no"] == created[0]["receipt_no"]
        assert client.get("/api/v1/payments/99999999", headers=admin_headers).status_code == 404

        # Root aliases (without /api/v1 prefix)
        assert client.get("/payments", params={"household_id": hh1_id}, headers=admin_headers).status_code == 200
        assert client.get(f"/households/{hh1_id}/credit", headers=admin_headers).status_code == 200

        # Zero N+1 verification on GET /payments
        engine = db_session.get_bind()
        queries = []

        def _capture(conn, cursor, statement, parameters, context, executemany):
            queries.append(statement)

        event.listen(engine, "before_cursor_execute", _capture)
        try:
            r_n1 = client.get("/api/v1/payments", params={"household_id": hh1_id, "page_size": 20}, headers=admin_headers)
        finally:
            event.remove(engine, "before_cursor_execute", _capture)
        assert r_n1.status_code == 200
        assert len(queries) <= 8


# ==============================================================================
# 4. US-22: POST /payments/{id}/cancel
# ==============================================================================

class TestCancelPaymentUS22:
    def test_cancel_rbac_validation_and_404(
        self,
        client,
        cashier_env,
        admin_headers,
        accountant_headers,
        treasurer_headers,
        resident_headers,
    ):
        p = client.post(
            "/api/v1/payments",
            json={"household_id": cashier_env["hh1_id"], "amount": 100000, "method": "CASH"},
            headers=_with_idem(treasurer_headers),
        ).json()

        assert client.post(f"/api/v1/payments/{p['id']}/cancel", json={"cancel_reason": "Sai"}).status_code == 401
        assert client.post(f"/api/v1/payments/{p['id']}/cancel", json={"cancel_reason": "Sai"}, headers=treasurer_headers).status_code == 403
        assert client.post(f"/api/v1/payments/{p['id']}/cancel", json={"cancel_reason": "Sai"}, headers=resident_headers).status_code == 403
        assert client.post(f"/api/v1/payments/{p['id']}/cancel", json={"cancel_reason": "   "}, headers=accountant_headers).status_code == 400
        assert client.post("/api/v1/payments/99999999/cancel", json={"cancel_reason": "Không tồn tại"}, headers=admin_headers).status_code == 404

    def test_cancel_restores_debt_reverses_credit_keeps_receipt_no_and_audits(
        self,
        client,
        db_session,
        cashier_env,
        admin_headers,
        accountant_headers,
        treasurer_headers,
    ):
        hh2_id = cashier_env["hh2_id"]

        # HH2 total debt = 520,000 (320k mgmt + 200k elec)
        # P1: 200,000 (PARTIAL), P2: 470,000 (320k remaining -> PAID + 150k overpayment credit)
        p1 = client.post(
            "/api/v1/payments",
            json={"household_id": hh2_id, "amount": 200000, "method": "CASH"},
            headers=_with_idem(treasurer_headers),
        ).json()
        p2 = client.post(
            "/api/v1/payments",
            json={"household_id": hh2_id, "amount": 470000, "method": "BANK_TRANSFER", "reference_no": "TCB-22"},
            headers=_with_idem(treasurer_headers),
        ).json()
        assert p2["allocated_amount"] == 320000 and p2["credit_amount"] == 150000

        # Cancel P2 by ACCOUNTANT
        r_c2 = client.post(
            f"/api/v1/payments/{p2['id']}/cancel",
            json={"cancel_reason": "Nhập sai số tiền chuyển khoản"},
            headers=accountant_headers,
        )
        assert r_c2.status_code == 200
        c2 = r_c2.json()
        assert c2["status"] == "CANCELLED"
        assert c2["receipt_no"] == p2["receipt_no"]
        assert c2["cancelled_by"] == 2
        assert c2["cancelled_at"] is not None
        assert c2["cancel_reason"] == "Nhập sai số tiền chuyển khoản"

        # Invoice restored to PARTIAL (200k), credit reversed to 0, AuditLog CANCEL_RECEIPT written
        db_session.expire_all()
        inv2 = db_session.get(Invoice, cashier_env["inv2_jan_id"])
        assert inv2.status == "PARTIAL"
        assert inv2.paid_amount == Decimal("200000")

        audit = db_session.scalar(
            select(AuditLog).where(
                AuditLog.action == "CANCEL_RECEIPT",
                AuditLog.entity_type == "PAYMENT",
                AuditLog.entity_id == str(p2["id"]),
            )
        )
        assert audit is not None
        assert audit.reason == "Nhập sai số tiền chuyển khoản"

        cred = client.get(f"/api/v1/households/{hh2_id}/credit", headers=admin_headers).json()
        assert cred["credit_balance"] == 0
        assert {e["entry_type"] for e in cred["entries"]} == {"OVERPAYMENT", "REVERSAL"}

        search_hh2 = client.get("/api/v1/cashier/search", params={"q": "CSH-A102"}, headers=treasurer_headers).json()[0]
        assert search_hh2["total_debt"] == 320000 and search_hh2["credit_balance"] == 0

        # Double cancel -> 409 ALREADY_CANCELLED
        r_dup = client.post(
            f"/api/v1/payments/{p2['id']}/cancel",
            json={"cancel_reason": "Hủy lần 2"},
            headers=admin_headers,
        )
        assert r_dup.status_code == 409 and r_dup.json()["code"] == "ALREADY_CANCELLED"

        # Cancel P1 -> Invoice restored to UNPAID (0)
        r_c1 = client.post(
            f"/api/v1/payments/{p1['id']}/cancel",
            json={"cancel_reason": "Thu nhầm hộ"},
            headers=admin_headers,
        )
        assert r_c1.status_code == 200
        db_session.expire_all()
        inv2_unpaid = db_session.get(Invoice, cashier_env["inv2_jan_id"])
        assert inv2_unpaid.status == "UNPAID" and inv2_unpaid.paid_amount == Decimal("0")

    def test_cancel_blocked_on_closed_period_but_allows_pure_overpayment(
        self,
        client,
        db_session,
        cashier_env,
        admin_headers,
        treasurer_headers,
    ):
        hh2_id = cashier_env["hh2_id"]

        # Pay HH2 Jan invoice in full (520k), then create a pure overpayment (100k)
        p_inv = client.post(
            "/api/v1/payments",
            json={"household_id": hh2_id, "amount": 520000, "method": "CASH"},
            headers=_with_idem(treasurer_headers),
        ).json()
        p_over = client.post(
            "/api/v1/payments",
            json={"household_id": hh2_id, "amount": 100000, "method": "CASH"},
            headers=_with_idem(treasurer_headers),
        ).json()
        assert int(p_over["receipt_no"][2:]) == int(p_inv["receipt_no"][2:]) + 1

        # Close Jan billing period (AC-22.2)
        bp_jan = db_session.get(BillingPeriod, cashier_env["bp_jan_id"])
        bp_jan.status = "CLOSED"
        db_session.commit()

        # Cancel payment linked to closed period -> 409 PERIOD_CLOSED
        r_closed = client.post(
            f"/api/v1/payments/{p_inv['id']}/cancel",
            json={"cancel_reason": "Thử hủy kỳ đã chốt"},
            headers=admin_headers,
        )
        assert r_closed.status_code == 409 and r_closed.json()["code"] == "PERIOD_CLOSED"
        db_session.expire_all()
        assert db_session.get(Payment, p_inv["id"]).status == "VALID"
        assert db_session.get(Invoice, cashier_env["inv2_jan_id"]).status == "PAID"

        # Pure overpayment (0 allocations) can still be cancelled cleanly
        r_over = client.post(
            f"/api/v1/payments/{p_over['id']}/cancel",
            json={"cancel_reason": "Hoàn lại tiền nộp trước"},
            headers=admin_headers,
        )
        assert r_over.status_code == 200 and r_over.json()["status"] == "CANCELLED"
        assert client.get(f"/api/v1/households/{hh2_id}/credit", headers=admin_headers).json()["credit_balance"] == 0


# ==============================================================================
# 5. Cross-Module Integration (US-39 Provider Settlements & US-17 Billing Engine)
# ==============================================================================

class TestCashierCrossModuleIntegration:
    def test_provider_settlements_auto_sync_and_billing_credit_carryover(
        self,
        client,
        cashier_env,
        admin_headers,
        accountant_headers,
        treasurer_headers,
    ):
        prov_id = cashier_env["prov_elec_id"]
        bp_jan_id = cashier_env["bp_jan_id"]
        bp_apr_id = cashier_env["bp_apr_id"]
        hh1_id = cashier_env["hh1_id"]
        hh2_id = cashier_env["hh2_id"]

        # 1. Before payment: EVN settlement total_collected = 0
        s0 = client.get(
            "/api/v1/provider-settlements",
            params={"provider_id": prov_id, "billing_period_id": bp_jan_id},
            headers=accountant_headers,
        ).json()
        assert s0["total"] == 1 and s0["items"][0]["total_collected"] == 0

        # 2. HH1 pays 1,250,000 (covers 1,050,000 debt incl. 250k electricity + 200k overpayment credit)
        p1 = client.post(
            "/api/v1/payments",
            json={"household_id": hh1_id, "amount": 1250000, "method": "CASH"},
            headers=_with_idem(treasurer_headers),
        ).json()
        assert p1["allocated_amount"] == 1050000 and p1["credit_amount"] == 200000

        # 3. HH2 pays 150,000 manually toward electricity
        p2 = client.post(
            "/api/v1/payments",
            json={
                "household_id": hh2_id,
                "amount": 150000,
                "method": "CASH",
                "allocations": [{"invoice_item_id": cashier_env["it2_jan_elec_id"], "amount": 150000}],
            },
            headers=_with_idem(treasurer_headers),
        ).json()

        # EVN settlement automatically reflects 250k + 150k = 400k (excludes non-pass-through fees)
        s1 = client.get(
            "/api/v1/provider-settlements",
            params={"provider_id": prov_id, "billing_period_id": bp_jan_id},
            headers=accountant_headers,
        ).json()
        assert s1["items"][0]["total_collected"] == 400000

        # 4. Cancel HH2 payment -> EVN settlement reverts to 250k
        assert client.post(
            f"/api/v1/payments/{p2['id']}/cancel",
            json={"cancel_reason": "Thu nhầm tiền điện"},
            headers=accountant_headers,
        ).status_code == 200
        s2 = client.get(
            "/api/v1/provider-settlements",
            params={"provider_id": prov_id, "billing_period_id": bp_jan_id},
            headers=accountant_headers,
        ).json()
        assert s2["items"][0]["total_collected"] == 250000

        # 5. US-17: Regenerating paid period Jan -> 409 PERIOD_HAS_PAYMENTS
        r_regen = client.post(f"/api/v1/billing-periods/{bp_jan_id}/generate", headers=accountant_headers)
        assert r_regen.status_code == 409 and r_regen.json()["code"] == "PERIOD_HAS_PAYMENTS"

        # 6. US-17: Generating April period automatically applies HH1's 200k credit
        r_gen_apr = client.post(f"/api/v1/billing-periods/{bp_apr_id}/generate", headers=accountant_headers)
        assert r_gen_apr.status_code == 200

        cred_hh1 = client.get(f"/api/v1/households/{hh1_id}/credit", headers=admin_headers).json()
        assert cred_hh1["credit_balance"] == 0
        assert {e["entry_type"] for e in cred_hh1["entries"]} == {"OVERPAYMENT", "APPLIED"}


class TestSprint3AuditCashierCreditAndIdempotency:
    def test_credit_applied_reconciled_across_cashier_payment_and_cancel_blocked(
        self,
        client,
        db_session,
        cashier_env,
        admin_headers,
        accountant_headers,
        treasurer_headers,
    ):
        """BE-01 & BE-02: credit_applied giảm công nợ thực ở Cashier Search/Payment/Debt Report và chặn hủy biên lai khi credit đã dùng."""
        hh1_id = cashier_env["hh1_id"]
        bp_apr_id = cashier_env["bp_apr_id"]

        # 1. HH1 trả hết 1,050,000 nợ cũ + nộp dư 200,000 -> có số dư có 200k
        p_over = client.post(
            "/api/v1/payments",
            json={"household_id": hh1_id, "amount": 1250000, "method": "CASH"},
            headers=_with_idem(treasurer_headers),
        ).json()
        assert p_over["credit_amount"] == 200000

        # 2. Sinh hóa đơn kỳ 04/2031: HH1 phát sinh phí quản lý 300k, trừ 200k credit -> còn 100k phải thu
        r_gen = client.post(f"/api/v1/billing-periods/{bp_apr_id}/generate", headers=accountant_headers)
        assert r_gen.status_code == 200

        # BE-02: Hủy p_over sau khi 200k credit đã APPLIED sang kỳ 04 -> 409 CREDIT_ALREADY_APPLIED
        r_cancel_blocked = client.post(
            f"/api/v1/payments/{p_over['id']}/cancel",
            json={"cancel_reason": "Thử hủy sau khi đã khấu trừ credit"},
            headers=accountant_headers,
        )
        assert r_cancel_blocked.status_code == 409
        assert r_cancel_blocked.json()["code"] == "CREDIT_ALREADY_APPLIED"

        # BE-01: Cashier search phải thấy tổng nợ HH1 = 100,000 (không phải 300,000)
        s_hh1 = next(
            row for row in client.get("/api/v1/cashier/search", params={"q": "CSH-A101"}, headers=treasurer_headers).json()
            if row["household_id"] == hh1_id
        )
        assert s_hh1["total_debt"] == 100000
        assert len(s_hh1["unpaid_items"]) == 1
        assert s_hh1["unpaid_items"][0]["net_amount"] == 300000
        assert s_hh1["unpaid_items"][0]["paid_amount"] == 200000
        assert s_hh1["unpaid_items"][0]["outstanding"] == 100000

        # BE-01: GET /reports/debt cũng phải thấy nợ thực của HH1 = 100,000
        debt_apr = client.get(
            "/api/v1/reports/debt",
            params={"billing_period_id": bp_apr_id},
            headers=admin_headers,
        ).json()
        hh1_debt_row = next(r for r in debt_apr["rows"] if r["household_id"] == hh1_id)
        assert hh1_debt_row["total_debt"] == 100000

        # BE-01: Thu đúng 100,000 qua Auto FIFO phải tất toán sạch (allocated=100k, credit=0)
        r_pay_rem = client.post(
            "/api/v1/payments",
            json={"household_id": hh1_id, "amount": 100000, "method": "CASH"},
            headers=_with_idem(treasurer_headers),
        )
        assert r_pay_rem.status_code == 201
        p_rem = r_pay_rem.json()
        assert p_rem["allocated_amount"] == 100000 and p_rem["credit_amount"] == 0

        db_session.expire_all()
        apr_inv = db_session.scalar(
            select(Invoice).where(Invoice.household_id == hh1_id, Invoice.billing_period_id == bp_apr_id)
        )
        assert apr_inv.status == "PAID"
        assert apr_inv.credit_applied == Decimal("200000")
        assert apr_inv.paid_amount == Decimal("100000")

        # Kiểm tra không còn nợ trên Cashier search hay Debt report
        s_after = client.get("/api/v1/cashier/search", params={"q": "CSH-A101"}, headers=treasurer_headers).json()[0]
        assert s_after["total_debt"] == 0 and s_after["unpaid_items"] == []

    def test_idempotency_required_length_and_auto_vs_manual_conflict(
        self,
        client,
        cashier_env,
        treasurer_headers,
    ):
        """BE-03: Idempotency-Key bắt buộc (8..100 ký tự) và phân biệt replay Auto-FIFO với xung đột Manual↔Auto."""
        hh1_id = cashier_env["hh1_id"]
        it1_m = cashier_env["it1_jan_mgmt_id"]

        # Thiếu header hoặc độ dài < 8 hoặc > 100 -> 400 VALIDATION_ERROR
        for bad_headers in (
            treasurer_headers,
            {**treasurer_headers, "Idempotency-Key": "short7"},
            {**treasurer_headers, "Idempotency-Key": "k" * 101},
        ):
            r_bad = client.post(
                "/api/v1/payments",
                json={"household_id": hh1_id, "amount": 100000, "method": "CASH"},
                headers=bad_headers,
            )
            assert r_bad.status_code == 400
            assert r_bad.json()["code"] == "VALIDATION_ERROR"

        # Key 1: Manual allocation -> replay giống hệt (200) vs đổi sang AUTO (409)
        man_key = "csh-mode-manual-key-01"
        man_body = {
            "household_id": hh1_id,
            "amount": 100000,
            "method": "CASH",
            "allocations": [{"invoice_item_id": it1_m, "amount": 100000}],
        }
        r_m1 = client.post("/api/v1/payments", json=man_body, headers=_with_idem(treasurer_headers, man_key))
        assert r_m1.status_code == 201
        r_m_replay = client.post("/api/v1/payments", json=man_body, headers=_with_idem(treasurer_headers, man_key))
        assert r_m_replay.status_code == 200 and r_m_replay.json()["id"] == r_m1.json()["id"]
        r_m_to_auto = client.post(
            "/api/v1/payments",
            json={"household_id": hh1_id, "amount": 100000, "method": "CASH"},
            headers=_with_idem(treasurer_headers, man_key),
        )
        assert r_m_to_auto.status_code == 409 and r_m_to_auto.json()["code"] == "IDEMPOTENCY_KEY_REUSED"

        # Key 2: Auto FIFO tất toán hết nợ còn lại (950k) -> replay Auto FIFO khi nợ = 0 vẫn trả 200 (không 409 giả)
        auto_key = "csh-mode-auto-key-02"
        auto_body = {"household_id": hh1_id, "amount": 950000, "method": "CASH"}
        r_a1 = client.post("/api/v1/payments", json=auto_body, headers=_with_idem(treasurer_headers, auto_key))
        assert r_a1.status_code == 201
        assert len(r_a1.json()["allocations"]) >= 1

        r_a_replay = client.post("/api/v1/payments", json=auto_body, headers=_with_idem(treasurer_headers, auto_key))
        assert r_a_replay.status_code == 200 and r_a_replay.json()["id"] == r_a1.json()["id"]

        # Đổi từ Auto sang Manual cùng key (dù dùng đúng allocation DB đã tạo) -> 409 IDEMPOTENCY_KEY_REUSED
        r_a_to_manual = client.post(
            "/api/v1/payments",
            json={**auto_body, "allocations": r_a1.json()["allocations"]},
            headers=_with_idem(treasurer_headers, auto_key),
        )
        assert r_a_to_manual.status_code == 409 and r_a_to_manual.json()["code"] == "IDEMPOTENCY_KEY_REUSED"

    def test_list_payments_vn_timezone_day_boundary(
        self,
        client,
        db_session,
        cashier_env,
        admin_headers,
        treasurer_headers,
    ):
        """BE-07: Bộ lọc from/to trên GET /payments hiểu đúng ngày theo UTC+7."""
        hh2_id = cashier_env["hh2_id"]
        p = client.post(
            "/api/v1/payments",
            json={"household_id": hh2_id, "amount": 100000, "method": "CASH"},
            headers=_with_idem(treasurer_headers),
        ).json()

        # Đặt paid_at = 2035-04-01 18:30 UTC == 2035-04-02 01:30 UTC+7
        pay_obj = db_session.get(Payment, p["id"])
        pay_obj.paid_at = datetime(2035, 4, 1, 18, 30, tzinfo=timezone.utc)
        db_session.commit()

        r_apr2 = client.get(
            "/api/v1/payments",
            params={"household_id": hh2_id, "from": "2035-04-02", "to": "2035-04-02"},
            headers=admin_headers,
        )
        r_apr1 = client.get(
            "/api/v1/payments",
            params={"household_id": hh2_id, "from": "2035-04-01", "to": "2035-04-01"},
            headers=admin_headers,
        )
        assert any(item["id"] == p["id"] for item in r_apr2.json()["items"])
        assert all(item["id"] != p["id"] for item in r_apr1.json()["items"])
