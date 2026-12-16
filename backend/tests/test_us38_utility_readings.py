"""
Test Suite for US-38 & CR-BE-06 Utility Separation:
- Nhập & sửa chỉ số điện/nước (GET/POST /utility-readings, PATCH /utility-readings/{id})
- Gói dịch vụ thu hộ cố định (/utility-subscriptions)
- Tổng hợp hóa đơn thu hộ (/utility-bills/generate, GET /utility-bills)
- Thu hộ & biên lai TH... (/utility-payments, /receipt, /cancel)
"""

from datetime import date
from decimal import Decimal
import re
import pytest
from sqlalchemy import delete, select, text

from app.models.billing import HouseholdCreditLedger, UtilityReading
from app.models.fee import FeeRate, FeeType, ProviderSettlement, ServiceProvider
from app.models.property import Apartment, ApartmentOccupancy, Household
from app.models.user import AuditLog, User
from app.models.utility import UtilityBill, UtilityPayment, UtilityPaymentAllocation, UtilitySubscription
from tests.conftest import IS_POSTGRES_TEST


_TH_RE = re.compile(r"^TH\d{8}$")


@pytest.fixture(autouse=True)
def clean_us38_tables(db_session):
    """Dọn sạch dữ liệu thu hộ theo đúng thứ tự khóa ngoại trước và sau mỗi test."""
    def _cleanup():
        if IS_POSTGRES_TEST:
            return
        db_session.rollback()
        db_session.execute(delete(AuditLog).where(
            AuditLog.entity_type.in_(("UTILITY_READING", "UTILITY_SUBSCRIPTION", "UTILITY_BILL", "UTILITY_PAYMENT", "PROVIDER_SETTLEMENT"))
        ))
        db_session.execute(delete(UtilityPaymentAllocation))
        db_session.execute(delete(UtilityPayment))
        db_session.execute(delete(ProviderSettlement))
        db_session.execute(delete(UtilityBill))
        db_session.execute(delete(UtilitySubscription))
        db_session.execute(delete(UtilityReading))
        db_session.execute(delete(FeeRate))
        db_session.execute(delete(FeeType).where(FeeType.code.like("FEE_US38_%")))
        db_session.execute(delete(ServiceProvider).where(ServiceProvider.name.like("%US38%")))
        db_session.execute(delete(ApartmentOccupancy))
        db_session.execute(delete(Household).where(Household.household_code.like("HH_US38_%")))
        db_session.execute(delete(Apartment).where(Apartment.code.like("APT_US38_%")))
        db_session.commit()

    _cleanup()
    yield
    _cleanup()


@pytest.fixture
def utility_env(db_session):
    """Thiết lập 3 hộ (2 ACTIVE, 1 INACTIVE), NCC Điện/Nước/Internet và biểu giá đồng giá/bậc thang."""
    apt1 = Apartment(code="APT_US38_01", address="Tầng 1, P101", floor=1, area_m2=Decimal("80"), status="ACTIVE")
    apt2 = Apartment(code="APT_US38_02", address="Tầng 1, P102", floor=1, area_m2=Decimal("70"), status="ACTIVE")
    db_session.add_all([apt1, apt2])
    db_session.flush()

    hh1 = Household(household_code="HH_US38_01", status="ACTIVE", contact_phone="0938000001")
    hh2 = Household(household_code="HH_US38_02", status="ACTIVE", contact_phone="0938000002")
    hh_inactive = Household(household_code="HH_US38_OFF", status="INACTIVE", contact_phone="0938000003")
    db_session.add_all([hh1, hh2, hh_inactive])
    db_session.flush()

    db_session.add_all([
        ApartmentOccupancy(apartment_id=apt1.id, household_id=hh1.id, start_date=date(2025, 1, 1)),
        ApartmentOccupancy(apartment_id=apt2.id, household_id=hh2.id, start_date=date(2025, 1, 1)),
    ])

    prov_elec = ServiceProvider(name="EVN US38", service_type="ELECTRIC", is_active=True)
    prov_water = ServiceProvider(name="Nước US38", service_type="WATER", is_active=True)
    prov_net = ServiceProvider(name="FPT US38", service_type="INTERNET", is_active=True)
    db_session.add_all([prov_elec, prov_water, prov_net])
    db_session.flush()

    ft_elec = FeeType(
        code="FEE_US38_ELEC", name="Tiền điện sinh hoạt", fee_group="UTILITY",
        calc_method="METERED", unit_label="kWh", is_mandatory=True, is_pass_through=True,
        provider_id=prov_elec.id, status="ACTIVE",
    )
    ft_water = FeeType(
        code="FEE_US38_WATER", name="Tiền nước bậc thang", fee_group="UTILITY",
        calc_method="METERED", unit_label="m³", is_mandatory=True, is_pass_through=True,
        provider_id=prov_water.id, status="ACTIVE",
    )
    ft_net = FeeType(
        code="FEE_US38_NET", name="Internet Cáp Quang", fee_group="UTILITY",
        calc_method="PER_HOUSEHOLD", unit_label="tháng", is_mandatory=True, is_pass_through=True,
        provider_id=prov_net.id, status="ACTIVE",
    )
    ft_mgt = FeeType(
        code="FEE_US38_MGT", name="Phí quản lý (không thu hộ)", fee_group="MANAGEMENT",
        calc_method="PER_M2", unit_label="m²", is_mandatory=True, is_pass_through=False, status="ACTIVE",
    )
    ft_no_rate = FeeType(
        code="FEE_US38_NORATE", name="Thu hộ chưa có giá", fee_group="UTILITY",
        calc_method="METERED", unit_label="kWh", is_mandatory=True, is_pass_through=True,
        provider_id=prov_elec.id, status="ACTIVE",
    )
    db_session.add_all([ft_elec, ft_water, ft_net, ft_mgt, ft_no_rate])
    db_session.flush()

    # Điện: tháng 1-5/2026 = 2.000đ, từ 01/06/2026 = 2.500đ
    # Nước bậc thang từ 01/01/2026: bậc 1 (0..10m3 = 8.000đ), bậc 2 (10.. = 12.000đ)
    db_session.add_all([
        FeeRate(fee_type_id=ft_elec.id, unit_price=Decimal("2000"), effective_from=date(2026, 1, 1), effective_to=date(2026, 5, 31)),
        FeeRate(fee_type_id=ft_elec.id, unit_price=Decimal("2500"), effective_from=date(2026, 6, 1), effective_to=None),
        FeeRate(
            fee_type_id=ft_water.id, unit_price=None,
            tier_rates=[
                {"tier_order": 1, "from_qty": 0, "to_qty": 10, "unit_price": 8000},
                {"tier_order": 2, "from_qty": 10, "to_qty": None, "unit_price": 12000},
            ],
            effective_from=date(2026, 1, 1), effective_to=None,
        ),
        FeeRate(fee_type_id=ft_net.id, unit_price=Decimal("220000"), effective_from=date(2026, 1, 1)),
    ])
    db_session.commit()

    return {
        "hh1_id": hh1.id, "hh2_id": hh2.id, "hh_inactive_id": hh_inactive.id,
        "prov_elec_id": prov_elec.id, "prov_water_id": prov_water.id, "prov_net_id": prov_net.id,
        "ft_elec_id": ft_elec.id, "ft_water_id": ft_water.id, "ft_net_id": ft_net.id,
        "ft_mgt_id": ft_mgt.id, "ft_no_rate_id": ft_no_rate.id,
    }


def test_create_reading_auto_flat_rate_historical_override_decimals_and_audit(
    client, db_session, auth_headers_accountant, auth_headers_bqt, utility_env
):
    """AC-38.1: Tính tiêu thụ, áp đúng đơn giá lịch sử, hỗ trợ số thập phân, tiêu thụ=0, ghi đè unit_price & AuditLog."""
    # 1. Tháng 11/2026 -> đơn giá hiện hành 2.500 đ/kWh: 150 * 2.500 = 375.000 đ
    r1 = client.post("/api/v1/utility-readings", json={
        "household_id": utility_env["hh1_id"], "fee_type_id": utility_env["ft_elec_id"],
        "billing_month": "2026-11-01", "previous_index": 100.0, "current_index": 250.0,
    }, headers=auth_headers_accountant)
    assert r1.status_code == 201
    d1 = r1.json()
    assert d1["consumption"] == 150.0 and d1["unit_price"] == 2500 and d1["amount"] == 375000
    assert d1["household_code"] == "HH_US38_01" and d1["fee_name"] == "Tiền điện sinh hoạt"

    # BQT được quyền đọc danh sách
    r_bqt = client.get(f"/api/v1/utility-readings?billing_month=2026-11-01", headers=auth_headers_bqt)
    assert r_bqt.status_code == 200 and r_bqt.json()["total"] == 1

    # AuditLog
    audit = db_session.scalar(select(AuditLog).where(
        AuditLog.entity_type == "UTILITY_READING", AuditLog.action == "CREATE_UTILITY_READING", AuditLog.entity_id == str(d1["id"])
    ))
    assert audit is not None and audit.user_id == 2 and audit.new_value["amount"] == 375000

    # 2. Tháng 03/2026 (lịch sử) -> đơn giá 2.000 đ/kWh: 100 * 2.000 = 200.000 đ
    r_hist = client.post("/api/v1/utility-readings", json={
        "household_id": utility_env["hh1_id"], "fee_type_id": utility_env["ft_elec_id"],
        "billing_month": "2026-03-01", "previous_index": 0, "current_index": 100,
    }, headers=auth_headers_accountant)
    assert r_hist.status_code == 201 and r_hist.json()["unit_price"] == 2000 and r_hist.json()["amount"] == 200000

    # 3. Số thập phân + ghi đè đơn giá & tiêu thụ = 0 + số lớn (999900 -> 999999.9)
    r_dec = client.post("/api/v1/utility-readings", json={
        "household_id": utility_env["hh2_id"], "fee_type_id": utility_env["ft_elec_id"],
        "billing_month": "2026-11-01", "previous_index": 12.5, "current_index": 25.3, "unit_price": 3000,
    }, headers=auth_headers_accountant)
    assert r_dec.status_code == 201 and r_dec.json()["consumption"] == pytest.approx(12.8) and r_dec.json()["amount"] == 38400

    r_zero = client.post("/api/v1/utility-readings", json={
        "household_id": utility_env["hh2_id"], "fee_type_id": utility_env["ft_elec_id"],
        "billing_month": "2026-10-01", "previous_index": 999900, "current_index": 999900,
    }, headers=auth_headers_accountant)
    assert r_zero.status_code == 201 and r_zero.json()["consumption"] == 0.0 and r_zero.json()["amount"] == 0


def test_tiered_water_tariff_and_validation_conflicts(client, auth_headers_accountant, utility_env):
    """AC-38.3 / D-15: Biểu giá bậc thang lũy tiến & kiểm tra toàn bộ điều kiện lỗi 400/404/409."""
    # Nước bậc thang: 15 m3 = 10 * 8.000 + 5 * 12.000 = 80.000 + 60.000 = 140.000 đ
    r_tier = client.post("/api/v1/utility-readings", json={
        "household_id": utility_env["hh1_id"], "fee_type_id": utility_env["ft_water_id"],
        "billing_month": "2026-11-01", "previous_index": 50, "current_index": 65,
    }, headers=auth_headers_accountant)
    assert r_tier.status_code == 201
    dt = r_tier.json()
    assert dt["consumption"] == 15.0 and dt["amount"] == 140000 and len(dt["tier_breakdown"]) == 2
    assert dt["tier_breakdown"][0]["amount"] == 80000 and dt["tier_breakdown"][1]["amount"] == 60000

    # Trùng chỉ số cùng hộ + khoản thu + tháng -> 409 DUPLICATE_READING
    r_dup = client.post("/api/v1/utility-readings", json={
        "household_id": utility_env["hh1_id"], "fee_type_id": utility_env["ft_water_id"],
        "billing_month": "2026-11-01", "previous_index": 50, "current_index": 70,
    }, headers=auth_headers_accountant)
    assert r_dup.status_code == 409 and r_dup.json()["code"] == "DUPLICATE_READING"

    # current < previous hoặc billing_month != day 1 -> 400
    assert client.post("/api/v1/utility-readings", json={
        "household_id": utility_env["hh1_id"], "fee_type_id": utility_env["ft_elec_id"],
        "billing_month": "2026-11-01", "previous_index": 200, "current_index": 100,
    }, headers=auth_headers_accountant).status_code == 400
    assert client.post("/api/v1/utility-readings", json={
        "household_id": utility_env["hh1_id"], "fee_type_id": utility_env["ft_elec_id"],
        "billing_month": "2026-11-15", "previous_index": 10, "current_index": 20,
    }, headers=auth_headers_accountant).status_code == 400

    # 404 household/fee_type, 409 INVALID_FEE_TYPE_METHOD, thiếu đơn giá 400/422
    assert client.post("/api/v1/utility-readings", json={
        "household_id": 999999, "fee_type_id": utility_env["ft_elec_id"],
        "billing_month": "2026-11-01", "previous_index": 10, "current_index": 20,
    }, headers=auth_headers_accountant).status_code == 404
    assert client.post("/api/v1/utility-readings", json={
        "household_id": utility_env["hh1_id"], "fee_type_id": 999999,
        "billing_month": "2026-11-01", "previous_index": 10, "current_index": 20,
    }, headers=auth_headers_accountant).status_code == 404
    r_bad_ft = client.post("/api/v1/utility-readings", json={
        "household_id": utility_env["hh1_id"], "fee_type_id": utility_env["ft_mgt_id"],
        "billing_month": "2026-11-01", "previous_index": 10, "current_index": 20,
    }, headers=auth_headers_accountant)
    assert r_bad_ft.status_code == 409 and r_bad_ft.json()["code"] == "INVALID_FEE_TYPE_METHOD"
    r_no_rate = client.post("/api/v1/utility-readings", json={
        "household_id": utility_env["hh1_id"], "fee_type_id": utility_env["ft_no_rate_id"],
        "billing_month": "2026-11-01", "previous_index": 10, "current_index": 20,
    }, headers=auth_headers_accountant)
    assert r_no_rate.status_code == 409 and r_no_rate.json()["code"] == "TARIFF_NOT_CONFIGURED"


def test_patch_utility_reading_and_list_filters(client, db_session, auth_headers_accountant, utility_env):
    """Kiểm tra PATCH /utility-readings/{id} (current/prev/both/price/AuditLog/400/404) & bộ lọc phân trang."""
    r = client.post("/api/v1/utility-readings", json={
        "household_id": utility_env["hh1_id"], "fee_type_id": utility_env["ft_elec_id"],
        "billing_month": "2026-11-01", "previous_index": 100, "current_index": 200,
    }, headers=auth_headers_accountant)
    rid = r.json()["id"]

    # Sửa current_index -> 240 (140 * 2500 = 350.000 đ)
    p1 = client.patch(f"/api/v1/utility-readings/{rid}", json={"current_index": 240}, headers=auth_headers_accountant)
    assert p1.status_code == 200 and p1.json()["amount"] == 350000

    # Sửa cả hai & unit_price
    p2 = client.patch(
        f"/api/v1/utility-readings/{rid}",
        json={"previous_index": 110, "current_index": 210, "unit_price": 3000},
        headers=auth_headers_accountant,
    )
    assert p2.status_code == 200 and p2.json()["consumption"] == 100.0 and p2.json()["amount"] == 300000
    assert client.patch(f"/api/v1/utility-readings/{rid}", json={"current_index": 50}, headers=auth_headers_accountant).status_code == 400
    assert client.patch("/api/v1/utility-readings/999999", json={"current_index": 50}, headers=auth_headers_accountant).status_code == 404

    audit = db_session.scalar(select(AuditLog).where(
        AuditLog.entity_type == "UTILITY_READING", AuditLog.action == "UPDATE_UTILITY_READING", AuditLog.entity_id == str(rid)
    ))
    assert audit is not None

    # Lọc rỗng & phân trang
    assert client.get("/api/v1/utility-readings?billing_month=2039-09-01", headers=auth_headers_accountant).json()["total"] == 0
    r_list = client.get(
        f"/api/v1/utility-readings?provider_id={utility_env['prov_elec_id']}&page=1&page_size=5",
        headers=auth_headers_accountant,
    )
    assert r_list.status_code == 200 and r_list.json()["total"] == 1


def test_cr_be_06_full_utility_lifecycle_subscriptions_bills_payments_and_cancel(
    client, db_session, auth_headers_accountant, auth_headers_treasurer, utility_env
):
    """Kiểm tra toàn bộ luồng thu hộ tách biệt: Subscriptions -> Generate Bills -> TH Payment -> Receipt PDF -> Cancel & Lock."""
    hh1 = utility_env["hh1_id"]
    month = "2026-11-01"

    # 1. Tạo reading bậc thang Nước (140k) + đăng ký Internet cố định (220k)
    r_water = client.post("/api/v1/utility-readings", json={
        "household_id": hh1, "fee_type_id": utility_env["ft_water_id"],
        "billing_month": month, "previous_index": 10, "current_index": 25,
    }, headers=auth_headers_accountant)
    assert r_water.status_code == 201 and r_water.json()["amount"] == 140000

    # Hộ INACTIVE không được đăng ký gói cước
    assert client.post("/api/v1/utility-subscriptions", json={
        "household_id": utility_env["hh_inactive_id"], "provider_id": utility_env["prov_net_id"],
        "fee_type_id": utility_env["ft_net_id"], "effective_from": "2026-01-01",
    }, headers=auth_headers_accountant).status_code == 409

    r_sub = client.post("/api/v1/utility-subscriptions", json={
        "household_id": hh1, "provider_id": utility_env["prov_net_id"],
        "fee_type_id": utility_env["ft_net_id"], "package_name": "Fiber 150Mbps", "effective_from": "2026-01-01",
    }, headers=auth_headers_accountant)
    assert r_sub.status_code == 201 and r_sub.json()["monthly_fee"] == 220000
    assert client.get(f"/api/v1/utility-subscriptions?household_id={hh1}", headers=auth_headers_accountant).json()["total"] == 1

    # 2. Sinh hóa đơn thu hộ tháng 11/2026 -> 2 hóa đơn (Nước 140k + Internet 220k = 360k)
    r_gen = client.post("/api/v1/utility-bills/generate", json={
        "billing_month": month, "due_date": "2026-11-25",
    }, headers=auth_headers_accountant)
    assert r_gen.status_code == 200 and r_gen.json()["bills_created"] == 2 and r_gen.json()["total_amount"] == 360000
    # Sinh lại cùng tháng -> 409 DUPLICATE_UTILITY_BILL
    assert client.post("/api/v1/utility-bills/generate", json={"billing_month": month}, headers=auth_headers_accountant).status_code == 409

    bills = client.get(f"/api/v1/utility-bills?household_id={hh1}", headers=auth_headers_treasurer).json()["items"]
    bill_water = next(b for b in bills if b["provider_id"] == utility_env["prov_water_id"])
    assert bill_water["tier_breakdown"] is not None and len(bill_water["tier_breakdown"]) == 2

    # 3. Thu hộ tiền nước một phần (80k / 140k) + kiểm tra khóa PATCH chỉ số
    pay_payload = {
        "household_id": hh1, "provider_id": utility_env["prov_water_id"],
        "amount": 80000, "method": "CASH", "note": "Thu hộ nước đợt 1",
        "allocations": [{"utility_bill_id": bill_water["id"], "amount": 80000}],
    }
    # ACCOUNTANT dùng CASH -> 403; thiếu Idempotency-Key -> 400
    assert client.post("/api/v1/utility-payments", json=pay_payload, headers={**auth_headers_accountant, "Idempotency-Key": "util-idem-acc1"}).status_code == 403
    assert client.post("/api/v1/utility-payments", json=pay_payload, headers=auth_headers_treasurer).status_code == 400

    r_pay = client.post("/api/v1/utility-payments", json=pay_payload, headers={**auth_headers_treasurer, "Idempotency-Key": "util-idem-pay-01"})
    assert r_pay.status_code == 201
    up = r_pay.json()
    assert _TH_RE.match(up["receipt_no"]) and up["status"] == "VALID"

    # Idempotency replay -> 200 cùng biên lai; payload khác -> 409 IDEMPOTENCY_KEY_REUSED
    assert client.post("/api/v1/utility-payments", json=pay_payload, headers={**auth_headers_treasurer, "Idempotency-Key": "util-idem-pay-01"}).status_code == 200
    assert client.post("/api/v1/utility-payments", json={**pay_payload, "amount": 90000}, headers={**auth_headers_treasurer, "Idempotency-Key": "util-idem-pay-01"}).status_code == 409

    # Đã phát sinh thanh toán -> không sửa được chỉ số (409 UTILITY_BILL_ALREADY_PAID)
    r_locked = client.patch(f"/api/v1/utility-readings/{r_water.json()['id']}", json={"current_index": 30}, headers=auth_headers_accountant)
    assert r_locked.status_code == 409 and r_locked.json()["code"] == "UTILITY_BILL_ALREADY_PAID"

    # Tách bạch sổ cái số dư có bắt buộc
    assert db_session.scalars(select(HouseholdCreditLedger).where(HouseholdCreditLedger.household_id == hh1)).all() == []

    # 4. In biên lai PDF TH... (lần 1 & lần 2 BẢN SAO), hủy biên lai -> hoàn nợ hóa đơn -> chặn in lại 409
    r_pdf1 = client.get(f"/api/v1/utility-payments/{up['id']}/receipt", headers=auth_headers_treasurer)
    assert r_pdf1.status_code == 200 and r_pdf1.content.startswith(b"%PDF") and r_pdf1.headers["x-receipt-print-count"] == "1"
    r_pdf2 = client.get(f"/api/v1/utility-payments/{up['id']}/receipt", headers=auth_headers_accountant)
    assert r_pdf2.status_code == 200 and r_pdf2.headers["x-receipt-print-count"] == "2"

    r_canc = client.post(
        f"/api/v1/utility-payments/{up['id']}/cancel",
        json={"cancel_reason": "Thu nhầm số tiền nước"},
        headers=auth_headers_accountant,
    )
    assert r_canc.status_code == 200 and r_canc.json()["status"] == "CANCELLED"
    r_pdf_canc = client.get(f"/api/v1/utility-payments/{up['id']}/receipt", headers=auth_headers_accountant)
    assert r_pdf_canc.status_code == 409 and r_pdf_canc.json()["code"] == "PAYMENT_CANCELLED"
