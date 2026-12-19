"""
Test Suite for User Story US-47: In giấy báo nộp phí hàng loạt / Chi tiết giấy báo nộp phí.

Specification & Standards:
- docs/openapi.yaml:
  - GET /invoices (listInvoices, US-17, US-47)
  - GET /invoices/{id} (getInvoice, US-47)
  - GET /invoices/{id}/notice, GET /billing-periods/{id}/notices
- docs/PRODUCT_BACKLOG.md (F-03.1, WBS 2.3.2, AC-47.1)
"""

import io
import time
from datetime import date, timedelta
from decimal import Decimal

import pytest
from openpyxl import load_workbook
from sqlalchemy import select, text

from app.core.security import create_access_token
from app.models.billing import BillingPeriod, Invoice, InvoiceItem, UtilityReading
from app.models.fee import FeeExemption, FeeRate, FeeType
from app.models.property import Apartment, ApartmentOccupancy, Household
from app.models.user import AuditLog, User
from app.models.vehicle import Vehicle
from tests.conftest import IS_POSTGRES_TEST

US47_HOUSEHOLD_CODES = (
    "HH_US47_FULL",
    "HH_US47_AREA_ONLY",
    "HH_US47_PARKING_ONLY",
    "HH_US47_UTILITY_ONLY",
    "HH_US47_EXEMPTION",
    "HH_US47_DEBT",
    "HH_US47_PAID",
)
US47_FEE_CODES = (
    "FEE_US47_MGT",
    "FEE_US47_MOTO",
    "FEE_US47_CAR",
    "FEE_US47_ELEC",
    "FEE_US47_WATER",
    "FEE_US47_FIXED",
)


@pytest.fixture(autouse=True)
def clean_us47_tables(db_session):
    """Dọn dẹp sạch sẽ dữ liệu của suite test US-47 trước và sau mỗi test."""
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
        db_session.query(FeeType).filter(FeeType.code.in_(US47_FEE_CODES)).delete(
            synchronize_session=False
        )
        db_session.query(Vehicle).delete(synchronize_session=False)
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
def setup_us47_environment(client, auth_headers_accountant, db_session):
    """Thiết lập 7 căn hộ/hộ, 6 loại phí, xe, miễn giảm, chỉ số điện và chạy generate kỳ 11/2026."""
    apt_specs = [
        ("APT_US47_101", 1, "85.50"),
        ("APT_US47_102", 1, "110.00"),
        ("APT_US47_103", 2, "70.00"),
        ("APT_US47_104", 2, "60.00"),
        ("APT_US47_105", 3, "60.00"),
        ("APT_US47_106", 3, "60.00"),
        ("APT_US47_107", 3, "60.00"),
    ]
    apts = [
        Apartment(code=code, address="Tầng 1, Bluemoon", floor=floor, area_m2=Decimal(area), status="ACTIVE")
        for code, floor, area in apt_specs
    ]
    db_session.add_all(apts)
    db_session.flush()

    households = {code: Household(household_code=code, status="ACTIVE") for code in US47_HOUSEHOLD_CODES}
    db_session.add_all(households.values())
    db_session.flush()

    occ_map = [
        (apts[0], "HH_US47_FULL"),
        (apts[1], "HH_US47_AREA_ONLY"),
        (apts[2], "HH_US47_EXEMPTION"),
        (apts[3], "HH_US47_PARKING_ONLY"),
        (apts[4], "HH_US47_UTILITY_ONLY"),
        (apts[5], "HH_US47_DEBT"),
        (apts[6], "HH_US47_PAID"),
    ]
    db_session.add_all([
        ApartmentOccupancy(apartment_id=apt.id, household_id=households[hh_code].id, start_date=date(2025, 1, 1))
        for apt, hh_code in occ_map
    ])
    db_session.flush()

    ft_mgt = FeeType(code="FEE_US47_MGT", name="Phí quản lý", fee_group="MANAGEMENT", calc_method="PER_M2", unit_label="m²", status="ACTIVE")
    ft_moto = FeeType(code="FEE_US47_MOTO", name="Phí gửi xe máy", fee_group="PARKING", calc_method="PER_VEHICLE", vehicle_type="MOTORBIKE", unit_label="xe", status="ACTIVE")
    ft_car = FeeType(code="FEE_US47_CAR", name="Phí gửi ô tô", fee_group="PARKING", calc_method="PER_VEHICLE", vehicle_type="CAR", unit_label="xe", status="ACTIVE")
    ft_elec = FeeType(code="FEE_US47_ELEC", name="Tiền điện", fee_group="UTILITY", calc_method="METERED", is_pass_through=True, unit_label="kWh", status="ACTIVE")
    ft_water = FeeType(code="FEE_US47_WATER", name="Tiền nước", fee_group="UTILITY", calc_method="METERED", is_pass_through=True, unit_label="m³", status="ACTIVE")
    ft_fixed = FeeType(code="FEE_US47_FIXED", name="Phí an ninh", fee_group="OTHER", calc_method="PER_HOUSEHOLD", unit_label="hộ", status="ACTIVE")
    db_session.add_all([ft_mgt, ft_moto, ft_car, ft_elec, ft_water, ft_fixed])
    db_session.flush()

    db_session.add_all([
        FeeRate(fee_type_id=ft_mgt.id, unit_price=Decimal("8000.00"), effective_from=date(2026, 1, 1)),
        FeeRate(fee_type_id=ft_moto.id, unit_price=Decimal("70000.00"), effective_from=date(2026, 1, 1)),
        FeeRate(fee_type_id=ft_car.id, unit_price=Decimal("1200000.00"), effective_from=date(2026, 1, 1)),
        FeeRate(fee_type_id=ft_elec.id, unit_price=Decimal("2500.00"), effective_from=date(2026, 1, 1)),
        FeeRate(fee_type_id=ft_water.id, unit_price=Decimal("15000.00"), effective_from=date(2026, 1, 1)),
        FeeRate(fee_type_id=ft_fixed.id, unit_price=Decimal("50000.00"), effective_from=date(2026, 1, 1)),
        Vehicle(household_id=households["HH_US47_FULL"].id, plate_number="29A-11111", vehicle_type="MOTORBIKE", status="ACTIVE"),
        Vehicle(household_id=households["HH_US47_FULL"].id, plate_number="29A-22222", vehicle_type="MOTORBIKE", status="ACTIVE"),
        Vehicle(household_id=households["HH_US47_FULL"].id, plate_number="30F-99999", vehicle_type="CAR", status="ACTIVE"),
        Vehicle(household_id=households["HH_US47_PARKING_ONLY"].id, plate_number="29B-33333", vehicle_type="MOTORBIKE", status="ACTIVE"),
        FeeExemption(
            household_id=households["HH_US47_EXEMPTION"].id,
            fee_type_id=ft_mgt.id,
            discount_type="PERCENT",
            discount_value=Decimal("20.00"),
            valid_from=date(2026, 1, 1),
            status="ACTIVE",
            reason="Giảm 20% phí quản lý cư dân cao tuổi",
        ),
    ])
    db_session.commit()

    res_period = client.post(
        "/api/v1/billing-periods",
        json={
            "due_date": (date.today() + timedelta(days=30)).isoformat(),
            "period_month": "2026-11-01",
            "name": "Kỳ thu tháng 11/2026 US-47",
        },
        headers=auth_headers_accountant,
    )
    assert res_period.status_code == 201
    period_id = res_period.json()["id"]

    db_session.add(UtilityReading(
        household_id=households["HH_US47_UTILITY_ONLY"].id,
        fee_type_id=ft_elec.id,
        billing_month=date(2026, 11, 1),
        previous_index=Decimal("100.000"),
        current_index=Decimal("220.000"),
        unit_price=Decimal("2500.00"),
        amount=Decimal("300000.00"),
    ))
    db_session.commit()

    res_gen = client.post(
        f"/api/v1/billing-periods/{period_id}/generate", headers=auth_headers_accountant
    )
    assert res_gen.status_code == 200

    return {
        "period_id": period_id,
        "households": households,
        "fee_types": {
            "mgt": ft_mgt,
            "moto": ft_moto,
            "car": ft_car,
            "elec": ft_elec,
            "water": ft_water,
            "fixed": ft_fixed,
        },
    }


def _find_invoice(client, headers, period_id, household_id):
    res = client.get(
        f"/api/v1/invoices?billing_period_id={period_id}&household_id={household_id}",
        headers=headers,
    )
    assert res.status_code == 200
    return res.json()["items"][0]


# ==============================================================================
# 1. Phân quyền RBAC & bảo mật (US-47)
# ==============================================================================

def test_invoices_rbac_and_password_change_guard(
    client,
    auth_headers_bqt,
    auth_headers_accountant,
    auth_headers_treasurer,
    auth_headers_resident_101,
    db_session,
    setup_us47_environment,
):
    """AC-47.1: ADMIN/ACCOUNTANT 200; TREASURER/RESIDENT 403; unauth 401; must_change_password 403."""
    period_id = setup_us47_environment["period_id"]

    for headers in (auth_headers_bqt, auth_headers_accountant):
        res_list = client.get(f"/api/v1/invoices?billing_period_id={period_id}", headers=headers)
        assert res_list.status_code == 200
        first_id = res_list.json()["items"][0]["id"]
        res_det = client.get(f"/api/v1/invoices/{first_id}", headers=headers)
        assert res_det.status_code == 200
        assert res_det.json()["id"] == first_id

    for headers in (auth_headers_treasurer, auth_headers_resident_101):
        assert client.get("/api/v1/invoices", headers=headers).status_code == 403
        assert client.get(f"/api/v1/invoices?billing_period_id={period_id}", headers=headers).status_code == 403
        assert client.get("/api/v1/invoices/1", headers=headers).status_code == 403

    assert client.get("/api/v1/invoices").status_code == 401
    assert client.get("/api/v1/invoices/1").status_code == 401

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
        res_pw = client.get("/api/v1/invoices", headers={"Authorization": f"Bearer {token}"})
        assert res_pw.status_code == 403
        assert res_pw.json().get("code") == "PASSWORD_CHANGE_REQUIRED"
    finally:
        user.must_change_password = orig_flag
        db_session.commit()


# ==============================================================================
# 2. Danh sách, phân trang, sắp xếp & bộ lọc (GET /invoices)
# ==============================================================================

def test_list_invoices_pagination_sorting_and_boundaries(
    client, auth_headers_accountant, setup_us47_environment
):
    """AC-47.1: Phân trang không trùng ID, sắp xếp id DESC, kiểm tra biên page/page_size và kết quả rỗng."""
    period_id = setup_us47_environment["period_id"]

    data1 = client.get(
        f"/api/v1/invoices?billing_period_id={period_id}&page=1&page_size=3",
        headers=auth_headers_accountant,
    ).json()
    data2 = client.get(
        f"/api/v1/invoices?billing_period_id={period_id}&page=2&page_size=3",
        headers=auth_headers_accountant,
    ).json()
    assert data1["page"] == 1 and data1["page_size"] == 3 and len(data1["items"]) == 3
    assert data1["total"] >= 7 and data1["total_pages"] >= 3
    assert data2["page"] == 2 and len(data2["items"]) == 3
    assert set(x["id"] for x in data1["items"]).isdisjoint(x["id"] for x in data2["items"])

    ids_all = [
        inv["id"]
        for inv in client.get("/api/v1/invoices?page=1&page_size=10", headers=auth_headers_accountant).json()["items"]
    ]
    assert ids_all == sorted(ids_all, reverse=True)

    assert client.get("/api/v1/invoices?page=1&page_size=101", headers=auth_headers_accountant).status_code == 400
    assert client.get("/api/v1/invoices?page=0&page_size=20", headers=auth_headers_accountant).status_code == 400

    empty = client.get("/api/v1/invoices?household_id=99999", headers=auth_headers_accountant)
    assert empty.status_code == 200
    assert empty.json()["items"] == []
    assert empty.json()["total"] == 0
    assert empty.json()["total_pages"] == 0


def test_list_invoices_filters_and_codes(
    client, auth_headers_accountant, db_session, setup_us47_environment
):
    """AC-47.1: Lọc theo kỳ thu, hộ gia đình, trạng thái UNPAID/PAID, tổ hợp và kèm mã hộ/mã căn/diện tích."""
    period_id = setup_us47_environment["period_id"]
    hh_full = setup_us47_environment["households"]["HH_US47_FULL"]
    hh_area = setup_us47_environment["households"]["HH_US47_AREA_ONLY"]

    by_period = client.get(
        f"/api/v1/invoices?billing_period_id={period_id}", headers=auth_headers_accountant
    ).json()["items"]
    assert len(by_period) >= 7
    assert all(inv["billing_period_id"] == period_id for inv in by_period)

    miss_period = client.get(
        "/api/v1/invoices?billing_period_id=99999", headers=auth_headers_accountant
    ).json()
    assert miss_period["items"] == [] and miss_period["total"] == 0

    inv_full = client.get(
        f"/api/v1/invoices?household_id={hh_full.id}", headers=auth_headers_accountant
    ).json()["items"]
    assert len(inv_full) == 1
    assert inv_full[0]["household_code"] == "HH_US47_FULL"
    assert inv_full[0]["apartment_code"] == "APT_US47_101"
    assert inv_full[0]["apartment_area"] == 85.5

    inv_to_pay = db_session.scalar(select(Invoice).where(Invoice.billing_period_id == period_id))
    inv_to_pay.status = "PAID"
    inv_to_pay.paid_amount = inv_to_pay.total_due
    db_session.commit()

    unpaid_items = client.get(
        f"/api/v1/invoices?billing_period_id={period_id}&status=UNPAID",
        headers=auth_headers_accountant,
    ).json()["items"]
    paid_items = client.get(
        f"/api/v1/invoices?billing_period_id={period_id}&status=PAID",
        headers=auth_headers_accountant,
    ).json()["items"]
    assert len(unpaid_items) >= 1 and all(x["status"] == "UNPAID" for x in unpaid_items)
    assert any(x["id"] == inv_to_pay.id for x in paid_items)

    combo = client.get(
        f"/api/v1/invoices?billing_period_id={period_id}&household_id={hh_area.id}&status=UNPAID",
        headers=auth_headers_accountant,
    ).json()["items"]
    assert len(combo) == 1
    assert combo[0]["household_id"] == hh_area.id
    assert combo[0]["status"] == "UNPAID"


# ==============================================================================
# 3. Chi tiết giấy báo, cơ cấu khoản thu & công thức (GET /invoices/{id})
# ==============================================================================

def test_get_invoice_detail_and_not_found(
    client, auth_headers_accountant, setup_us47_environment
):
    """AC-47.1: Chi tiết giấy báo đầy đủ trường tổng hợp và mảng items; không tồn tại -> 404 kèm details."""
    period_id = setup_us47_environment["period_id"]
    hh_full = setup_us47_environment["households"]["HH_US47_FULL"]
    inv_id = _find_invoice(client, auth_headers_accountant, period_id, hh_full.id)["id"]

    res_det = client.get(f"/api/v1/invoices/{inv_id}", headers=auth_headers_accountant)
    assert res_det.status_code == 200
    data = res_det.json()
    assert data["id"] == inv_id
    assert data["billing_period_id"] == period_id
    assert data["household_id"] == hh_full.id
    assert data["household_code"] == "HH_US47_FULL"
    assert data["apartment_code"] == "APT_US47_101"
    assert data["apartment_area"] == 85.5
    assert data["status"] == "UNPAID"
    assert data["total_due"] > 0
    assert data["total_due"] == data["fee_amount"] - data["discount_amount"] + data["previous_debt"] - data["credit_applied"]
    assert isinstance(data["items"], list) and len(data["items"]) >= 4

    res_404 = client.get("/api/v1/invoices/99999", headers=auth_headers_accountant)
    assert res_404.status_code == 404
    err = res_404.json()
    assert err["code"] == "NOT_FOUND"
    assert err["details"][0]["field"] == "id"


def test_invoice_detail_breakdowns_parking_mgt_and_utility_split(
    client, auth_headers_accountant, setup_us47_environment
):
    """AC-47.1, US-37, CR-BE-06: Thể hiện rõ dòng xe, phí quản lý theo m² và tách điện METERED khỏi hóa đơn bắt buộc."""
    period_id = setup_us47_environment["period_id"]
    ft = setup_us47_environment["fee_types"]

    hh_full = setup_us47_environment["households"]["HH_US47_FULL"]
    full_id = _find_invoice(client, auth_headers_accountant, period_id, hh_full.id)["id"]
    full_items = {
        it["fee_type_id"]: it
        for it in client.get(f"/api/v1/invoices/{full_id}", headers=auth_headers_accountant).json()["items"]
    }

    moto = full_items[ft["moto"].id]
    assert moto["fee_name"] == "Phí gửi xe máy"
    assert moto["quantity"] == 2.0 and moto["unit_price"] == 70000
    assert moto["gross_amount"] == 140000 and moto["net_amount"] == 140000
    assert "2 Phí gửi xe máy" in moto["description"]

    car = full_items[ft["car"].id]
    assert car["fee_name"] == "Phí gửi ô tô"
    assert car["quantity"] == 1.0 and car["unit_price"] == 1200000
    assert car["gross_amount"] == 1200000 and car["net_amount"] == 1200000

    mgt = full_items[ft["mgt"].id]
    assert mgt["fee_name"] == "Phí quản lý"
    assert mgt["quantity"] == 85.5 and mgt["unit_price"] == 8000
    assert mgt["gross_amount"] == 684000 and mgt["net_amount"] == 684000
    assert "m²" in mgt["description"] and "8,000 đ" in mgt["description"]

    # Theo CR-BE-06: Phí điện METERED/is_pass_through tách sang /utility-bills
    hh_util = setup_us47_environment["households"]["HH_US47_UTILITY_ONLY"]
    util_id = _find_invoice(client, auth_headers_accountant, period_id, hh_util.id)["id"]
    util_items = {
        it["fee_type_id"]: it
        for it in client.get(f"/api/v1/invoices/{util_id}", headers=auth_headers_accountant).json()["items"]
    }
    assert ft["elec"].id not in util_items
    assert ft["mgt"].id in util_items


def test_invoice_detail_exemption_debt_credit_and_partial_status(
    client, auth_headers_accountant, db_session, setup_us47_environment
):
    """AC-47.1, US-15: Ghi nhận miễn giảm 20%, nợ cũ, số dư có và trạng thái PARTIAL."""
    period_id = setup_us47_environment["period_id"]
    ft_mgt = setup_us47_environment["fee_types"]["mgt"]

    hh_ex = setup_us47_environment["households"]["HH_US47_EXEMPTION"]
    inv_ex = _find_invoice(client, auth_headers_accountant, period_id, hh_ex.id)
    assert inv_ex["fee_amount"] == 610000
    assert inv_ex["discount_amount"] == 112000
    assert inv_ex["total_due"] == 498000
    ex_items = {
        it["fee_type_id"]: it
        for it in client.get(f"/api/v1/invoices/{inv_ex['id']}", headers=auth_headers_accountant).json()["items"]
    }
    assert ex_items[ft_mgt.id]["gross_amount"] == 560000
    assert ex_items[ft_mgt.id]["discount_amount"] == 112000
    assert ex_items[ft_mgt.id]["net_amount"] == 448000

    hh_debt = setup_us47_environment["households"]["HH_US47_DEBT"]
    inv_debt = db_session.scalar(
        select(Invoice).where(
            Invoice.billing_period_id == period_id,
            Invoice.household_id == hh_debt.id,
        )
    )
    inv_debt.previous_debt = Decimal("500000")
    inv_debt.credit_applied = Decimal("100000")
    inv_debt.total_due = inv_debt.fee_amount - inv_debt.discount_amount + inv_debt.previous_debt - inv_debt.credit_applied
    inv_debt.paid_amount = Decimal("100000")
    inv_debt.status = "PARTIAL"
    db_session.commit()

    det = client.get(f"/api/v1/invoices/{inv_debt.id}", headers=auth_headers_accountant).json()
    assert det["previous_debt"] == 500000
    assert det["credit_applied"] == 100000
    assert det["total_due"] == int(inv_debt.total_due)
    assert det["status"] == "PARTIAL"
    assert det["paid_amount"] == 100000


def test_invoices_and_items_formula_integrity(
    client, auth_headers_accountant, setup_us47_environment
):
    """AC-17.1, AC-47.1: Toàn bộ hóa đơn và dòng phí thỏa mãn công thức tiền tệ và đầy đủ trường hiển thị."""
    period_id = setup_us47_environment["period_id"]
    invoices = client.get(
        f"/api/v1/invoices?billing_period_id={period_id}&page_size=100",
        headers=auth_headers_accountant,
    ).json()["items"]
    assert len(invoices) >= 7

    for inv in invoices:
        expected_total = inv["fee_amount"] - inv["discount_amount"] + inv["previous_debt"] - inv["credit_applied"]
        assert inv["total_due"] == max(0, expected_total)

        det = client.get(f"/api/v1/invoices/{inv['id']}", headers=auth_headers_accountant).json()
        for item in det["items"]:
            assert item["invoice_id"] == inv["id"]
            assert item["fee_name"] and len(item["fee_name"].strip()) > 0
            assert item["quantity"] > 0 and item["unit_price"] > 0
            assert item["gross_amount"] >= item["discount_amount"] >= 0
            assert item["net_amount"] == item["gross_amount"] - item["discount_amount"] >= 0
            assert item["paid_amount"] >= 0
            assert item["description"] is not None


# ==============================================================================
# 4. Hiệu năng & kết xuất giấy báo DOC-01 hàng loạt (AC-47.1)
# ==============================================================================

def test_invoices_performance_and_batch_print_simulation(
    client, auth_headers_accountant, setup_us47_environment
):
    """AC-47.1: Phản hồi list/detail <= 1s và duyệt in hàng loạt toàn bộ hộ <= 2s."""
    period_id = setup_us47_environment["period_id"]

    t0 = time.perf_counter()
    res_list = client.get(
        f"/api/v1/invoices?billing_period_id={period_id}&page_size=100",
        headers=auth_headers_accountant,
    )
    list_duration = time.perf_counter() - t0
    assert res_list.status_code == 200
    assert list_duration < 1.0, f"Thời gian list {list_duration:.3f}s vượt 1s"

    invoices = res_list.json()["items"]
    assert len(invoices) >= 7

    t1 = time.perf_counter()
    for idx, inv in enumerate(invoices):
        t_item = time.perf_counter()
        res_det = client.get(f"/api/v1/invoices/{inv['id']}", headers=auth_headers_accountant)
        item_duration = time.perf_counter() - t_item
        assert res_det.status_code == 200
        if idx == 0:
            assert item_duration < 1.0, f"Thời gian detail {item_duration:.3f}s vượt 1s"
        detail = res_det.json()
        assert "items" in detail and detail["household_code"] != ""

    batch_duration = time.perf_counter() - t1 + list_duration
    assert batch_duration < 2.0, f"Tổng thời gian kết xuất {batch_duration:.3f}s vượt 2s"


def test_invoice_notice_pdf_and_batch_notices_export(
    client, auth_headers_accountant, auth_headers_bqt, setup_us47_environment
):
    """AC-47.1: Xuất DOC-01 PDF đơn lẻ (/invoices/{id}/notice) và hàng loạt (?format=pdf|xlsx)."""
    period_id = setup_us47_environment["period_id"]
    hh_full = setup_us47_environment["households"]["HH_US47_FULL"]
    inv_id = _find_invoice(client, auth_headers_bqt, period_id, hh_full.id)["id"]

    r_pdf = client.get(f"/api/v1/invoices/{inv_id}/notice", headers=auth_headers_bqt)
    assert r_pdf.status_code == 200
    assert r_pdf.headers["content-type"].startswith("application/pdf")
    assert r_pdf.content.startswith(b"%PDF")

    r_batch_pdf = client.get(
        f"/api/v1/billing-periods/{period_id}/notices?format=pdf",
        headers=auth_headers_accountant,
    )
    assert r_batch_pdf.status_code == 200
    assert r_batch_pdf.content.startswith(b"%PDF")

    r_batch_xlsx = client.get(
        f"/api/v1/billing-periods/{period_id}/notices?format=xlsx",
        headers=auth_headers_accountant,
    )
    assert r_batch_xlsx.status_code == 200
    wb = load_workbook(io.BytesIO(r_batch_xlsx.content))
    assert wb.active.max_row >= 8
