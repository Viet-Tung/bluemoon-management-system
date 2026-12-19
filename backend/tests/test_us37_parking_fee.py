"""
Test Suite for User Story US-37: Tính Phí gửi xe (Parking Fee Calculation).

Specification & Standards:
- docs/openapi.yaml:
  - POST /billing-periods, GET /billing-periods, GET /billing-periods/{id}
  - POST /billing-periods/{id}/generate, POST /billing-periods/{id}/close
  - GET /invoices, GET /invoices/{id}
- docs/PRODUCT_BACKLOG.md (F-06.2, AC-37.1)
"""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import delete, select, text

from app.models.billing import BillingPeriod, Invoice, InvoiceItem
from app.models.fee import FeeExemption, FeeRate, FeeType
from app.models.property import Apartment, ApartmentOccupancy, Household
from app.models.user import AuditLog
from app.models.vehicle import Vehicle
from tests.conftest import IS_POSTGRES_TEST

US37_FEE_CODES = (
    "FEE_US37_MOTO",
    "FEE_US37_MOTO_EXTRA",
    "FEE_US37_CAR",
    "FEE_US37_BIKE",
    "FEE_US37_MGT",
)


@pytest.fixture(autouse=True)
def clean_us37_tables(db_session):
    """Dọn dẹp sạch sẽ dữ liệu của suite test US-37 trước và sau mỗi test."""
    def _cleanup():
        if IS_POSTGRES_TEST:
            return
        db_session.query(AuditLog).filter(
            AuditLog.entity_type.in_(("BILLING_PERIOD", "INVOICE"))
        ).delete(synchronize_session=False)
        db_session.query(InvoiceItem).delete(synchronize_session=False)
        db_session.query(Invoice).delete(synchronize_session=False)
        db_session.query(BillingPeriod).delete(synchronize_session=False)
        db_session.query(Vehicle).delete(synchronize_session=False)
        db_session.query(FeeExemption).delete(synchronize_session=False)
        db_session.query(FeeRate).delete(synchronize_session=False)
        db_session.query(FeeType).filter(FeeType.code.in_(US37_FEE_CODES)).delete(
            synchronize_session=False
        )
        for tbl in (
            "apartment_occupancies",
            "resident_members",
            "residents",
            "households",
            "apartments",
        ):
            try:
                db_session.execute(text(f"DELETE FROM {tbl}"))
            except Exception:
                pass
        db_session.commit()

    _cleanup()
    yield
    _cleanup()


@pytest.fixture
def setup_parking_environment(db_session):
    """Thiết lập môi trường chuẩn: 3 hộ, 3 căn hộ, phương tiện và biểu phí gửi xe."""
    apt1 = Apartment(code="APT_US37_101", address="Tầng 1, Bluemoon", floor=1, area_m2=Decimal("80.00"), status="ACTIVE")
    apt2 = Apartment(code="APT_US37_102", address="Tầng 1, Bluemoon", floor=1, area_m2=Decimal("100.00"), status="ACTIVE")
    apt3 = Apartment(code="APT_US37_103", address="Tầng 1, Bluemoon", floor=2, area_m2=Decimal("60.00"), status="ACTIVE")
    db_session.add_all([apt1, apt2, apt3])
    db_session.flush()

    hh1 = Household(household_code="HH_US37_01", status="ACTIVE")
    hh2 = Household(household_code="HH_US37_02", status="ACTIVE")
    hh3 = Household(household_code="HH_US37_NO_VEHICLE", status="ACTIVE")
    db_session.add_all([hh1, hh2, hh3])
    db_session.flush()

    db_session.add_all([
        ApartmentOccupancy(household_id=hh1.id, apartment_id=apt1.id, start_date=date(2026, 1, 1)),
        ApartmentOccupancy(household_id=hh2.id, apartment_id=apt2.id, start_date=date(2026, 1, 1)),
        ApartmentOccupancy(household_id=hh3.id, apartment_id=apt3.id, start_date=date(2026, 1, 1)),
        Vehicle(household_id=hh1.id, plate_number="29M1-11111", vehicle_type="MOTORBIKE", status="ACTIVE"),
        Vehicle(household_id=hh1.id, plate_number="29M1-22222", vehicle_type="MOTORBIKE", status="ACTIVE"),
        Vehicle(household_id=hh1.id, plate_number="30A-88888", vehicle_type="CAR", status="ACTIVE"),
        Vehicle(household_id=hh1.id, plate_number="29M1-99999", vehicle_type="MOTORBIKE", status="INACTIVE"),
        Vehicle(household_id=hh2.id, plate_number="29M2-33333", vehicle_type="MOTORBIKE", status="ACTIVE"),
        Vehicle(household_id=hh2.id, plate_number="BIKE-001", vehicle_type="BICYCLE", status="ACTIVE"),
    ])

    ft_moto = FeeType(
        code="FEE_US37_MOTO", name="Phí gửi xe máy", fee_group="PARKING",
        calc_method="PER_VEHICLE", unit_label="xe", vehicle_type="MOTORBIKE", status="ACTIVE",
    )
    ft_car = FeeType(
        code="FEE_US37_CAR", name="Phí gửi ô tô", fee_group="PARKING",
        calc_method="PER_VEHICLE", unit_label="xe", vehicle_type="CAR", status="ACTIVE",
    )
    ft_bike = FeeType(
        code="FEE_US37_BIKE", name="Phí gửi xe đạp", fee_group="PARKING",
        calc_method="PER_VEHICLE", unit_label="xe", vehicle_type="BICYCLE", status="ACTIVE",
    )
    db_session.add_all([ft_moto, ft_car, ft_bike])
    db_session.flush()

    db_session.add_all([
        FeeRate(fee_type_id=ft_moto.id, unit_price=Decimal("70000.00"), effective_from=date(2026, 1, 1)),
        FeeRate(fee_type_id=ft_car.id, unit_price=Decimal("1200000.00"), effective_from=date(2026, 1, 1)),
        FeeRate(fee_type_id=ft_bike.id, unit_price=Decimal("30000.00"), effective_from=date(2026, 1, 1)),
    ])
    db_session.commit()

    return {
        "hh1_id": hh1.id,
        "hh2_id": hh2.id,
        "hh3_id": hh3.id,
        "ft_moto_id": ft_moto.id,
        "ft_car_id": ft_car.id,
        "ft_bike_id": ft_bike.id,
    }


def _create_and_generate(client, headers, period_month="2026-11-01", name="Kỳ 11/2026", due_date=None):
    due = due_date or (date.today() + timedelta(days=30)).isoformat()
    res_p = client.post(
        "/api/v1/billing-periods",
        json={"due_date": due, "period_month": period_month, "name": name},
        headers=headers,
    )
    assert res_p.status_code == 201
    period_id = res_p.json()["id"]
    res_gen = client.post(f"/api/v1/billing-periods/{period_id}/generate", headers=headers)
    assert res_gen.status_code == 200
    return period_id, res_gen.json()


# ==============================================================================
# 1. RBAC & validation tạo kỳ thu (US-17, US-37)
# ==============================================================================

def test_billing_and_invoice_rbac(
    client,
    auth_headers_accountant,
    auth_headers_treasurer,
    auth_headers_resident_101,
    setup_parking_environment,
):
    """AC-37.1, US-17: ACCOUNTANT tạo kỳ thu (DRAFT); TREASURER/RESIDENT 403; unauth 401; RESIDENT bị chặn /invoices."""
    res_unauth = client.post(
        "/api/v1/billing-periods",
        json={"due_date": "2026-11-20", "period_month": "2026-11-01", "name": "Kỳ 11/2026"},
    )
    assert res_unauth.status_code == 401
    assert res_unauth.json()["code"] == "UNAUTHENTICATED"

    for headers in (auth_headers_treasurer, auth_headers_resident_101):
        res_forb = client.post(
            "/api/v1/billing-periods",
            json={"due_date": "2026-11-20", "period_month": "2026-11-01", "name": "Kỳ 11/2026"},
            headers=headers,
        )
        assert res_forb.status_code == 403
        assert res_forb.json()["code"] == "FORBIDDEN"

    period_id, _ = _create_and_generate(client, auth_headers_accountant, due_date="2026-11-20")
    res_p2 = client.post(
        "/api/v1/billing-periods",
        json={"due_date": "2026-12-20", "period_month": "2026-12-01", "name": "Kỳ 12/2026"},
        headers=auth_headers_accountant,
    )
    assert res_p2.status_code == 201
    assert res_p2.json()["status"] == "DRAFT"

    for path in ("/api/v1/invoices", f"/api/v1/invoices/{period_id}"):
        res_inv = client.get(path, headers=auth_headers_resident_101)
        assert res_inv.status_code == 403
        assert res_inv.json()["code"] == "FORBIDDEN"


def test_create_billing_period_validation_duplicate_and_audit(
    client, auth_headers_accountant, db_session
):
    """US-17: Chặn period_month giữa tháng, thiếu due_date, tên rỗng/khoảng trắng, trùng tháng 409 và ghi AuditLog."""
    invalid_payloads = [
        {"due_date": "2026-11-20", "period_month": "2026-11-15", "name": "Kỳ giữa tháng"},
        {"period_month": "2026-11-01", "name": "Kỳ 11/2026"},
        {"due_date": "2026-11-20", "period_month": "2026-11-01", "name": ""},
        {"due_date": "2026-11-20", "period_month": "2026-11-01", "name": "    "},
    ]
    for payload in invalid_payloads:
        res_bad = client.post("/api/v1/billing-periods", json=payload, headers=auth_headers_accountant)
        assert res_bad.status_code == 400
        assert res_bad.json()["code"] == "VALIDATION_ERROR"

    res_ok = client.post(
        "/api/v1/billing-periods",
        json={"due_date": "2026-11-20", "period_month": "2026-11-01", "name": "Kỳ thu tháng 11 Audit"},
        headers=auth_headers_accountant,
    )
    assert res_ok.status_code == 201
    period_id = res_ok.json()["id"]

    res_dup = client.post(
        "/api/v1/billing-periods",
        json={"due_date": "2026-11-20", "period_month": "2026-11-01", "name": "Kỳ 11 lần 2"},
        headers=auth_headers_accountant,
    )
    assert res_dup.status_code == 409
    assert res_dup.json()["code"] == "DUPLICATE_PERIOD"

    audit = db_session.scalar(
        select(AuditLog).where(
            AuditLog.action == "CREATE_BILLING_PERIOD",
            AuditLog.entity_id == str(period_id),
        )
    )
    assert audit is not None
    assert audit.new_value["name"] == "Kỳ thu tháng 11 Audit"


# ==============================================================================
# 2. Tính phí gửi xe theo loại xe, trạng thái & biểu phí (AC-37.1)
# ==============================================================================

def test_calculate_parking_fees_across_households(
    client, auth_headers_accountant, db_session, setup_parking_environment
):
    """AC-37.1: Tính đúng phí cho hộ nhiều xe (bỏ qua xe INACTIVE), xe máy+xe đạp, hộ không xe và ghi AuditLog."""
    period_id, gen_data = _create_and_generate(
        client, auth_headers_accountant, name="Kỳ thu tháng 11/2026"
    )
    assert gen_data["households_processed"] == 3
    assert gen_data["invoices_created"] == 3

    # Hộ 1: 2 xe máy (140k) + 1 ô tô (1.2M) = 1.340.000 đ (bỏ qua xe máy INACTIVE)
    hh1_id = setup_parking_environment["hh1_id"]
    inv1 = client.get(
        f"/api/v1/invoices?billing_period_id={period_id}&household_id={hh1_id}",
        headers=auth_headers_accountant,
    ).json()["items"][0]
    assert inv1["fee_amount"] == 1340000
    assert inv1["discount_amount"] == 0
    assert inv1["total_due"] == 1340000
    assert inv1["status"] == "UNPAID"

    items1 = client.get(
        f"/api/v1/invoices/{inv1['id']}", headers=auth_headers_accountant
    ).json()["items"]
    assert len(items1) == 2
    moto_it = next(it for it in items1 if it["fee_type_id"] == setup_parking_environment["ft_moto_id"])
    assert moto_it["quantity"] == 2.0
    assert moto_it["unit_price"] == 70000
    assert moto_it["gross_amount"] == 140000
    assert moto_it["net_amount"] == 140000
    assert "2 Phí gửi xe máy × 70,000 đ" in moto_it["description"]

    car_it = next(it for it in items1 if it["fee_type_id"] == setup_parking_environment["ft_car_id"])
    assert car_it["quantity"] == 1.0
    assert car_it["unit_price"] == 1200000
    assert car_it["gross_amount"] == 1200000
    assert car_it["net_amount"] == 1200000
    assert "1 Phí gửi ô tô × 1,200,000 đ" in car_it["description"]

    # Hộ 2: 1 xe máy (70k) + 1 xe đạp (30k) = 100.000 đ
    hh2_id = setup_parking_environment["hh2_id"]
    inv2 = client.get(
        f"/api/v1/invoices?billing_period_id={period_id}&household_id={hh2_id}",
        headers=auth_headers_accountant,
    ).json()["items"][0]
    assert inv2["total_due"] == 100000
    items2 = client.get(
        f"/api/v1/invoices/{inv2['id']}", headers=auth_headers_accountant
    ).json()["items"]
    assert len(items2) == 2
    bike_it = next(it for it in items2 if it["fee_type_id"] == setup_parking_environment["ft_bike_id"])
    assert bike_it["quantity"] == 1.0
    assert bike_it["unit_price"] == 30000
    assert bike_it["net_amount"] == 30000

    # Hộ 3: không có xe -> 0 đ, PAID, 0 dòng phí
    hh3_id = setup_parking_environment["hh3_id"]
    inv3 = client.get(
        f"/api/v1/invoices?billing_period_id={period_id}&household_id={hh3_id}",
        headers=auth_headers_accountant,
    ).json()["items"][0]
    assert inv3["fee_amount"] == 0
    assert inv3["total_due"] == 0
    assert inv3["status"] == "PAID"
    assert len(
        client.get(f"/api/v1/invoices/{inv3['id']}", headers=auth_headers_accountant).json()["items"]
    ) == 0

    audit = db_session.scalar(
        select(AuditLog).where(
            AuditLog.action == "GENERATE_INVOICES",
            AuditLog.entity_id == str(period_id),
        )
    )
    assert audit is not None
    assert audit.new_value["households_processed"] == 3
    assert audit.new_value["invoices_created"] == 3
    assert audit.new_value["total_fee_amount"] == 1440000
    assert "Chạy động cơ tính phí" in audit.reason


def test_inactive_only_vehicles_excluded_from_billing(
    client, auth_headers_accountant, db_session, setup_parking_environment
):
    """AC-37.1: Hộ chỉ còn phương tiện INACTIVE không bị tính phí gửi xe."""
    hh1_id = setup_parking_environment["hh1_id"]
    db_session.execute(
        delete(Vehicle).where(Vehicle.household_id == hh1_id, Vehicle.vehicle_type == "CAR")
    )
    db_session.query(Vehicle).filter(
        Vehicle.household_id == hh1_id, Vehicle.vehicle_type == "MOTORBIKE"
    ).update({"status": "INACTIVE"})
    db_session.commit()

    period_id, _ = _create_and_generate(
        client, auth_headers_accountant, due_date="2026-11-20", name="Kỳ 11 Xe hủy"
    )
    inv = client.get(
        f"/api/v1/invoices?billing_period_id={period_id}&household_id={hh1_id}",
        headers=auth_headers_accountant,
    ).json()["items"][0]
    assert inv["total_due"] == 0
    assert len(
        client.get(f"/api/v1/invoices/{inv['id']}", headers=auth_headers_accountant).json()["items"]
    ) == 0


def test_parking_fee_missing_rate_and_multiple_per_vehicle_fees(
    client, auth_headers_accountant, db_session, setup_parking_environment
):
    """AC-37.1: Thiếu đơn giá bỏ qua an toàn; nhiều khoản PER_VEHICLE cùng loại xe không ghi đè nhau."""
    hh1_id = setup_parking_environment["hh1_id"]
    ft_moto_id = setup_parking_environment["ft_moto_id"]

    # Case 1: Thiếu FeeRate cho CAR -> không lỗi 500, chỉ tính 2 xe máy (140k)
    car_rate_backup = db_session.scalar(
        select(FeeRate).where(FeeRate.fee_type_id == setup_parking_environment["ft_car_id"])
    )
    car_price = car_rate_backup.unit_price
    db_session.query(FeeRate).filter(
        FeeRate.fee_type_id == setup_parking_environment["ft_car_id"]
    ).delete()
    db_session.commit()

    p1_id, _ = _create_and_generate(
        client, auth_headers_accountant, period_month="2026-10-01", due_date="2026-10-20", name="Kỳ Thiếu Giá"
    )
    inv1 = client.get(
        f"/api/v1/invoices?billing_period_id={p1_id}&household_id={hh1_id}",
        headers=auth_headers_accountant,
    ).json()["items"][0]
    assert inv1["total_due"] == 140000

    # Case 2: Khôi phục giá CAR và thêm phụ phí xe máy thứ hai cùng vehicle_type=MOTORBIKE
    db_session.add(
        FeeRate(fee_type_id=setup_parking_environment["ft_car_id"], unit_price=car_price, effective_from=date(2026, 1, 1))
    )
    ft_moto_extra = FeeType(
        code="FEE_US37_MOTO_EXTRA", name="Phụ phí bảo vệ bãi xe máy",
        fee_group="PARKING", calc_method="PER_VEHICLE", vehicle_type="MOTORBIKE",
        unit_label="xe", cycle="MONTHLY", due_day=10, status="ACTIVE",
    )
    db_session.add(ft_moto_extra)
    db_session.flush()
    db_session.add(
        FeeRate(fee_type_id=ft_moto_extra.id, unit_price=Decimal("10000"), effective_from=date(2026, 1, 1))
    )
    db_session.commit()

    p2_id, _ = _create_and_generate(
        client, auth_headers_accountant, period_month="2026-11-01", due_date="2026-11-20", name="Kỳ Nhiều Phí Xe"
    )
    inv2 = client.get(
        f"/api/v1/invoices?billing_period_id={p2_id}&household_id={hh1_id}",
        headers=auth_headers_accountant,
    ).json()["items"][0]
    assert inv2["fee_amount"] == 1360000  # 2*70k + 2*10k + 1*1.200k
    fee_ids = {
        it["fee_type_id"]: it
        for it in client.get(f"/api/v1/invoices/{inv2['id']}", headers=auth_headers_accountant).json()["items"]
    }
    assert fee_ids[ft_moto_id]["gross_amount"] == 140000
    assert fee_ids[ft_moto_extra.id]["gross_amount"] == 20000


# ==============================================================================
# 3. Miễn giảm & đơn giá theo lịch sử (US-14, US-15, US-16 + US-37)
# ==============================================================================

@pytest.mark.parametrize(
    "case,expected_inv_discount,expected_total_due,target_fee,exp_gross,exp_disc,exp_net",
    [
        ("percent_50", 70000, 1270000, "moto", 140000, 70000, 70000),
        ("percent_100", 140000, 1200000, "moto", 140000, 140000, 0),
        ("amount_200k", 200000, 1140000, "car", 1200000, 200000, 1000000),
        ("expired_and_revoked", 0, 1340000, None, None, None, None),
    ],
)
def test_parking_fee_exemptions(
    client,
    auth_headers_accountant,
    db_session,
    setup_parking_environment,
    case,
    expected_inv_discount,
    expected_total_due,
    target_fee,
    exp_gross,
    exp_disc,
    exp_net,
):
    """AC-37.1, US-15, US-16: Áp dụng miễn giảm PERCENT (50%/100%), AMOUNT cố định; bỏ qua hết hạn/REVOKED."""
    hh1_id = setup_parking_environment["hh1_id"]
    ft_moto_id = setup_parking_environment["ft_moto_id"]
    ft_car_id = setup_parking_environment["ft_car_id"]

    if case == "percent_50":
        db_session.add(FeeExemption(
            household_id=hh1_id, fee_type_id=ft_moto_id, discount_type="PERCENT",
            discount_value=Decimal("50.00"), reason="Hộ chính sách",
            valid_from=date(2026, 1, 1), valid_to=date(2026, 12, 31), status="ACTIVE",
        ))
    elif case == "percent_100":
        db_session.add(FeeExemption(
            household_id=hh1_id, fee_type_id=ft_moto_id, discount_type="PERCENT",
            discount_value=Decimal("100.00"), reason="Miễn 100%",
            valid_from=date(2026, 1, 1), status="ACTIVE",
        ))
    elif case == "amount_200k":
        db_session.add(FeeExemption(
            household_id=hh1_id, fee_type_id=ft_car_id, discount_type="AMOUNT",
            discount_value=Decimal("200000.00"), reason="Hỗ trợ ô tô",
            valid_from=date(2026, 1, 1), status="ACTIVE",
        ))
    else:
        db_session.add_all([
            FeeExemption(
                household_id=hh1_id, fee_type_id=ft_moto_id, discount_type="PERCENT",
                discount_value=Decimal("50.00"), reason="Hết hạn",
                valid_from=date(2026, 1, 1), valid_to=date(2026, 10, 31), status="ACTIVE",
            ),
            FeeExemption(
                household_id=hh1_id, fee_type_id=ft_car_id, discount_type="AMOUNT",
                discount_value=Decimal("500000.00"), reason="Đã thu hồi",
                valid_from=date(2026, 1, 1), status="REVOKED",
            ),
        ])
    db_session.commit()

    period_id, _ = _create_and_generate(
        client, auth_headers_accountant, due_date="2026-11-20", name=f"Kỳ Miễn Giảm {case}"
    )
    inv = client.get(
        f"/api/v1/invoices?billing_period_id={period_id}&household_id={hh1_id}",
        headers=auth_headers_accountant,
    ).json()["items"][0]
    assert inv["fee_amount"] == 1340000
    assert inv["discount_amount"] == expected_inv_discount
    assert inv["total_due"] == expected_total_due

    if target_fee:
        target_id = ft_moto_id if target_fee == "moto" else ft_car_id
        items = client.get(f"/api/v1/invoices/{inv['id']}", headers=auth_headers_accountant).json()["items"]
        it = next(x for x in items if x["fee_type_id"] == target_id)
        assert it["gross_amount"] == exp_gross
        assert it["discount_amount"] == exp_disc
        assert it["net_amount"] == exp_net


def test_parking_fee_historical_rate_selection(
    client, auth_headers_accountant, db_session, setup_parking_environment
):
    """AC-37.1, US-14: Chọn đúng đơn giá lịch sử theo period_month (05/2026 -> 60k, 11/2026 -> 70k)."""
    ft_moto_id = setup_parking_environment["ft_moto_id"]
    hh1_id = setup_parking_environment["hh1_id"]
    db_session.query(FeeRate).filter(FeeRate.fee_type_id == ft_moto_id).delete()
    db_session.add_all([
        FeeRate(fee_type_id=ft_moto_id, unit_price=Decimal("60000.00"), effective_from=date(2026, 1, 1), effective_to=date(2026, 6, 30)),
        FeeRate(fee_type_id=ft_moto_id, unit_price=Decimal("70000.00"), effective_from=date(2026, 7, 1)),
    ])
    db_session.commit()

    for month, due, exp_price, exp_net in (
        ("2026-05-01", "2026-05-20", 60000, 120000),
        ("2026-11-01", "2026-11-20", 70000, 140000),
    ):
        p_id, _ = _create_and_generate(
            client, auth_headers_accountant, period_month=month, due_date=due, name=f"Kỳ {month}"
        )
        inv_id = client.get(
            f"/api/v1/invoices?billing_period_id={p_id}&household_id={hh1_id}",
            headers=auth_headers_accountant,
        ).json()["items"][0]["id"]
        items = client.get(f"/api/v1/invoices/{inv_id}", headers=auth_headers_accountant).json()["items"]
        moto = next(it for it in items if it["fee_type_id"] == ft_moto_id)
        assert moto["unit_price"] == exp_price
        assert moto["net_amount"] == exp_net


# ==============================================================================
# 4. Vòng đời kỳ thu (generate / close) & tra cứu (US-17, US-37)
# ==============================================================================

def test_billing_period_generate_and_close_lifecycle(
    client, auth_headers_accountant, setup_parking_environment
):
    """AC-37.1, US-17: Ràng buộc 404/409 khi generate và close kỳ thu (DRAFT -> OPEN -> CLOSED)."""
    for suffix in ("generate", "close"):
        res_404 = client.post(
            f"/api/v1/billing-periods/999999/{suffix}", headers=auth_headers_accountant
        )
        assert res_404.status_code == 404
        assert res_404.json()["code"] == "NOT_FOUND"

    res_p = client.post(
        "/api/v1/billing-periods",
        json={"due_date": "2026-11-20", "period_month": "2026-11-01", "name": "Kỳ Chốt"},
        headers=auth_headers_accountant,
    )
    p_id = res_p.json()["id"]

    res_draft_close = client.post(
        f"/api/v1/billing-periods/{p_id}/close", headers=auth_headers_accountant
    )
    assert res_draft_close.status_code == 409
    assert res_draft_close.json()["code"] == "PERIOD_NOT_GENERATED"

    assert client.post(f"/api/v1/billing-periods/{p_id}/generate", headers=auth_headers_accountant).status_code == 200
    res_close = client.post(f"/api/v1/billing-periods/{p_id}/close", headers=auth_headers_accountant)
    assert res_close.status_code == 200
    assert res_close.json()["status"] == "CLOSED"

    for suffix in ("close", "generate"):
        res_closed = client.post(
            f"/api/v1/billing-periods/{p_id}/{suffix}", headers=auth_headers_accountant
        )
        assert res_closed.status_code == 409
        assert res_closed.json()["code"] == "PERIOD_CLOSED"


def test_regenerate_blocked_by_payments(
    client, auth_headers_accountant, db_session, setup_parking_environment
):
    """AC-37.1, US-17: Kỳ thu đã có thanh toán bị chặn chạy lại tính phí (409 PERIOD_HAS_PAYMENTS)."""
    period_id, _ = _create_and_generate(
        client, auth_headers_accountant, due_date="2026-11-20", name="Kỳ Đã Đóng Tiền"
    )
    inv = db_session.scalar(select(Invoice).where(Invoice.billing_period_id == period_id))
    inv.paid_amount = Decimal("50000.00")
    inv.status = "PARTIAL"
    db_session.commit()

    res_re = client.post(
        f"/api/v1/billing-periods/{period_id}/generate", headers=auth_headers_accountant
    )
    assert res_re.status_code == 409
    assert res_re.json()["code"] == "PERIOD_HAS_PAYMENTS"


def test_idempotent_and_updated_regeneration(
    client, auth_headers_accountant, db_session, setup_parking_environment
):
    """AC-37.1, US-17: Chạy lại generate không nhân đôi hóa đơn và cập nhật khi thêm phương tiện mới."""
    hh1_id = setup_parking_environment["hh1_id"]
    period_id, gen1 = _create_and_generate(
        client, auth_headers_accountant, due_date="2026-11-20", name="Kỳ Chạy Lại"
    )
    assert gen1["invoices_created"] == 3

    res_gen2 = client.post(
        f"/api/v1/billing-periods/{period_id}/generate", headers=auth_headers_accountant
    )
    assert res_gen2.status_code == 200
    assert res_gen2.json()["invoices_created"] == 3
    assert client.get(
        f"/api/v1/invoices?billing_period_id={period_id}", headers=auth_headers_accountant
    ).json()["total"] == 3

    db_session.add(
        Vehicle(household_id=hh1_id, plate_number="29M1-99999-NEW", vehicle_type="MOTORBIKE", status="ACTIVE")
    )
    db_session.commit()

    assert client.post(f"/api/v1/billing-periods/{period_id}/generate", headers=auth_headers_accountant).status_code == 200
    inv2 = client.get(
        f"/api/v1/invoices?billing_period_id={period_id}&household_id={hh1_id}",
        headers=auth_headers_accountant,
    ).json()["items"][0]
    assert inv2["total_due"] == 1410000
    moto_it = next(
        it for it in client.get(f"/api/v1/invoices/{inv2['id']}", headers=auth_headers_accountant).json()["items"]
        if it["fee_type_id"] == setup_parking_environment["ft_moto_id"]
    )
    assert moto_it["quantity"] == 3.0
    assert moto_it["gross_amount"] == 210000


def test_billing_periods_and_invoices_listing_and_detail(
    client, auth_headers_accountant, setup_parking_environment
):
    """AC-37.1, US-17: Phân trang/lọc kỳ thu, xem chi tiết kỳ thu, lọc hóa đơn và 404 chi tiết hóa đơn."""
    client.post(
        "/api/v1/billing-periods",
        json={"due_date": "2026-08-20", "period_month": "2026-08-01", "name": "Kỳ 08"},
        headers=auth_headers_accountant,
    )
    res_p09 = client.post(
        "/api/v1/billing-periods",
        json={"due_date": "2026-09-20", "period_month": "2026-09-01", "name": "Kỳ 09"},
        headers=auth_headers_accountant,
    )
    p09_id = res_p09.json()["id"]
    p10_id, _ = _create_and_generate(
        client,
        auth_headers_accountant,
        period_month="2026-10-01",
        due_date=(date.today() + timedelta(days=30)).isoformat(),
        name="Kỳ 10",
    )

    # Billing periods pagination, status filter & detail
    page1 = client.get("/api/v1/billing-periods?page=1&page_size=2", headers=auth_headers_accountant)
    assert page1.status_code == 200
    assert page1.json()["total"] == 3
    assert len(page1.json()["items"]) == 2
    assert page1.json()["total_pages"] == 2

    assert client.get("/api/v1/billing-periods?status=DRAFT", headers=auth_headers_accountant).json()["total"] == 2
    open_res = client.get("/api/v1/billing-periods?status=OPEN", headers=auth_headers_accountant).json()
    assert open_res["total"] == 1
    assert open_res["items"][0]["name"] == "Kỳ 10"

    p09_det = client.get(f"/api/v1/billing-periods/{p09_id}", headers=auth_headers_accountant)
    assert p09_det.status_code == 200
    assert p09_det.json()["name"] == "Kỳ 09"
    assert p09_det.json()["period_month"] == "2026-09-01"
    assert p09_det.json()["due_date"] == "2026-09-20"
    assert p09_det.json()["status"] == "DRAFT"

    # Invoices filters & 404 detail
    assert client.get(f"/api/v1/invoices?billing_period_id={p10_id}", headers=auth_headers_accountant).json()["total"] == 3
    hh1_id = setup_parking_environment["hh1_id"]
    res_hh = client.get(f"/api/v1/invoices?household_id={hh1_id}", headers=auth_headers_accountant).json()
    assert res_hh["total"] == 1
    assert res_hh["items"][0]["household_id"] == hh1_id
    assert client.get(f"/api/v1/invoices?billing_period_id={p10_id}&status=UNPAID", headers=auth_headers_accountant).json()["total"] == 2
    assert client.get(f"/api/v1/invoices?billing_period_id={p10_id}&status=PAID", headers=auth_headers_accountant).json()["total"] == 1

    res_404 = client.get("/api/v1/invoices/999999", headers=auth_headers_accountant)
    assert res_404.status_code == 404
    assert res_404.json()["code"] == "NOT_FOUND"
