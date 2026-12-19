"""
Consolidated Black-box Test Suite for US-32: Nhật ký thao tác (Audit Log).

Covers GET /api/v1/audit-logs (listAuditLogs) against docs/openapi.yaml:
RBAC (ADMIN only), parameter validation, multi-criteria filtering (including
DOC-AUDIT-04 date boundaries), pagination/sorting, schema shape, and immutability.
"""

from datetime import datetime, timedelta, timezone

import pytest

from app.core.security import create_access_token
from app.models.user import AuditLog


def _auth_headers(sub="1", username="admin_test", role="ADMIN", must_change_password=False, expires_delta=None) -> dict:
    payload = {
        "sub": str(sub),
        "username": username,
        "role": role,
        "must_change_password": must_change_password,
    }
    token = create_access_token(payload, expires_delta=expires_delta) if expires_delta else create_access_token(payload)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def seeded_audit_logs(db_session):
    """Seed 15 bản ghi AuditLog đa dạng ngày/người dùng/hành động/thực thể."""
    rows = [
        (1, "LOGIN_SUCCESS", "AUTH", "1", None, None, "Đăng nhập thành công", "127.0.0.1", "Chrome", datetime(2026, 11, 1, 8, 30)),
        (1, "UPDATE_ROLE", "USER", "2", {"role": "RESIDENT"}, {"role": "ACCOUNTANT"}, "Phân quyền", "192.168.1.10", "Firefox", datetime(2026, 11, 1, 14, 0)),
        (2, "CREATE_APARTMENT", "APARTMENT", "A-101", None, {"code": "A-101"}, "Thêm căn hộ", "192.168.1.20", "Safari", datetime(2026, 11, 2, 9, 15)),
        (2, "CREATE_HOUSEHOLD", "HOUSEHOLD", "HH-101", None, {"code": "HH-101"}, "Lập hộ mới", "192.168.1.20", "Safari", datetime(2026, 11, 2, 10, 45)),
        (1, "LOCK_USER", "USER", "3", {"is_active": True}, {"is_active": False}, "Khóa tài khoản", "127.0.0.1", "Chrome", datetime(2026, 11, 2, 16, 20)),
        (2, "UPDATE_APARTMENT", "APARTMENT", "A-101", {"area_m2": 70}, {"area_m2": 75}, "Cập nhật diện tích", "192.168.1.20", "Safari", datetime(2026, 11, 3, 8, 0)),
        (1, "CHANGE_ROLE", "USER", "2", {"role": "ACCOUNTANT"}, {"role": "ADMIN"}, "Nâng quyền", "127.0.0.1", "Chrome", datetime(2026, 11, 3, 11, 30)),
        (3, "ACCESS_DENIED", "SYSTEM", "/users", None, None, "Truy cập trái phép", "10.0.0.5", "Curl", datetime(2026, 11, 3, 15, 10)),
        (1, "CREATE_BACKUP", "BACKUP", "1", None, {"status": "PENDING"}, "Sao lưu thủ công", "127.0.0.1", "Chrome", datetime(2026, 11, 4, 7, 45)),
        (2, "UPDATE_HOUSEHOLD", "HOUSEHOLD", "HH-101", {"note": ""}, {"note": "Ưu tiên"}, "Sửa ghi chú", "192.168.1.20", "Safari", datetime(2026, 11, 4, 13, 0)),
        (1, "UNLOCK_USER", "USER", "3", {"is_active": False}, {"is_active": True}, "Mở khóa", "127.0.0.1", "Chrome", datetime(2026, 11, 4, 17, 5)),
        (2, "CREATE_FEE_TYPE", "FEE_TYPE", "FT-1", None, {"code": "MGMT"}, "Thêm phí quản lý", "192.168.1.20", "Edge", datetime(2026, 11, 5, 9, 0)),
        (1, "CHANGE_ROLE", "USER", "4", {"role": "RESIDENT"}, {"role": "ACCOUNTANT"}, "Điều chỉnh quyền", "127.0.0.1", "Chrome", datetime(2026, 11, 5, 10, 30)),
        (1, "CHANGE_ROLE", "USER", "5", {"role": "ACCOUNTANT"}, {"role": "TREASURER"}, "Cập nhật vai trò", "127.0.0.1", "Chrome", datetime(2026, 11, 5, 15, 0)),
        (1, "LOGIN_SUCCESS", "AUTH", "1", None, None, None, None, None, datetime(2026, 11, 6, 8, 0)),
    ]
    _tz = timezone(timedelta(hours=7)) if (db_session.bind is not None and db_session.bind.dialect.name != "sqlite") else None
    logs = [
        AuditLog(
            user_id=r[0], action=r[1], entity_type=r[2], entity_id=r[3],
            old_value=r[4], new_value=r[5], reason=r[6], ip_address=r[7],
            user_agent=r[8], created_at=r[9].replace(tzinfo=_tz),
        )
        for r in rows
    ]
    db_session.add_all(logs)
    db_session.commit()
    return logs


def test_audit_logs_rbac_guard(client, db_session):
    """AC-32.1 / AC-44.2: Chỉ ADMIN (đã đổi mật khẩu) truy cập GET /audit-logs; sai token -> 401, trái vai trò -> 403."""
    from app.models.user import User

    assert client.get("/api/v1/audit-logs").status_code == 401
    assert client.get("/api/v1/audit-logs", headers={"Authorization": "Bearer invalid.jwt"}).status_code == 401
    expired = _auth_headers(expires_delta=timedelta(seconds=-10))
    assert client.get("/api/v1/audit-logs", headers=expired).status_code == 401

    for sub, uname, role in [("2", "accountant_test", "ACCOUNTANT"), ("3", "resident_101", "RESIDENT")]:
        res = client.get("/api/v1/audit-logs", headers=_auth_headers(sub=sub, username=uname, role=role))
        assert res.status_code == 403 and res.json()["code"] == "FORBIDDEN"

    admin = db_session.get(User, 1)
    admin.must_change_password = True
    db_session.commit()
    try:
        mcp = client.get("/api/v1/audit-logs", headers=_auth_headers(must_change_password=True))
        assert mcp.status_code == 403 and mcp.json()["code"] == "PASSWORD_CHANGE_REQUIRED"
    finally:
        admin.must_change_password = False
        db_session.commit()


@pytest.mark.parametrize("query", [
    "page=0",
    "page=-1",
    "page=abc",
    "page=1.5",
    "page_size=0",
    "page_size=-5",
    "page_size=101",
    "page_size=fifty",
    "from=2026/11/04",
    "from=04-11-2026",
    "from=2026-02-31",
    "to=invalid-date",
    "from=2026-11-05&to=2026-11-02",
    "user_id=abc",
])
def test_audit_logs_invalid_query_params_return_400(client, auth_headers_admin, query):
    """AC-32.1: Tham số phân trang, ngày tháng, hoặc khoảng from > to không hợp lệ -> 400 VALIDATION_ERROR."""
    res = client.get(f"/api/v1/audit-logs?{query}", headers=auth_headers_admin)
    assert res.status_code == 400
    assert res.json()["code"] == "VALIDATION_ERROR"


def test_audit_logs_filters_exact_and_combined(client, auth_headers_admin, seeded_audit_logs):
    """AC-32.1: Lọc theo user_id, action, entity_type và kết hợp nhiều bộ lọc trả về đúng tập con."""
    r_user = client.get("/api/v1/audit-logs?user_id=2", headers=auth_headers_admin)
    assert r_user.status_code == 200
    assert r_user.json()["total"] == 5 and all(i["user_id"] == 2 for i in r_user.json()["items"])

    r_action = client.get("/api/v1/audit-logs?action=CHANGE_ROLE", headers=auth_headers_admin)
    assert r_action.json()["total"] == 3 and all(i["action"] == "CHANGE_ROLE" for i in r_action.json()["items"])

    r_entity = client.get("/api/v1/audit-logs?entity_type=HOUSEHOLD", headers=auth_headers_admin)
    assert r_entity.json()["total"] == 2 and all(i["entity_type"] == "HOUSEHOLD" for i in r_entity.json()["items"])

    r_combo = client.get("/api/v1/audit-logs?user_id=1&action=CHANGE_ROLE&entity_type=USER", headers=auth_headers_admin)
    assert r_combo.json()["total"] == 3

    r_empty = client.get("/api/v1/audit-logs?action=NO_SUCH_ACTION", headers=auth_headers_admin)
    assert r_empty.json()["total"] == 0 and r_empty.json()["items"] == []


def test_audit_logs_date_range_boundaries(client, auth_headers_admin, seeded_audit_logs):
    """AC-32.1 / DOC-AUDIT-04: Lọc theo from, to, cùng ngày và dải [from, to] bao gồm cả hai biên."""
    r_range = client.get("/api/v1/audit-logs?from=2026-11-02&to=2026-11-04", headers=auth_headers_admin)
    assert r_range.status_code == 200
    items = r_range.json()["items"]
    assert len(items) == 9
    for item in items:
        day = item["created_at"][:10]
        assert "2026-11-02" <= day <= "2026-11-04"

    r_same = client.get("/api/v1/audit-logs?from=2026-11-05&to=2026-11-05", headers=auth_headers_admin)
    assert r_same.json()["total"] == 3

    r_from = client.get("/api/v1/audit-logs?from=2026-11-06", headers=auth_headers_admin)
    assert r_from.json()["total"] == 1

    r_to = client.get("/api/v1/audit-logs?to=2026-11-01", headers=auth_headers_admin)
    assert r_to.json()["total"] == 2


def test_audit_logs_pagination_sorting_and_schema(client, auth_headers_admin, seeded_audit_logs):
    """AC-32.1: Phân trang PageMeta đủ total_pages, sắp xếp giảm dần theo created_at, item đúng schema."""
    p1 = client.get("/api/v1/audit-logs?page=1&page_size=5", headers=auth_headers_admin)
    p2 = client.get("/api/v1/audit-logs?page=2&page_size=5", headers=auth_headers_admin)
    p_oob = client.get("/api/v1/audit-logs?page=99&page_size=5", headers=auth_headers_admin)
    assert p1.status_code == 200 and p2.status_code == 200 and p_oob.status_code == 200

    d1, d2 = p1.json(), p2.json()
    assert d1["total"] == 15 and d1["total_pages"] == 3 and len(d1["items"]) == 5
    assert {i["id"] for i in d1["items"]}.isdisjoint({i["id"] for i in d2["items"]})
    assert p_oob.json()["items"] == []

    all_items = client.get("/api/v1/audit-logs?page_size=100", headers=auth_headers_admin).json()["items"]
    timestamps = [i["created_at"] for i in all_items]
    assert timestamps == sorted(timestamps, reverse=True)
    required_keys = {"id", "user_id", "action", "entity_type", "entity_id", "old_value", "new_value", "reason", "ip_address", "user_agent", "created_at"}
    assert required_keys.issubset(all_items[0].keys())


def test_audit_logs_is_immutable_read_only_resource(client, auth_headers_admin, seeded_audit_logs):
    """AC-32.2: Nhật ký kiểm toán là bất biến, từ chối mọi thao tác POST/PUT/PATCH/DELETE (405)."""
    for method in ("post", "put", "patch", "delete"):
        assert getattr(client, method)("/api/v1/audit-logs", headers=auth_headers_admin).status_code == 405
        assert getattr(client, method)("/api/v1/audit-logs/1", headers=auth_headers_admin).status_code in (404, 405)
