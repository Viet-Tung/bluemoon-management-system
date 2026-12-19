"""
Test Suite for User Story US-14: Quản lý lịch sử đơn giá khoản thu (Fee Rates).

Standards:
- docs/openapi.yaml (/fee-types/{id}/rates: GET, POST)
- AC-14.1: Lưu bảng lịch sử đơn giá theo ngày hiệu lực, tự động khép đơn giá cũ,
  ngăn chồng lấn thời gian và ghi Audit Log khi đổi giá.
"""

from datetime import date, timedelta

import pytest
from sqlalchemy import select

from app.models.fee import FeeRate, FeeType
from app.models.user import AuditLog
from tests.conftest import IS_POSTGRES_TEST


@pytest.fixture(autouse=True)
def clean_fee_tables(db_session):
    """Đảm bảo bảng fee_rates, fee_types và audit_logs sạch sẽ trước và sau mỗi test."""
    def _cleanup():
        if IS_POSTGRES_TEST:
            return
        db_session.query(AuditLog).delete()
        db_session.query(FeeRate).delete()
        db_session.query(FeeType).delete()
        db_session.commit()

    _cleanup()
    yield
    _cleanup()


@pytest.fixture
def sample_fee_type(db_session):
    """Tạo 1 khoản thu mẫu để test đơn giá."""
    fee = FeeType(
        code="PQL_TEST_14",
        name="Phí quản lý test US-14",
        fee_group="MANAGEMENT",
        calc_method="PER_M2",
        unit_label="m2",
        cycle="MONTHLY",
        status="ACTIVE",
    )
    db_session.add(fee)
    db_session.commit()
    db_session.refresh(fee)
    return fee


# ==============================================================================
# 1. RBAC & Authentication Tests (AC-14.1)
# ==============================================================================

@pytest.mark.parametrize(
    ("method", "headers"),
    [
        ("GET", {}),
        ("GET", {"Authorization": "Bearer invalid_token_xyz"}),
        ("POST", {}),
    ],
    ids=["get_no_auth", "get_invalid_token", "post_no_auth"],
)
def test_rbac_auth_required_401(client, sample_fee_type, method, headers):
    """AC-14.1: GET/POST /fee-types/{id}/rates yêu cầu xác thực hợp lệ (401)."""
    url = f"/api/v1/fee-types/{sample_fee_type.id}/rates"
    if method == "GET":
        res = client.get(url, headers=headers)
    else:
        res = client.post(url, json={"unit_price": 10000, "effective_from": "2026-01-01"}, headers=headers)
    assert res.status_code == 401


@pytest.mark.parametrize(
    ("headers_fixture", "expected_status"),
    [
        ("auth_headers_treasurer", 403),
        ("auth_headers_resident_101", 403),
        ("auth_headers_bqt", 200),
        ("auth_headers_accountant", 200),
    ],
)
def test_rbac_list_rates_roles(client, sample_fee_type, request, headers_fixture, expected_status):
    """AC-14.1: Chỉ BQT/ACCOUNTANT được xem lịch sử đơn giá; TREASURER/RESIDENT bị 403."""
    headers = request.getfixturevalue(headers_fixture)
    res = client.get(f"/api/v1/fee-types/{sample_fee_type.id}/rates", headers=headers)
    assert res.status_code == expected_status
    if expected_status == 200:
        assert isinstance(res.json(), list)


@pytest.mark.parametrize(
    ("headers_fixture", "expected_status"),
    [
        ("auth_headers_treasurer", 403),
        ("auth_headers_resident_101", 403),
        ("auth_headers_accountant", 201),
    ],
)
def test_rbac_create_rate_roles(client, sample_fee_type, request, headers_fixture, expected_status):
    """AC-14.1: Chỉ ACCOUNTANT (và ADMIN) được tạo đơn giá; TREASURER/RESIDENT bị 403."""
    headers = request.getfixturevalue(headers_fixture)
    res = client.post(
        f"/api/v1/fee-types/{sample_fee_type.id}/rates",
        json={"unit_price": 15000, "effective_from": "2026-01-01"},
        headers=headers,
    )
    assert res.status_code == expected_status


# ==============================================================================
# 2. GET /fee-types/{id}/rates Tests (AC-14.1)
# ==============================================================================

@pytest.mark.parametrize("method", ["GET", "POST"])
def test_rates_fee_type_not_found_404(client, auth_headers_accountant, method):
    """AC-14.1: Khoản thu không tồn tại trả 404 NOT_FOUND cho cả GET và POST."""
    url = "/api/v1/fee-types/999999/rates"
    if method == "GET":
        res = client.get(url, headers=auth_headers_accountant)
    else:
        res = client.post(url, json={"unit_price": 10000, "effective_from": "2026-01-01"}, headers=auth_headers_accountant)
    assert res.status_code == 404
    assert res.json()["code"] == "NOT_FOUND"


def test_list_rates_empty_and_sorted_desc(client, sample_fee_type, auth_headers_accountant, db_session):
    """AC-14.1: Trả [] khi chưa có đơn giá và sắp xếp theo effective_from giảm dần khi có nhiều mốc."""
    res_empty = client.get(f"/api/v1/fee-types/{sample_fee_type.id}/rates", headers=auth_headers_accountant)
    assert res_empty.status_code == 200
    assert res_empty.json() == []

    db_session.add_all([
        FeeRate(fee_type_id=sample_fee_type.id, unit_price=10000, effective_from=date(2025, 1, 1), effective_to=date(2025, 12, 31)),
        FeeRate(fee_type_id=sample_fee_type.id, unit_price=12000, effective_from=date(2026, 1, 1), effective_to=date(2026, 6, 30)),
        FeeRate(fee_type_id=sample_fee_type.id, unit_price=15000, effective_from=date(2026, 7, 1), effective_to=None),
    ])
    db_session.commit()

    res = client.get(f"/api/v1/fee-types/{sample_fee_type.id}/rates", headers=auth_headers_accountant)
    assert res.status_code == 200
    rates = res.json()
    assert len(rates) == 3
    assert [(r["unit_price"], r["effective_from"], r["effective_to"]) for r in rates] == [
        (15000, "2026-07-01", None),
        (12000, "2026-01-01", "2026-06-30"),
        (10000, "2025-01-01", "2025-12-31"),
    ]


def test_list_rates_isolates_fee_types(client, auth_headers_accountant, db_session):
    """AC-14.1: Đơn giá của khoản thu này không bị lẫn sang khoản thu khác."""
    fee1 = FeeType(code="FEE_1", name="Phí 1", fee_group="OTHER", calc_method="PER_HOUSEHOLD", unit_label="hộ", status="ACTIVE")
    fee2 = FeeType(code="FEE_2", name="Phí 2", fee_group="OTHER", calc_method="PER_HOUSEHOLD", unit_label="hộ", status="ACTIVE")
    db_session.add_all([fee1, fee2])
    db_session.commit()

    db_session.add_all([
        FeeRate(fee_type_id=fee1.id, unit_price=50000, effective_from=date(2026, 1, 1), effective_to=None),
        FeeRate(fee_type_id=fee2.id, unit_price=90000, effective_from=date(2026, 1, 1), effective_to=None),
    ])
    db_session.commit()

    for fee, expected_price in ((fee1, 50000), (fee2, 90000)):
        res = client.get(f"/api/v1/fee-types/{fee.id}/rates", headers=auth_headers_accountant)
        assert res.status_code == 200
        rates = res.json()
        assert len(rates) == 1
        assert rates[0]["unit_price"] == expected_price


# ==============================================================================
# 3. POST /fee-types/{id}/rates Creation, Auto-Close & Audit Log (AC-14.1)
# ==============================================================================

def test_create_first_rate_and_audit_log(client, sample_fee_type, auth_headers_accountant, db_session):
    """AC-14.1: Tạo đơn giá đầu tiên (effective_to=None), lưu DB và ghi AuditLog old_value=None."""
    res = client.post(
        f"/api/v1/fee-types/{sample_fee_type.id}/rates",
        json={"unit_price": 15000, "effective_from": "2026-01-01"},
        headers=auth_headers_accountant,
    )
    assert res.status_code == 201
    data = res.json()
    assert data["unit_price"] == 15000
    assert data["effective_from"] == "2026-01-01"
    assert data["effective_to"] is None
    assert data["fee_type_id"] == sample_fee_type.id
    assert "created_at" in data

    rate_in_db = db_session.get(FeeRate, data["id"])
    assert rate_in_db is not None
    assert int(rate_in_db.unit_price) == 15000
    assert rate_in_db.effective_to is None

    audit = db_session.scalar(select(AuditLog).where(AuditLog.action == "CREATE_FEE_RATE"))
    assert audit is not None
    assert audit.entity_type == "FEE_RATE"
    assert audit.entity_id == str(data["id"])
    assert audit.old_value is None
    assert audit.new_value["unit_price"] == 15000


def test_create_rate_auto_closes_and_chains_history(client, sample_fee_type, auth_headers_accountant, db_session):
    """AC-14.1: Đơn giá mới tự động khép đơn giá cũ (ngày liền trước), nối tiếp nhiều mốc và ghi AuditLog."""
    res1 = client.post(
        f"/api/v1/fee-types/{sample_fee_type.id}/rates",
        json={"unit_price": 12000, "effective_from": "2026-01-01"},
        headers=auth_headers_accountant,
    )
    assert res1.status_code == 201
    rate1_id = res1.json()["id"]

    res2 = client.post(
        f"/api/v1/fee-types/{sample_fee_type.id}/rates",
        json={"unit_price": 16000, "effective_from": "2026-07-01"},
        headers=auth_headers_accountant,
    )
    assert res2.status_code == 201
    rate2 = res2.json()
    assert rate2["unit_price"] == 16000
    assert rate2["effective_from"] == "2026-07-01"
    assert rate2["effective_to"] is None

    rate1_in_db = db_session.get(FeeRate, rate1_id)
    assert rate1_in_db.effective_to == date(2026, 6, 30)

    audits = db_session.scalars(
        select(AuditLog).where(AuditLog.action == "CREATE_FEE_RATE").order_by(AuditLog.id.desc())
    ).all()
    assert len(audits) >= 2
    latest_audit = audits[0]
    assert latest_audit.old_value is not None
    assert latest_audit.old_value["rate_id"] == rate1_id
    assert latest_audit.old_value["unit_price"] == 12000
    assert latest_audit.new_value["unit_price"] == 16000

    res3 = client.post(
        f"/api/v1/fee-types/{sample_fee_type.id}/rates",
        json={"unit_price": 18000, "effective_from": "2027-01-01"},
        headers=auth_headers_accountant,
    )
    assert res3.status_code == 201

    rates = db_session.scalars(
        select(FeeRate).where(FeeRate.fee_type_id == sample_fee_type.id).order_by(FeeRate.effective_from.asc())
    ).all()
    assert [(r.effective_from, r.effective_to) for r in rates] == [
        (date(2026, 1, 1), date(2026, 6, 30)),
        (date(2026, 7, 1), date(2026, 12, 31)),
        (date(2027, 1, 1), None),
    ]


def test_create_zero_unit_price_allowed(client, sample_fee_type, auth_headers_accountant):
    """AC-14.1: Đơn giá bằng 0 VNĐ (vd miễn phí gửi xe đạp) là hợp lệ."""
    res = client.post(
        f"/api/v1/fee-types/{sample_fee_type.id}/rates",
        json={"unit_price": 0, "effective_from": "2026-01-01"},
        headers=auth_headers_accountant,
    )
    assert res.status_code == 201
    assert res.json()["unit_price"] == 0


# ==============================================================================
# 4. Overlap Conflicts & Input Validation (AC-14.1)
# ==============================================================================

@pytest.mark.parametrize(
    ("existing_from", "existing_to", "new_from", "expected_msg_fragment"),
    [
        (date(2026, 6, 1), None, "2026-06-01", "phải sau ngày bắt đầu"),
        (date(2026, 6, 1), None, "2026-01-01", None),
        (date(2025, 1, 1), date(2025, 12, 31), "2025-06-01", "chồng lấn"),
    ],
    ids=["same_as_active", "earlier_than_active", "inside_closed_rate"],
)
def test_create_rate_overlap_conflicts_409(
    client,
    sample_fee_type,
    auth_headers_accountant,
    db_session,
    existing_from,
    existing_to,
    new_from,
    expected_msg_fragment,
):
    """AC-14.1: Trùng/trước đơn giá đang mở hoặc nằm trong khoảng đơn giá đã đóng trả 409 RATE_OVERLAP."""
    db_session.add(
        FeeRate(
            fee_type_id=sample_fee_type.id,
            unit_price=10000,
            effective_from=existing_from,
            effective_to=existing_to,
        )
    )
    db_session.commit()

    res = client.post(
        f"/api/v1/fee-types/{sample_fee_type.id}/rates",
        json={"unit_price": 12000, "effective_from": new_from},
        headers=auth_headers_accountant,
    )
    assert res.status_code == 409
    data = res.json()
    assert data["code"] == "RATE_OVERLAP"
    if expected_msg_fragment:
        assert expected_msg_fragment in data["message"].lower()


@pytest.mark.parametrize(
    "payload",
    [
        {"unit_price": -5000, "effective_from": "2026-01-01"},
        {"unit_price": True, "effective_from": "2026-01-01"},
        {"unit_price": 7500.9, "effective_from": "2026-01-01"},
        {"unit_price": 10000, "effective_from": "01-01-2026"},
        {"effective_from": "2026-01-01"},
        {"unit_price": 10000},
    ],
    ids=["negative", "boolean", "decimal", "invalid_date", "missing_unit_price", "missing_effective_from"],
)
def test_create_rate_validation_errors(client, sample_fee_type, auth_headers_accountant, payload):
    """AC-14.1: Đơn giá âm/boolean/thập phân, sai định dạng ngày hoặc thiếu trường bắt buộc bị từ chối."""
    res = client.post(
        f"/api/v1/fee-types/{sample_fee_type.id}/rates",
        json=payload,
        headers=auth_headers_accountant,
    )
    assert res.status_code in (400, 422)


# ==============================================================================
# 5. Integration with FeeType.current_unit_price (AC-14.1)
# ==============================================================================

def test_current_unit_price_reflects_active_and_ignores_future_rate(client, sample_fee_type, auth_headers_accountant):
    """AC-14.1: current_unit_price là None khi chưa có giá, phản ánh giá hiệu lực và chưa lấy giá tương lai."""
    res_initial = client.get(f"/api/v1/fee-types/{sample_fee_type.id}", headers=auth_headers_accountant)
    assert res_initial.status_code == 200
    assert res_initial.json()["current_unit_price"] is None

    today = date.today()
    past_date = (today - timedelta(days=30)).strftime("%Y-%m-%d")
    future_date = (today + timedelta(days=60)).strftime("%Y-%m-%d")

    assert client.post(
        f"/api/v1/fee-types/{sample_fee_type.id}/rates",
        json={"unit_price": 20000, "effective_from": past_date},
        headers=auth_headers_accountant,
    ).status_code == 201

    res_active = client.get(f"/api/v1/fee-types/{sample_fee_type.id}", headers=auth_headers_accountant)
    assert res_active.status_code == 200
    assert res_active.json()["current_unit_price"] == 20000

    assert client.post(
        f"/api/v1/fee-types/{sample_fee_type.id}/rates",
        json={"unit_price": 25000, "effective_from": future_date},
        headers=auth_headers_accountant,
    ).status_code == 201

    res_after_future = client.get(f"/api/v1/fee-types/{sample_fee_type.id}", headers=auth_headers_accountant)
    assert res_after_future.status_code == 200
    assert res_after_future.json()["current_unit_price"] == 20000
