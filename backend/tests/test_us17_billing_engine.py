"""
Test Suite for User Story US-17: Động cơ tạo kỳ thu & Tính phí tự động (Billing Engine).

Specification & Standards:
- docs/openapi.yaml:
  - POST/GET /billing-periods, GET /billing-periods/{id}
  - POST /billing-periods/{id}/generate, POST /billing-periods/{id}/close
  - GET /invoices, GET /invoices/{id}
- AC-17.1: Tổng phải nộp = Σ(Phí kỳ này - Miễn giảm) + Nợ cũ - Số dư có.
- NFR-005: Chạy xong 1.000 hộ <= 10 giây.
"""

import time
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest
from sqlalchemy import select, text

from app.core.security import create_access_token
from app.models.billing import BillingPeriod, Invoice, InvoiceItem, UtilityReading
from app.models.fee import FeeExemption, FeeRate, FeeType
from app.models.property import Apartment, ApartmentOccupancy, Household
from app.models.user import AuditLog, User
from app.models.vehicle import Vehicle
from tests.conftest import IS_POSTGRES_TEST

US17_HOUSEHOLD_CODES = (
    "HH_US17_FULL",
    "HH_US17_AREA_ONLY",
    "HH_US17_VEHICLE_ONLY",
    "HH_US17_UTILITY_ONLY",
    "HH_US17_EXEMPTION_PCT",
    "HH_US17_EXEMPTION_AMT",
    "HH_US17_DEBT",
    "HH_US17_EMPTY",
)
US17_FEE_CODES = (
    "FEE_US17_MGT",
    "FEE_US17_MOTO",
    "FEE_US17_CAR",
    "FEE_US17_BIKE",
    "FEE_US17_ELEC",
    "FEE_US17_WATER",
    "FEE_US17_FIXED",
)


@pytest.fixture(autouse=True)
def clean_us17_tables(db_session):
    """Dọn dẹp sạch sẽ dữ liệu của suite test US-17 trước và sau mỗi test."""
    def _cleanup():
        if IS_POSTGRES_TEST:
            return
        db_session.query(AuditLog).filter(
            AuditLog.entity_type.in_(("BILLING_PERIOD", "INVOICE", "UTILITY_READING"))
        ).delete(synchronize_session=False)
        db_session.query(InvoiceItem).delete(synchronize_session=False)
        db_session.query(Invoice).delete(synchronize_session=False)
        db_session.query(UtilityReading).delete(synchronize_session=False)
        db_session.query(BillingPeriod).delete(synchronize_session=False)
        db_session.query(FeeExemption).delete(synchronize_session=False)
        db_session.query(FeeRate).delete(synchronize_session=False)
        db_session.query(FeeType).filter(FeeType.code.in_(US17_FEE_CODES)).delete(synchronize_session=False)
        db_session.query(Vehicle).delete(synchronize_session=False)
        for tbl in ("apartment_occupancies", "resident_members", "residents", "households", "apartments"):
            try:
                db_session.execute(text(f"DELETE FROM {tbl}"))
            except Exception:
                pass
        db_session.commit()

    _cleanup()
    yield
    _cleanup()


@pytest.fixture
def setup_us17_environment(db_session):
    """
    Thiết lập môi trường đa dạng cho US-17:
    - 7 Căn hộ, 8 Hộ gia đình (riêng HH_US17_EMPTY không gắn căn hộ để kiểm chứng CHECK > 0)
    - 7 Khoản thu (Quản lý m2, Xe máy/Ô tô/Xe đạp, Điện, Nước, An ninh cố định)
    - Biểu giá chuẩn hiệu lực từ 01/01/2026 và 2 chính sách miễn giảm (50% và 200.000đ)
    """
    apts = [
        Apartment(code="APT_US17_101", address="Tầng 1, Bluemoon", floor=1, area_m2=Decimal("80.00"), status="ACTIVE"),
        Apartment(code="APT_US17_102", address="Tầng 1, Bluemoon", floor=1, area_m2=Decimal("100.00"), status="ACTIVE"),
        Apartment(code="APT_US17_103", address="Tầng 1, Bluemoon", floor=2, area_m2=Decimal("65.50"), status="ACTIVE"),
        Apartment(code="APT_US17_104", address="Tầng 1, Bluemoon", floor=2, area_m2=Decimal("120.00"), status="ACTIVE"),
        Apartment(code="APT_US17_201", address="Tầng 1, Bluemoon", floor=3, area_m2=Decimal("50.00"), status="ACTIVE"),
        Apartment(code="APT_US17_202", address="Tầng 1, Bluemoon", floor=3, area_m2=Decimal("50.00"), status="ACTIVE"),
        Apartment(code="APT_US17_203", address="Tầng 1, Bluemoon", floor=3, area_m2=Decimal("50.00"), status="ACTIVE"),
    ]
    db_session.add_all(apts)
    db_session.flush()

    households = {code: Household(household_code=code, status="ACTIVE") for code in US17_HOUSEHOLD_CODES}
    db_session.add_all(households.values())
    db_session.flush()

    occ_map = [
        (apts[0], "HH_US17_FULL"),
        (apts[1], "HH_US17_AREA_ONLY"),
        (apts[2], "HH_US17_EXEMPTION_PCT"),
        (apts[3], "HH_US17_DEBT"),
        (apts[4], "HH_US17_VEHICLE_ONLY"),
        (apts[5], "HH_US17_UTILITY_ONLY"),
        (apts[6], "HH_US17_EXEMPTION_AMT"),
    ]
    db_session.add_all([
        ApartmentOccupancy(apartment_id=apt.id, household_id=households[code].id, start_date=date(2025, 1, 1))
        for apt, code in occ_map
    ])
    db_session.flush()

    ft_mgt = FeeType(code="FEE_US17_MGT", name="Phí quản lý vận hành", fee_group="MANAGEMENT", calc_method="PER_M2", unit_label="m²", status="ACTIVE")
    ft_moto = FeeType(code="FEE_US17_MOTO", name="Phí gửi xe máy", fee_group="PARKING", calc_method="PER_VEHICLE", vehicle_type="MOTORBIKE", unit_label="xe", status="ACTIVE")
    ft_car = FeeType(code="FEE_US17_CAR", name="Phí gửi ô tô", fee_group="PARKING", calc_method="PER_VEHICLE", vehicle_type="CAR", unit_label="xe", status="ACTIVE")
    ft_bike = FeeType(code="FEE_US17_BIKE", name="Phí gửi xe đạp", fee_group="PARKING", calc_method="PER_VEHICLE", vehicle_type="BICYCLE", unit_label="xe", status="ACTIVE")
    ft_elec = FeeType(code="FEE_US17_ELEC", name="Tiền điện", fee_group="UTILITY", calc_method="METERED", is_pass_through=True, unit_label="kWh", status="ACTIVE")
    ft_water = FeeType(code="FEE_US17_WATER", name="Tiền nước", fee_group="UTILITY", calc_method="METERED", is_pass_through=True, unit_label="m³", status="ACTIVE")
    ft_fixed = FeeType(code="FEE_US17_FIXED", name="Phí an ninh trật tự", fee_group="OTHER", calc_method="PER_HOUSEHOLD", unit_label="hộ", status="ACTIVE")
    db_session.add_all([ft_mgt, ft_moto, ft_car, ft_bike, ft_elec, ft_water, ft_fixed])
    db_session.flush()

    db_session.add_all([
        FeeRate(fee_type_id=ft_mgt.id, unit_price=Decimal("10000.00"), effective_from=date(2026, 1, 1)),
        FeeRate(fee_type_id=ft_moto.id, unit_price=Decimal("70000.00"), effective_from=date(2026, 1, 1)),
        FeeRate(fee_type_id=ft_car.id, unit_price=Decimal("1200000.00"), effective_from=date(2026, 1, 1)),
        FeeRate(fee_type_id=ft_bike.id, unit_price=Decimal("30000.00"), effective_from=date(2026, 1, 1)),
        FeeRate(fee_type_id=ft_elec.id, unit_price=Decimal("2500.00"), effective_from=date(2026, 1, 1)),
        FeeRate(fee_type_id=ft_water.id, unit_price=Decimal("15000.00"), effective_from=date(2026, 1, 1)),
        FeeRate(fee_type_id=ft_fixed.id, unit_price=Decimal("50000.00"), effective_from=date(2026, 1, 1)),
    ])
    db_session.flush()

    db_session.add_all([
        Vehicle(household_id=households["HH_US17_FULL"].id, plate_number="29A-11111", vehicle_type="MOTORBIKE", status="ACTIVE"),
        Vehicle(household_id=households["HH_US17_FULL"].id, plate_number="29A-22222", vehicle_type="MOTORBIKE", status="ACTIVE"),
        Vehicle(household_id=households["HH_US17_FULL"].id, plate_number="30F-99999", vehicle_type="CAR", status="ACTIVE"),
        Vehicle(household_id=households["HH_US17_VEHICLE_ONLY"].id, plate_number="29B-33333", vehicle_type="MOTORBIKE", status="ACTIVE"),
        Vehicle(household_id=households["HH_US17_VEHICLE_ONLY"].id, plate_number="XD-001", vehicle_type="BICYCLE", status="ACTIVE"),
        Vehicle(household_id=households["HH_US17_VEHICLE_ONLY"].id, plate_number="XD-002", vehicle_type="BICYCLE", status="ACTIVE"),
        Vehicle(household_id=households["HH_US17_EXEMPTION_AMT"].id, plate_number="30A-88888", vehicle_type="CAR", status="ACTIVE"),
    ])
    db_session.flush()

    db_session.add_all([
        FeeExemption(
            household_id=households["HH_US17_EXEMPTION_PCT"].id,
            fee_type_id=ft_mgt.id,
            discount_type="PERCENT",
            discount_value=Decimal("50.00"),
            valid_from=date(2026, 1, 1),
            status="ACTIVE",
            reason="Gia đình chính sách giảm 50% phí dịch vụ",
        ),
        FeeExemption(
            household_id=households["HH_US17_EXEMPTION_AMT"].id,
            fee_type_id=ft_car.id,
            discount_type="AMOUNT",
            discount_value=Decimal("200000.00"),
            valid_from=date(2026, 1, 1),
            status="ACTIVE",
            reason="Khuyến mại cư dân mới giảm 200.000 đ",
        ),
    ])
    db_session.commit()

    return {
        "households": households,
        "fee_types": {
            "mgt": ft_mgt,
            "moto": ft_moto,
            "car": ft_car,
            "bike": ft_bike,
            "elec": ft_elec,
            "water": ft_water,
            "fixed": ft_fixed,
        },
    }


# ==============================================================================
# 1. Phân quyền RBAC & Bảo mật (AC-17.1)
# ==============================================================================

def test_rbac_billing_period_access_matrix(
    client, auth_headers_accountant, auth_headers_treasurer, auth_headers_resident_101
):
    """AC-17.1: ACCOUNTANT được truy cập; TREASURER/RESIDENT bị 403; chưa đăng nhập bị 401 trên 5 endpoint kỳ thu."""
    assert client.get("/api/v1/billing-periods", headers=auth_headers_accountant).status_code == 200
    res_create = client.post(
        "/api/v1/billing-periods",
        json={"period_month": "2026-05-01", "due_date": "2026-05-25", "name": "Kỳ thu tháng 05/2026 - RBAC"},
        headers=auth_headers_accountant,
    )
    assert res_create.status_code in (201, 409)

    endpoints = [
        ("GET", "/api/v1/billing-periods", None),
        ("POST", "/api/v1/billing-periods", {"due_date": "2026-06-20", "period_month": "2026-06-01", "name": "Kỳ 6"}),
        ("GET", "/api/v1/billing-periods/1", None),
        ("POST", "/api/v1/billing-periods/1/generate", None),
        ("POST", "/api/v1/billing-periods/1/close", None),
    ]
    for headers, expected in (
        (auth_headers_treasurer, 403),
        (auth_headers_resident_101, 403),
        ({}, 401),
    ):
        for method, path, body in endpoints:
            res = client.request(method, path, json=body, headers=headers)
            assert res.status_code == expected, f"{method} {path} -> {res.status_code} != {expected}"


def test_rbac_password_change_required_blocked(client, db_session):
    """AC-17.1: Tài khoản có must_change_password=True bị chặn 403 PASSWORD_CHANGE_REQUIRED."""
    user = db_session.get(User, 2)
    assert user is not None
    orig_flag = user.must_change_password
    user.must_change_password = True
    db_session.commit()

    try:
        token = create_access_token({
            "sub": str(user.id),
            "username": user.username,
            "role": "ACCOUNTANT",
            "must_change_password": True,
        })
        res = client.get("/api/v1/billing-periods", headers={"Authorization": f"Bearer {token}"})
        assert res.status_code == 403
        assert res.json().get("code") == "PASSWORD_CHANGE_REQUIRED"
    finally:
        user.must_change_password = orig_flag
        db_session.commit()


# ==============================================================================
# 2. Quản lý kỳ thu (CRUD Lifecycle & Validations, AC-17.1)
# ==============================================================================

def test_create_billing_period_draft_and_audit_log(client, auth_headers_accountant, db_session):
    """AC-17.1: Tạo kỳ thu mới ở trạng thái DRAFT và ghi AuditLog CREATE_BILLING_PERIOD."""
    payload = {
        "period_month": "2026-07-01",
        "due_date": "2026-07-25",
        "name": "Kỳ thu phí dịch vụ tháng 07/2026",
    }
    res = client.post("/api/v1/billing-periods", json=payload, headers=auth_headers_accountant)
    assert res.status_code == 201
    data = res.json()
    assert data["period_month"] == "2026-07-01"
    assert data["name"] == payload["name"]
    assert data["due_date"] == "2026-07-25"
    assert data["status"] == "DRAFT"
    assert data["generated_at"] is None
    assert data["closed_at"] is None

    audit = db_session.scalar(
        select(AuditLog).where(
            AuditLog.entity_type == "BILLING_PERIOD",
            AuditLog.entity_id == str(data["id"]),
            AuditLog.action == "CREATE_BILLING_PERIOD",
        )
    )
    assert audit is not None
    assert audit.user_id == 2


@pytest.mark.parametrize(
    "payload",
    [
        {"due_date": "2026-08-20", "period_month": "2026-08-15", "name": "Kỳ thu ngày 15 không hợp lệ"},
        {"period_month": "2026-09-01", "name": "Kỳ thu thiếu hạn nộp"},
    ],
    ids=["not_first_day_of_month", "missing_due_date"],
)
def test_create_billing_period_validation_errors_400(client, auth_headers_accountant, payload):
    """AC-17.1: Ngày bắt đầu kỳ không phải ngày 1 hoặc thiếu due_date bị từ chối 400."""
    res = client.post("/api/v1/billing-periods", json=payload, headers=auth_headers_accountant)
    assert res.status_code == 400


def test_create_duplicate_period_month_returns_409(client, auth_headers_accountant):
    """AC-17.1: Tạo trùng kỳ thu trong cùng tháng trả 409 DUPLICATE_PERIOD."""
    payload = {"due_date": "2026-10-20", "period_month": "2026-10-01", "name": "Kỳ thu tháng 10/2026"}
    assert client.post("/api/v1/billing-periods", json=payload, headers=auth_headers_accountant).status_code == 201
    res_dup = client.post("/api/v1/billing-periods", json=payload, headers=auth_headers_accountant)
    assert res_dup.status_code == 409
    assert res_dup.json().get("code") == "DUPLICATE_PERIOD"


def test_get_and_list_billing_periods_filters_and_404(client, auth_headers_accountant, db_session):
    """AC-17.1: Tra cứu chi tiết (404 khi không tồn tại), phân trang và lọc theo status, year."""
    res_create = client.post(
        "/api/v1/billing-periods",
        json={"due_date": "2026-12-20", "period_month": "2026-12-01", "name": "Kỳ thu tháng 12/2026"},
        headers=auth_headers_accountant,
    )
    period_id = res_create.json()["id"]

    res_get = client.get(f"/api/v1/billing-periods/{period_id}", headers=auth_headers_accountant)
    assert res_get.status_code == 200
    assert res_get.json()["id"] == period_id
    assert res_get.json()["status"] == "DRAFT"

    res_404 = client.get("/api/v1/billing-periods/99999", headers=auth_headers_accountant)
    assert res_404.status_code == 404
    assert res_404.json().get("code") == "NOT_FOUND"

    db_session.add_all([
        BillingPeriod(due_date=date(2026, 3, 15), period_month=date(2025, 11, 1), name="Kỳ 11/2025", status="CLOSED"),
        BillingPeriod(due_date=date(2026, 3, 15), period_month=date(2025, 12, 1), name="Kỳ 12/2025", status="OPEN"),
        BillingPeriod(due_date=date(2026, 3, 15), period_month=date(2026, 1, 1), name="Kỳ 01/2026", status="DRAFT"),
    ])
    db_session.commit()

    res_page = client.get("/api/v1/billing-periods?page=1&page_size=2", headers=auth_headers_accountant)
    assert res_page.status_code == 200
    assert len(res_page.json()["items"]) == 2
    assert res_page.json()["total"] >= 4

    res_closed = client.get("/api/v1/billing-periods?status=CLOSED", headers=auth_headers_accountant)
    assert res_closed.status_code == 200
    closed_items = res_closed.json()["items"]
    assert len(closed_items) >= 1
    assert all(it["status"] == "CLOSED" for it in closed_items)

    res_year = client.get("/api/v1/billing-periods?year=2025", headers=auth_headers_accountant)
    assert res_year.status_code == 200
    items_2025 = res_year.json()["items"]
    assert len(items_2025) == 2
    assert all(it["period_month"].startswith("2025") for it in items_2025)


# ==============================================================================
# 3. Động cơ tính phí tự động (POST /billing-periods/{id}/generate, AC-17.1)
# ==============================================================================

def test_generate_invoices_guard_errors(client, auth_headers_accountant, db_session, setup_us17_environment):
    """AC-17.1: Chặn tính phí cho kỳ không tồn tại (404), đã chốt (409 PERIOD_CLOSED), hoặc đã có thu (409 PERIOD_HAS_PAYMENTS)."""
    res_404 = client.post("/api/v1/billing-periods/99999/generate", headers=auth_headers_accountant)
    assert res_404.status_code == 404
    assert res_404.json().get("code") == "NOT_FOUND"

    closed_period = BillingPeriod(
        due_date=date(2026, 3, 15),
        period_month=date(2026, 2, 1),
        name="Kỳ đã chốt",
        status="CLOSED",
        closed_at=datetime.now(timezone.utc),
    )
    paid_period = BillingPeriod(
        due_date=date(2026, 3, 15),
        period_month=date(2026, 3, 1),
        name="Kỳ thu tháng 3",
        status="OPEN",
    )
    db_session.add_all([closed_period, paid_period])
    db_session.flush()
    db_session.add(Invoice(
        billing_period_id=paid_period.id,
        household_id=setup_us17_environment["households"]["HH_US17_FULL"].id,
        apartment_area=Decimal("80.00"),
        fee_amount=Decimal("1000000"),
        total_due=Decimal("1000000"),
        paid_amount=Decimal("500000"),
        status="PARTIAL",
    ))
    db_session.commit()

    res_closed = client.post(f"/api/v1/billing-periods/{closed_period.id}/generate", headers=auth_headers_accountant)
    assert res_closed.status_code == 409
    assert res_closed.json().get("code") == "PERIOD_CLOSED"

    res_paid = client.post(f"/api/v1/billing-periods/{paid_period.id}/generate", headers=auth_headers_accountant)
    assert res_paid.status_code == 409
    assert res_paid.json().get("code") == "PERIOD_HAS_PAYMENTS"


def test_generate_invoices_standard_formula_and_household_profiles(
    client, auth_headers_accountant, setup_us17_environment
):
    """AC-17.1: Tính đúng công thức chuẩn cho hộ đầy đủ, chỉ diện tích, chỉ xe và bỏ qua hộ không có căn hộ."""
    res_period = client.post(
        "/api/v1/billing-periods",
        json={
            "due_date": (date.today() + timedelta(days=30)).isoformat(),
            "period_month": "2026-04-01",
            "name": "Kỳ thu tháng 04/2026",
        },
        headers=auth_headers_accountant,
    )
    period_id = res_period.json()["id"]

    res_gen = client.post(f"/api/v1/billing-periods/{period_id}/generate", headers=auth_headers_accountant)
    assert res_gen.status_code == 200
    assert res_gen.json()["households_processed"] >= 8
    assert res_gen.json()["invoices_created"] >= 7

    hh_map = setup_us17_environment["households"]
    ft_map = setup_us17_environment["fee_types"]

    # HH_US17_FULL: 80m2*10k + 2*70k + 1.2M + 50k = 2.190.000 đ
    res_full = client.get(
        f"/api/v1/invoices?billing_period_id={period_id}&household_id={hh_map['HH_US17_FULL'].id}",
        headers=auth_headers_accountant,
    )
    inv_full = res_full.json()["items"][0]
    assert inv_full["fee_amount"] == 2190000
    assert inv_full["discount_amount"] == 0
    assert inv_full["previous_debt"] == 0
    assert inv_full["credit_applied"] == 0
    assert inv_full["total_due"] == 2190000
    assert inv_full["status"] == "UNPAID"

    detail_items = client.get(f"/api/v1/invoices/{inv_full['id']}", headers=auth_headers_accountant).json()["items"]
    assert len(detail_items) == 4
    fee_map = {it["fee_type_id"]: it for it in detail_items}
    assert fee_map[ft_map["mgt"].id]["gross_amount"] == 800000
    assert fee_map[ft_map["moto"].id]["gross_amount"] == 140000
    assert fee_map[ft_map["car"].id]["gross_amount"] == 1200000
    assert fee_map[ft_map["fixed"].id]["gross_amount"] == 50000

    # HH_US17_AREA_ONLY: 100m2*10k + 50k = 1.050.000 đ
    inv_area = client.get(
        f"/api/v1/invoices?billing_period_id={period_id}&household_id={hh_map['HH_US17_AREA_ONLY'].id}",
        headers=auth_headers_accountant,
    ).json()["items"][0]
    assert inv_area["fee_amount"] == 1050000
    assert inv_area["total_due"] == 1050000

    # HH_US17_VEHICLE_ONLY: 50m2*10k + 70k + 2*30k + 50k = 680.000 đ
    inv_veh = client.get(
        f"/api/v1/invoices?billing_period_id={period_id}&household_id={hh_map['HH_US17_VEHICLE_ONLY'].id}",
        headers=auth_headers_accountant,
    ).json()["items"][0]
    assert inv_veh["apartment_area"] == 50.0
    assert inv_veh["fee_amount"] == 680000
    assert inv_veh["total_due"] == 680000

    # HH_US17_EMPTY: không gắn căn hộ -> bỏ qua an toàn theo CHECK (apartment_area > 0)
    res_empty = client.get(
        f"/api/v1/invoices?billing_period_id={period_id}&household_id={hh_map['HH_US17_EMPTY'].id}",
        headers=auth_headers_accountant,
    )
    assert res_empty.status_code == 200
    assert res_empty.json()["items"] == []


def test_generate_invoices_excludes_utility_readings(
    client, auth_headers_accountant, db_session, setup_us17_environment
):
    """AC-17.1: Hóa đơn bắt buộc loại trừ chỉ số điện/nước thu hộ (UtilityReading)."""
    res_period = client.post(
        "/api/v1/billing-periods",
        json={"due_date": "2026-07-20", "period_month": "2026-07-01", "name": "Kỳ thu tháng 07/2026"},
        headers=auth_headers_accountant,
    )
    period_id = res_period.json()["id"]

    hh_util = setup_us17_environment["households"]["HH_US17_UTILITY_ONLY"]
    ft_elec = setup_us17_environment["fee_types"]["elec"]
    ft_water = setup_us17_environment["fee_types"]["water"]
    db_session.add_all([
        UtilityReading(
            household_id=hh_util.id,
            fee_type_id=ft_elec.id,
            billing_month=date(2026, 7, 1),
            previous_index=Decimal("100.000"),
            current_index=Decimal("250.000"),
            unit_price=Decimal("2500.00"),
            amount=Decimal("375000.00"),
        ),
        UtilityReading(
            household_id=hh_util.id,
            fee_type_id=ft_water.id,
            billing_month=date(2026, 7, 1),
            previous_index=Decimal("50.000"),
            current_index=Decimal("70.000"),
            unit_price=Decimal("15000.00"),
            amount=Decimal("300000.00"),
        ),
    ])
    db_session.commit()

    assert client.post(f"/api/v1/billing-periods/{period_id}/generate", headers=auth_headers_accountant).status_code == 200

    inv = client.get(
        f"/api/v1/invoices?billing_period_id={period_id}&household_id={hh_util.id}",
        headers=auth_headers_accountant,
    ).json()["items"][0]
    assert inv["fee_amount"] == 550000
    assert inv["total_due"] == 550000

    item_fee_ids = {it["fee_type_id"] for it in client.get(f"/api/v1/invoices/{inv['id']}", headers=auth_headers_accountant).json()["items"]}
    assert ft_elec.id not in item_fee_ids
    assert ft_water.id not in item_fee_ids


def test_generate_invoices_exemptions_percent_and_amount(client, auth_headers_accountant, setup_us17_environment):
    """AC-17.1: Áp dụng đúng miễn giảm PERCENT (50% phí QL 65.5m2) và AMOUNT (200.000đ phí ô tô)."""
    res_period = client.post(
        "/api/v1/billing-periods",
        json={"due_date": "2026-08-20", "period_month": "2026-08-01", "name": "Kỳ thu tháng 08/2026"},
        headers=auth_headers_accountant,
    )
    period_id = res_period.json()["id"]
    assert client.post(f"/api/v1/billing-periods/{period_id}/generate", headers=auth_headers_accountant).status_code == 200

    hh_map = setup_us17_environment["households"]

    # PERCENT: 65.5m2 * 10k = 655k (giảm 50% = 327.5k) + 50k = 705k -> nộp 377.5k
    inv_pct = client.get(
        f"/api/v1/invoices?billing_period_id={period_id}&household_id={hh_map['HH_US17_EXEMPTION_PCT'].id}",
        headers=auth_headers_accountant,
    ).json()["items"][0]
    assert inv_pct["fee_amount"] == 705000
    assert inv_pct["discount_amount"] == 327500
    assert inv_pct["total_due"] == 377500

    # AMOUNT: 500k QL + 1.2M ô tô (giảm 200k) + 50k an ninh = 1.75M -> nộp 1.55M
    inv_amt = client.get(
        f"/api/v1/invoices?billing_period_id={period_id}&household_id={hh_map['HH_US17_EXEMPTION_AMT'].id}",
        headers=auth_headers_accountant,
    ).json()["items"][0]
    assert inv_amt["fee_amount"] == 1750000
    assert inv_amt["discount_amount"] == 200000
    assert inv_amt["total_due"] == 1550000


def test_generate_invoices_accumulates_previous_debt(
    client, auth_headers_accountant, db_session, setup_us17_environment
):
    """AC-17.1: Cộng dồn chính xác nợ cũ chưa thanh toán từ kỳ trước vào total_due kỳ mới."""
    p_old = BillingPeriod(due_date=date(2026, 3, 15), period_month=date(2026, 1, 1), name="Kỳ 01/2026 Cũ", status="CLOSED")
    db_session.add(p_old)
    db_session.flush()

    hh_debt = setup_us17_environment["households"]["HH_US17_DEBT"]
    db_session.add(Invoice(
        billing_period_id=p_old.id,
        household_id=hh_debt.id,
        apartment_area=Decimal("120.00"),
        fee_amount=Decimal("1200000"),
        discount_amount=Decimal("0"),
        previous_debt=Decimal("0"),
        credit_applied=Decimal("0"),
        total_due=Decimal("1200000"),
        paid_amount=Decimal("0"),
        status="UNPAID",
    ))
    db_session.commit()

    res_period = client.post(
        "/api/v1/billing-periods",
        json={"due_date": "2026-02-20", "period_month": "2026-02-01", "name": "Kỳ thu tháng 02/2026"},
        headers=auth_headers_accountant,
    )
    period_id = res_period.json()["id"]
    assert client.post(f"/api/v1/billing-periods/{period_id}/generate", headers=auth_headers_accountant).status_code == 200

    inv = client.get(
        f"/api/v1/invoices?billing_period_id={period_id}&household_id={hh_debt.id}",
        headers=auth_headers_accountant,
    ).json()["items"][0]
    assert inv["fee_amount"] == 1250000
    assert inv["previous_debt"] == 1200000
    assert inv["total_due"] == 2450000


def test_generate_invoices_idempotent_status_and_audit_log(
    client, auth_headers_accountant, db_session, setup_us17_environment
):
    """AC-17.1: Chạy lại generate an toàn (idempotent), chuyển kỳ thu sang OPEN, lưu generated_at và ghi AuditLog."""
    res_period = client.post(
        "/api/v1/billing-periods",
        json={"due_date": "2026-11-20", "period_month": "2026-11-01", "name": "Kỳ thu tháng 11/2026"},
        headers=auth_headers_accountant,
    )
    period_id = res_period.json()["id"]

    res1 = client.post(f"/api/v1/billing-periods/{period_id}/generate", headers=auth_headers_accountant)
    res2 = client.post(f"/api/v1/billing-periods/{period_id}/generate", headers=auth_headers_accountant)
    assert res1.status_code == 200
    assert res2.status_code == 200
    count1 = res1.json()["invoices_created"]
    assert count1 == res2.json()["invoices_created"]

    res_list = client.get(f"/api/v1/invoices?billing_period_id={period_id}", headers=auth_headers_accountant)
    assert res_list.json()["total"] == count1

    period = db_session.get(BillingPeriod, period_id)
    assert period.status == "OPEN"
    assert period.generated_at is not None

    audit = db_session.scalar(
        select(AuditLog).where(
            AuditLog.entity_type == "BILLING_PERIOD",
            AuditLog.entity_id == str(period_id),
            AuditLog.action == "GENERATE_INVOICES",
        )
    )
    assert audit is not None
    assert "invoices_created" in audit.new_value


# ==============================================================================
# 4. Chốt kỳ thu & Hiệu năng NFR-005 (AC-17.1, NFR-005)
# ==============================================================================

def test_close_billing_period_lifecycle_and_audit_log(client, auth_headers_accountant, db_session):
    """AC-17.1: Chặn chốt kỳ 404/DRAFT (409 PERIOD_NOT_GENERATED), chốt OPEN -> CLOSED kèm AuditLog, chặn chốt lại (409 PERIOD_CLOSED)."""
    res_404 = client.post("/api/v1/billing-periods/99999/close", headers=auth_headers_accountant)
    assert res_404.status_code == 404
    assert res_404.json().get("code") == "NOT_FOUND"

    res_p = client.post(
        "/api/v1/billing-periods",
        json={"due_date": "2026-06-20", "period_month": "2026-06-01", "name": "Kỳ 06/2026 Close Lifecycle"},
        headers=auth_headers_accountant,
    )
    period_id = res_p.json()["id"]

    res_draft = client.post(f"/api/v1/billing-periods/{period_id}/close", headers=auth_headers_accountant)
    assert res_draft.status_code == 409
    assert res_draft.json().get("code") == "PERIOD_NOT_GENERATED"

    assert client.post(f"/api/v1/billing-periods/{period_id}/generate", headers=auth_headers_accountant).status_code == 200

    res_close = client.post(f"/api/v1/billing-periods/{period_id}/close", headers=auth_headers_accountant)
    assert res_close.status_code == 200
    assert res_close.json()["status"] == "CLOSED"
    assert res_close.json()["closed_at"] is not None

    period = db_session.get(BillingPeriod, period_id)
    assert period.status == "CLOSED"
    assert period.closed_at is not None

    audit = db_session.scalar(
        select(AuditLog).where(
            AuditLog.entity_type == "BILLING_PERIOD",
            AuditLog.entity_id == str(period_id),
            AuditLog.action == "CLOSE_BILLING_PERIOD",
        )
    )
    assert audit is not None
    assert audit.user_id == 2
    assert audit.old_value.get("status") == "OPEN"
    assert audit.new_value.get("status") == "CLOSED"

    res_twice = client.post(f"/api/v1/billing-periods/{period_id}/close", headers=auth_headers_accountant)
    assert res_twice.status_code == 409
    assert res_twice.json().get("code") == "PERIOD_CLOSED"


def test_nfr005_generate_bulk_households_performance(client, auth_headers_accountant, db_session):
    """AC-17.1, NFR-005: Chạy động cơ tính phí cho 50 hộ gia đình giả lập hoàn thành dưới 2.0 giây (chuẩn 1.000 hộ <= 10s)."""
    db_session.add_all([Household(household_code=f"HH_PERF_{i:04d}", status="ACTIVE") for i in range(1, 51)])
    db_session.flush()

    ft_perf = FeeType(
        code="FEE_PERF_MGT",
        name="Phí quản lý test hiệu năng",
        fee_group="MANAGEMENT",
        calc_method="PER_M2",
        unit_label="m²",
        status="ACTIVE",
    )
    db_session.add(ft_perf)
    db_session.flush()

    db_session.add(FeeRate(fee_type_id=ft_perf.id, unit_price=Decimal("12000.00"), effective_from=date(2026, 1, 1)))
    period = BillingPeriod(due_date=date(2026, 3, 15), period_month=date(2026, 7, 1), name="Kỳ Test NFR-005", status="DRAFT")
    db_session.add(period)
    db_session.commit()

    start_time = time.perf_counter()
    res = client.post(f"/api/v1/billing-periods/{period.id}/generate", headers=auth_headers_accountant)
    elapsed_seconds = time.perf_counter() - start_time

    assert res.status_code == 200
    assert res.json()["households_processed"] >= 50
    assert elapsed_seconds < 2.0, f"Thời gian chạy {elapsed_seconds:.3f}s vượt quá giới hạn benchmark"
