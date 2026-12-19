"""
Test Suite for User Story US-15 & US-16: Quản lý chính sách miễn giảm phí (Fee Exemptions).

Standards:
- docs/openapi.yaml:
  * GET /fee-exemptions (listExemptions, US-15)
  * POST /fee-exemptions (createExemption, US-15)
  * POST /fee-exemptions/{id}/approve (approveExemption, US-16)
  * POST /fee-exemptions/{id}/revoke (revokeExemption, US-16)
- AC-15.1: Gắn mức miễn giảm theo hộ + khoản thu + thời hạn hiệu lực; số tiền miễn giảm không vượt quá phí gốc.
- AC-16.1: Hiển thị rõ lý do miễn giảm, người phê duyệt và tổng số tiền miễn giảm trong kỳ.
- AC-16.2 / AC-16.3: Phân tách nhiệm vụ (SoD) — ACCOUNTANT đề xuất PENDING, BQT phê duyệt ACTIVE / thu hồi REVOKED.
"""

from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.models.billing import BillingPeriod, Invoice, InvoiceItem
from app.models.fee import FeeExemption, FeeRate, FeeType
from app.models.property import Household
from app.models.user import AuditLog
from tests.conftest import IS_POSTGRES_TEST


@pytest.fixture(autouse=True)
def clean_exemption_tables(db_session):
    """Đảm bảo các bảng liên quan sạch sẽ trước và sau mỗi test."""
    def _cleanup():
        if IS_POSTGRES_TEST:
            return
        db_session.query(AuditLog).delete()
        db_session.query(FeeExemption).delete()
        db_session.query(FeeRate).delete()
        db_session.query(FeeType).delete()
        db_session.query(Household).delete()
        db_session.commit()

    _cleanup()
    yield
    _cleanup()


@pytest.fixture
def sample_household(db_session):
    """Tạo 1 hộ gia đình mẫu để gắn chính sách miễn giảm."""
    hh = Household(
        household_code="H_US15_01",
        status="ACTIVE",
        contact_phone="0912345678",
        note="Hộ diện chính sách có công",
    )
    db_session.add(hh)
    db_session.commit()
    return hh


@pytest.fixture
def sample_household_2(db_session):
    """Tạo hộ gia đình thứ 2 để kiểm thử phân biệt hộ."""
    hh = Household(
        household_code="H_US15_02",
        status="ACTIVE",
        contact_phone="0987654321",
        note="Hộ gia đình thứ hai",
    )
    db_session.add(hh)
    db_session.commit()
    return hh


@pytest.fixture
def sample_fee_type_fixed(db_session):
    """Tạo khoản thu cố định theo hộ (PER_HOUSEHOLD) kèm đơn giá gốc 50,000 VNĐ."""
    fee = FeeType(
        code="P_AN_NINH_15",
        name="Phí an ninh US-15",
        fee_group="MANAGEMENT",
        calc_method="PER_HOUSEHOLD",
        unit_label="hộ",
        cycle="MONTHLY",
        status="ACTIVE",
    )
    db_session.add(fee)
    db_session.commit()
    db_session.add(FeeRate(fee_type_id=fee.id, unit_price=50000, effective_from=date(2026, 1, 1), effective_to=None))
    db_session.commit()
    return fee


@pytest.fixture
def sample_fee_type_metered(db_session):
    """Tạo khoản thu theo m2 (PER_M2) để kiểm thử miễn giảm không bị ràng buộc đơn giá hộ."""
    fee = FeeType(
        code="PQL_TEST_15",
        name="Phí quản lý test US-15",
        fee_group="MANAGEMENT",
        calc_method="PER_M2",
        unit_label="m2",
        cycle="MONTHLY",
        status="ACTIVE",
    )
    db_session.add(fee)
    db_session.commit()
    db_session.add(FeeRate(fee_type_id=fee.id, unit_price=10000, effective_from=date(2026, 1, 1), effective_to=None))
    db_session.commit()
    return fee


@pytest.fixture
def inactive_fee_type(db_session):
    """Tạo khoản thu đã ngừng áp dụng (INACTIVE)."""
    fee = FeeType(
        code="P_CU_INACTIVE",
        name="Phí cũ ngừng áp dụng",
        fee_group="OTHER",
        calc_method="PER_HOUSEHOLD",
        unit_label="hộ",
        cycle="MONTHLY",
        status="INACTIVE",
    )
    db_session.add(fee)
    db_session.commit()
    return fee


# ==============================================================================
# 1. Tra cứu, phân trang & bộ lọc (US-15, AC-15.1)
# ==============================================================================

def test_list_empty_pagination_and_sort_order(
    client, auth_headers_accountant, sample_household, sample_fee_type_fixed, db_session
):
    """AC-15.1: Trả trang rỗng khi chưa có dữ liệu, hỗ trợ phân trang và sắp xếp id giảm dần."""
    res_empty = client.get("/api/v1/fee-exemptions", headers=auth_headers_accountant)
    assert res_empty.status_code == 200
    assert res_empty.json() | {"items": [], "total": 0, "page": 1, "page_size": 20} == res_empty.json()

    created = []
    for i in range(1, 6):
        ex = FeeExemption(
            household_id=sample_household.id,
            fee_type_id=sample_fee_type_fixed.id,
            discount_type="PERCENT",
            discount_value=10,
            reason=f"Chính sách số {i}",
            valid_from=date(2020 + i, 1, 1),
            valid_to=date(2020 + i, 12, 31),
            status="ACTIVE",
        )
        db_session.add(ex)
        created.append(ex)
    db_session.commit()

    res_p1 = client.get("/api/v1/fee-exemptions?page=1&page_size=2", headers=auth_headers_accountant)
    assert res_p1.status_code == 200
    p1 = res_p1.json()
    assert p1["total"] == 5
    assert p1["page"] == 1
    assert p1["page_size"] == 2
    assert [it["id"] for it in p1["items"]] == [created[4].id, created[3].id]

    res_p3 = client.get("/api/v1/fee-exemptions?page=3&page_size=2", headers=auth_headers_accountant)
    assert res_p3.status_code == 200
    assert len(res_p3.json()["items"]) == 1


def test_list_filters_and_invalid_status(
    client,
    auth_headers_accountant,
    sample_household,
    sample_household_2,
    sample_fee_type_fixed,
    sample_fee_type_metered,
    db_session,
):
    """AC-15.1: Lọc theo household_id, fee_type_id, status (ACTIVE/REVOKED) và từ chối status sai (400)."""
    db_session.add_all([
        FeeExemption(
            household_id=sample_household.id,
            fee_type_id=sample_fee_type_fixed.id,
            discount_type="PERCENT",
            discount_value=30,
            reason="Hộ 1 active",
            valid_from=date(2026, 1, 1),
            status="ACTIVE",
        ),
        FeeExemption(
            household_id=sample_household_2.id,
            fee_type_id=sample_fee_type_fixed.id,
            discount_type="PERCENT",
            discount_value=50,
            reason="Hộ 2 revoked",
            valid_from=date(2025, 1, 1),
            status="REVOKED",
        ),
        FeeExemption(
            household_id=sample_household.id,
            fee_type_id=sample_fee_type_metered.id,
            discount_type="AMOUNT",
            discount_value=15000,
            reason="Khoản thu metered",
            valid_from=date(2026, 1, 1),
            status="ACTIVE",
        ),
    ])
    db_session.commit()

    res_hh = client.get(f"/api/v1/fee-exemptions?household_id={sample_household_2.id}", headers=auth_headers_accountant)
    assert res_hh.status_code == 200
    assert res_hh.json()["total"] == 1
    assert res_hh.json()["items"][0]["household_id"] == sample_household_2.id
    assert res_hh.json()["items"][0]["reason"] == "Hộ 2 revoked"

    res_ft = client.get(f"/api/v1/fee-exemptions?fee_type_id={sample_fee_type_metered.id}", headers=auth_headers_accountant)
    assert res_ft.status_code == 200
    assert res_ft.json()["total"] == 1
    assert res_ft.json()["items"][0]["fee_type_id"] == sample_fee_type_metered.id
    assert res_ft.json()["items"][0]["reason"] == "Khoản thu metered"

    res_active = client.get("/api/v1/fee-exemptions?status=ACTIVE", headers=auth_headers_accountant)
    assert res_active.status_code == 200
    assert res_active.json()["total"] == 2
    assert all(it["status"] == "ACTIVE" for it in res_active.json()["items"])

    res_revoked = client.get("/api/v1/fee-exemptions?status=REVOKED", headers=auth_headers_accountant)
    assert res_revoked.status_code == 200
    assert res_revoked.json()["total"] == 1
    assert res_revoked.json()["items"][0]["status"] == "REVOKED"

    res_invalid = client.get("/api/v1/fee-exemptions?status=INVALID_STATUS", headers=auth_headers_accountant)
    assert res_invalid.status_code == 400
    assert res_invalid.json()["code"] == "VALIDATION_ERROR"


# ==============================================================================
# 2. Tạo chính sách miễn giảm & Audit Log (US-15, AC-15.1)
# ==============================================================================

def test_create_percent_exemption_and_audit_log(
    client, auth_headers_accountant, sample_household, sample_fee_type_fixed, db_session
):
    """AC-15.1: Tạo đề xuất miễn giảm PERCENT ở trạng thái PENDING, approved_by=None và ghi AuditLog."""
    payload = {
        "household_id": sample_household.id,
        "fee_type_id": sample_fee_type_fixed.id,
        "discount_type": "PERCENT",
        "discount_value": 75.5,
        "reason": "Gia đình thương binh liệt sĩ",
        "decision_no": "QD-2026/01/UBND",
        "valid_from": "2026-01-01",
        "valid_to": "2026-12-31",
    }
    res = client.post("/api/v1/fee-exemptions", json=payload, headers=auth_headers_accountant)
    assert res.status_code == 201
    data = res.json()
    assert data["household_id"] == sample_household.id
    assert data["fee_type_id"] == sample_fee_type_fixed.id
    assert data["discount_type"] == "PERCENT"
    assert data["discount_value"] == 75.5
    assert data["reason"] == "Gia đình thương binh liệt sĩ"
    assert data["decision_no"] == "QD-2026/01/UBND"
    assert data["valid_from"] == "2026-01-01"
    assert data["valid_to"] == "2026-12-31"
    assert data["status"] == "PENDING"
    assert data["approved_by"] is None

    audit = db_session.scalar(
        select(AuditLog).where(
            AuditLog.entity_type == "FEE_EXEMPTION",
            AuditLog.action == "CREATE_EXEMPTION",
            AuditLog.entity_id == str(data["id"]),
        )
    )
    assert audit is not None
    assert audit.user_id == 2
    assert audit.new_value["discount_value"] == 75.5
    assert audit.new_value["discount_type"] == "PERCENT"
    assert audit.new_value["reason"] == "Gia đình thương binh liệt sĩ"
    assert "Đề xuất chính sách miễn giảm" in audit.reason


@pytest.mark.parametrize(
    ("discount_value", "reason"),
    [
        (30000, "Hỗ trợ hộ cận nghèo"),
        (50000, "Miễn 100% bằng số tiền"),
    ],
    ids=["below_unit_price", "equal_to_unit_price"],
)
def test_create_amount_exemption_boundary_values(
    client, auth_headers_accountant, sample_household, sample_fee_type_fixed, discount_value, reason
):
    """AC-15.1: Miễn giảm AMOUNT nhỏ hơn hoặc bằng đúng đơn giá gốc (50,000đ) và không giới hạn valid_to được chấp nhận."""
    res = client.post(
        "/api/v1/fee-exemptions",
        json={
            "household_id": sample_household.id,
            "fee_type_id": sample_fee_type_fixed.id,
            "discount_type": "AMOUNT",
            "discount_value": discount_value,
            "decision_no": "QĐ-15/2026",
            "reason": reason,
            "valid_from": "2026-03-01",
        },
        headers=auth_headers_accountant,
    )
    assert res.status_code == 201
    data = res.json()
    assert data["discount_type"] == "AMOUNT"
    assert data["discount_value"] == float(discount_value)
    assert data["valid_to"] is None
    assert data["approved_by"] is None


# ==============================================================================
# 3. Validation & Business Rule Errors (US-15, AC-15.1)
# ==============================================================================

@pytest.mark.parametrize("missing_target", ["household", "fee_type"])
def test_create_exemption_not_found_404(
    client, auth_headers_accountant, sample_household, sample_fee_type_fixed, missing_target
):
    """AC-15.1: Hộ gia đình hoặc khoản thu không tồn tại trả 404 NOT_FOUND."""
    payload = {
        "household_id": 999999 if missing_target == "household" else sample_household.id,
        "fee_type_id": 999999 if missing_target == "fee_type" else sample_fee_type_fixed.id,
        "discount_type": "PERCENT",
        "discount_value": 20,
        "decision_no": "QĐ-15/2026",
        "reason": "Test not found",
        "valid_from": "2026-01-01",
    }
    res = client.post("/api/v1/fee-exemptions", json=payload, headers=auth_headers_accountant)
    assert res.status_code == 404
    assert res.json()["code"] == "NOT_FOUND"


@pytest.mark.parametrize(
    ("overrides", "use_inactive_fee", "expected_msg_fragment"),
    [
        ({"discount_type": "PERCENT", "discount_value": 20, "reason": "Gắn cho phí ngừng áp dụng"}, True, "ngừng áp dụng"),
        ({"discount_type": "PERCENT", "discount_value": 105.0, "reason": "Giảm quá 100%"}, False, None),
        ({"discount_type": "AMOUNT", "discount_value": 15000.5, "reason": "Số tiền lẻ"}, False, None),
        ({"discount_type": "PERCENT", "discount_value": -10, "reason": "Giảm âm"}, False, None),
        ({"discount_type": "AMOUNT", "discount_value": 0, "reason": "Giảm 0 đồng"}, False, None),
        ({"discount_type": "PERCENT", "discount_value": 50, "reason": "   "}, False, None),
        ({"discount_type": "PERCENT", "discount_value": 50, "valid_from": "2026-06-01", "valid_to": "2026-05-31"}, False, None),
        ({"discount_type": "AMOUNT", "discount_value": 60000, "reason": "Giảm vượt quá đơn giá gốc"}, False, "không được vượt quá đơn giá gốc"),
    ],
    ids=[
        "inactive_fee_type",
        "percent_gt_100",
        "amount_decimal",
        "negative_value",
        "zero_value",
        "blank_reason",
        "valid_to_before_valid_from",
        "amount_exceeds_unit_price",
    ],
)
def test_create_exemption_validation_errors_400(
    client,
    auth_headers_accountant,
    sample_household,
    sample_fee_type_fixed,
    inactive_fee_type,
    overrides,
    use_inactive_fee,
    expected_msg_fragment,
):
    """AC-15.1: Từ chối 400 VALIDATION_ERROR khi vi phạm ràng buộc khoản thu, mức giảm, lý do hoặc thời hạn."""
    payload = {
        "household_id": sample_household.id,
        "fee_type_id": inactive_fee_type.id if use_inactive_fee else sample_fee_type_fixed.id,
        "decision_no": "QĐ-15/2026",
        "reason": "Validation test",
        "valid_from": "2026-01-01",
    } | overrides
    res = client.post("/api/v1/fee-exemptions", json=payload, headers=auth_headers_accountant)
    assert res.status_code == 400
    assert res.json()["code"] == "VALIDATION_ERROR"
    if expected_msg_fragment:
        assert expected_msg_fragment in res.json()["message"]


# ==============================================================================
# 4. Kiểm soát xung đột chồng lấn thời gian (EXEMPTION_OVERLAP, 409)
# ==============================================================================

@pytest.mark.parametrize(
    ("first_to", "second_from", "second_to"),
    [
        ("2026-06-30", "2026-05-01", "2026-12-31"),
        (None, "2027-01-01", "2027-12-31"),
    ],
    ids=["finite_overlap", "permanent_overlap"],
)
def test_create_exemption_overlap_conflict_409(
    client, auth_headers_accountant, sample_household, sample_fee_type_fixed, first_to, second_from, second_to
):
    """AC-15.1: Chặn chồng lấn thời gian (có hạn hoặc vô thời hạn) cho cùng hộ + khoản thu (409 EXEMPTION_OVERLAP)."""
    p1 = {
        "household_id": sample_household.id,
        "fee_type_id": sample_fee_type_fixed.id,
        "discount_type": "PERCENT",
        "discount_value": 30,
        "decision_no": "QĐ-15/2026",
        "reason": "Chính sách 1",
        "valid_from": "2026-01-01",
    }
    if first_to is not None:
        p1["valid_to"] = first_to
    assert client.post("/api/v1/fee-exemptions", json=p1, headers=auth_headers_accountant).status_code == 201

    p2 = {
        "household_id": sample_household.id,
        "fee_type_id": sample_fee_type_fixed.id,
        "discount_type": "PERCENT",
        "discount_value": 50,
        "decision_no": "QĐ-15/2026",
        "reason": "Chính sách 2 chồng lấn",
        "valid_from": second_from,
        "valid_to": second_to,
    }
    res2 = client.post("/api/v1/fee-exemptions", json=p2, headers=auth_headers_accountant)
    assert res2.status_code == 409
    assert res2.json()["code"] == "EXEMPTION_OVERLAP"


def test_create_exemption_non_overlapping_allowed(
    client,
    auth_headers_accountant,
    sample_household,
    sample_household_2,
    sample_fee_type_fixed,
    sample_fee_type_metered,
):
    """AC-15.1: Cho phép tạo khi nối tiếp thời gian, khác hộ gia đình hoặc khác khoản thu."""
    cases = [
        # Nối tiếp thời gian trên cùng hộ + khoản thu
        (sample_household.id, sample_fee_type_fixed.id, "2026-01-01", "2026-06-30", "6 tháng đầu năm"),
        (sample_household.id, sample_fee_type_fixed.id, "2026-07-01", "2026-12-31", "6 tháng cuối năm"),
        # Khác hộ, cùng khoản thu
        (sample_household_2.id, sample_fee_type_fixed.id, "2026-01-01", None, "Hộ 2 cùng khoản thu"),
        # Cùng hộ, khác khoản thu
        (sample_household.id, sample_fee_type_metered.id, "2026-01-01", None, "Hộ 1 khác khoản thu"),
    ]
    for hh_id, ft_id, valid_from, valid_to, reason in cases:
        payload = {
            "household_id": hh_id,
            "fee_type_id": ft_id,
            "discount_type": "PERCENT",
            "discount_value": 30,
            "decision_no": "QĐ-15/2026",
            "reason": reason,
            "valid_from": valid_from,
        }
        if valid_to is not None:
            payload["valid_to"] = valid_to
        res = client.post("/api/v1/fee-exemptions", json=payload, headers=auth_headers_accountant)
        assert res.status_code == 201, reason


def test_create_exemption_allowed_after_previous_revoked(
    client, auth_headers_accountant, auth_headers_bqt, sample_household, sample_fee_type_fixed
):
    """AC-15.1, AC-16.2: Được phép tạo chính sách mới trùng thời gian sau khi chính sách cũ đã bị thu hồi."""
    payload = {
        "household_id": sample_household.id,
        "fee_type_id": sample_fee_type_fixed.id,
        "discount_type": "PERCENT",
        "discount_value": 30,
        "decision_no": "QĐ-15/2026",
        "reason": "Chính sách ban đầu",
        "valid_from": "2026-01-01",
        "valid_to": "2026-12-31",
    }
    res1 = client.post("/api/v1/fee-exemptions", json=payload, headers=auth_headers_accountant)
    assert res1.status_code == 201
    ex_id = res1.json()["id"]

    assert client.post(f"/api/v1/fee-exemptions/{ex_id}/approve", headers=auth_headers_bqt).status_code == 200
    assert client.post(
        f"/api/v1/fee-exemptions/{ex_id}/revoke",
        json={"reason": "Hết điều kiện miễn giảm"},
        headers=auth_headers_bqt,
    ).status_code == 200

    res2 = client.post(
        "/api/v1/fee-exemptions",
        json=payload | {"discount_value": 50, "reason": "Chính sách mới thay thế"},
        headers=auth_headers_accountant,
    )
    assert res2.status_code == 201
    assert res2.json()["reason"] == "Chính sách mới thay thế"


# ==============================================================================
# 5. Thu hồi, Phê duyệt SoD & Báo cáo theo kỳ (US-16, AC-16.1, AC-16.2, AC-16.3)
# ==============================================================================

def test_revoke_exemption_not_found_and_already_revoked(
    client, auth_headers_bqt, sample_household, sample_fee_type_fixed, db_session
):
    """AC-16.2: Thu hồi ID không tồn tại trả 404 NOT_FOUND; đã thu hồi trước đó trả 409 ALREADY_REVOKED."""
    res_404 = client.post(
        "/api/v1/fee-exemptions/999999/revoke",
        json={"reason": "Hết điều kiện miễn giảm"},
        headers=auth_headers_bqt,
    )
    assert res_404.status_code == 404
    assert res_404.json()["code"] == "NOT_FOUND"

    ex = FeeExemption(
        household_id=sample_household.id,
        fee_type_id=sample_fee_type_fixed.id,
        discount_type="PERCENT",
        discount_value=30,
        reason="Đã thu hồi trước đó",
        valid_from=date(2026, 1, 1),
        status="REVOKED",
    )
    db_session.add(ex)
    db_session.commit()

    res_409 = client.post(
        f"/api/v1/fee-exemptions/{ex.id}/revoke",
        json={"reason": "Hết điều kiện miễn giảm"},
        headers=auth_headers_bqt,
    )
    assert res_409.status_code == 409
    assert res_409.json()["code"] == "ALREADY_REVOKED"
    assert "đã bị thu hồi trước đó" in res_409.json()["message"]


def test_revoke_active_exemption_and_audit_log(
    client, auth_headers_bqt, sample_household, sample_fee_type_fixed, db_session
):
    """AC-16.1, AC-16.2: BQT thu hồi chính sách ACTIVE cập nhật DB sang REVOKED và ghi AuditLog đầy đủ."""
    ex = FeeExemption(
        household_id=sample_household.id,
        fee_type_id=sample_fee_type_fixed.id,
        discount_type="AMOUNT",
        discount_value=25000,
        reason="Thu hồi kèm ghi log",
        valid_from=date(2026, 1, 1),
        status="ACTIVE",
    )
    db_session.add(ex)
    db_session.commit()

    res = client.post(
        f"/api/v1/fee-exemptions/{ex.id}/revoke",
        json={"reason": "Hết điều kiện miễn giảm"},
        headers=auth_headers_bqt,
    )
    assert res.status_code == 200
    assert res.json()["id"] == ex.id
    assert res.json()["status"] == "REVOKED"

    db_session.expire_all()
    assert db_session.get(FeeExemption, ex.id).status == "REVOKED"

    audit = db_session.scalar(
        select(AuditLog).where(
            AuditLog.entity_type == "FEE_EXEMPTION",
            AuditLog.action == "REVOKE_EXEMPTION",
            AuditLog.entity_id == str(ex.id),
        )
    )
    assert audit is not None
    assert audit.user_id == 5
    assert audit.old_value == {"status": "ACTIVE"}
    assert audit.new_value["status"] == "REVOKED"
    assert audit.new_value["revoke_reason"] == "Hết điều kiện miễn giảm"
    assert f"Thu hồi chính sách miễn giảm ID {ex.id}" in audit.reason


def test_sod_create_approve_revoke_and_period_total(
    client, db_session, auth_headers_accountant, auth_headers_bqt, sample_household
):
    """AC-16.1, AC-16.2, AC-16.3: SoD (ACCOUNTANT đề xuất PENDING -> BQT duyệt ACTIVE) & tổng miễn giảm theo kỳ."""
    ft = FeeType(
        code="PQL_US15_SOD",
        name="Phí QL Test SoD",
        fee_group="MANAGEMENT",
        calc_method="PER_M2",
        unit_label="m2",
        cycle="MONTHLY",
        status="ACTIVE",
    )
    db_session.add(ft)
    db_session.commit()

    payload = {
        "household_id": sample_household.id,
        "fee_type_id": ft.id,
        "discount_type": "PERCENT",
        "discount_value": 50,
        "reason": "Hộ chính sách ưu đãi",
        "decision_no": "QĐ-2026/001",
        "valid_from": "2026-01-01",
        "valid_to": "2026-12-31",
    }
    assert client.post("/api/v1/fee-exemptions", json=payload, headers=auth_headers_bqt).status_code == 403

    r_create = client.post("/api/v1/fee-exemptions", json=payload, headers=auth_headers_accountant)
    assert r_create.status_code == 201
    ex_id = r_create.json()["id"]
    assert r_create.json()["status"] == "PENDING"
    assert r_create.json()["approved_by"] is None

    assert client.post(f"/api/v1/fee-exemptions/{ex_id}/approve", headers=auth_headers_accountant).status_code == 403
    r_rev_pending = client.post(
        f"/api/v1/fee-exemptions/{ex_id}/revoke",
        json={"reason": "Chưa duyệt"},
        headers=auth_headers_bqt,
    )
    assert r_rev_pending.status_code == 409
    assert r_rev_pending.json()["code"] == "INVALID_EXEMPTION_STATUS"

    r_app = client.post(f"/api/v1/fee-exemptions/{ex_id}/approve", headers=auth_headers_bqt)
    assert r_app.status_code == 200
    assert r_app.json()["status"] == "ACTIVE"
    assert r_app.json()["approved_by"] is not None

    bp = BillingPeriod(
        period_month=date(2026, 3, 1),
        name="Kỳ 03/2026",
        cycle="MONTHLY",
        due_date=date(2026, 3, 15),
        status="OPEN",
    )
    db_session.add(bp)
    db_session.flush()
    inv = Invoice(
        billing_period_id=bp.id,
        household_id=sample_household.id,
        apartment_area=Decimal("100"),
        fee_amount=Decimal("1000000"),
        discount_amount=Decimal("500000"),
        previous_debt=Decimal("0"),
        credit_applied=Decimal("0"),
        total_due=Decimal("500000"),
        paid_amount=Decimal("0"),
        status="UNPAID",
    )
    db_session.add(inv)
    db_session.flush()
    db_session.add(InvoiceItem(
        invoice_id=inv.id,
        fee_type_id=ft.id,
        quantity=Decimal("100"),
        unit_price=Decimal("10000"),
        gross_amount=Decimal("1000000"),
        discount_amount=Decimal("500000"),
        net_amount=Decimal("500000"),
    ))
    db_session.commit()

    r_period = client.get(f"/api/v1/fee-exemptions?billing_period_id={bp.id}", headers=auth_headers_bqt)
    assert r_period.status_code == 200
    assert r_period.json()["total"] == 1
    assert r_period.json()["total_exempted_amount"] == 500000

    db_session.query(InvoiceItem).delete()
    db_session.query(Invoice).delete()
    db_session.query(BillingPeriod).delete()
    db_session.commit()
