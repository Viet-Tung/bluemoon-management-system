"""
Test Suite for Sprint 3 (US-39):
Quản lý Nhà cung cấp dịch vụ thu hộ (Điện/Nước/Internet) & Đối soát thu hộ theo kỳ.

Specification & Standards:
- docs/openapi.yaml:
  - GET  /service-providers                    (listServiceProviders, US-39: ADMIN, ACCOUNTANT)
  - POST /service-providers                    (createServiceProvider, US-39: ADMIN, ACCOUNTANT)
  - GET  /provider-settlements                 (listProviderSettlements, US-39: ADMIN, ACCOUNTANT)
  - POST /provider-settlements/{id}/reconcile  (reconcileProviderSettlement, US-39: ADMIN, ACCOUNTANT)
- database/01_schema.sql (service_providers, provider_settlements)
- docs/PRODUCT_BACKLOG.md (US-39, AC-39.1)
"""

from datetime import date
from decimal import Decimal
import pytest
from sqlalchemy import select

from app.core.security import create_access_token, get_password_hash
from app.models.billing import BillingPeriod, Invoice, InvoiceItem
from app.models.fee import FeeType, ProviderSettlement, ServiceProvider
from app.models.property import Apartment, Household
from app.models.user import AuditLog, Role, User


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
def treasurer_headers(db_session):
    role = db_session.scalar(select(Role).where(Role.code == "TREASURER"))
    if not role:
        role = Role(id=3, code="TREASURER", name="Thủ quỹ")
        db_session.add(role)
        db_session.commit()

    user = db_session.scalar(select(User).where(User.username == "treasurer_us39"))
    if not user:
        user = User(
            username="treasurer_us39",
            password_hash=get_password_hash("TreasurerPass123!"),
            full_name="Thủ Quỹ US39",
            email="treasurer_us39@bluemoon.local",
            role_id=role.id,
            is_active=True,
            must_change_password=False,
        )
        db_session.add(user)
        db_session.commit()
    return make_headers(role="TREASURER", sub=str(user.id), username=user.username)


@pytest.fixture
def must_change_headers(db_session):
    user = db_session.scalar(select(User).where(User.username == "must_change_us39"))
    if not user:
        user = User(
            username="must_change_us39",
            password_hash=get_password_hash("ChangePass123!"),
            full_name="Đổi Mật Khẩu US39",
            email="must_change_us39@bluemoon.local",
            role_id=2,
            is_active=True,
            must_change_password=True,
        )
        db_session.add(user)
        db_session.commit()
    return make_headers(role="ACCOUNTANT", sub=str(user.id), username=user.username, must_change_password=True)


# ==============================================================================
# Dedicated Data Fixture with Complete FK-Ordered Cleanup
# ==============================================================================

@pytest.fixture
def us39_env(db_session):
    """Seed isolated providers, pass-through fee types, billing periods, invoices, and items."""
    apt = Apartment(code="APT_US39_01", floor=9, area_m2=80.0, status="ACTIVE")
    hh1 = Household(household_code="HH_US39_01", status="ACTIVE")
    hh2 = Household(household_code="HH_US39_02", status="ACTIVE")
    db_session.add_all([apt, hh1, hh2])
    db_session.flush()

    prov_elec = ServiceProvider(name="EVN US39", service_type="ELECTRIC", contact="19001288", is_active=True)
    prov_water = ServiceProvider(name="Nước Sạch US39", service_type="WATER", contact="02438293179", is_active=True)
    prov_inactive = ServiceProvider(name="NCC Ngừng US39", service_type="OTHER", is_active=False)
    db_session.add_all([prov_elec, prov_water, prov_inactive])
    db_session.flush()

    fee_elec_main = FeeType(
        code="FEE_US39_ELEC1",
        name="Điện sinh hoạt US39",
        fee_group="UTILITY",
        calc_method="METERED",
        unit_label="kWh",
        is_pass_through=True,
        provider_id=prov_elec.id,
        cycle="MONTHLY",
        status="ACTIVE",
    )
    fee_elec_extra = FeeType(
        code="FEE_US39_ELEC2",
        name="Phụ phí điện US39",
        fee_group="UTILITY",
        calc_method="PER_HOUSEHOLD",
        unit_label="hộ",
        is_pass_through=True,
        provider_id=prov_elec.id,
        cycle="MONTHLY",
        status="ACTIVE",
    )
    fee_water = FeeType(
        code="FEE_US39_WATER",
        name="Nước sạch US39",
        fee_group="UTILITY",
        calc_method="METERED",
        unit_label="m3",
        is_pass_through=True,
        provider_id=prov_water.id,
        cycle="MONTHLY",
        status="ACTIVE",
    )
    # Non-pass-through fee (must NEVER be included in provider settlements per AC-39.1)
    fee_mgt = FeeType(
        code="FEE_US39_MGT",
        name="Phí quản lý US39",
        fee_group="MANAGEMENT",
        calc_method="PER_M2",
        unit_label="m2",
        is_pass_through=False,
        provider_id=prov_elec.id,
        cycle="MONTHLY",
        status="ACTIVE",
    )
    db_session.add_all([fee_elec_main, fee_elec_extra, fee_water, fee_mgt])
    db_session.flush()

    period1 = BillingPeriod(period_month=date(2039, 1, 1), name="Kỳ 01/2039 US39", status="OPEN")
    period2 = BillingPeriod(period_month=date(2039, 2, 1), name="Kỳ 02/2039 US39", status="OPEN")
    db_session.add_all([period1, period2])
    db_session.flush()

    inv1 = Invoice(
        billing_period_id=period1.id,
        household_id=hh1.id,
        apartment_id=apt.id,
        apartment_area=Decimal("80.00"),
        fee_amount=Decimal("1000000"),
        discount_amount=Decimal("0"),
        previous_debt=Decimal("0"),
        credit_applied=Decimal("0"),
        total_due=Decimal("1000000"),
        paid_amount=Decimal("800000"),
        status="PARTIAL",
    )
    inv2 = Invoice(
        billing_period_id=period1.id,
        household_id=hh2.id,
        apartment_id=apt.id,
        apartment_area=Decimal("80.00"),
        fee_amount=Decimal("500000"),
        discount_amount=Decimal("0"),
        previous_debt=Decimal("0"),
        credit_applied=Decimal("0"),
        total_due=Decimal("500000"),
        paid_amount=Decimal("300000"),
        status="PARTIAL",
    )
    db_session.add_all([inv1, inv2])
    db_session.flush()

    # Period 1 collections:
    # - EVN (pass-through): 300k (inv1 elec1) + 50k (inv1 elec2) + 200k (inv2 elec1) = 550k
    # - Water (pass-through): 150k (inv1) + 100k (inv2) = 250k
    # - MGT (is_pass_through=False): 300k -> MUST BE EXCLUDED!
    item_inv1_elec1 = InvoiceItem(
        invoice_id=inv1.id, fee_type_id=fee_elec_main.id, quantity=100, unit_price=3000,
        gross_amount=300000, discount_amount=0, net_amount=300000, paid_amount=300000,
    )
    item_inv1_elec2 = InvoiceItem(
        invoice_id=inv1.id, fee_type_id=fee_elec_extra.id, quantity=1, unit_price=50000,
        gross_amount=50000, discount_amount=0, net_amount=50000, paid_amount=50000,
    )
    item_inv1_water = InvoiceItem(
        invoice_id=inv1.id, fee_type_id=fee_water.id, quantity=15, unit_price=10000,
        gross_amount=150000, discount_amount=0, net_amount=150000, paid_amount=150000,
    )
    item_inv1_mgt = InvoiceItem(
        invoice_id=inv1.id, fee_type_id=fee_mgt.id, quantity=80, unit_price=5000,
        gross_amount=400000, discount_amount=0, net_amount=400000, paid_amount=300000,
    )
    item_inv2_elec1 = InvoiceItem(
        invoice_id=inv2.id, fee_type_id=fee_elec_main.id, quantity=200, unit_price=2000,
        gross_amount=400000, discount_amount=0, net_amount=400000, paid_amount=200000,
    )
    item_inv2_water = InvoiceItem(
        invoice_id=inv2.id, fee_type_id=fee_water.id, quantity=10, unit_price=10000,
        gross_amount=100000, discount_amount=0, net_amount=100000, paid_amount=100000,
    )
    db_session.add_all([
        item_inv1_elec1, item_inv1_elec2, item_inv1_water, item_inv1_mgt,
        item_inv2_elec1, item_inv2_water,
    ])
    db_session.commit()

    created_provider_ids: list[int] = [prov_elec.id, prov_water.id, prov_inactive.id]
    created_fee_codes: list[str] = [fee_elec_main.code, fee_elec_extra.code, fee_water.code, fee_mgt.code]

    yield {
        "apt": apt,
        "hh1": hh1,
        "hh2": hh2,
        "prov_elec": prov_elec,
        "prov_water": prov_water,
        "prov_inactive": prov_inactive,
        "period1": period1,
        "period2": period2,
        "item_inv2_elec1": item_inv2_elec1,
        "created_provider_ids": created_provider_ids,
        "created_fee_codes": created_fee_codes,
    }

    # Cleanup in strict FK order
    period_ids = [period1.id, period2.id]
    inv_ids = list(db_session.scalars(select(Invoice.id).where(Invoice.billing_period_id.in_(period_ids))).all())
    if inv_ids:
        db_session.query(InvoiceItem).filter(InvoiceItem.invoice_id.in_(inv_ids)).delete(synchronize_session=False)
        db_session.query(Invoice).filter(Invoice.id.in_(inv_ids)).delete(synchronize_session=False)
    db_session.query(ProviderSettlement).filter(
        ProviderSettlement.billing_period_id.in_(period_ids)
    ).delete(synchronize_session=False)
    db_session.query(ProviderSettlement).filter(
        ProviderSettlement.provider_id.in_(created_provider_ids)
    ).delete(synchronize_session=False)
    db_session.query(BillingPeriod).filter(BillingPeriod.id.in_(period_ids)).delete(synchronize_session=False)
    db_session.query(FeeType).filter(FeeType.code.in_(created_fee_codes)).delete(synchronize_session=False)
    db_session.query(ServiceProvider).filter(ServiceProvider.id.in_(created_provider_ids)).delete(synchronize_session=False)
    db_session.query(Household).filter(Household.id.in_([hh1.id, hh2.id])).delete(synchronize_session=False)
    db_session.query(Apartment).filter(Apartment.id == apt.id).delete(synchronize_session=False)
    db_session.commit()


# ==============================================================================
# 1. AUTHENTICATION & RBAC TESTS (ALL 4 ENDPOINTS)
# ==============================================================================

class TestServiceProvidersRBAC:
    def test_unauthenticated_all_4_endpoints_return_401(self, client):
        calls = [
            ("GET", "/api/v1/service-providers", None),
            ("POST", "/api/v1/service-providers", {"name": "EVN", "service_type": "ELECTRIC"}),
            ("GET", "/api/v1/provider-settlements", None),
            ("POST", "/api/v1/provider-settlements/1/reconcile", {"amount_remitted": 1000, "remitted_date": "2026-12-01"}),
        ]
        for method, url, payload in calls:
            resp = client.request(method, url, json=payload)
            assert resp.status_code == 401
            assert resp.json()["code"] == "UNAUTHENTICATED"

    def test_must_change_password_blocked_403(self, client, must_change_headers):
        for url in ("/api/v1/service-providers", "/api/v1/provider-settlements"):
            resp = client.get(url, headers=must_change_headers)
            assert resp.status_code == 403
            assert resp.json()["code"] == "PASSWORD_CHANGE_REQUIRED"

    def test_treasurer_and_resident_forbidden_on_all_4_endpoints(
        self, client, treasurer_headers, resident_headers
    ):
        calls = [
            ("GET", "/api/v1/service-providers", None),
            ("POST", "/api/v1/service-providers", {"name": "EVN", "service_type": "ELECTRIC"}),
            ("GET", "/api/v1/provider-settlements", None),
            ("POST", "/api/v1/provider-settlements/1/reconcile", {"amount_remitted": 1000, "remitted_date": "2026-12-01"}),
        ]
        for headers in (treasurer_headers, resident_headers):
            for method, url, payload in calls:
                resp = client.request(method, url, json=payload, headers=headers)
                assert resp.status_code == 403
                assert resp.json()["code"] == "FORBIDDEN"

    def test_admin_and_accountant_allowed_on_list_endpoints(self, client, admin_headers, accountant_headers):
        for headers in (admin_headers, accountant_headers):
            assert client.get("/api/v1/service-providers", headers=headers).status_code == 200
            assert client.get("/api/v1/provider-settlements", headers=headers).status_code == 200


# ==============================================================================
# 2. SERVICE PROVIDERS CRUD & FEE TYPE INTEGRATION
# ==============================================================================

class TestServiceProvidersCatalog:
    def test_create_all_4_service_types_with_audit_log(self, client, db_session, us39_env, accountant_headers):
        for idx, stype in enumerate(("ELECTRIC", "WATER", "INTERNET", "OTHER"), start=1):
            resp = client.post(
                "/api/v1/service-providers",
                json={"name": f"  Nhà cung cấp {stype} {idx}  ", "service_type": stype, "contact": "  0900112233  "},
                headers=accountant_headers,
            )
            assert resp.status_code == 201
            body = resp.json()
            us39_env["created_provider_ids"].append(body["id"])
            assert body["name"] == f"Nhà cung cấp {stype} {idx}"
            assert body["service_type"] == stype
            assert body["contact"] == "0900112233"
            assert body["is_active"] is True

            audit = db_session.scalar(
                select(AuditLog).where(
                    AuditLog.action == "CREATE_SERVICE_PROVIDER",
                    AuditLog.entity_id == str(body["id"]),
                )
            )
            assert audit is not None

    def test_create_service_provider_validation_errors_400(self, client, admin_headers):
        for bad in (
            {"name": "", "service_type": "ELECTRIC"},
            {"name": "   ", "service_type": "WATER"},
            {"name": "EVN", "service_type": "GAS"},
            {"service_type": "ELECTRIC"},
        ):
            resp = client.post("/api/v1/service-providers", json=bad, headers=admin_headers)
            assert resp.status_code == 400
            assert resp.json()["code"] == "VALIDATION_ERROR"

    def test_list_service_providers_pagination(self, client, us39_env, admin_headers):
        resp = client.get("/api/v1/service-providers?page=1&page_size=2", headers=admin_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["page"] == 1
        assert data["page_size"] == 2
        assert data["total"] >= 3
        assert len(data["items"]) == 2

    def test_fee_type_cannot_attach_inactive_or_missing_provider(self, client, us39_env, accountant_headers):
        for bad_pid in (us39_env["prov_inactive"].id, 999999):
            resp = client.post(
                "/api/v1/fee-types",
                json={
                    "code": f"FEE_US39_BAD_{bad_pid}",
                    "name": "Thu hộ lỗi",
                    "fee_group": "UTILITY",
                    "calc_method": "PER_HOUSEHOLD",
                    "unit_label": "hộ",
                    "is_pass_through": True,
                    "provider_id": bad_pid,
                    "cycle": "MONTHLY",
                },
                headers=accountant_headers,
            )
            assert resp.status_code == 400
            assert resp.json()["code"] == "VALIDATION_ERROR"


# ==============================================================================
# 3. PROVIDER SETTLEMENTS SYNC, FILTERING & RECONCILIATION
# ==============================================================================

class TestProviderSettlements:
    def test_auto_sync_separates_providers_and_excludes_management_fees(self, client, us39_env, accountant_headers):
        p1 = us39_env["period1"]
        resp = client.get(f"/api/v1/provider-settlements?billing_period_id={p1.id}", headers=accountant_headers)
        assert resp.status_code == 200
        body = resp.json()
        assert body["total"] == 2

        by_pid = {it["provider_id"]: it for it in body["items"]}
        elec = by_pid[us39_env["prov_elec"].id]
        water = by_pid[us39_env["prov_water"].id]

        # EVN = 300k + 50k + 200k = 550k (300k management fee excluded per AC-39.1)
        assert elec["total_collected"] == 550000
        assert elec["amount_remitted"] == 0
        assert elec["status"] == "PENDING"
        assert elec["provider_name"] == "EVN US39"
        assert elec["billing_period_name"] == "Kỳ 01/2039 US39"

        # Water = 150k + 100k = 250k
        assert water["total_collected"] == 250000
        assert water["status"] == "PENDING"
        assert water["provider_name"] == "Nước Sạch US39"

    def test_reconcile_refreshes_latest_collection_locks_snapshot_and_logs_audit(
        self, client, db_session, us39_env, admin_headers
    ):
        p1 = us39_env["period1"]
        prov_elec = us39_env["prov_elec"]

        # Trigger initial sync (550k)
        r_init = client.get(
            f"/api/v1/provider-settlements?billing_period_id={p1.id}&provider_id={prov_elec.id}",
            headers=admin_headers,
        )
        sid = r_init.json()["items"][0]["id"]
        assert r_init.json()["items"][0]["total_collected"] == 550000

        # Simulate extra resident payment (+150k -> total 700k) right before reconcile
        item = db_session.get(InvoiceItem, us39_env["item_inv2_elec1"].id)
        item.paid_amount = Decimal("350000")
        db_session.commit()

        # Reconcile -> refreshes total_collected to 700k & transitions to RECONCILED
        r_rec = client.post(
            f"/api/v1/provider-settlements/{sid}/reconcile",
            json={"amount_remitted": 700000, "remitted_date": "2039-01-25", "note": "  UNC EVN #01  "},
            headers=admin_headers,
        )
        assert r_rec.status_code == 200
        rec_body = r_rec.json()
        assert rec_body["status"] == "RECONCILED"
        assert rec_body["total_collected"] == 700000
        assert rec_body["amount_remitted"] == 700000
        assert rec_body["remitted_date"] == "2039-01-25"
        assert rec_body["note"] == "UNC EVN #01"
        assert rec_body["provider_name"] == "EVN US39"

        # AuditLog recorded
        audit = db_session.scalar(
            select(AuditLog).where(
                AuditLog.action == "RECONCILE_PROVIDER_SETTLEMENT",
                AuditLog.entity_id == str(sid),
            )
        )
        assert audit is not None
        assert audit.old_value["status"] == "PENDING"
        assert audit.new_value["status"] == "RECONCILED"
        assert audit.new_value["amount_remitted"] == 700000

        # Snapshot remains locked even if paid_amount changes later
        item.paid_amount = Decimal("100000")
        db_session.commit()
        r_after = client.get(
            f"/api/v1/provider-settlements?billing_period_id={p1.id}&provider_id={prov_elec.id}",
            headers=admin_headers,
        )
        assert r_after.json()["items"][0]["total_collected"] == 700000

        # Re-reconciling -> 409 ALREADY_RECONCILED
        r_dup = client.post(
            f"/api/v1/provider-settlements/{sid}/reconcile",
            json={"amount_remitted": 700000, "remitted_date": "2039-01-26"},
            headers=admin_headers,
        )
        assert r_dup.status_code == 409
        assert r_dup.json()["code"] == "ALREADY_RECONCILED"

    def test_reconcile_validation_and_not_found(self, client, us39_env, accountant_headers):
        p1 = us39_env["period1"]
        sid = client.get(
            f"/api/v1/provider-settlements?billing_period_id={p1.id}",
            headers=accountant_headers,
        ).json()["items"][0]["id"]

        for bad in (
            {"amount_remitted": -1, "remitted_date": "2039-01-25"},
            {"amount_remitted": True, "remitted_date": "2039-01-25"},
            {"amount_remitted": 123.45, "remitted_date": "2039-01-25"},
            {"amount_remitted": 100000},
            {"remitted_date": "2039-01-25"},
        ):
            r = client.post(f"/api/v1/provider-settlements/{sid}/reconcile", json=bad, headers=accountant_headers)
            assert r.status_code == 400
            assert r.json()["code"] == "VALIDATION_ERROR"

        assert client.post(
            "/api/v1/provider-settlements/999999/reconcile",
            json={"amount_remitted": 0, "remitted_date": "2039-01-25"},
            headers=accountant_headers,
        ).status_code == 404

    def test_filter_provider_settlements_by_status_and_aliases(self, client, us39_env, admin_headers):
        p1 = us39_env["period1"]
        prov_water = us39_env["prov_water"]

        # Trigger sync and reconcile only Water
        r_water = client.get(
            f"/api/v1/provider-settlements?billing_period_id={p1.id}&provider_id={prov_water.id}",
            headers=admin_headers,
        )
        water_sid = r_water.json()["items"][0]["id"]
        client.post(
            f"/api/v1/provider-settlements/{water_sid}/reconcile",
            json={"amount_remitted": 250000, "remitted_date": "2039-01-28"},
            headers=admin_headers,
        )

        r_pending = client.get(
            f"/api/v1/provider-settlements?billing_period_id={p1.id}&status=PENDING",
            headers=admin_headers,
        )
        r_reconciled = client.get(
            f"/api/v1/provider-settlements?billing_period_id={p1.id}&status=RECONCILED",
            headers=admin_headers,
        )
        assert r_pending.json()["total"] == 1
        assert r_pending.json()["items"][0]["provider_id"] == us39_env["prov_elec"].id
        assert r_reconciled.json()["total"] == 1
        assert r_reconciled.json()["items"][0]["provider_id"] == prov_water.id

        # Invalid status -> 400
        assert client.get("/api/v1/provider-settlements?status=INVALID", headers=admin_headers).status_code == 400

        # Root and /api/v1 aliases match
        assert client.get("/service-providers", headers=admin_headers).json() == client.get(
            "/api/v1/service-providers", headers=admin_headers
        ).json()
        assert client.get(f"/provider-settlements?billing_period_id={p1.id}", headers=admin_headers).json() == client.get(
            f"/api/v1/provider-settlements?billing_period_id={p1.id}", headers=admin_headers
        ).json()

    def test_provider_settlements_includes_credit_applied_pass_through(
        self, client, db_session, us39_env, accountant_headers
    ):
        """BE-01: Khoản thu hộ được trừ bằng Invoice.credit_applied phải được tính vào total_collected của NCC."""
        p1 = us39_env["period1"]
        prov_elec = us39_env["prov_elec"]
        item_elec = us39_env["item_inv2_elec1"]

        # inv2 có item điện net=400k, cash paid=200k; thêm credit_applied=150k -> điện thu hộ tăng +150k (tổng EVN 550k -> 700k)
        inv2 = db_session.get(Invoice, item_elec.invoice_id)
        inv2.credit_applied = Decimal("150000")
        inv2.total_due = Decimal("350000")
        db_session.commit()

        r_sync = client.get(
            f"/api/v1/provider-settlements?billing_period_id={p1.id}&provider_id={prov_elec.id}",
            headers=accountant_headers,
        )
        assert r_sync.status_code == 200
        settlement = r_sync.json()["items"][0]
        assert settlement["total_collected"] == 700000

        r_rec = client.post(
            f"/api/v1/provider-settlements/{settlement['id']}/reconcile",
            json={"amount_remitted": 700000, "remitted_date": "2039-01-30"},
            headers=accountant_headers,
        )
        assert r_rec.status_code == 200
        assert r_rec.json()["total_collected"] == 700000
        assert r_rec.json()["status"] == "RECONCILED"
