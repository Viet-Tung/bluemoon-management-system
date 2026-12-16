import os
from pathlib import Path
import sys
from urllib.parse import quote_plus, urlparse

from dotenv import dotenv_values
import psycopg
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, delete, event, select, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core import database as _app_database, security
from app.core.database import get_db
from app.core.security import create_access_token, get_password_hash
from app.main import app
from app.models import Base  # noqa: F401 - imports all ORM models into Base.metadata
from app.models.user import Role, User
from app.services import backup_service as _backup_service


_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
_SCHEMA_SQL_PATH = _REPO_ROOT / "database" / "01_schema.sql"
_PG_TPL_DB = "bluemoon_test_tpl"
_PG_RUN_DB = "bluemoon_test_run"


def pytest_addoption(parser):
    parser.addoption(
        "--pg",
        action="store_true",
        default=False,
        help="Chạy suite kiểm thử trực tiếp trên Docker PostgreSQL 16 (nạp từ database/01_schema.sql).",
    )


def _use_postgres_mode() -> bool:
    if "--pg" in sys.argv:
        return True
    if os.getenv("PYTEST_USE_POSTGRES", "").strip().lower() in ("1", "true", "yes"):
        return True
    env_url = os.getenv("TEST_DATABASE_URL", "").strip()
    return env_url.startswith("postgresql")


def _resolve_postgres_urls() -> tuple[str, str, str, str]:
    """Trả về `(sqlalchemy_run_url, psycopg_maint_dsn, psycopg_tpl_dsn, run_db_name)` từ env/.env."""
    explicit_sa = os.getenv("TEST_DATABASE_URL", "").strip()
    if explicit_sa.startswith("postgresql"):
        parsed = urlparse(explicit_sa)
        user = parsed.username or "bluemoon_app"
        pw = parsed.password or ""
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or 5432
        run_db = (parsed.path or "").lstrip("/") or _PG_RUN_DB
        auth = f"{user}:{pw}@" if pw else f"{user}@"
        return (
            explicit_sa,
            f"postgresql://{auth}{host}:{port}/postgres",
            f"postgresql://{auth}{host}:{port}/{_PG_TPL_DB}",
            run_db,
        )

    env_cfg = dotenv_values(_REPO_ROOT / ".env")
    user = os.getenv("POSTGRES_USER") or env_cfg.get("POSTGRES_USER") or "bluemoon_app"
    pw = os.getenv("POSTGRES_PASSWORD") or env_cfg.get("POSTGRES_PASSWORD") or ""
    host = os.getenv("POSTGRES_HOST") or "127.0.0.1"
    port = os.getenv("POSTGRES_PORT") or "5432"
    u_enc = quote_plus(str(user))
    p_enc = quote_plus(str(pw))
    auth = f"{u_enc}:{p_enc}@" if pw else f"{u_enc}@"
    return (
        f"postgresql+psycopg://{auth}{host}:{port}/{_PG_RUN_DB}",
        f"postgresql://{auth}{host}:{port}/postgres",
        f"postgresql://{auth}{host}:{port}/{_PG_TPL_DB}",
        _PG_RUN_DB,
    )


IS_POSTGRES_TEST = _use_postgres_mode()

if IS_POSTGRES_TEST:
    TEST_DATABASE_URL, _PG_MAINT_DSN, _PG_TPL_DSN, _PG_TARGET_DB = _resolve_postgres_urls()
    test_engine = create_engine(TEST_DATABASE_URL, pool_pre_ping=True)
else:
    TEST_DATABASE_URL = "sqlite:///:memory:"
    _PG_MAINT_DSN = ""
    _PG_TPL_DSN = ""
    _PG_TARGET_DB = ""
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
    """Đảm bảo 5 vai trò RBAC và tài khoản seed cơ bản luôn tồn tại sạch (SQLite mode)."""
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


def _init_postgres_template() -> None:
    """Khởi tạo DB mẫu PostgreSQL 16 trực tiếp từ database/01_schema.sql (không dùng create_all)."""
    with psycopg.connect(_PG_MAINT_DSN, autocommit=True) as conn:
        conn.execute(f"DROP DATABASE IF EXISTS {_PG_TARGET_DB} WITH (FORCE)")
        conn.execute(f"DROP DATABASE IF EXISTS {_PG_TPL_DB} WITH (FORCE)")
        conn.execute(f"CREATE DATABASE {_PG_TPL_DB}")

    schema_sql = _SCHEMA_SQL_PATH.read_text(encoding="utf-8")
    pg_users = [
        (1, "admin_test", _ADMIN_HASH, "Quản Trị Viên Test", "admin@bluemoon.local", "ADMIN"),
        (2, "accountant_test", _ACC_HASH, "Kế Toán Test", "accountant@bluemoon.local", "ACCOUNTANT"),
        (3, "resident_101", _RES_HASH, "Cư Dân Hộ 101", "resident101@bluemoon.local", "RESIDENT"),
        (4, "resident_102", _RES_HASH, "Cư Dân Hộ 102", "resident102@bluemoon.local", "RESIDENT"),
        (5, "bqt_test", _BQT_HASH, "Ban Quản Trị Test", "bqt@bluemoon.local", "BQT"),
        (6, "treasurer_test", _TREAS_HASH, "Thủ Quỹ Test", "treasurer@bluemoon.local", "TREASURER"),
    ]
    with psycopg.connect(_PG_TPL_DSN, autocommit=True) as conn:
        conn.execute(schema_sql)
        with conn.cursor() as cur:
            for uid, uname, phash, fname, mail, rcode in pg_users:
                cur.execute(
                    """
                    INSERT INTO users (id, username, password_hash, full_name, email, role_id, is_active, must_change_password)
                    OVERRIDING SYSTEM VALUE
                    VALUES (%s, %s, %s, %s, %s, (SELECT id FROM roles WHERE code = %s), TRUE, FALSE)
                    """,
                    (uid, uname, phash, fname, mail, rcode),
                )
            cur.execute("SELECT setval(pg_get_serial_sequence('users', 'id'), 6, TRUE)")


def _clone_postgres_run_db() -> None:
    """Nhân bản DB kiểm thử sạch từ template 01_schema.sql giữa các test (tránh trigger chặn xóa/truncate)."""
    test_engine.dispose()
    with psycopg.connect(_PG_MAINT_DSN, autocommit=True) as conn:
        conn.execute(f"DROP DATABASE IF EXISTS {_PG_TARGET_DB} WITH (FORCE)")
        conn.execute(f"CREATE DATABASE {_PG_TARGET_DB} TEMPLATE {_PG_TPL_DB}")


def _reset_database_state(db) -> None:
    """Cô lập dữ liệu tuyệt đối giữa các test case trên cả SQLite và PostgreSQL 16."""
    db.rollback()
    with security._REVOKED_LOCK:
        security._REVOKED_TOKENS.clear()

    if IS_POSTGRES_TEST:
        db.close()
        _clone_postgres_run_db()
        return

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
    """Khởi tạo CSDL kiểm thử (01_schema.sql khi chạy PostgreSQL 16, hoặc in-memory khi chạy SQLite)."""
    orig_db_session_local = _app_database.SessionLocal
    orig_bk_session_local = _backup_service.SessionLocal
    _app_database.SessionLocal = TestingSessionLocal
    _backup_service.SessionLocal = TestingSessionLocal

    if IS_POSTGRES_TEST:
        _init_postgres_template()
        _clone_postgres_run_db()
        try:
            yield
        finally:
            _app_database.SessionLocal = orig_db_session_local
            _backup_service.SessionLocal = orig_bk_session_local
            test_engine.dispose()
            with psycopg.connect(_PG_MAINT_DSN, autocommit=True) as conn:
                conn.execute(f"DROP DATABASE IF EXISTS {_PG_TARGET_DB} WITH (FORCE)")
                conn.execute(f"DROP DATABASE IF EXISTS {_PG_TPL_DB} WITH (FORCE)")
        return

    Base.metadata.create_all(bind=test_engine)
    db = TestingSessionLocal()
    try:
        _seed_baseline_data(db)
    finally:
        db.close()

    try:
        yield
    finally:
        _app_database.SessionLocal = orig_db_session_local
        _backup_service.SessionLocal = orig_bk_session_local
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


def _headers_for_user(db_session, username: str, fallback_role: str, household_id: int | None = None) -> dict[str, str]:
    user = db_session.scalar(select(User).where(User.username == username))
    uid = str(user.id) if user else "0"
    role_code = user.role.code if (user and user.role) else fallback_role
    hh_id = user.household_id if user is not None else household_id
    payload = {
        "sub": uid,
        "username": username,
        "role": role_code,
        "must_change_password": False,
    }
    if hh_id is not None:
        payload["household_id"] = hh_id
    return {"Authorization": f"Bearer {create_access_token(payload)}"}


@pytest.fixture
def auth_headers_admin(db_session):
    """Generate auth headers for admin_test."""
    return _headers_for_user(db_session, "admin_test", "ADMIN")


@pytest.fixture
def auth_headers_accountant(db_session):
    """Generate auth headers for accountant_test."""
    return _headers_for_user(db_session, "accountant_test", "ACCOUNTANT")


@pytest.fixture
def auth_headers_bqt(db_session):
    """Generate auth headers for bqt_test."""
    return _headers_for_user(db_session, "bqt_test", "BQT")


@pytest.fixture
def auth_headers_treasurer(db_session):
    """Generate auth headers for treasurer_test."""
    return _headers_for_user(db_session, "treasurer_test", "TREASURER")


@pytest.fixture
def auth_headers_resident_101(db_session):
    """Generate auth headers for resident of household 101."""
    return _headers_for_user(db_session, "resident_101", "RESIDENT", household_id=101)


@pytest.fixture
def auth_headers_resident_102(db_session):
    """Generate auth headers for resident of household 102."""
    return _headers_for_user(db_session, "resident_102", "RESIDENT", household_id=102)
