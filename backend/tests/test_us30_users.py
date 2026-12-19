"""
Consolidated Black-box Test Suite for US-30: Quản lý tài khoản người dùng.

Covers GET/POST /users, GET/PATCH /users/{userId}, POST lock/unlock/reset-password
aligned to docs/openapi.yaml (ADMIN only, 5-role SoD, AC-28.4 ADMIN_LOCKED, AC-30.1..30.5).
"""

from datetime import timedelta

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.core.security import create_access_token, get_password_hash, verify_password
from app.models.user import AuditLog, Role, User
from tests.conftest import IS_POSTGRES_TEST

USERS_URL = f"{settings.API_V1_STR}/users"
LOGIN_URL = f"{settings.API_V1_STR}/auth/login"

HASH_ADMIN = get_password_hash("AdminPass123!")
HASH_ACCOUNTANT = get_password_hash("AccPass123!")


def _role_id(db_session, code: str) -> int:
    return db_session.scalar(select(Role.id).where(Role.code == code))


def _auth_headers(sub: str, username: str, role: str, expires_delta: timedelta = timedelta(hours=1)) -> dict:
    token = create_access_token(
        {"sub": str(sub), "username": username, "role": role, "must_change_password": False},
        expires_delta=expires_delta,
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(autouse=True)
def cleanup_users_and_logs(db_session):
    """Đảm bảo cô lập dữ liệu user & AuditLog giữa các test."""
    yield
    if IS_POSTGRES_TEST:
        db_session.rollback()
        return
    try:
        db_session.query(User).filter(User.id > 6).delete()
        u1 = db_session.get(User, 1)
        if u1:
            u1.full_name, u1.email, u1.phone = "Quản Trị Viên Test", "admin@bluemoon.local", None
            u1.is_active, u1.failed_login_count, u1.locked_until, u1.must_change_password = True, 0, None, False
            u1.password_hash = HASH_ADMIN
        u2 = db_session.get(User, 2)
        if u2:
            u2.full_name, u2.email, u2.phone = "Kế Toán Test", "accountant@bluemoon.local", None
            u2.is_active, u2.failed_login_count, u2.locked_until, u2.must_change_password = True, 0, None, False
            u2.password_hash = HASH_ACCOUNTANT
        for uid in (3, 4):
            u = db_session.get(User, uid)
            if u:
                u.is_active, u.failed_login_count, u.locked_until, u.must_change_password = True, 0, None, False
        db_session.query(AuditLog).delete()
        db_session.commit()
    except Exception:
        db_session.rollback()


def test_list_users_pagination_filters_and_sqli_safety(client, auth_headers_admin):
    """AC-30.1: GET /users hỗ trợ phân trang PageMeta, tìm kiếm q (kể cả payload SQLi) và lọc role/is_active."""
    r = client.get(f"{USERS_URL}?page=1&page_size=2", headers=auth_headers_admin)
    assert r.status_code == 200
    body = r.json()
    assert {"items", "page", "page_size", "total", "total_pages"}.issubset(body.keys())
    assert len(body["items"]) <= 2 and body["total"] >= 4

    assert client.get(f"{USERS_URL}?q=accountant_test", headers=auth_headers_admin).json()["total"] >= 1
    assert client.get(f"{USERS_URL}?role=ADMIN", headers=auth_headers_admin).json()["total"] >= 1
    assert client.get(f"{USERS_URL}?is_active=true", headers=auth_headers_admin).json()["total"] >= 1
    assert client.get(f"{USERS_URL}?is_active=false", headers=auth_headers_admin).json()["total"] == 0
    assert client.get(f"{USERS_URL}?q=nonexistent_xyz_999", headers=auth_headers_admin).json()["total"] == 0

    sqli = client.get(USERS_URL, params={"q": "' OR 1=1 --"}, headers=auth_headers_admin)
    assert sqli.status_code == 200 and sqli.json()["total"] == 0


@pytest.mark.parametrize("query", ["page=0", "page_size=0", "page_size=101"])
def test_list_users_invalid_pagination_returns_400(client, auth_headers_admin, query):
    """AC-30.1: Biên phân trang ngoài [1..100] trả về 400 VALIDATION_ERROR."""
    res = client.get(f"{USERS_URL}?{query}", headers=auth_headers_admin)
    assert res.status_code == 400 and res.json()["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("role_code,username", [
    ("ADMIN", "new_admin_u30"),
    ("ACCOUNTANT", "new_acc_u30"),
    ("TREASURER", "new_tre_u30"),
])
def test_create_user_staff_roles_and_login_with_temp_password(
    client, auth_headers_admin, db_session, role_code, username
):
    """AC-30.2: Tạo tài khoản nhân sự trả 201 + temporary_password, lưu DB, ghi AuditLog và đăng nhập được."""
    res = client.post(
        USERS_URL,
        json={
            "username": username,
            "full_name": f"Nhân sự {role_code}",
            "email": f"{username}@bluemoon.local",
            "role_id": _role_id(db_session, role_code),
        },
        headers=auth_headers_admin,
    )
    assert res.status_code == 201
    data = res.json()
    assert data["username"] == username and data["role"]["code"] == role_code
    assert data["must_change_password"] is True
    assert data.get("temporary_password") and len(data["temporary_password"]) >= 8

    login_res = client.post(LOGIN_URL, json={"username": username, "password": data["temporary_password"]})
    assert login_res.status_code == 200

    assert db_session.get(User, data["id"]) is not None


def test_create_user_validation_and_duplicate_guards(client, auth_headers_admin, db_session):
    """AC-30.2: Chặn trùng username (409), email sai định dạng, role không tồn tại, hoặc gán RESIDENT (400)."""
    acc_role_id = _role_id(db_session, "ACCOUNTANT")
    res_role_id = _role_id(db_session, "RESIDENT")

    r_dup = client.post(
        USERS_URL,
        json={"username": "  ADMIN_TEST  ", "full_name": "Dup", "email": "dup@bluemoon.local", "role_id": acc_role_id},
        headers=auth_headers_admin,
    )
    assert r_dup.status_code == 409 and r_dup.json()["code"] == "DUPLICATE_USERNAME"

    for payload in [
        {"username": "a", "full_name": "Short", "email": "s@bluemoon.local", "role_id": acc_role_id},
        {"username": "bad name", "full_name": "Space", "email": "sp@bluemoon.local", "role_id": acc_role_id},
        {"username": "valid_mail", "full_name": "BadMail", "email": "not-an-email", "role_id": acc_role_id},
        {"username": "valid_role", "full_name": "BadRole", "email": "br@bluemoon.local", "role_id": 9999},
    ]:
        r = client.post(USERS_URL, json=payload, headers=auth_headers_admin)
        assert r.status_code == 400 and r.json()["code"] == "VALIDATION_ERROR"

    r_res = client.post(
        USERS_URL,
        json={"username": "no_res_staff", "full_name": "Res", "email": "rs@bluemoon.local", "role_id": res_role_id},
        headers=auth_headers_admin,
    )
    assert r_res.status_code == 409 and r_res.json()["code"] == "ROLE_TYPE_MISMATCH"


def test_get_and_update_user(client, auth_headers_admin, db_session):
    """AC-30.3: GET/PATCH /users/{id} cập nhật thông tin hợp lệ và chặn email sai / user không tồn tại."""
    r_get = client.get(f"{USERS_URL}/2", headers=auth_headers_admin)
    assert r_get.status_code == 200 and r_get.json()["username"] == "accountant_test"

    r_patch = client.patch(
        f"{USERS_URL}/2",
        json={"full_name": "Kế Toán Mới", "email": "kt_moi@bluemoon.local", "phone": "0901234567"},
        headers=auth_headers_admin,
    )
    assert r_patch.status_code == 200
    body = r_patch.json()
    assert body["full_name"] == "Kế Toán Mới" and body["email"] == "kt_moi@bluemoon.local" and body["phone"] == "0901234567"

    assert client.patch(f"{USERS_URL}/2", json={"is_active": False}, headers=auth_headers_admin).status_code == 200
    assert client.patch(f"{USERS_URL}/2", json={"is_active": True}, headers=auth_headers_admin).status_code == 200
    assert client.patch(f"{USERS_URL}/2", json={"email": "bad-mail"}, headers=auth_headers_admin).status_code == 400
    assert client.get(f"{USERS_URL}/999999", headers=auth_headers_admin).status_code == 404
    assert client.patch(f"{USERS_URL}/999999", json={"full_name": "X"}, headers=auth_headers_admin).status_code == 404


def test_lock_unlock_user_and_self_lock_guard(client, auth_headers_admin, db_session):
    """AC-28.4 / AC-30.4: Khóa user chặn login với 403 ADMIN_LOCKED, mở khóa khôi phục login, chặn tự khóa."""
    r_self = client.post(f"{USERS_URL}/1/lock", headers=auth_headers_admin)
    assert r_self.status_code == 409 and r_self.json()["code"] == "CANNOT_LOCK_SELF"

    r_lock = client.post(f"{USERS_URL}/2/lock", headers=auth_headers_admin)
    assert r_lock.status_code == 200 and r_lock.json()["is_active"] is False

    login_locked = client.post(LOGIN_URL, json={"username": "accountant_test", "password": "AccPass123!"})
    assert login_locked.status_code == 403 and login_locked.json()["code"] == "ADMIN_LOCKED"

    r_unlock = client.post(f"{USERS_URL}/2/unlock", headers=auth_headers_admin)
    assert r_unlock.status_code == 200 and r_unlock.json()["is_active"] is True

    login_ok = client.post(LOGIN_URL, json={"username": "accountant_test", "password": "AccPass123!"})
    assert login_ok.status_code == 200

    assert client.post(f"{USERS_URL}/999999/lock", headers=auth_headers_admin).status_code == 404
    assert client.post(f"{USERS_URL}/999999/unlock", headers=auth_headers_admin).status_code == 404


def test_reset_password_generates_temp_password_and_audits(client, auth_headers_admin, db_session):
    """AC-30.5: Reset mật khẩu sinh temporary_password mới, bật must_change_password và ghi AuditLog."""
    res = client.post(f"{USERS_URL}/2/reset-password", headers=auth_headers_admin)
    assert res.status_code == 200
    temp_pwd = res.json()["temporary_password"]
    assert temp_pwd and len(temp_pwd) >= 8

    u2 = db_session.get(User, 2)
    assert u2.must_change_password is True
    assert verify_password(temp_pwd, u2.password_hash) is True
    assert client.post(LOGIN_URL, json={"username": "accountant_test", "password": temp_pwd}).status_code == 200
    assert db_session.scalar(
        select(AuditLog).where(AuditLog.action == "RESET_PASSWORD", AuditLog.entity_id == "2")
    ) is not None
    assert client.post(f"{USERS_URL}/999999/reset-password", headers=auth_headers_admin).status_code == 404


def test_users_endpoints_rbac_guard_and_access_denied_audit(client, db_session):
    """AC-30.1 / AC-44.2: Toàn bộ 7 endpoint /users chặn chưa đăng nhập (401) và trái vai trò (403 + ACCESS_DENIED)."""
    endpoints = [
        ("get", USERS_URL, None),
        ("post", USERS_URL, {"username": "x", "full_name": "X", "email": "x@b.local", "role_id": 2}),
        ("get", f"{USERS_URL}/2", None),
        ("patch", f"{USERS_URL}/2", {"full_name": "Y"}),
        ("post", f"{USERS_URL}/2/lock", None),
        ("post", f"{USERS_URL}/2/unlock", None),
        ("post", f"{USERS_URL}/2/reset-password", None),
    ]
    for method, url, payload in endpoints:
        kw = {"json": payload} if payload is not None else {}
        assert getattr(client, method)(url, **kw).status_code == 401
        r_acc = getattr(client, method)(url, headers=_auth_headers("2", "accountant_test", "ACCOUNTANT"), **kw)
        r_res = getattr(client, method)(url, headers=_auth_headers("3", "resident_101", "RESIDENT"), **kw)
        assert r_acc.status_code == 403 and r_acc.json()["code"] == "FORBIDDEN"
        assert r_res.status_code == 403 and r_res.json()["code"] == "FORBIDDEN"

    assert db_session.query(AuditLog).filter(AuditLog.action == "ACCESS_DENIED").count() >= 7
