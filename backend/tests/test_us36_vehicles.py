"""
Test Suite for User Story US-36: Quản lý phương tiện gửi tại chung cư (Vehicles).

Standards:
- docs/openapi.yaml:
  - GET /vehicles (listVehicles, US-36)
  - POST /vehicles (createVehicle, US-36)
  - PATCH /vehicles/{id} (updateVehicle, US-36)
  - POST /vehicles/{id}/unregister (unregisterVehicle, US-36)
- docs/PRODUCT_BACKLOG.md (AC-36.1, AC-36.2, AC-36.3)
"""

from datetime import date

import pytest
from sqlalchemy import select

from app.models.property import Household
from app.models.user import AuditLog
from app.models.vehicle import Vehicle
from tests.conftest import IS_POSTGRES_TEST

US36_HOUSEHOLD_CODES = ("H_US36_01", "H_US36_02", "H_INACTIVE_36")


@pytest.fixture(autouse=True)
def clean_vehicle_tables(db_session):
    """Đảm bảo các bảng liên quan sạch sẽ trước và sau mỗi test."""
    def _cleanup():
        if IS_POSTGRES_TEST:
            return
        db_session.query(AuditLog).filter(AuditLog.entity_type == "VEHICLE").delete(
            synchronize_session=False
        )
        db_session.query(Vehicle).delete(synchronize_session=False)
        db_session.query(Household).filter(
            Household.household_code.in_(US36_HOUSEHOLD_CODES)
        ).delete(synchronize_session=False)
        db_session.commit()

    _cleanup()
    yield
    _cleanup()


@pytest.fixture
def sample_household(db_session):
    """Tạo 1 hộ gia đình đang hoạt động."""
    hh = Household(
        household_code="H_US36_01",
        status="ACTIVE",
        contact_phone="0911223344",
        note="Hộ gia đình mẫu test xe",
    )
    db_session.add(hh)
    db_session.commit()
    db_session.refresh(hh)
    return hh


@pytest.fixture
def sample_household_2(db_session):
    """Tạo hộ gia đình thứ hai."""
    hh = Household(
        household_code="H_US36_02",
        status="ACTIVE",
        contact_phone="0988776655",
        note="Hộ gia đình thứ hai",
    )
    db_session.add(hh)
    db_session.commit()
    db_session.refresh(hh)
    return hh


@pytest.fixture
def inactive_household(db_session):
    """Tạo hộ gia đình đã ngừng quản lý."""
    hh = Household(
        household_code="H_INACTIVE_36",
        status="INACTIVE",
        contact_phone="0900000000",
        note="Hộ đã dọn đi",
    )
    db_session.add(hh)
    db_session.commit()
    db_session.refresh(hh)
    return hh


# ==============================================================================
# 1. Tra cứu, lọc và phân trang phương tiện (GET /vehicles)
# ==============================================================================

def test_list_vehicles_empty_pagination_and_sorting(
    client, auth_headers_bqt, sample_household, db_session
):
    """AC-36.1: Danh sách rỗng mặc định, phân trang đúng và sắp xếp id giảm dần."""
    res_empty = client.get("/api/v1/vehicles", headers=auth_headers_bqt)
    assert res_empty.status_code == 200
    empty_data = res_empty.json()
    assert empty_data["items"] == []
    assert empty_data["total"] == 0
    assert empty_data["page"] == 1
    assert empty_data["page_size"] == 20

    created = []
    for i in range(1, 6):
        v = Vehicle(
            household_id=sample_household.id,
            plate_number=f"29A-{i:03d}.99",
            vehicle_type="MOTORBIKE",
            brand="Honda",
            color="Đen",
            status="ACTIVE",
            registered_date=date(2026, 1, i),
        )
        db_session.add(v)
        created.append(v)
    db_session.commit()

    res1 = client.get("/api/v1/vehicles?page=1&page_size=2", headers=auth_headers_bqt)
    assert res1.status_code == 200
    data1 = res1.json()
    assert data1["total"] == 5
    assert len(data1["items"]) == 2
    assert data1["page"] == 1
    assert data1["page_size"] == 2
    assert data1["items"][0]["id"] == created[-1].id
    assert data1["items"][1]["id"] == created[-2].id

    res3 = client.get("/api/v1/vehicles?page=3&page_size=2", headers=auth_headers_bqt)
    assert res3.status_code == 200
    assert len(res3.json()["items"]) == 1


def test_list_vehicles_filters_and_wildcard_escape(
    client, auth_headers_bqt, sample_household, sample_household_2, db_session
):
    """AC-36.1: Lọc theo hộ, trạng thái, loại xe, tổ hợp, tìm biển số chuẩn hóa và chặn SQL wildcard."""
    db_session.add_all([
        Vehicle(
            household_id=sample_household.id,
            plate_number="29A-001",
            vehicle_type="CAR",
            status="ACTIVE",
        ),
        Vehicle(
            household_id=sample_household.id,
            plate_number="29A-002",
            vehicle_type="CAR",
            status="INACTIVE",
            unregistered_date=date(2026, 2, 1),
        ),
        Vehicle(
            household_id=sample_household.id,
            plate_number="29A-999.88",
            vehicle_type="MOTORBIKE",
            status="ACTIVE",
        ),
        Vehicle(
            household_id=sample_household.id,
            plate_number="29A-BIKE",
            vehicle_type="BICYCLE",
            status="ACTIVE",
        ),
        Vehicle(
            household_id=sample_household_2.id,
            plate_number="29A-004",
            vehicle_type="CAR",
            status="ACTIVE",
        ),
    ])
    db_session.commit()

    res_hh = client.get(
        f"/api/v1/vehicles?household_id={sample_household_2.id}",
        headers=auth_headers_bqt,
    )
    assert res_hh.status_code == 200
    assert res_hh.json()["total"] == 1
    assert res_hh.json()["items"][0]["household_id"] == sample_household_2.id
    assert res_hh.json()["items"][0]["plate_number"] == "29A-004"

    res_act = client.get("/api/v1/vehicles?status=ACTIVE", headers=auth_headers_bqt)
    assert res_act.status_code == 200
    assert res_act.json()["total"] == 4
    assert all(it["status"] == "ACTIVE" for it in res_act.json()["items"])

    res_inact = client.get("/api/v1/vehicles?status=INACTIVE", headers=auth_headers_bqt)
    assert res_inact.status_code == 200
    assert res_inact.json()["total"] == 1
    assert res_inact.json()["items"][0]["status"] == "INACTIVE"

    res_type = client.get("/api/v1/vehicles?vehicle_type=BICYCLE", headers=auth_headers_bqt)
    assert res_type.status_code == 200
    assert res_type.json()["total"] == 1
    assert res_type.json()["items"][0]["vehicle_type"] == "BICYCLE"

    # Tìm kiếm biển số chuẩn hóa chữ thường và khoảng trắng
    res_search = client.get(
        "/api/v1/vehicles",
        params={"plate_number": "  29a - 999.88  "},
        headers=auth_headers_bqt,
    )
    assert res_search.status_code == 200
    assert res_search.json()["total"] == 1
    assert res_search.json()["items"][0]["plate_number"] == "29A-999.88"

    # Escape SQL wildcards ('%' và '_')
    for wildcard in ("%", "_"):
        res_wc = client.get(
            "/api/v1/vehicles",
            params={"plate_number": wildcard},
            headers=auth_headers_bqt,
        )
        assert res_wc.status_code == 200
        assert res_wc.json()["total"] == 0

    # Lọc tổ hợp phục vụ tính phí gửi xe (US-17 / US-37)
    res_combo = client.get(
        "/api/v1/vehicles",
        params={
            "household_id": sample_household.id,
            "status": "ACTIVE",
            "vehicle_type": "CAR",
        },
        headers=auth_headers_bqt,
    )
    assert res_combo.status_code == 200
    assert res_combo.json()["total"] == 1
    assert res_combo.json()["items"][0]["plate_number"] == "29A-001"


# ==============================================================================
# 2. Đăng ký phương tiện & validation (POST /vehicles)
# ==============================================================================

@pytest.mark.parametrize(
    "vehicle_type,plate_input,expected_plate,extra,expected_date",
    [
        (
            "MOTORBIKE",
            "29B1-123.45",
            "29B1-123.45",
            {"brand": "Honda SH 150i", "color": "Trắng", "registered_date": "2026-01-15"},
            "2026-01-15",
        ),
        (
            "CAR",
            "30H-888.88",
            "30H-888.88",
            {"brand": "Mercedes GLC 300", "color": "Đen"},
            None,
        ),
        (
            "BICYCLE",
            "XE-DAP-001",
            "XE-DAP-001",
            {"brand": "Giant Escape 3", "color": "Xanh dương"},
            None,
        ),
        (
            "MOTORBIKE",
            "  29a - 999.99  ",
            "29A-999.99",
            {},
            None,
        ),
    ],
)
def test_create_vehicle_types_normalization_and_audit(
    client,
    auth_headers_bqt,
    sample_household,
    db_session,
    vehicle_type,
    plate_input,
    expected_plate,
    extra,
    expected_date,
):
    """AC-36.1: Đăng ký MOTORBIKE/CAR/BICYCLE, mặc định ngày đăng ký, chuẩn hóa biển số và ghi AuditLog."""
    payload = {
        "household_id": sample_household.id,
        "plate_number": plate_input,
        "vehicle_type": vehicle_type,
        **extra,
    }
    res = client.post("/api/v1/vehicles", json=payload, headers=auth_headers_bqt)
    assert res.status_code == 201
    data = res.json()
    assert data["household_id"] == sample_household.id
    assert data["plate_number"] == expected_plate
    assert data["vehicle_type"] == vehicle_type
    assert data["status"] == "ACTIVE"
    assert data["unregistered_date"] is None
    assert data["registered_date"] == (expected_date or str(date.today()))
    for key in ("brand", "color"):
        if key in extra:
            assert data[key] == extra[key]

    audit = db_session.scalar(
        select(AuditLog).where(
            AuditLog.entity_type == "VEHICLE",
            AuditLog.action == "CREATE_VEHICLE",
            AuditLog.entity_id == str(data["id"]),
        )
    )
    assert audit is not None
    assert audit.user_id == 5
    assert audit.new_value["plate_number"] == expected_plate
    assert audit.new_value["vehicle_type"] == vehicle_type
    assert "Đăng ký phương tiện" in audit.reason


@pytest.mark.parametrize(
    "target,plate_number,vehicle_type,expected_status,expected_code,msg_fragment",
    [
        ("missing", "29A-123.45", "MOTORBIKE", 404, "NOT_FOUND", None),
        ("inactive", "29A-123.45", "MOTORBIKE", 400, "VALIDATION_ERROR", "đã ngừng hoạt động"),
        ("active", "    ", "MOTORBIKE", 400, "VALIDATION_ERROR", None),
        ("active", "29A-123.45", "TRUCK", 400, "VALIDATION_ERROR", None),
    ],
)
def test_create_vehicle_validation_errors(
    client,
    auth_headers_bqt,
    sample_household,
    inactive_household,
    target,
    plate_number,
    vehicle_type,
    expected_status,
    expected_code,
    msg_fragment,
):
    """AC-36.1: Từ chối hộ không tồn tại/ngừng hoạt động, biển số rỗng và loại xe không hợp lệ."""
    hh_id = (
        999999
        if target == "missing"
        else inactive_household.id
        if target == "inactive"
        else sample_household.id
    )
    res = client.post(
        "/api/v1/vehicles",
        json={"household_id": hh_id, "plate_number": plate_number, "vehicle_type": vehicle_type},
        headers=auth_headers_bqt,
    )
    assert res.status_code == expected_status
    body = res.json()
    assert body["code"] == expected_code
    if msg_fragment:
        assert msg_fragment in body["message"]


def test_create_vehicle_duplicate_plate_and_reuse_after_unregister(
    client, auth_headers_bqt, sample_household, sample_household_2
):
    """AC-36.1, AC-36.2: Chặn trùng biển số ACTIVE (không phân biệt hoa/thường/khoảng trắng), cho phép tái đăng ký sau hủy."""
    res1 = client.post(
        "/api/v1/vehicles",
        json={"household_id": sample_household.id, "plate_number": "29A-123.45", "vehicle_type": "CAR"},
        headers=auth_headers_bqt,
    )
    assert res1.status_code == 201
    v_id = res1.json()["id"]

    # Trùng chính xác và trùng sau chuẩn hóa (khác hộ) -> 409 DUPLICATE_PLATE
    for dup_plate in ("29A-123.45", "  29a - 123.45  "):
        res_dup = client.post(
            "/api/v1/vehicles",
            json={"household_id": sample_household_2.id, "plate_number": dup_plate, "vehicle_type": "CAR"},
            headers=auth_headers_bqt,
        )
        assert res_dup.status_code == 409
        assert res_dup.json()["code"] == "DUPLICATE_PLATE"
        assert "đã được đăng ký" in res_dup.json()["message"]

    # Hủy đăng ký xe cũ rồi đăng ký lại cùng biển số cho hộ khác -> 201
    assert client.post(f"/api/v1/vehicles/{v_id}/unregister", headers=auth_headers_bqt).status_code == 200
    res_reuse = client.post(
        "/api/v1/vehicles",
        json={"household_id": sample_household_2.id, "plate_number": "29A-123.45", "vehicle_type": "CAR"},
        headers=auth_headers_bqt,
    )
    assert res_reuse.status_code == 201
    assert res_reuse.json()["status"] == "ACTIVE"


# ==============================================================================
# 3. Cập nhật thông tin phương tiện (PATCH /vehicles/{id})
# ==============================================================================

def test_update_vehicle_fields_normalization_self_plate_and_audit(
    client, auth_headers_bqt, sample_household, db_session
):
    """AC-36.1: Cập nhật hãng/màu/biển số, chuẩn hóa biển, xóa trường optional, không tự xung đột và ghi AuditLog."""
    v = Vehicle(
        household_id=sample_household.id,
        plate_number="29A-OLD-01",
        vehicle_type="CAR",
        brand="Mazda 3",
        color="Đỏ",
        status="ACTIVE",
    )
    db_session.add(v)
    db_session.commit()

    # Đổi brand & color, giữ nguyên biển số
    res1 = client.patch(
        f"/api/v1/vehicles/{v.id}",
        json={"brand": "Mazda 6", "color": "Xám"},
        headers=auth_headers_bqt,
    )
    assert res1.status_code == 200
    assert res1.json()["brand"] == "Mazda 6"
    assert res1.json()["color"] == "Xám"
    assert res1.json()["plate_number"] == "29A-OLD-01"

    # Đổi biển số có chuẩn hóa và xóa brand=None (giữ nguyên color)
    res2 = client.patch(
        f"/api/v1/vehicles/{v.id}",
        json={"plate_number": "  30h - 111.22  ", "brand": None},
        headers=auth_headers_bqt,
    )
    assert res2.status_code == 200
    assert res2.json()["plate_number"] == "30H-111.22"
    assert res2.json()["brand"] is None
    assert res2.json()["color"] == "Xám"

    # Gửi lại đúng biển số hiện tại kèm đổi màu -> không xung đột với chính mình
    res3 = client.patch(
        f"/api/v1/vehicles/{v.id}",
        json={"plate_number": "30H-111.22", "color": "Vàng cát"},
        headers=auth_headers_bqt,
    )
    assert res3.status_code == 200
    assert res3.json()["color"] == "Vàng cát"

    audit = db_session.scalar(
        select(AuditLog).where(
            AuditLog.entity_type == "VEHICLE",
            AuditLog.action == "UPDATE_VEHICLE",
            AuditLog.entity_id == str(v.id),
        ).order_by(AuditLog.id.desc())
    )
    assert audit is not None
    assert audit.user_id == 5
    assert audit.old_value["color"] == "Xám"
    assert audit.new_value["color"] == "Vàng cát"


def test_update_vehicle_errors_and_conflicts(
    client, auth_headers_bqt, sample_household, db_session
):
    """AC-36.1: PATCH không tồn tại -> 404, trùng biển active khác -> 409, null bắt buộc -> 400."""
    res_404 = client.patch(
        "/api/v1/vehicles/999999",
        json={"color": "Đỏ"},
        headers=auth_headers_bqt,
    )
    assert res_404.status_code == 404
    assert res_404.json()["code"] == "NOT_FOUND"

    v1 = Vehicle(household_id=sample_household.id, plate_number="29A-EXISTS", vehicle_type="CAR", status="ACTIVE")
    v2 = Vehicle(household_id=sample_household.id, plate_number="29A-TARGET", vehicle_type="CAR", status="ACTIVE")
    db_session.add_all([v1, v2])
    db_session.commit()

    res_dup = client.patch(
        f"/api/v1/vehicles/{v2.id}",
        json={"plate_number": "29A-EXISTS"},
        headers=auth_headers_bqt,
    )
    assert res_dup.status_code == 409
    assert res_dup.json()["code"] == "DUPLICATE_PLATE"

    for payload in ({"plate_number": None}, {"vehicle_type": None}):
        res_null = client.patch(
            f"/api/v1/vehicles/{v2.id}",
            json=payload,
            headers=auth_headers_bqt,
        )
        assert res_null.status_code == 400
        assert res_null.json()["code"] == "VALIDATION_ERROR"


# ==============================================================================
# 4. Hủy đăng ký phương tiện (POST /vehicles/{id}/unregister)
# ==============================================================================

@pytest.mark.parametrize(
    "request_kwargs,expected_date",
    [
        ({}, None),
        ({"json": {}}, None),
        ({"json": {"unregistered_date": "2026-06-30"}}, "2026-06-30"),
    ],
)
def test_unregister_vehicle_modes_and_audit(
    client, auth_headers_bqt, sample_household, db_session, request_kwargs, expected_date
):
    """AC-36.1, AC-36.2: Hủy đăng ký không body, body {}, hoặc ngày chỉ định; cập nhật DB và ghi AuditLog."""
    v = Vehicle(
        household_id=sample_household.id,
        plate_number="29A-UNREG-1",
        vehicle_type="MOTORBIKE",
        status="ACTIVE",
        registered_date=date(2026, 1, 1),
    )
    db_session.add(v)
    db_session.commit()

    res = client.post(
        f"/api/v1/vehicles/{v.id}/unregister",
        headers=auth_headers_bqt,
        **request_kwargs,
    )
    assert res.status_code == 200
    expected = expected_date or str(date.today())
    data = res.json()
    assert data["id"] == v.id
    assert data["status"] == "INACTIVE"
    assert data["unregistered_date"] == expected

    db_session.expire_all()
    reloaded = db_session.get(Vehicle, v.id)
    assert reloaded.status == "INACTIVE"
    assert str(reloaded.unregistered_date) == expected

    audit = db_session.scalar(
        select(AuditLog).where(
            AuditLog.entity_type == "VEHICLE",
            AuditLog.action == "UNREGISTER_VEHICLE",
            AuditLog.entity_id == str(v.id),
        )
    )
    assert audit is not None
    assert audit.user_id == 5
    assert audit.old_value["status"] == "ACTIVE"
    assert audit.new_value["status"] == "INACTIVE"
    assert f"Hủy đăng ký phương tiện ID {v.id}" in audit.reason


def test_unregister_vehicle_errors(
    client, auth_headers_bqt, sample_household, db_session
):
    """AC-36.1, AC-36.2: Hủy xe không tồn tại -> 404, ngày hủy trước ngày đăng ký -> 400, đã INACTIVE -> 409."""
    res_404 = client.post("/api/v1/vehicles/999999/unregister", headers=auth_headers_bqt)
    assert res_404.status_code == 404
    assert res_404.json()["code"] == "NOT_FOUND"

    v_active = Vehicle(
        household_id=sample_household.id,
        plate_number="29A-DATE-ORDER",
        vehicle_type="CAR",
        status="ACTIVE",
        registered_date=date(2026, 5, 1),
    )
    v_inactive = Vehicle(
        household_id=sample_household.id,
        plate_number="29A-INACTIVE-ALREADY",
        vehicle_type="MOTORBIKE",
        status="INACTIVE",
        registered_date=date(2026, 1, 1),
        unregistered_date=date(2026, 2, 1),
    )
    db_session.add_all([v_active, v_inactive])
    db_session.commit()

    res_date = client.post(
        f"/api/v1/vehicles/{v_active.id}/unregister",
        json={"unregistered_date": "2026-04-30"},
        headers=auth_headers_bqt,
    )
    assert res_date.status_code == 400
    assert res_date.json()["code"] == "VALIDATION_ERROR"
    assert "không được nhỏ hơn ngày đăng ký" in res_date.json()["message"]

    res_already = client.post(
        f"/api/v1/vehicles/{v_inactive.id}/unregister",
        headers=auth_headers_bqt,
    )
    assert res_already.status_code == 409
    assert res_already.json()["code"] == "ALREADY_INACTIVE"
    assert "đã ở trạng thái ngừng gửi" in res_already.json()["message"]


# ==============================================================================
# 5. Xe đạp không biển số & phân quyền ACCOUNTANT (AC-36.3)
# ==============================================================================

def test_bicycle_without_plate_and_accountant_rbac(
    client, auth_headers_bqt, auth_headers_accountant, sample_household
):
    """AC-36.3: Cho phép nhiều xe đạp không biển số; ACCOUNTANT chỉ có quyền đọc, bị chặn POST 403."""
    for idx in range(2):
        res = client.post(
            "/api/v1/vehicles",
            json={
                "household_id": sample_household.id,
                "vehicle_type": "BICYCLE",
                "plate_number": None,
                "brand": f"Thống Nhất #{idx + 1}",
            },
            headers=auth_headers_bqt,
        )
        assert res.status_code == 201
        assert res.json()["plate_number"] is None

    res_list = client.get(
        f"/api/v1/vehicles?household_id={sample_household.id}",
        headers=auth_headers_accountant,
    )
    assert res_list.status_code == 200
    assert res_list.json()["total"] == 2

    res_forbidden = client.post(
        "/api/v1/vehicles",
        json={"household_id": sample_household.id, "vehicle_type": "BICYCLE"},
        headers=auth_headers_accountant,
    )
    assert res_forbidden.status_code == 403
