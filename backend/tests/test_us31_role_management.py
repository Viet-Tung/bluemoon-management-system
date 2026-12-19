"""
Consolidated Black-box Test Suite for US-31: Phân quyền & Quản lý vai trò.

Covers GET /api/v1/roles (listRoles) and PUT /api/v1/users/{userId}/role (setUserRole)
aligned to the 5-role SoD model in docs/openapi.yaml (ADMIN, BQT, ACCOUNTANT, TREASURER, RESIDENT).
"""

from datetime import timedelta
import uuid

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.core.security import create_access_token, get_password_hash
from app.models.property import Household
from app.models.user import AuditLog, Role, User
from tests.conftest import IS_POSTGRES_TEST

ROLES_URL = f"{settings.API_V1_STR}/roles"
USERS_URL = f"{settings.API_V1_STR}/users"


def _auth_headers(user_id: int, username: str, role: str, expires_delta: timedelta = timedelta(hours=1)) -> dict:
    token = create_access_token(
        data={"sub": str(user_id), "username": username, "role": role, "must_change_password": False},
        expires_delta=expires_delta,
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def staff_users(db_session):
    """Tạo tài khoản nhân sự và cư dân biệt lập cho mỗi test."""
    pw_hash = get_password_hash("TestPass123!")
    suffix = uuid.uuid4().hex[:6]
    role_map = {r.code: r.id for r in db_session.scalars(select(Role)).all()}
    hh = Household(household_code=f"HH-US31-{suffix}", status="ACTIVE")
    db_session.add(hh)
    db_session.flush()

    u_acc = User(
        username=f"u31_acc_{suffix}", password_hash=pw_hash, full_name="Kế Toán US31",
        email=f"acc_{suffix}@bluemoon.local", role_id=role_map["ACCOUNTANT"],
        is_active=True, must_change_password=False,
    )
    u_tre = User(
        username=f"u31_tre_{suffix}", password_hash=pw_hash, full_name="Thủ Quỹ US31",
        email=f"tre_{suffix}@bluemoon.local", role_id=role_map["TREASURER"],
        is_active=True, must_change_password=False,
    )
    u_adm = User(
        username=f"u31_adm_{suffix}", password_hash=pw_hash, full_name="Admin Phụ US31",
        email=f"adm_{suffix}@bluemoon.local", role_id=role_map["ADMIN"],
        is_active=True, must_change_password=False,
    )
    u_res = User(
        username=f"u31_res_{suffix}", password_hash=pw_hash, full_name="Cư Dân US31",
        email=f"res_{suffix}@bluemoon.local", role_id=role_map["RESIDENT"],
        household_id=hh.id, is_active=True, must_change_password=False,
    )
    db_session.add_all([u_acc, u_tre, u_adm, u_res])
    db_session.commit()
    for u in (u_acc, u_tre, u_adm, u_res):
        db_session.refresh(u)

    yield {
        "accountant": u_acc,
        "treasurer": u_tre,
        "secondary_admin": u_adm,
        "resident": u_res,
        "roles": role_map,
    }

    if IS_POSTGRES_TEST:
        return
    try:
        for obj in (u_acc, u_tre, u_adm, u_res, hh):
            db_session.delete(obj)
        db_session.commit()
    except Exception:
        db_session.rollback()


def test_list_roles_returns_five_sod_roles_ordered(client, auth_headers_admin):
    """AC-31.1: GET /roles trả về 200, mảng 5 vai trò SoD sắp xếp theo id tăng dần đúng schema."""
    res = client.get(ROLES_URL, headers=auth_headers_admin)
    assert res.status_code == 200
    roles = res.json()
    assert isinstance(roles, list) and len(roles) == 5
    assert [r["id"] for r in roles] == sorted(r["id"] for r in roles)
    assert {r["code"] for r in roles} == {"ADMIN", "BQT", "ACCOUNTANT", "TREASURER", "RESIDENT"}
    for r in roles:
        assert {"id", "code", "name"}.issubset(r.keys())


@pytest.mark.parametrize("src_key,target_code", [
    ("accountant", "TREASURER"),
    ("treasurer", "ACCOUNTANT"),
    ("accountant", "ADMIN"),
    ("secondary_admin", "ACCOUNTANT"),
    ("secondary_admin", "TREASURER"),
    ("treasurer", "ADMIN"),
    ("accountant", "ACCOUNTANT"),
])
def test_set_user_role_valid_transitions_and_audit_log(
    client, auth_headers_admin, db_session, staff_users, src_key, target_code
):
    """AC-31.1 / AC-31.2: Đổi vai trò nhân sự hợp lệ cập nhật DB ngay lập tức và ghi AuditLog CHANGE_ROLE."""
    user = staff_users[src_key]
    old_role_code = db_session.get(Role, user.role_id).code
    target_role_id = staff_users["roles"][target_code]

    res = client.put(
        f"{USERS_URL}/{user.id}/role",
        json={"role_id": target_role_id},
        headers={**auth_headers_admin, "User-Agent": "US31-TestClient/1.0"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["id"] == user.id and body["role"]["code"] == target_code
    assert {"id", "username", "full_name", "role", "is_active"}.issubset(body.keys())

    db_session.refresh(user)
    assert user.role_id == target_role_id

    audit = db_session.scalar(
        select(AuditLog)
        .where(AuditLog.action == "CHANGE_ROLE", AuditLog.entity_id == str(user.id))
        .order_by(AuditLog.id.desc())
    )
    assert audit is not None
    assert audit.old_value is not None and audit.new_value is not None
    assert audit.old_value.get("role_code") == old_role_code
    assert audit.new_value.get("role_code") == target_code
    assert audit.user_agent == "US31-TestClient/1.0"


def test_set_user_role_takes_effect_immediately_on_next_request(client, auth_headers_admin, staff_users):
    """AC-31.1: Nâng/hạ quyền ADMIN có hiệu lực ngay ở request tiếp theo mà không cần cấp lại token."""
    user = staff_users["accountant"]
    user_hdr = _auth_headers(user.id, user.username, "ACCOUNTANT")

    assert client.get(ROLES_URL, headers=user_hdr).status_code == 403

    r_up = client.put(
        f"{USERS_URL}/{user.id}/role",
        json={"role_id": staff_users["roles"]["ADMIN"]},
        headers=auth_headers_admin,
    )
    assert r_up.status_code == 200
    assert client.get(ROLES_URL, headers=user_hdr).status_code == 200

    r_down = client.put(
        f"{USERS_URL}/{user.id}/role",
        json={"role_id": staff_users["roles"]["ACCOUNTANT"]},
        headers=auth_headers_admin,
    )
    assert r_down.status_code == 200
    assert client.get(ROLES_URL, headers=user_hdr).status_code == 403


@pytest.mark.parametrize("target_code", ["ADMIN", "ACCOUNTANT", "TREASURER", "RESIDENT"])
def test_admin_cannot_change_own_role(client, auth_headers_admin, db_session, staff_users, target_code):
    """AC-31.3: ADMIN không được tự đổi vai trò của chính mình -> 409 CANNOT_CHANGE_OWN_ROLE, không ghi CHANGE_ROLE."""
    before_count = len(db_session.scalars(select(AuditLog).where(AuditLog.action == "CHANGE_ROLE", AuditLog.entity_id == "1")).all())
    res = client.put(
        f"{USERS_URL}/1/role",
        json={"role_id": staff_users["roles"][target_code]},
        headers=auth_headers_admin,
    )
    assert res.status_code == 409
    assert res.json()["code"] == "CANNOT_CHANGE_OWN_ROLE"
    after_count = len(db_session.scalars(select(AuditLog).where(AuditLog.action == "CHANGE_ROLE", AuditLog.entity_id == "1")).all())
    assert after_count == before_count


@pytest.mark.parametrize("src_key,target_code", [
    ("accountant", "RESIDENT"),
    ("treasurer", "RESIDENT"),
    ("secondary_admin", "RESIDENT"),
    ("resident", "ADMIN"),
    ("resident", "ACCOUNTANT"),
    ("resident", "TREASURER"),
])
def test_set_user_role_prohibits_staff_resident_crossover(client, auth_headers_admin, staff_users, src_key, target_code):
    """AC-31.2: Cấm chuyển chéo giữa tài khoản nhân sự và RESIDENT -> 400/409."""
    user = staff_users[src_key]
    res = client.put(
        f"{USERS_URL}/{user.id}/role",
        json={"role_id": staff_users["roles"][target_code]},
        headers=auth_headers_admin,
    )
    assert res.status_code in (400, 409)
    assert res.json()["code"] in ("ROLE_TYPE_MISMATCH", "VALIDATION_ERROR")


@pytest.mark.parametrize("user_id,payload,expected_status", [
    (999999, {"role_id": 2}, 404),
    (2, {"role_id": 9999}, 400),
    (2, {"role_id": 0}, 400),
    (2, {"role_id": -1}, 400),
    (2, {}, 400),
    (2, {"role_id": "abc"}, 400),
    (2, {"role_id": None}, 400),
    (-1, {"role_id": 2}, 404),
    (0, {"role_id": 2}, 400),
    ("not-an-int", {"role_id": 2}, 404),
])
def test_set_user_role_invalid_inputs(client, auth_headers_admin, user_id, payload, expected_status):
    """AC-31.1: Kiểm tra biên path userId và body role_id không hợp lệ."""
    res = client.put(f"{USERS_URL}/{user_id}/role", json=payload, headers=auth_headers_admin)
    assert res.status_code == expected_status


def test_role_endpoints_rbac_and_access_denied_audit(client, db_session, staff_users):
    """AC-31.1 / AC-44.2: Chỉ ADMIN được gọi GET /roles & PUT /users/{id}/role; non-ADMIN bị 403 và ghi ACCESS_DENIED."""
    assert client.get(ROLES_URL).status_code == 401
    assert client.put(f"{USERS_URL}/2/role", json={"role_id": 2}).status_code == 401

    for role_code, u in [("ACCOUNTANT", staff_users["accountant"]), ("TREASURER", staff_users["treasurer"]), ("RESIDENT", staff_users["resident"])]:
        hdr = _auth_headers(u.id, u.username, role_code)
        r_list = client.get(ROLES_URL, headers=hdr)
        r_put = client.put(f"{USERS_URL}/2/role", json={"role_id": 2}, headers=hdr)
        assert r_list.status_code == 403 and r_list.json()["code"] == "FORBIDDEN"
        assert r_put.status_code == 403 and r_put.json()["code"] == "FORBIDDEN"

    denied_logs = db_session.scalars(select(AuditLog).where(AuditLog.action == "ACCESS_DENIED")).all()
    assert len(denied_logs) >= 2
