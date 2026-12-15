import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, delete, event, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core import security
from app.core.database import get_db
from app.core.security import create_access_token, get_password_hash
from app.main import app
from app.models import Base  # noqa: F401 - imports all ORM models into Base.metadata
from app.models.user import Role, User

# In-memory SQLite Database dedicated for fast, isolated testing
TEST_DATABASE_URL = "sqlite:///:memory:"

test_engine = create_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)


@event.listens_for(test_engine, "connect")
def _set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

_ADMIN_HASH = get_password_hash("AdminPass123!")
_ACC_HASH = get_password_hash("AccPass123!")
_RES_HASH = get_password_hash("ResPass123!")
_BQT_HASH = get_password_hash("BqtPass123!")
_TREAS_HASH = get_password_hash("TreasPass123!")

_BASELINE_ROLES = [
    {"id": 1, "code": "ADMIN", "name": "Quản trị kỹ thuật", "description": "Tài khoản, phân quyền, nhật ký, sao lưu và phục hồi"},
    {"id": 2, "code": "ACCOUNTANT", "name": "Kế toán", "description": "Danh mục phí, biểu giá, lập kỳ thu, chuyển khoản, hủy giao dịch, đối soát"},
    {"id": 3, "code": "TREASURER", "name": "Thủ quỹ", "description": "Thu tiền mặt/chuyển khoản tại quầy, in biên lai, ghi nhận đóng góp"},
    {"id": 4, "code": "RESIDENT", "name": "Cư dân", "description": "Xem thông tin hộ, hóa đơn, thanh toán và gửi đề nghị sửa đổi"},
    {"id": 5, "code": "BQT", "name": "Ban Quản Trị", "description": "Căn hộ, hộ, nhân khẩu, cư trú, phương tiện, duyệt miễn giảm và giám sát"},
]


def _seed_baseline_data(db) -> None:
    """Đảm bảo 5 vai trò RBAC và 6 tài khoản seed cơ bản luôn tồn tại sạch."""
    for role_cfg in _BASELINE_ROLES:
        existing_role = db.get(Role, role_cfg["id"])
        if existing_role is None:
            db.add(Role(**role_cfg))
        else:
            existing_role.code = role_cfg["code"]
            existing_role.name = role_cfg["name"]
            existing_role.description = role_cfg["description"]
    db.flush()

    baseline_users = [
        {
            "id": 1,
            "username": "admin_test",
            "password_hash": _ADMIN_HASH,
            "full_name": "Quản Trị Viên Test",
            "email": "admin@bluemoon.local",
            "role_id": 1,
            "household_id": None,
            "is_active": True,
            "must_change_password": False,
            "failed_login_count": 0,
            "locked_until": None,
        },
        {
            "id": 2,
            "username": "accountant_test",
            "password_hash": _ACC_HASH,
            "full_name": "Kế Toán Test",
            "email": "accountant@bluemoon.local",
            "role_id": 2,
            "household_id": None,
            "is_active": True,
            "must_change_password": False,
            "failed_login_count": 0,
            "locked_until": None,
        },
        {
            "id": 3,
            "username": "resident_101",
            "password_hash": _RES_HASH,
            "full_name": "Cư Dân Hộ 101",
            "email": "resident101@bluemoon.local",
            "role_id": 4,
            "household_id": 101,
            "is_active": True,
            "must_change_password": False,
            "failed_login_count": 0,
            "locked_until": None,
        },
        {
            "id": 4,
            "username": "resident_102",
            "password_hash": _RES_HASH,
            "full_name": "Cư Dân Hộ 102",
            "email": "resident102@bluemoon.local",
            "role_id": 4,
            "household_id": 102,
            "is_active": True,
            "must_change_password": False,
            "failed_login_count": 0,
            "locked_until": None,
        },
        {
            "id": 5,
            "username": "bqt_test",
            "password_hash": _BQT_HASH,
            "full_name": "Ban Quản Trị Test",
            "email": "bqt@bluemoon.local",
            "role_id": 5,
            "household_id": None,
            "is_active": True,
            "must_change_password": False,
            "failed_login_count": 0,
            "locked_until": None,
        },
        {
            "id": 6,
            "username": "treasurer_test",
            "password_hash": _TREAS_HASH,
            "full_name": "Thủ Quỹ Test",
            "email": "treasurer@bluemoon.local",
            "role_id": 3,
            "household_id": None,
            "is_active": True,
            "must_change_password": False,
            "failed_login_count": 0,
            "locked_until": None,
        },
    ]
    for user_cfg in baseline_users:
        existing_user = db.get(User, user_cfg["id"])
        if existing_user is None:
            db.add(User(**user_cfg))
        else:
            for k, v in user_cfg.items():
                setattr(existing_user, k, v)
    db.commit()


def _reset_database_state(db) -> None:
    """Cô lập dữ liệu tuyệt đối giữa các test case, tránh rò rỉ dữ liệu chéo giữa các file test."""
    db.rollback()
    with security._REVOKED_LOCK:
        security._REVOKED_TOKENS.clear()

    # Tạm tắt FK check trên SQLite để xóa sạch toàn bộ dữ liệu test theo thứ tự ngược
    db.execute(text("PRAGMA foreign_keys=OFF"))
    try:
        for table in reversed(Base.metadata.sorted_tables):
            if table.name in ("roles", "users"):
                continue
            db.execute(delete(table))
        db.execute(delete(User).where(User.id > 6))
        db.execute(delete(Role).where(Role.id > 5))
        db.commit()
    finally:
        db.execute(text("PRAGMA foreign_keys=ON"))

    _seed_baseline_data(db)


@pytest.fixture(scope="session", autouse=True)
def setup_test_database():
    """Create all tables in memory once for the test session."""
    Base.metadata.create_all(bind=test_engine)
    db = TestingSessionLocal()
    try:
        _seed_baseline_data(db)
    finally:
        db.close()

    yield

    Base.metadata.drop_all(bind=test_engine)


@pytest.fixture
def db_session():
    """Provide an isolated transactional session and restore clean baseline state after each test."""
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        try:
            _reset_database_state(session)
        except Exception:
            session.rollback()
        finally:
            session.close()


@pytest.fixture
def client(db_session):
    """Provide a TestClient with overridden get_db dependency."""
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def auth_headers_admin(db_session):
    """Generate auth headers for admin_test."""
    token = create_access_token({
        "sub": "1",
        "username": "admin_test",
        "role": "ADMIN",
        "must_change_password": False,
    })
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def auth_headers_accountant(db_session):
    """Generate auth headers for accountant_test."""
    token = create_access_token({
        "sub": "2",
        "username": "accountant_test",
        "role": "ACCOUNTANT",
        "must_change_password": False,
    })
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def auth_headers_bqt(db_session):
    """Generate auth headers for bqt_test."""
    token = create_access_token({
        "sub": "5",
        "username": "bqt_test",
        "role": "BQT",
        "must_change_password": False,
    })
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def auth_headers_treasurer(db_session):
    """Generate auth headers for treasurer_test."""
    token = create_access_token({
        "sub": "6",
        "username": "treasurer_test",
        "role": "TREASURER",
        "must_change_password": False,
    })
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def auth_headers_resident_101(db_session):
    """Generate auth headers for resident of household 101."""
    token = create_access_token({
        "sub": "3",
        "username": "resident_101",
        "role": "RESIDENT",
        "household_id": 101,
        "must_change_password": False,
    })
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def auth_headers_resident_102(db_session):
    """Generate auth headers for resident of household 102."""
    token = create_access_token({
        "sub": "4",
        "username": "resident_102",
        "role": "RESIDENT",
        "household_id": 102,
        "must_change_password": False,
    })
    return {"Authorization": f"Bearer {token}"}
