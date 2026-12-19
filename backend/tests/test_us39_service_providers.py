"""
Test Suite for US-39 & CR-BE-06:
Quản lý Nhà cung cấp dịch vụ thu hộ (service_providers) & Đối soát theo tháng thu hộ (provider_settlements)
- Đồng bộ tách biệt từ utility_payments (`VALID`) & utility_bills (KHÔNG tính hóa đơn bắt buộc / biên lai đã hủy)
- Tạo bảng đối soát (/provider-settlements), Chốt đối soát (/reconcile), Xuất Excel (openpyxl) & PDF
"""

from datetime import date, datetime, timezone
from decimal import Decimal
import io
import pytest
from openpyxl import load_workbook
from sqlalchemy import delete, select

from app.models.billing import BillingPeriod, Invoice, InvoiceItem
from app.models.fee import FeeType, ProviderSettlement, ServiceProvider
from app.models.property import Apartment, ApartmentOccupancy, Household
from app.models.user import AuditLog
from app.models.utility import UtilityBill, UtilityPayment, UtilityPaymentAllocation
from tests.conftest import IS_POSTGRES_TEST


@pytest.fixture
def us39_env(db_session):
    """Seed NCC Điện/Nước/Ngừng hoạt động, khoản thu hộ + quản lý, UtilityBills & UtilityPayments."""
    apt = Apartment(code="APT_US39_01", address="Tầng 9, P901", floor=9, area_m2=80.0, status="ACTIVE")
    hh1 = Household(household_code="HH_US39_01", status="ACTIVE")
    hh2 = Household(household_code="HH_US39_02", status="ACTIVE")
    db_session.add_all([apt, hh1, hh2])
    db_session.flush()
    db_session.add(ApartmentOccupancy(apartment_id=apt.id, household_id=hh1.id, start_date=date(2025, 1, 1)))

    prov_elec = ServiceProvider(name="EVN US39", service_type="ELECTRIC", contact="19001288", is_active=True)
    prov_water = ServiceProvider(name="Nước Sạch US39", service_type="WATER", contact="02438293179", is_active=True)
    prov_inactive = ServiceProvider(name="NCC Ngừng US39", service_type="OTHER", is_active=False)
    db_session.add_all([prov_elec, prov_water, prov_inactive])
    db_session.flush()

    fee_elec = FeeType(
        code="FEE_US39_ELEC", name="Điện US39", fee_group="UTILITY", calc_method="METERED",
        unit_label="kWh", is_mandatory=True, is_pass_through=True, provider_id=prov_elec.id, status="ACTIVE",
    )
    fee_water = FeeType(
        code="FEE_US39_WATER", name="Nước US39", fee_group="UTILITY", calc_method="METERED",
        unit_label="m3", is_mandatory=True, is_pass_through=True, provider_id=prov_water.id, status="ACTIVE",
    )
    fee_mgt = FeeType(
        code="FEE_US39_MGT", name="Phí quản lý US39", fee_group="MANAGEMENT", calc_method="PER_M2",
        unit_label="m2", is_mandatory=True, is_pass_through=False, status="ACTIVE",
    )
    db_session.add_all([fee_elec, fee_water, fee_mgt])
    db_session.flush()

    b_month = date(2039, 1, 1)
    # Seed UtilityBills & UtilityPayments (VALID + CANCELLED).
    # Trên PG, trigger trg_utility_payment_allocations_apply tự cộng/trừ paid_amount nên khởi tạo paid=0 trước khi phân bổ rồi mới hủy.
    init_e1_paid, init_e1_status = (Decimal("0"), "UNPAID") if IS_POSTGRES_TEST else (Decimal("350000"), "PAID")
    init_e2_paid, init_e2_status = (Decimal("0"), "UNPAID") if IS_POSTGRES_TEST else (Decimal("200000"), "PARTIAL")
    init_w1_paid, init_w1_status = (Decimal("0"), "UNPAID") if IS_POSTGRES_TEST else (Decimal("250000"), "PAID")
    ub_e1 = UtilityBill(
        household_id=hh1.id, provider_id=prov_elec.id, fee_type_id=fee_elec.id,
        service_type="ELECTRIC", billing_month=b_month, amount=Decimal("350000"), paid_amount=init_e1_paid, status=init_e1_status,
    )
    ub_e2 = UtilityBill(
        household_id=hh2.id, provider_id=prov_elec.id, fee_type_id=fee_elec.id,
        service_type="ELECTRIC", billing_month=b_month, amount=Decimal("400000"), paid_amount=init_e2_paid, status=init_e2_status,
    )
    ub_w1 = UtilityBill(
        household_id=hh1.id, provider_id=prov_water.id, fee_type_id=fee_water.id,
        service_type="WATER", billing_month=b_month, amount=Decimal("250000"), paid_amount=init_w1_paid, status=init_w1_status,
    )
    db_session.add_all([ub_e1, ub_e2, ub_w1])
    db_session.flush()

    now = datetime.now(timezone.utc)
    up_e1 = UtilityPayment(
        receipt_no="TH39000001", household_id=hh1.id, provider_id=prov_elec.id,
        billing_month=b_month, paid_at=now, amount=Decimal("350000"), method="CASH",
        collected_by=3, status="VALID", idempotency_key="us39-up-e1",
    )
    up_e2 = UtilityPayment(
        receipt_no="TH39000002", household_id=hh2.id, provider_id=prov_elec.id,
        billing_month=b_month, paid_at=now, amount=Decimal("200000"), method="BANK_TRANSFER",
        collected_by=2, status="VALID", idempotency_key="us39-up-e2", note="CK hộ 2",
    )
    up_e_canc = UtilityPayment(
        receipt_no="TH39000003", household_id=hh2.id, provider_id=prov_elec.id,
        billing_month=b_month, paid_at=now, amount=Decimal("100000"), method="CASH",
        collected_by=3,
        status="VALID" if IS_POSTGRES_TEST else "CANCELLED",
        idempotency_key="us39-up-e3-canc",
        cancel_reason=None if IS_POSTGRES_TEST else "Thu nhầm",
        cancelled_by=None if IS_POSTGRES_TEST else 2,
        cancelled_at=None if IS_POSTGRES_TEST else now,
    )
    up_w1 = UtilityPayment(
        receipt_no="TH39000004", household_id=hh1.id, provider_id=prov_water.id,
        billing_month=b_month, paid_at=now, amount=Decimal("250000"), method="CASH",
        collected_by=3, status="VALID", idempotency_key="us39-up-w1",
    )
    db_session.add_all([up_e1, up_e2, up_e_canc, up_w1])
    db_session.flush()

    db_session.add_all([
        UtilityPaymentAllocation(utility_payment_id=up_e1.id, utility_bill_id=ub_e1.id, amount=Decimal("350000")),
        UtilityPaymentAllocation(utility_payment_id=up_e2.id, utility_bill_id=ub_e2.id, amount=Decimal("200000")),
        UtilityPaymentAllocation(utility_payment_id=up_e_canc.id, utility_bill_id=ub_e2.id, amount=Decimal("100000")),
        UtilityPaymentAllocation(utility_payment_id=up_w1.id, utility_bill_id=ub_w1.id, amount=Decimal("250000")),
    ])
    db_session.flush()
    if IS_POSTGRES_TEST:
        up_e_canc.status = "CANCELLED"
        up_e_canc.cancel_reason = "Thu nhầm"
        up_e_canc.cancelled_by = 2
        up_e_canc.cancelled_at = now
        db_session.flush()

    # Hóa đơn bắt buộc không thu hộ (không được lẫn vào đối soát thu hộ)
    bp = BillingPeriod(period_month=b_month, name="Kỳ 01/2039 MGT", due_date=date(2039, 1, 25), status="OPEN")
    db_session.add(bp)
    db_session.flush()
    inv = Invoice(
        billing_period_id=bp.id, household_id=hh1.id, apartment_id=apt.id,
        apartment_area=Decimal("80"), fee_amount=Decimal("300000"), discount_amount=Decimal("0"),
        previous_debt=Decimal("0"), credit_applied=Decimal("0"), total_due=Decimal("300000"),
        paid_amount=Decimal("300000"), status="PAID",
    )
    db_session.add(inv)
    db_session.flush()
    db_session.add(InvoiceItem(
        invoice_id=inv.id, fee_type_id=fee_mgt.id, quantity=Decimal("80"),
        unit_price=Decimal("3750"), gross_amount=Decimal("300000"),
        discount_amount=Decimal("0"), net_amount=Decimal("300000"), paid_amount=Decimal("300000"),
    ))
    db_session.commit()

    created_provider_ids = [prov_elec.id, prov_water.id, prov_inactive.id]
    created_fee_codes = [fee_elec.code, fee_water.code, fee_mgt.code]

    yield {
        "hh1": hh1, "hh2": hh2,
        "b_month": b_month,
        "prov_elec": prov_elec, "prov_water": prov_water, "prov_inactive": prov_inactive,
        "ub_e2": ub_e2, "fee_elec": fee_elec,
        "created_provider_ids": created_provider_ids,
    }

    if IS_POSTGRES_TEST:
        return
    db_session.rollback()
    db_session.execute(delete(AuditLog).where(AuditLog.entity_type.in_(("SERVICE_PROVIDER", "PROVIDER_SETTLEMENT"))))
    db_session.execute(delete(UtilityPaymentAllocation))
    db_session.execute(delete(UtilityPayment))
    db_session.execute(delete(ProviderSettlement))
    db_session.execute(delete(UtilityBill))
    db_session.execute(delete(InvoiceItem).where(InvoiceItem.invoice_id == inv.id))
    db_session.execute(delete(Invoice).where(Invoice.id == inv.id))
    db_session.execute(delete(BillingPeriod).where(BillingPeriod.id == bp.id))
    db_session.execute(delete(FeeType).where(FeeType.code.in_(created_fee_codes)))
    db_session.execute(delete(ServiceProvider).where(ServiceProvider.id.in_(created_provider_ids)))
    db_session.execute(delete(ApartmentOccupancy).where(ApartmentOccupancy.apartment_id == apt.id))
    db_session.execute(delete(Household).where(Household.id.in_([hh1.id, hh2.id])))
    db_session.execute(delete(Apartment).where(Apartment.id == apt.id))
    db_session.commit()


class TestServiceProvidersCatalog:
    def test_bqt_and_accountant_read_only_and_create_all_types(
        self, client, db_session, us39_env, auth_headers_bqt, auth_headers_accountant
    ):
        for headers in (auth_headers_bqt, auth_headers_accountant):
            assert client.get("/api/v1/service-providers", headers=headers).status_code == 200
            assert client.get("/api/v1/provider-settlements", headers=headers).status_code == 200

        # BQT không được tạo NCC
        assert client.post(
            "/api/v1/service-providers",
            json={"name": "BQT Blocked", "service_type": "ELECTRIC"},
            headers=auth_headers_bqt,
        ).status_code == 403

        for idx, stype in enumerate(("ELECTRIC", "WATER", "INTERNET", "OTHER"), start=1):
            resp = client.post(
                "/api/v1/service-providers",
                json={"name": f"  Nhà cung cấp {stype} {idx}  ", "service_type": stype, "contact": "  0900112233  "},
                headers=auth_headers_accountant,
            )
            assert resp.status_code == 201
            body = resp.json()
            us39_env["created_provider_ids"].append(body["id"])
            assert body["name"] == f"Nhà cung cấp {stype} {idx}"
            assert body["service_type"] == stype and body["contact"] == "0900112233"
            assert db_session.scalar(select(AuditLog).where(
                AuditLog.action == "CREATE_SERVICE_PROVIDER", AuditLog.entity_id == str(body["id"])
            )) is not None

        for bad in ({"name": "", "service_type": "ELECTRIC"}, {"name": "EVN", "service_type": "GAS"}, {"service_type": "ELECTRIC"}):
            r = client.post("/api/v1/service-providers", json=bad, headers=auth_headers_accountant)
            assert r.status_code == 400 and r.json()["code"] == "VALIDATION_ERROR"

    def test_fee_type_cannot_attach_inactive_or_missing_provider(self, client, us39_env, auth_headers_accountant):
        for bad_pid in (us39_env["prov_inactive"].id, 999999):
            resp = client.post("/api/v1/fee-types", json={
                "code": f"FEE_US39_BAD_{bad_pid}", "name": "Thu hộ lỗi",
                "fee_group": "UTILITY", "calc_method": "PER_HOUSEHOLD",
                "unit_label": "hộ", "is_pass_through": True, "provider_id": bad_pid, "cycle": "MONTHLY",
            }, headers=auth_headers_accountant)
            assert resp.status_code == 400 and resp.json()["code"] == "VALIDATION_ERROR"


class TestProviderSettlements:
    def test_auto_sync_from_utility_payments_and_exports_xlsx_pdf(self, client, us39_env, auth_headers_accountant):
        """AC-39.1: Đối soát tự động cộng VALID UtilityPayment theo (provider_id, billing_month), loại trừ CANCELLED & quản lý."""
        b_str = us39_env["b_month"].isoformat()
        resp = client.get(f"/api/v1/provider-settlements?billing_month={b_str}", headers=auth_headers_accountant)
        assert resp.status_code == 200
        body = resp.json()
        assert body["total"] == 2

        by_pid = {it["provider_id"]: it for it in body["items"]}
        elec = by_pid[us39_env["prov_elec"].id]
        water = by_pid[us39_env["prov_water"].id]
        # EVN = 350k + 200k = 550k (100k CANCELLED & 300k quản lý bị loại)
        assert elec["total_collected"] == 550000 and elec["status"] == "PENDING"
        assert water["total_collected"] == 250000 and water["status"] == "PENDING"

        # Xuất Excel & PDF đối soát (parse XLSX thực tế bằng openpyxl)
        r_xlsx = client.get(f"/api/v1/provider-settlements?billing_month={b_str}&format=xlsx", headers=auth_headers_accountant)
        assert r_xlsx.status_code == 200
        wb = load_workbook(io.BytesIO(r_xlsx.content))
        ws = wb.active
        sheet_vals = [str(v) for row in ws.iter_rows(values_only=True) for v in row if v is not None]
        assert any("EVN US39" in s for s in sheet_vals)

        r_pdf = client.get(f"/api/v1/provider-settlements?billing_month={b_str}&format=pdf", headers=auth_headers_accountant)
        assert r_pdf.status_code == 200 and r_pdf.content.startswith(b"%PDF")

    def test_create_settlement_reconcile_locks_snapshot_and_filters(
        self, client, db_session, us39_env, auth_headers_accountant
    ):
        b_str = us39_env["b_month"].isoformat()
        prov_elec = us39_env["prov_elec"]
        prov_water = us39_env["prov_water"]

        # Trigger sync -> EVN = 550k
        r_init = client.get(f"/api/v1/provider-settlements?billing_month={b_str}&provider_id={prov_elec.id}", headers=auth_headers_accountant)
        sid = r_init.json()["items"][0]["id"]
        assert r_init.json()["items"][0]["total_collected"] == 550000

        # POST /provider-settlements trùng (provider_id, billing_month) -> 409 DUPLICATE_SETTLEMENT
        assert client.post(
            "/api/v1/provider-settlements",
            json={"provider_id": prov_elec.id, "billing_month": b_str},
            headers=auth_headers_accountant,
        ).status_code == 409

        # Phát sinh thêm khoản thu VALID +150k ngay trước khi reconcile -> tổng lên 700k
        up_extra = UtilityPayment(
            receipt_no="TH39000005", household_id=us39_env["hh2"].id, provider_id=prov_elec.id,
            billing_month=us39_env["b_month"], paid_at=datetime.now(timezone.utc),
            amount=Decimal("150000"), method="CASH", collected_by=3, status="VALID", idempotency_key="us39-up-extra",
        )
        db_session.add(up_extra)
        db_session.flush()
        db_session.add(UtilityPaymentAllocation(
            utility_payment_id=up_extra.id, utility_bill_id=us39_env["ub_e2"].id, amount=Decimal("150000")
        ))
        db_session.commit()

        # Reconcile -> chốt 700k & khóa snapshot RECONCILED
        r_rec = client.post(
            f"/api/v1/provider-settlements/{sid}/reconcile",
            json={"amount_remitted": 700000, "remitted_date": "2039-01-25", "note": "  UNC EVN #01  "},
            headers=auth_headers_accountant,
        )
        assert r_rec.status_code == 200
        assert r_rec.json()["status"] == "RECONCILED" and r_rec.json()["total_collected"] == 700000
        assert r_rec.json()["note"] == "UNC EVN #01"

        assert db_session.scalar(select(AuditLog).where(
            AuditLog.action == "RECONCILE_PROVIDER_SETTLEMENT", AuditLog.entity_id == str(sid)
        )) is not None

        # Dù biên lai sau đó bị đổi trong DB, bản đã RECONCILED vẫn giữ nguyên 700k
        up_extra.status = "CANCELLED"
        up_extra.cancel_reason = "Sửa sau đối soát"
        up_extra.cancelled_by = 2
        up_extra.cancelled_at = datetime.now(timezone.utc)
        db_session.commit()
        r_after = client.get(f"/api/v1/provider-settlements?billing_month={b_str}&provider_id={prov_elec.id}", headers=auth_headers_accountant)
        assert r_after.json()["items"][0]["total_collected"] == 700000

        # Reconcile lại -> 409 ALREADY_RECONCILED
        r_dup = client.post(
            f"/api/v1/provider-settlements/{sid}/reconcile",
            json={"amount_remitted": 700000, "remitted_date": "2039-01-26"},
            headers=auth_headers_accountant,
        )
        assert r_dup.status_code == 409 and r_dup.json()["code"] == "ALREADY_RECONCILED"

        # Lọc PENDING (Water) vs RECONCILED (EVN) & prefix /api/v1 bắt buộc
        assert client.get(f"/api/v1/provider-settlements?billing_month={b_str}&status=PENDING", headers=auth_headers_accountant).json()["items"][0]["provider_id"] == prov_water.id
        assert client.get(f"/api/v1/provider-settlements?billing_month={b_str}&status=RECONCILED", headers=auth_headers_accountant).json()["items"][0]["provider_id"] == prov_elec.id
        assert client.get("/api/v1/provider-settlements?status=INVALID", headers=auth_headers_accountant).status_code == 400
        assert client.get("/service-providers", headers=auth_headers_accountant).status_code == 404
        assert client.get(f"/provider-settlements?billing_month={b_str}", headers=auth_headers_accountant).status_code == 404


def test_create_service_provider_duplicate_name_returns_409(client, auth_headers_accountant):
    """AC-39.1: Trùng tên nhà cung cấp (không phân biệt hoa thường) trả về 409 DUPLICATE_PROVIDER."""
    r1 = client.post(
        "/api/v1/service-providers",
        json={"name": "EVN Hoan Kiem QA", "service_type": "ELECTRIC", "contact": "024-1111"},
        headers=auth_headers_accountant,
    )
    assert r1.status_code == 201

    r2 = client.post(
        "/api/v1/service-providers",
        json={"name": "  evn hoan kiem qa  ", "service_type": "ELECTRIC", "contact": "024-2222"},
        headers=auth_headers_accountant,
    )
    assert r2.status_code == 409
    assert r2.json()["code"] == "DUPLICATE_PROVIDER"
