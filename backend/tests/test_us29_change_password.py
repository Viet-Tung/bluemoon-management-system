"""Black-box tests for US-29: Change Password (AC-29.1..AC-29.3)."""

from datetime import timedelta
import pytest

from app.core.config import settings
from app.core.security import create_access_token, get_password_hash, verify_password
from app.models.user import User


# ==============================================================================
# CONSTANTS & HELPERS
# ==============================================================================

ENDPOINT_CHANGE_PASSWORD = f"{settings.API_V1_STR}/auth/change-password"
ENDPOINT_LOGIN = f"{settings.API_V1_STR}/auth/login"

HASH_ADMIN = get_password_hash("AdminPass123!")
HASH_ACCOUNTANT = get_password_hash("AccPass123!")
HASH_RESIDENT = get_password_hash("ResPass123!")
HASH_TREASURER = get_password_hash("TreasPass123!")

DEFAULT_HASH_MAP = {
    1: HASH_ADMIN,
    2: HASH_ACCOUNTANT,
    3: HASH_RESIDENT,
    4: HASH_RESIDENT,
    6: HASH_TREASURER,
}


def make_auth_header(
    user_id: int,
    username: str = "test_user",
    role: str = "RESIDENT",
    household_id: int | None = None,
    must_change_password: bool = False,
    expires_delta: timedelta | None = None,
) -> dict:
    """Build Bearer Authorization header from JWT claims."""
    claims = {
        "sub": str(user_id),
        "username": username,
        "role": role,
        "household_id": household_id,
        "must_change_password": must_change_password,
    }
    return {"Authorization": f"Bearer {create_access_token(claims, expires_delta=expires_delta)}"}


@pytest.fixture(autouse=True)
def restore_seeded_users(db_session):
    """Restore seeded account hashes and flags after every test for isolation."""
    yield
    for uid, original_hash in DEFAULT_HASH_MAP.items():
        user = db_session.get(User, uid)
        if user:
            user.password_hash = original_hash
            user.must_change_password = False
            user.is_active = True
            user.password_changed_at = None
    db_session.commit()


@pytest.fixture
def ensure_treasurer_user(db_session):
    """Ensure TREASURER account (id=6, role_id=3) exists and is reset."""
    user = db_session.get(User, 6)
    if not user:
        user = User(
            id=6,
            username="treasurer_test",
            password_hash=HASH_TREASURER,
            full_name="Thủ Quỹ Test",
            email="treasurer@bluemoon.local",
            role_id=3,
            is_active=True,
            must_change_password=False,
        )
        db_session.add(user)
    else:
        user.password_hash = HASH_TREASURER
        user.must_change_password = False
        user.is_active = True
        user.password_changed_at = None
    db_session.commit()
    return user


# ==============================================================================
# 1. HAPPY PATHS & must_change_password LIFECYCLE (AC-29.1)
# ==============================================================================

@pytest.mark.parametrize("user_id, username, role, household_id, old_pwd, new_pwd", [
    (1, "admin_test", "ADMIN", None, "AdminPass123!", "NewAdminPass2026!"),
    (2, "accountant_test", "ACCOUNTANT", None, "AccPass123!", "NewAccPass2026@"),
    (3, "resident_101", "RESIDENT", 101, "ResPass123!", "NewRes101Pass#2026"),
    (4, "resident_102", "RESIDENT", 102, "ResPass123!", "NewRes102Pass$2026"),
    (6, "treasurer_test", "TREASURER", None, "TreasPass123!", "NewTreasurerPass2026!"),
])
def test_ac29_1_change_password_happy_path_all_roles(
    client, db_session, ensure_treasurer_user, user_id, username, role, household_id, old_pwd, new_pwd
):
    """AC-29.1: All roles change password (204), update DB hash/timestamp, login with new password, reject old."""
    headers = make_auth_header(user_id, username, role, household_id=household_id)
    res = client.post(
        ENDPOINT_CHANGE_PASSWORD,
        headers=headers,
        json={"old_password": old_pwd, "new_password": new_pwd},
    )
    assert res.status_code == 204
    assert res.content == b""

    user = db_session.get(User, user_id)
    assert verify_password(new_pwd, user.password_hash) is True
    assert verify_password(old_pwd, user.password_hash) is False
    assert user.must_change_password is False
    assert user.password_changed_at is not None

    login_new = client.post(ENDPOINT_LOGIN, json={"username": username, "password": new_pwd})
    assert login_new.status_code == 200
    assert "token" in login_new.json()

    login_old = client.post(ENDPOINT_LOGIN, json={"username": username, "password": old_pwd})
    assert login_old.status_code == 401
    assert login_old.json()["code"] == "INVALID_CREDENTIALS"


@pytest.mark.parametrize("user_id, username, role, household_id, old_pwd, new_pwd", [
    (1, "admin_test", "ADMIN", None, "AdminPass123!", "FreshAdminPass2026!"),
    (2, "accountant_test", "ACCOUNTANT", None, "AccPass123!", "FreshAccountant2026!"),
    (3, "resident_101", "RESIDENT", 101, "ResPass123!", "FreshResidentPass2026!"),
    (6, "treasurer_test", "TREASURER", None, "TreasPass123!", "FreshTreasurer2026!"),
])
def test_ac29_1_change_password_clears_must_change_flag_all_roles(
    client, db_session, ensure_treasurer_user, user_id, username, role, household_id, old_pwd, new_pwd
):
    """AC-29.1: Tokens with must_change_password=True are accepted and clear the flag to False on success."""
    user = db_session.get(User, user_id)
    user.must_change_password = True
    db_session.commit()

    headers = make_auth_header(user_id, username, role, household_id=household_id, must_change_password=True)
    res = client.post(
        ENDPOINT_CHANGE_PASSWORD,
        headers=headers,
        json={"old_password": old_pwd, "new_password": new_pwd},
    )
    assert res.status_code == 204
    db_session.refresh(user)
    assert user.must_change_password is False

    login_res = client.post(ENDPOINT_LOGIN, json={"username": username, "password": new_pwd})
    assert login_res.status_code == 200
    assert login_res.json()["user"]["must_change_password"] is False


# ==============================================================================
# 2. WRONG OLD PASSWORD (AC-29.2) & SAME AS OLD PASSWORD (AC-29.3)
# ==============================================================================

@pytest.mark.parametrize("wrong_old_pwd", [
    "adminpass123!",
    "ADMINPASS123!",
    "AdminPass123",
    "AdminPass123! ",
    " AdminPass123!",
    "Admin_Pass123!",
    "AdminPass123@",
    "AdminPass456!",
    "WrongPassword123!",
    "AccPass123!",
    "ResPass123!",
    "x",
    "   ",
    "AdminРass123!",
    "' OR '1'='1",
])
def test_ac29_2_wrong_old_password_variants(client, db_session, wrong_old_pwd):
    """AC-29.2: Wrong old password returns 400 WRONG_OLD_PASSWORD (never 401) and leaves DB unchanged."""
    headers = make_auth_header(1, "admin_test", "ADMIN")
    res = client.post(
        ENDPOINT_CHANGE_PASSWORD,
        headers=headers,
        json={"old_password": wrong_old_pwd, "new_password": "ValidNewPassword2026!"},
    )
    assert res.status_code == 400
    err = res.json()
    assert err["code"] == "WRONG_OLD_PASSWORD"
    assert err["message"] == "Mật khẩu cũ không chính xác."
    assert verify_password("AdminPass123!", db_session.get(User, 1).password_hash) is True


def test_ac29_3_change_password_same_as_old_rejected(client, db_session):
    """AC-29.3: Reject new_password == old_password with 400 SAME_AS_OLD_PASSWORD without mutating DB hash."""
    headers = make_auth_header(1, "admin_test", "ADMIN")
    user = db_session.get(User, 1)
    old_hash = user.password_hash

    res = client.post(
        ENDPOINT_CHANGE_PASSWORD,
        headers=headers,
        json={"old_password": "AdminPass123!", "new_password": "AdminPass123!"},
    )
    assert res.status_code == 400
    assert res.json()["code"] == "SAME_AS_OLD_PASSWORD"

    db_session.refresh(user)
    assert user.password_hash == old_hash
    assert verify_password("AdminPass123!", user.password_hash) is True


# ==============================================================================
# 3. PASSWORD STRENGTH & VALID VARIETIES (AC-29.1)
# ==============================================================================

@pytest.mark.parametrize("invalid_new_pwd", [
    "Aa1!bcd",
    "Pass1",
    "A1b!",
    "P1",
    "P",
    "abcdefg1",
    "bluemoon2026!",
    "superpassword123#",
    "ABCDEFG1",
    "BLUEMOON2026!",
    "ADMINPASS123#",
    "Abcdefgh",
    "BlueMoonManagement!",
    "1234567890",
    "abcdefghijk",
    "ABCDEFGHIJK",
])
def test_ac29_1_invalid_new_password_strength(client, invalid_new_pwd):
    """AC-29.1: Passwords violating length/uppercase/lowercase/digit policy return 400 VALIDATION_ERROR."""
    headers = make_auth_header(1, "admin_test", "ADMIN")
    res = client.post(
        ENDPOINT_CHANGE_PASSWORD,
        headers=headers,
        json={"old_password": "AdminPass123!", "new_password": invalid_new_pwd},
    )
    assert res.status_code == 400
    err = res.json()
    assert err["code"] == "VALIDATION_ERROR"
    assert "message" in err


@pytest.mark.parametrize("valid_new_pwd, verify_login", [
    ("Abcd1234", False),
    ("A1b!cdef", False),
    ("P@ssw0rd2026!", False),
    ("SuperSecurePassphraseWithDigits123456AndSpecialChars!#$", False),
    ("~`!@#$%^&*()_-+={[}]|:;'<,>.?/Aa1", False),
    ("MậtKhẩuMạnh2026!", False),
    ("123456aA", False),
    ("987654321Zz", False),
    ("BầuTrờiXanh#2026🔒", True),
    ("Pass" + ("a" * 65) + "1", False),  # 70 chars (near bcrypt 72-byte limit)
])
def test_ac29_1_valid_new_password_variety_and_boundaries(client, db_session, valid_new_pwd, verify_login):
    """AC-29.1: Valid password variants including unicode/emoji and 70-char boundary succeed (204)."""
    headers = make_auth_header(1, "admin_test", "ADMIN")
    res = client.post(
        ENDPOINT_CHANGE_PASSWORD,
        headers=headers,
        json={"old_password": "AdminPass123!", "new_password": valid_new_pwd},
    )
    assert res.status_code == 204
    assert verify_password(valid_new_pwd, db_session.get(User, 1).password_hash) is True
    if verify_login:
        assert client.post(ENDPOINT_LOGIN, json={"username": "admin_test", "password": valid_new_pwd}).status_code == 200


# ==============================================================================
# 4. TOKEN & AUTHENTICATION SECURITY (401 UNAUTHENTICATED)
# ==============================================================================

@pytest.mark.parametrize("headers", [
    {},
    {"Authorization": ""},
    {"Authorization": "   "},
    {"Authorization": "Bearer "},
    {"Authorization": "Basic dXNlcjpwYXNz"},
    {"Authorization": "Token eyJhbGciOiJIUzI1NiJ9.test"},
    {"Authorization": "Bearer not_a_valid_jwt_token_payload"},
])
def test_change_password_unauthenticated_invalid_headers(client, headers):
    """Missing or malformed Authorization headers return 401 UNAUTHENTICATED."""
    res = client.post(
        ENDPOINT_CHANGE_PASSWORD,
        headers=headers,
        json={"old_password": "AdminPass123!", "new_password": "NewAdminPass2026!"},
    )
    assert res.status_code == 401
    assert res.json()["code"] == "UNAUTHENTICATED"


@pytest.mark.parametrize("case, expected_msg_substr", [
    ("expired", "hết hạn"),
    ("tampered", None),
    ("nonexistent", "không tồn tại"),
    ("disabled", "vô hiệu hóa"),
])
def test_change_password_unauthenticated_token_and_user_states(client, db_session, case, expected_msg_substr):
    """Expired, tampered, nonexistent-user, and disabled-user tokens return 401 UNAUTHENTICATED."""
    if case == "expired":
        headers = make_auth_header(1, "admin_test", "ADMIN", expires_delta=timedelta(minutes=-30))
    elif case == "tampered":
        headers = {"Authorization": make_auth_header(1, "admin_test", "ADMIN")["Authorization"] + "tampered"}
    elif case == "nonexistent":
        headers = make_auth_header(99999, "ghost_user", "RESIDENT")
    else:
        user = db_session.get(User, 1)
        user.is_active = False
        db_session.commit()
        headers = make_auth_header(1, "admin_test", "ADMIN")

    res = client.post(
        ENDPOINT_CHANGE_PASSWORD,
        headers=headers,
        json={"old_password": "AdminPass123!", "new_password": "NewAdminPass2026!"},
    )
    assert res.status_code == 401
    assert res.json()["code"] == "UNAUTHENTICATED"
    if expected_msg_substr:
        assert expected_msg_substr in res.json()["message"]


# ==============================================================================
# 5. PAYLOAD VALIDATION & LIFECYCLE INTEGRITY
# ==============================================================================

@pytest.mark.parametrize("invalid_payload", [
    {},
    {"old_password": "AdminPass123!"},
    {"new_password": "NewAdminPass2026!"},
    {"old_password": "", "new_password": "NewAdminPass2026!"},
    {"old_password": "AdminPass123!", "new_password": ""},
    {"old_password": None, "new_password": "NewAdminPass2026!"},
    {"old_password": "AdminPass123!", "new_password": None},
    {"old_password": 12345, "new_password": "NewAdminPass2026!"},
    {"old_password": "AdminPass123!", "new_password": 12345678},
    {"old_password": True, "new_password": "NewAdminPass2026!"},
    {"old_password": "AdminPass123!", "new_password": False},
    {"old_password": ["AdminPass123!"], "new_password": "NewAdminPass2026!"},
    {"old_password": "AdminPass123!", "new_password": ["NewAdminPass2026!"]},
    {"old_password": {"p": "AdminPass123!"}, "new_password": "NewPass123!"},
])
def test_change_password_invalid_request_payloads(client, invalid_payload):
    """Malformed request schemas return 400 VALIDATION_ERROR with non-empty details."""
    res = client.post(
        ENDPOINT_CHANGE_PASSWORD,
        headers=make_auth_header(1, "admin_test", "ADMIN"),
        json=invalid_payload,
    )
    assert res.status_code == 400
    err = res.json()
    assert err["code"] == "VALIDATION_ERROR"
    assert len(err["details"]) > 0


def test_ac29_1_ac29_2_consecutive_changes_and_reuse_old_rejected(client):
    """AC-29.1 / AC-29.2: Consecutive A->B->C updates invalidate prior passwords; reusing initial old_password fails (400)."""
    headers = make_auth_header(1, "admin_test", "ADMIN")
    for old_p, new_p in [
        ("AdminPass123!", "PassPhase2026A!"),
        ("PassPhase2026A!", "PassPhase2026B!"),
        ("PassPhase2026B!", "PassPhase2026C!"),
    ]:
        res = client.post(ENDPOINT_CHANGE_PASSWORD, headers=headers, json={"old_password": old_p, "new_password": new_p})
        assert res.status_code == 204

    assert client.post(ENDPOINT_LOGIN, json={"username": "admin_test", "password": "PassPhase2026C!"}).status_code == 200
    for stale_p in ("PassPhase2026B!", "PassPhase2026A!", "AdminPass123!"):
        assert client.post(ENDPOINT_LOGIN, json={"username": "admin_test", "password": stale_p}).status_code == 401

    reuse_res = client.post(
        ENDPOINT_CHANGE_PASSWORD,
        headers=headers,
        json={"old_password": "AdminPass123!", "new_password": "AnotherSecret2026!"},
    )
    assert reuse_res.status_code == 400
    assert reuse_res.json()["code"] == "WRONG_OLD_PASSWORD"


def test_ac29_1_preserves_attributes_and_ignores_extra_fields(client, db_session):
    """AC-29.1: Changing password preserves all other user fields and ignores extra unknown payload keys."""
    res_headers = make_auth_header(3, "resident_101", "RESIDENT", household_id=101)
    before_user = db_session.get(User, 3)
    snapshot = {
        "id": before_user.id,
        "username": before_user.username,
        "full_name": before_user.full_name,
        "email": before_user.email,
        "role_id": before_user.role_id,
        "household_id": before_user.household_id,
        "is_active": before_user.is_active,
    }
    res_update = client.post(
        ENDPOINT_CHANGE_PASSWORD,
        headers=res_headers,
        json={"old_password": "ResPass123!", "new_password": "SafeUpdatePass2026!"},
    )
    assert res_update.status_code == 204
    db_session.refresh(before_user)
    for field, expected_val in snapshot.items():
        assert getattr(before_user, field) == expected_val

    extra_res = client.post(
        ENDPOINT_CHANGE_PASSWORD,
        headers=make_auth_header(1, "admin_test", "ADMIN"),
        json={
            "old_password": "AdminPass123!",
            "new_password": "ValidExtraFields2026!",
            "injected_admin_role": True,
            "fake_id": 9999,
            "extra_note": "Testing extra properties handling",
        },
    )
    assert extra_res.status_code == 204
    assert verify_password("ValidExtraFields2026!", db_session.get(User, 1).password_hash) is True
