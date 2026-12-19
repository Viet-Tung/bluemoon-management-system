"""
Tầng 2 — Ma trận kiểm thử Bảo mật, RBAC 5 vai trò & Biên hợp đồng API (Parametrized Security Matrix).
Bao phủ toàn bộ 128 protected operations trong docs/openapi.yaml (4 auth public routes kiểm riêng),
chặn 401/403 + AuditLog(ACCESS_DENIED), must_change_password=True, NFR-011 PII isolation,
tách kênh ACCOUNTANT/TREASURER, path converter :int -> 404 và immutability audit_logs.
"""

from datetime import date, datetime, timedelta, timezone
import uuid
import pytest
from sqlalchemy import select

from app.core.security import create_access_token
from app.models.property import Apartment, Household, Resident
from app.models.user import AuditLog, User
from tests.test_contract_drift import _extract_spec_metadata

ALL_ROLES = ("ADMIN", "BQT", "ACCOUNTANT", "TREASURER", "RESIDENT")

_ROLE_JWT_IDENTITY = {
    "ADMIN": {"sub": "1", "username": "admin_test", "role": "ADMIN"},
    "BQT": {"sub": "5", "username": "bqt_test", "role": "BQT"},
    "ACCOUNTANT": {"sub": "2", "username": "accountant_test", "role": "ACCOUNTANT"},
    "TREASURER": {"sub": "6", "username": "treasurer_test", "role": "TREASURER"},
    "RESIDENT": {"sub": "3", "username": "resident_101", "role": "RESIDENT", "household_id": 101},
}

# Tham số query bắt buộc cho các GET route
_REQUIRED_QUERY = {
    ("get", "/search"): {"q": "test"},
    ("get", "/cashier/search"): {"q": "test"},
    ("get", "/reports/residency"): {"from": "2026-11-01", "to": "2026-11-30"},
}

# Multipart upload routes
_MULTIPART_ROUTES = {
    ("post", "/import/excel"): ("test.xlsx", b"not-an-excel", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    ("post", "/import/excel/preview"): ("test.xlsx", b"not-an-excel", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    ("post", "/portal/change-requests/evidence"): ("proof.png", b"\x89PNG\r\n\x1a\n", "image/png"),
}

# Payload tối thiểu hợp lệ cú pháp Pydantic cho các route có required requestBody
# nhằm đảm bảo FastAPI không dừng ở 422 trước khi kiểm tra Depends(require_roles).
_MIN_JSON_BODIES = {
    ("post", "/apartments"): {"code": "RBAC-999", "address": "Tầng 1", "floor": 1, "area_m2": 65.0},
    ("patch", "/apartments/{id}"): {"note": "check"},
    ("post", "/billing-periods"): {"period_month": "2030-01-01", "name": "Kỳ 01/2030", "cycle": "MONTHLY", "due_date": "2030-01-20"},
    ("put", "/change-requests/{id}/reject"): {"reject_reason": "Thiếu minh chứng"},
    ("post", "/donation-campaigns"): {"code": "DC-RBAC", "name": "Quỹ RBAC", "start_date": "2030-01-01", "end_date": "2030-01-31"},
    ("post", "/donations"): {"campaign_id": 999999, "household_id": 999999, "amount": 100000, "method": "BANK_TRANSFER", "note": "CK RBAC"},
    ("post", "/donations/{id}/cancel"): {"cancel_reason": "Sai số tiền"},
    ("post", "/fee-exemptions"): {
        "household_id": 999999, "fee_type_id": 999999, "discount_type": "PERCENT",
        "discount_value": 50, "reason": "Hộ nghèo", "decision_no": "QD-01", "valid_from": "2030-01-01",
    },
    ("post", "/fee-exemptions/{id}/revoke"): {"reason": "Hết hiệu lực"},
    ("post", "/fee-types"): {"code": "FT_RBAC", "name": "Phí RBAC", "fee_group": "MANAGEMENT", "calc_method": "PER_HOUSEHOLD", "unit_label": "tháng"},
    ("patch", "/fee-types/{id}"): {"description": "update"},
    ("post", "/fee-types/{id}/rates"): {"effective_from": "2030-01-01", "unit_price": 10000},
    ("post", "/households"): {
        "household_code": "HO-RBAC", "apartment_id": 999999, "contact_phone": "0901234567",
        "head": {"full_name": "Chủ Hộ RBAC", "date_of_birth": "1990-01-01", "gender": "NAM", "permanent_address": "Hà Nội", "cccd": "001090009999"},
    },
    ("patch", "/households/{id}"): {"note": "update"},
    ("post", "/households/{id}/deactivate"): {"reason": "Chuyển đi"},
    ("put", "/households/{id}/head"): {"new_head_resident_id": 999999, "effective_date": "2030-01-01"},
    ("post", "/households/{id}/residents"): {
        "full_name": "NK RBAC", "date_of_birth": "1995-01-01", "gender": "NU",
        "permanent_address": "Hà Nội", "relationship_to_head": "Con", "cccd": "001095009999",
    },
    ("post", "/households/{id}/transfer"): {
        "new_household": {
            "household_code": "HO-NEW-RBAC", "contact_phone": "0909999888",
            "head": {"full_name": "Chủ Mới", "date_of_birth": "1992-01-01", "gender": "NAM", "permanent_address": "Hà Nội", "cccd": "001092008888"},
        },
        "effective_date": "2030-01-01",
    },
    ("post", "/payments"): {"household_id": 999999, "amount": 100000, "method": "BANK_TRANSFER", "note": "CK RBAC"},
    ("post", "/payments/{id}/cancel"): {"cancel_reason": "Hủy thử"},
    ("post", "/portal/change-requests"): {"request_type": "UPDATE_HOUSEHOLD", "proposed_data": {"contact_phone": "0901112233"}},
    ("post", "/provider-settlements"): {"provider_id": 999999, "billing_month": "2030-01-01"},
    ("post", "/provider-settlements/{id}/reconcile"): {"amount_remitted": 100000, "remitted_date": "2030-01-25"},
    ("patch", "/residents/{id}"): {"phone": "0901234567"},
    ("post", "/residents/{id}/events"): {"event_type": "CHUYEN_DI", "effective_date": "2030-01-10", "reason": "Chuyển chỗ ở"},
    ("post", "/service-providers"): {"name": "NCC RBAC", "service_type": "ELECTRIC"},
    ("patch", "/system/backup-policy"): {"retention_days": 30},
    ("post", "/temporary-absences"): {
        "resident_id": 999999, "start_date": "2030-01-01", "end_date": "2030-01-10",
        "destination": "Đà Nẵng", "reason": "Công tác",
    },
    ("patch", "/temporary-absences/{id}"): {"destination": "Huế"},
    ("post", "/temporary-absences/{id}/return"): {"returned_date": "2030-01-08"},
    ("post", "/temporary-stays"): {
        "household_id": 999999, "apartment_id": 999999, "full_name": "Khách RBAC",
        "date_of_birth": "1998-01-01", "gender": "NAM", "permanent_address": "Nam Định",
        "cccd": "036098001122", "start_date": "2030-01-01", "end_date": "2030-01-15",
    },
    ("patch", "/temporary-stays/{id}"): {"note": "Gia hạn"},
    ("post", "/users"): {"username": "staff_rbac", "full_name": "Nhân Viên RBAC", "role_id": 2},
    ("patch", "/users/{id}"): {"full_name": "Tên Mới"},
    ("put", "/users/{id}/role"): {"role_id": 2},
    ("post", "/utility-bills/generate"): {"billing_month": "2030-01-01"},
    ("post", "/utility-payments"): {
        "household_id": 999999, "provider_id": 999999, "amount": 50000,
        "method": "BANK_TRANSFER", "note": "CK tiện ích", "allocations": [{"utility_bill_id": 999999, "amount": 50000}],
    },
    ("post", "/utility-payments/{id}/cancel"): {"cancel_reason": "Hủy thử"},
    ("post", "/utility-readings"): {"household_id": 999999, "fee_type_id": 999999, "billing_month": "2030-01-01", "previous_index": 10, "current_index": 20},
    ("patch", "/utility-readings/{id}"): {"current_index": 25},
    ("post", "/utility-subscriptions"): {"household_id": 999999, "provider_id": 999999, "fee_type_id": 999999, "effective_from": "2030-01-01"},
    ("post", "/vehicles"): {"household_id": 999999, "vehicle_type": "BICYCLE"},
    ("patch", "/vehicles/{id}"): {"color": "Đen"},
}

_PROTECTED_OPERATIONS = sorted(
    ((path, method, meta) for (path, method), meta in _extract_spec_metadata().items() if meta.roles),
    key=lambda item: (item[0], item[1]),
)


def _headers_for_role(role: str, must_change_password: bool = False) -> dict:
    claims = dict(_ROLE_JWT_IDENTITY[role])
    claims["must_change_password"] = must_change_password
    token = create_access_token(claims)
    return {"Authorization": f"Bearer {token}"}


def _send_op(client, method: str, path_template: str, headers: dict):
    url = "/api/v1" + path_template.replace("{id}", "999999")
    req_headers = dict(headers)
    if method == "post" and path_template in ("/payments", "/utility-payments", "/donations"):
        req_headers["Idempotency-Key"] = str(uuid.uuid4())

    params = _REQUIRED_QUERY.get((method, path_template))
    if (method, path_template) in _MULTIPART_ROUTES:
        fname, content, ctype = _MULTIPART_ROUTES[(method, path_template)]
        return client.request(method.upper(), url, files={"file": (fname, content, ctype)}, params=params, headers=req_headers)
    json_body = _MIN_JSON_BODIES.get((method, path_template))
    return client.request(method.upper(), url, json=json_body, params=params, headers=req_headers)


def test_matrix_covers_all_128_protected_openapi_operations() -> None:
    assert len(_PROTECTED_OPERATIONS) == 128


@pytest.mark.parametrize("path_tmpl,method,meta", _PROTECTED_OPERATIONS, ids=lambda v: v if isinstance(v, str) else "")
def test_unauthenticated_rejected_401_across_all_128_operations(client, path_tmpl, method, meta) -> None:
    res = _send_op(client, method, path_tmpl, headers={})
    assert res.status_code == 401, f"{method.upper()} {path_tmpl} -> {res.status_code}: {res.text}"
    assert res.json()["code"] == "UNAUTHENTICATED"


@pytest.mark.parametrize("path_tmpl,method,meta", _PROTECTED_OPERATIONS, ids=lambda v: v if isinstance(v, str) else "")
def test_five_role_rbac_matrix_enforced_with_audit_across_all_128_operations(client, db_session, path_tmpl, method, meta) -> None:
    allowed = set(meta.roles)

    # 1. Mọi vai trò KHÔNG được phép đều bị chặn 403 FORBIDDEN (không bao giờ lọt vào handler hay 422)
    for role in ALL_ROLES:
        if role in allowed:
            continue
        res = _send_op(client, method, path_tmpl, headers=_headers_for_role(role))
        assert res.status_code == 403, (
            f"RBAC leak/validation mismatch tại {method.upper()} {path_tmpl} với role={role} "
            f"(expected 403, got {res.status_code}: {res.text})"
        )
        assert res.json()["code"] == "FORBIDDEN"

    # Kiểm chứng ghi nhận AuditLog ACCESS_DENIED trong phiên (ít nhất bằng số role bị từ chối)
    denied_logs = db_session.scalars(select(AuditLog).where(AuditLog.action == "ACCESS_DENIED")).all()
    assert len(denied_logs) >= len(ALL_ROLES) - len(allowed)

    # 2. Tối thiểu 1 vai trò ĐƯỢC PHÉP vượt qua lớp bảo vệ JWT/RBAC và Pydantic (không trả 401/403/422)
    sample_allowed_role = sorted(allowed)[0]
    if sample_allowed_role == "RESIDENT":
        res_user = db_session.scalar(select(User).where(User.id == 3))
        if res_user is not None and res_user.household_id is None:
            hh = Household(household_code="HO-RBAC-RES", status="ACTIVE", contact_phone="0901000003")
            db_session.add(hh)
            db_session.flush()
            res_user.household_id = hh.id
            db_session.commit()
    ok_res = _send_op(client, method, path_tmpl, headers=_headers_for_role(sample_allowed_role))
    assert ok_res.status_code not in (401, 403, 422), (
        f"Allowed role={sample_allowed_role} bị chặn tại {method.upper()} {path_tmpl}: "
        f"{ok_res.status_code} {ok_res.text}"
    )


def test_must_change_password_and_admin_locked_guards(client, db_session) -> None:
    """Tài khoản must_change_password=True bị chặn 403 trên mọi route nghiệp vụ, chỉ được vào /auth/me & /auth/logout."""
    admin = db_session.get(User, 1)
    admin.must_change_password = True
    db_session.commit()

    headers_pwd = _headers_for_role("ADMIN", must_change_password=True)
    assert client.get("/api/v1/auth/me", headers=headers_pwd).status_code == 200
    for ep in ("/api/v1/users", "/api/v1/roles", "/api/v1/audit-logs"):
        res = client.get(ep, headers=headers_pwd)
        assert res.status_code == 403
        assert res.json()["code"] == "PASSWORD_CHANGE_REQUIRED"

    # Tài khoản bị ADMIN khóa (is_active=False): token hiện hành nhận 401 UNAUTHENTICATED & login nhận 403 ADMIN_LOCKED (AC-28.4, AC-30.4)
    bqt = db_session.get(User, 5)
    bqt.is_active = False
    db_session.commit()
    res_locked = client.get("/api/v1/apartments", headers=_headers_for_role("BQT"))
    assert res_locked.status_code == 401
    assert res_locked.json()["code"] == "UNAUTHENTICATED"

    res_login_locked = client.post("/api/v1/auth/login", json={"username": "bqt_test", "password": "BqtPass123!"})
    assert res_login_locked.status_code == 403
    assert res_login_locked.json()["code"] == "ADMIN_LOCKED"


def test_accountant_cash_channel_forbidden_and_nfr011_pii_isolation(client, db_session) -> None:
    """SoD kênh thanh toán (D-03) & NFR-011 giới hạn PII của ACCOUNTANT trên GET /search và GET /dashboard."""
    apt = Apartment(code="P101-SEC", address="Tầng 1, Tòa A", floor=1, area_m2=70.0, status="ACTIVE")
    hh = Household(household_code="HO-SEC-101", status="ACTIVE")
    db_session.add_all([apt, hh])
    db_session.flush()
    res_rec = Resident(
        household_id=hh.id, full_name="Trần Bảo Mật", date_of_birth=date(1990, 5, 1),
        gender="NAM", cccd="001090777888", permanent_address="Hà Nội", is_head=True, residence_status="THUONG_TRU",
    )
    db_session.add(res_rec)
    db_session.commit()

    acc_headers = _headers_for_role("ACCOUNTANT")
    bqt_headers = _headers_for_role("BQT")

    # 1. ACCOUNTANT cố tạo CASH payment/utility-payment/donation -> bị chặn 403 FORBIDDEN
    for ep, payload in [
        ("/api/v1/payments", {"household_id": hh.id, "amount": 100000, "method": "CASH"}),
        ("/api/v1/utility-payments", {"household_id": hh.id, "provider_id": 1, "amount": 50000, "method": "CASH", "allocations": [{"utility_bill_id": 1, "amount": 50000}]}),
        ("/api/v1/donations", {"campaign_id": 1, "household_id": hh.id, "amount": 50000, "method": "CASH"}),
    ]:
        h = {**acc_headers, "Idempotency-Key": str(uuid.uuid4())}
        r = client.post(ep, json=payload, headers=h)
        assert r.status_code == 403, f"Expected 403 for ACCOUNTANT CASH on {ep}, got {r.status_code}: {r.text}"
        assert r.json()["code"] == "FORBIDDEN"

    # 2. NFR-011: GET /search theo CCCD không được trả RESIDENT cho ACCOUNTANT, trong khi BQT tìm thấy
    r_acc_cccd = client.get("/api/v1/search?q=001090777888", headers=acc_headers)
    assert r_acc_cccd.status_code == 200
    assert all(item["entity_type"] != "RESIDENT" for item in r_acc_cccd.json()["items"])

    r_bqt_cccd = client.get("/api/v1/search?q=001090777888", headers=bqt_headers)
    assert r_bqt_cccd.status_code == 200
    assert any(item["entity_type"] == "RESIDENT" for item in r_bqt_cccd.json()["items"])


@pytest.mark.parametrize("bad_url", [
    "/api/v1/apartments/not-an-int",
    "/api/v1/households/not-an-int",
    "/api/v1/households/abc/transfer",
    "/api/v1/residents/abc/events",
    "/api/v1/fee-types/abc/deactivate",
    "/api/v1/users/abc/lock",
    "/api/v1/utility-bills/abc",
])
def test_non_integer_path_converter_returns_404_before_auth(client, bad_url: str) -> None:
    """Starlette {id:int} converter phải trả 404 trước khi kiểm tra token."""
    res = client.get(bad_url)
    assert res.status_code == 404


def test_audit_logs_endpoint_rejects_mutation_methods_405(client) -> None:
    headers = _headers_for_role("ADMIN")
    for method in ("POST", "PUT", "PATCH", "DELETE"):
        res = client.request(method, "/api/v1/audit-logs", json={"action": "HACK"}, headers=headers)
        assert res.status_code in (404, 405)
