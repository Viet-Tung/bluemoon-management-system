"""
Tier 4 — True Black-Box End-to-End System Tests (Docker PostgreSQL 16 + Live Uvicorn HTTP + Parallel Concurrency).

Author Role: [QA Agent, Backend Developer, Team]
Scope:
- Khởi tạo CSDL PostgreSQL 16 độc lập trực tiếp từ `database/01_schema.sql` (KHÔNG dùng ORM `create_all`).
- Khởi chạy máy chủ `uvicorn` thật qua TCP socket (KHÔNG override `get_db`, KHÔNG lock giả lập).
- Kiểm thử bằng `httpx.Client` thuần qua mạng, xác minh Trigger/Constraint PostgreSQL,
  tranh chấp đồng thời qua `ThreadPoolExecutor`, khóa tài khoản, và Backup/Restore PA B.
"""

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, timedelta
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import uuid

import httpx
import psycopg
import pytest

from app.core.security import get_password_hash


pytestmark = pytest.mark.system

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
_BACKEND_DIR = _REPO_ROOT / "backend"
_SCHEMA_SQL_PATH = _REPO_ROOT / "database" / "01_schema.sql"


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _read_root_dotenv() -> dict[str, str]:
    """Đọc biến POSTGRES_* từ .env ở thư mục gốc nếu tồn tại."""
    env_path = _REPO_ROOT / ".env"
    values: dict[str, str] = {}
    if not env_path.exists():
        return values
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        values[k.strip()] = v.strip().strip('"').strip("'")
    return values


def _write_pg_tool_wrappers(
    bin_dir: Path,
    container_name: str,
    host_backup_dir: Path,
    *,
    has_backups_mount: bool = False,
) -> dict[str, str]:
    """Tạo wrapper đa nền tảng chuyển tiếp lệnh pg_dump/pg_restore/createdb/psql vào container Docker."""
    bridge_py = bin_dir / "pg_docker_bridge.py"
    bridge_py.write_text(
        '''import os
from pathlib import Path
import subprocess
import sys
import uuid

tool = sys.argv[1]
args = sys.argv[2:]
container = os.environ["SYS_PG_CONTAINER"]
host_root = Path(os.environ["SYS_PG_BACKUP_DIR"]).resolve()
host_bdir = os.path.normcase(str(host_root))
has_mount = os.environ.get("SYS_PG_HAS_MOUNT", "0") == "1"

translated = []
copy_out = None
container_tmp_files = []
tag = uuid.uuid4().hex[:8]

def _is_under_backup_dir(path_str: str) -> bool:
    norm = os.path.normcase(path_str)
    return norm.startswith(host_bdir)

i = 0
while i < len(args):
    a = args[i]
    if a in ("-h", "-p") and i + 1 < len(args):
        i += 2
        continue
    if a.startswith("--dbname="):
        translated.append(a)
        i += 1
        continue
    if _is_under_backup_dir(a):
        host_p = Path(a).resolve()
        rel = host_p.relative_to(host_root)
        if has_mount:
            translated.append("/backups/" + rel.as_posix())
        else:
            c_path = f"/tmp/sys_pg_{tag}_{rel.name}"
            container_tmp_files.append(c_path)
            if tool == "pg_dump":
                copy_out = (c_path, host_p)
            elif host_p.exists():
                cp_in = subprocess.run(["docker", "cp", str(host_p), f"{container}:{c_path}"], capture_output=True, text=True)
                if cp_in.returncode != 0:
                    sys.stderr.write(cp_in.stderr)
                    sys.exit(cp_in.returncode)
            translated.append(c_path)
    else:
        translated.append(a)
    i += 1

cmd = ["docker", "exec", "-i"]
if os.environ.get("PGPASSWORD"):
    cmd.extend(["-e", f"PGPASSWORD={os.environ['PGPASSWORD']}"])
cmd.extend([container, tool, "-h", "127.0.0.1", "-p", "5432", *translated])

try:
    proc = subprocess.run(cmd)
    if proc.returncode == 0 and copy_out is not None:
        c_src, h_dst = copy_out
        h_dst.parent.mkdir(parents=True, exist_ok=True)
        cp_out = subprocess.run(["docker", "cp", f"{container}:{c_src}", str(h_dst)], capture_output=True, text=True)
        if cp_out.returncode != 0:
            sys.stderr.write(cp_out.stderr)
            sys.exit(cp_out.returncode)
    sys.exit(proc.returncode)
finally:
    if container_tmp_files:
        subprocess.run(["docker", "exec", container, "rm", "-f", *container_tmp_files], capture_output=True)
''',
        encoding="utf-8",
    )

    paths: dict[str, str] = {}
    for tool in ("pg_dump", "pg_restore", "createdb", "psql"):
        if sys.platform == "win32":
            wrapper = bin_dir / f"{tool}.cmd"
            wrapper.write_text(
                f'@echo off\r\n"{sys.executable}" "{bridge_py}" {tool} %*\r\n',
                encoding="utf-8",
            )
        else:
            wrapper = bin_dir / tool
            wrapper.write_text(
                f'#!/bin/sh\nexec "{sys.executable}" "{bridge_py}" {tool} "$@"\n',
                encoding="utf-8",
            )
            wrapper.chmod(0o755)
        paths[tool] = str(wrapper)
    return paths


@pytest.fixture(scope="module")
def live_system_env():
    """Sử dụng container compose `bluemoon-postgres` nếu đang chạy (hoặc tạo container PG16 tạm) + Uvicorn thật."""
    docker_chk = subprocess.run(["docker", "info"], capture_output=True, text=True)
    if docker_chk.returncode != 0:
        pytest.fail(f"Docker daemon is not available for Tier 4 system tests: {docker_chk.stderr}")

    uid = uuid.uuid4().hex[:8]
    http_port = _find_free_port()

    tmp_root = Path(tempfile.mkdtemp(prefix=f"bluemoon_sys_{uid}_"))
    backups_dir = tmp_root / "backups"
    uploads_dir = tmp_root / "uploads"
    bin_dir = tmp_root / "bin"
    backups_dir.mkdir(parents=True, exist_ok=True)
    uploads_dir.mkdir(parents=True, exist_ok=True)
    bin_dir.mkdir(parents=True, exist_ok=True)

    compose_probe = subprocess.run(
        ["docker", "inspect", "-f", "{{.State.Running}}", "bluemoon-postgres"],
        capture_output=True,
        text=True,
    )
    use_compose_pg = compose_probe.returncode == 0 and compose_probe.stdout.strip().lower() == "true"

    pre_existing_restored: set[str] = set()
    if use_compose_pg:
        dotenv_vars = _read_root_dotenv()
        container_name = "bluemoon-postgres"
        pg_port = 5432
        pg_user = dotenv_vars.get("POSTGRES_USER") or os.getenv("POSTGRES_USER", "bluemoon")
        pg_pass = dotenv_vars.get("POSTGRES_PASSWORD") or os.getenv("POSTGRES_PASSWORD", "bluemoon123")
        pg_db = f"bluemoon_sys_{uid}"
        admin_dsn = f"postgresql://{pg_user}:{pg_pass}@127.0.0.1:{pg_port}/postgres"
        with psycopg.connect(admin_dsn, autocommit=True) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT datname FROM pg_database WHERE datname LIKE 'bluemoon_restored_%'")
                pre_existing_restored = {row[0] for row in cur.fetchall()}
                cur.execute(f'CREATE DATABASE "{pg_db}" TEMPLATE template0')
    else:
        container_name = f"bluemoon-sys-pg-{uid}"
        pg_port = _find_free_port()
        pg_user = "bluemoon_sys"
        pg_pass = "SysTestPass123!"
        pg_db = "bluemoon_sys_db"
        run_pg = subprocess.run(
            [
                "docker", "run", "-d", "--rm",
                "--name", container_name,
                "-e", f"POSTGRES_USER={pg_user}",
                "-e", f"POSTGRES_PASSWORD={pg_pass}",
                "-e", f"POSTGRES_DB={pg_db}",
                "-p", f"127.0.0.1:{pg_port}:5432",
                "-v", f"{backups_dir.resolve()}:/backups",
                "postgres:16",
                "-c", "max_connections=120",
            ],
            capture_output=True,
            text=True,
        )
        if run_pg.returncode != 0:
            shutil.rmtree(tmp_root, ignore_errors=True)
            pytest.fail(f"Failed to start postgres:16 container: {run_pg.stderr}")

    uvicorn_proc = None
    try:
        # Chờ PostgreSQL sẵn sàng
        deadline = time.time() + 45.0
        ready = False
        while time.time() < deadline:
            probe = subprocess.run(
                ["docker", "exec", container_name, "pg_isready", "-U", pg_user, "-d", pg_db, "-h", "127.0.0.1"],
                capture_output=True,
                text=True,
            )
            if probe.returncode == 0:
                ready = True
                break
            time.sleep(0.5)
        if not ready:
            raise RuntimeError("Timed out waiting for PostgreSQL 16 container readiness.")

        # Nạp DDL chuẩn 100% từ database/01_schema.sql (KHÔNG dùng SQLAlchemy create_all)
        schema_sql = _SCHEMA_SQL_PATH.read_text(encoding="utf-8")
        apply_schema = subprocess.run(
            ["docker", "exec", "-i", container_name, "psql", "-U", pg_user, "-d", pg_db, "-v", "ON_ERROR_STOP=1"],
            input=schema_sql,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        if apply_schema.returncode != 0:
            raise RuntimeError(f"01_schema.sql failed:\n{apply_schema.stderr}\n{apply_schema.stdout}")

        # Seed tối thiểu 4 tài khoản nghiệp vụ bằng SQL thuần qua psycopg
        psycopg_dsn = f"postgresql://{pg_user}:{pg_pass}@127.0.0.1:{pg_port}/{pg_db}"
        sa_dsn = f"postgresql+psycopg://{pg_user}:{pg_pass}@127.0.0.1:{pg_port}/{pg_db}"
        staff_rows = [
            ("admin_sys", get_password_hash("AdminSys123!"), "Admin System", "admin.sys@bluemoon.local", "ADMIN"),
            ("bqt_sys", get_password_hash("BqtSys123!"), "BQT System", "bqt.sys@bluemoon.local", "BQT"),
            ("acc_sys", get_password_hash("AccSys123!"), "Accountant System", "acc.sys@bluemoon.local", "ACCOUNTANT"),
            ("trs_sys", get_password_hash("TrsSys123!"), "Treasurer System", "trs.sys@bluemoon.local", "TREASURER"),
        ]
        with psycopg.connect(psycopg_dsn, autocommit=True) as conn:
            with conn.cursor() as cur:
                for uname, phash, fname, mail, rcode in staff_rows:
                    cur.execute(
                        """
                        INSERT INTO users (username, password_hash, full_name, email, role_id, is_active, must_change_password)
                        VALUES (%s, %s, %s, %s, (SELECT id FROM roles WHERE code = %s), TRUE, FALSE)
                        """,
                        (uname, phash, fname, mail, rcode),
                    )

        tool_paths = _write_pg_tool_wrappers(
            bin_dir,
            container_name,
            backups_dir,
            has_backups_mount=(not use_compose_pg),
        )
        env = os.environ.copy()
        env.update({
            "DATABASE_URL": sa_dsn,
            "BACKUP_DIR": str(backups_dir),
            "UPLOAD_DIR": str(uploads_dir),
            "PG_DUMP_PATH": tool_paths["pg_dump"],
            "PG_RESTORE_PATH": tool_paths["pg_restore"],
            "CREATEDB_PATH": tool_paths["createdb"],
            "PSQL_PATH": tool_paths["psql"],
            "SYS_PG_CONTAINER": container_name,
            "SYS_PG_BACKUP_DIR": str(backups_dir.resolve()),
            "SYS_PG_HAS_MOUNT": "0" if use_compose_pg else "1",
            "APP_ENV": "system_test",
            "DEBUG": "False",
            "PYTHONUNBUFFERED": "1",
        })

        uv_log = tmp_root / "uvicorn.log"
        uv_log_fp = uv_log.open("w", encoding="utf-8")
        uvicorn_proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(http_port)],
            cwd=str(_BACKEND_DIR),
            env=env,
            stdout=uv_log_fp,
            stderr=subprocess.STDOUT,
        )

        base_url = f"http://127.0.0.1:{http_port}"
        http_deadline = time.time() + 30.0
        while time.time() < http_deadline:
            if uvicorn_proc.poll() is not None:
                uv_log_fp.close()
                raise RuntimeError(f"Uvicorn exited early:\n{uv_log.read_text(encoding='utf-8')}")
            try:
                r = httpx.get(f"{base_url}/openapi.json", timeout=2.0)
                if r.status_code == 200:
                    break
            except Exception:
                pass
            time.sleep(0.3)
        else:
            uv_log_fp.close()
            raise RuntimeError(f"Timed out waiting for Uvicorn:\n{uv_log.read_text(encoding='utf-8')}")

        yield {
            "base_url": base_url,
            "psycopg_dsn": psycopg_dsn,
            "pg_user": pg_user,
            "pg_pass": pg_pass,
            "pg_port": pg_port,
            "container_name": container_name,
            "backups_dir": backups_dir,
            "uvicorn_log": uv_log,
        }
        uv_log_fp.close()
    finally:
        if uvicorn_proc is not None and uvicorn_proc.poll() is None:
            uvicorn_proc.terminate()
            try:
                uvicorn_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                uvicorn_proc.kill()
        if use_compose_pg:
            admin_dsn = f"postgresql://{pg_user}:{pg_pass}@127.0.0.1:{pg_port}/postgres"
            try:
                with psycopg.connect(admin_dsn, autocommit=True) as conn:
                    with conn.cursor() as cur:
                        cur.execute("SELECT datname FROM pg_database WHERE datname LIKE 'bluemoon_restored_%'")
                        new_restored = [row[0] for row in cur.fetchall() if row[0] not in pre_existing_restored]
                        for target_db in [pg_db, *new_restored]:
                            cur.execute(
                                "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = %s AND pid <> pg_backend_pid()",
                                (target_db,),
                            )
                            cur.execute(f'DROP DATABASE IF EXISTS "{target_db}"')
            except Exception:
                pass
        else:
            subprocess.run(["docker", "rm", "-f", container_name], capture_output=True, text=True)
        shutil.rmtree(tmp_root, ignore_errors=True)


def _http_login(http: httpx.Client, username: str, password: str) -> dict[str, str]:
    r = http.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, f"Login failed for {username}: {r.status_code} {r.text}"
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _create_apt_hh_via_api(http: httpx.Client, bqt_hdr: dict, apt_code: str, hh_code: str, cccd: str, area_m2: float = 80.0) -> dict:
    r_apt = http.post(
        "/api/v1/apartments",
        json={"code": apt_code, "address": f"Tòa PG - {apt_code}", "floor": 1, "area_m2": area_m2},
        headers=bqt_hdr,
    )
    assert r_apt.status_code == 201, r_apt.text
    r_hh = http.post(
        "/api/v1/households",
        json={
            "household_code": hh_code,
            "apartment_id": r_apt.json()["id"],
            "occupancy_start_date": "2026-01-01",
            "contact_phone": "0909888777",
            "head": {
                "full_name": f"Chủ hộ {hh_code}",
                "date_of_birth": "1988-03-10",
                "gender": "NAM",
                "cccd": cccd,
                "permanent_address": f"Bluemoon {apt_code}",
                "phone": "0909888777",
                "relationship_to_head": "CHỦ HỘ",
                "is_head": True,
            },
        },
        headers=bqt_hdr,
    )
    assert r_hh.status_code == 201, r_hh.text
    return r_hh.json()


class TestSystemPostgresAndUvicorn:
    """Kiểm thử hệ thống black-box hoàn chỉnh trên Docker PostgreSQL 16 + Uvicorn TCP."""

    def test_sys_01_pg16_triggers_constraints_generated_cols_and_audit_immutability(self, live_system_env):
        """
        SYS-01: Kiểm chứng PostgreSQL 16 (01_schema.sql) phối hợp qua HTTP thật:
                - Partial unique index (CCCD hoạt động, biển số xe sau khi hủy đăng ký)
                - GENERATED ALWAYS AS (consumption) & JSONB tier_breakdown bậc thang
                - Channel triggers (tách luồng thu hộ vs phí bắt buộc)
                - PG triggers snapshot utility_bills, apply_utility_allocation, cancel_utility_payment
                - Trigger trg_audit_logs_immutable chặn DELETE/UPDATE AuditLog ở tầng CSDL.
        """
        with httpx.Client(base_url=live_system_env["base_url"], timeout=15.0) as http:
            bqt_hdr = _http_login(http, "bqt_sys", "BqtSys123!")
            acc_hdr = _http_login(http, "acc_sys", "AccSys123!")
            trs_hdr = _http_login(http, "trs_sys", "TrsSys123!")

            hh = _create_apt_hh_via_api(http, bqt_hdr, "SYS-101", "HO-SYS-01", "001088009001", area_m2=85.5)

            # 1. Partial unique index ux_residents_cccd chặn trùng CCCD hoạt động -> 409
            r_dup_cccd = http.post(
                f"/api/v1/households/{hh['id']}/residents",
                json={
                    "full_name": "Trùng CCCD PG",
                    "date_of_birth": "1990-01-01",
                    "gender": "NU",
                    "cccd": "001088009001",
                    "permanent_address": "Hà Nội",
                    "relationship_to_head": "VỢ",
                    "is_head": False,
                },
                headers=bqt_hdr,
            )
            assert r_dup_cccd.status_code == 409 and r_dup_cccd.json()["code"] == "DUPLICATE_CCCD"

            # 2. Partial unique index ux_vehicles_plate_active: trùng khi ACTIVE -> 409; hủy xong đăng ký lại -> 201
            rv1 = http.post(
                "/api/v1/vehicles",
                json={"household_id": hh["id"], "vehicle_type": "MOTORBIKE", "plate_number": "29B1-555.01"},
                headers=bqt_hdr,
            )
            assert rv1.status_code == 201
            assert http.post(
                "/api/v1/vehicles",
                json={"household_id": hh["id"], "vehicle_type": "MOTORBIKE", "plate_number": "29B1-555.01"},
                headers=bqt_hdr,
            ).status_code == 409
            assert http.post(f"/api/v1/vehicles/{rv1.json()['id']}/unregister", headers=bqt_hdr).status_code == 200
            assert http.post(
                "/api/v1/vehicles",
                json={"household_id": hh["id"], "vehicle_type": "MOTORBIKE", "plate_number": "29B1-555.01"},
                headers=bqt_hdr,
            ).status_code == 201

            # 3. GENERATED ALWAYS consumption + JSONB tier_breakdown + utility PG triggers (alloc & cancel)
            p_water = http.post("/api/v1/service-providers", json={"name": "BIWASE SYS", "service_type": "WATER"}, headers=acc_hdr).json()
            ft_water = http.post(
                "/api/v1/fee-types",
                json={"code": "NUOC_SYS", "name": "Nước PG", "fee_group": "UTILITY", "calc_method": "METERED", "unit_label": "m3", "is_mandatory": True, "is_pass_through": True, "provider_id": p_water["id"], "cycle": "MONTHLY"},
                headers=acc_hdr,
            ).json()
            assert http.post(
                f"/api/v1/fee-types/{ft_water['id']}/rates",
                json={
                    "effective_from": "2026-01-01",
                    "tier_rates": [
                        {"tier_order": 1, "from_qty": 0, "to_qty": 10, "unit_price": 8000},
                        {"tier_order": 2, "from_qty": 10, "to_qty": None, "unit_price": 12000},
                    ],
                },
                headers=acc_hdr,
            ).status_code == 201

            r_read = http.post(
                "/api/v1/utility-readings",
                json={"household_id": hh["id"], "fee_type_id": ft_water["id"], "billing_month": "2026-05-01", "previous_index": 10, "current_index": 25},
                headers=acc_hdr,
            )
            assert r_read.status_code == 201
            rd = r_read.json()
            assert rd["consumption"] == 15.0 and rd["amount"] == 140000 and len(rd["tier_breakdown"]) == 2

            # Trigger snapshot_utility_bill() trên PostgreSQL tự chụp consumption & tier_breakdown
            assert http.post("/api/v1/utility-bills/generate", json={"billing_month": "2026-05-01", "due_date": "2026-05-25"}, headers=acc_hdr).status_code == 200
            ub = http.get(f"/api/v1/utility-bills?household_id={hh['id']}", headers=acc_hdr).json()["items"][0]
            assert ub["consumption"] == 15.0 and len(ub["tier_breakdown"]) == 2 and ub["status"] == "UNPAID"

            # Thu hộ -> trigger apply_utility_allocation() cộng đúng 140k (không cộng đúp) & Hủy -> trigger cancel_utility_payment() trừ đúng về 0
            r_up = http.post(
                "/api/v1/utility-payments",
                json={"household_id": hh["id"], "provider_id": p_water["id"], "amount": 140000, "method": "CASH", "allocations": [{"utility_bill_id": ub["id"], "amount": 140000}]},
                headers={**trs_hdr, "Idempotency-Key": "sys01-up-1"},
            )
            assert r_up.status_code == 201 and r_up.json()["receipt_no"].startswith("TH"), (
                f"status={r_up.status_code} body={r_up.text}\nuvicorn={live_system_env['uvicorn_log'].read_text(encoding='utf-8')[-3000:]}"
            )
            ub_paid = http.get(f"/api/v1/utility-bills/{ub['id']}", headers=acc_hdr).json()
            assert ub_paid["paid_amount"] == 140000 and ub_paid["status"] == "PAID"

            assert http.post(
                f"/api/v1/utility-payments/{r_up.json()['id']}/cancel",
                json={"cancel_reason": "Kiểm thử trigger PG hoàn tác"},
                headers=acc_hdr,
            ).status_code == 200
            ub_rev = http.get(f"/api/v1/utility-bills/{ub['id']}", headers=acc_hdr).json()
            assert ub_rev["paid_amount"] == 0 and ub_rev["status"] == "UNPAID"

        # 4. Trigger trg_audit_logs_immutable: Cấm UPDATE & DELETE trực tiếp trong PostgreSQL
        with psycopg.connect(live_system_env["psycopg_dsn"]) as conn:
            with conn.cursor() as cur:
                with pytest.raises(psycopg.errors.RaiseException):
                    cur.execute("DELETE FROM audit_logs WHERE id = (SELECT max(id) FROM audit_logs)")
                conn.rollback()
                with pytest.raises(psycopg.errors.RaiseException):
                    cur.execute("UPDATE audit_logs SET reason = 'tamper' WHERE id = (SELECT max(id) FROM audit_logs)")
                conn.rollback()

    def test_sys_02_real_parallel_concurrency_idempotency_payments_and_transfer(self, live_system_env):
        """
        SYS-02: Đua luồng song song thật qua `ThreadPoolExecutor` + Uvicorn + PostgreSQL row locks:
                - 5 request thanh toán đồng thời cùng Idempotency-Key -> đúng 1 biên lai BL duy nhất
                - 4 thủ quỹ thu đồng thời cùng 1 hóa đơn tiện ích với key khác nhau -> 1 thắng (201), 3 bị chặn (409/400), paid_amount == amount
                - 3 request transfer đồng thời cùng lúc -> 1 thắng (200), 2 thất bại sạch sẽ (409 HOUSEHOLD_INACTIVE), zero 500.
        """
        base_url = live_system_env["base_url"]
        with httpx.Client(base_url=base_url, timeout=15.0) as http:
            bqt_hdr = _http_login(http, "bqt_sys", "BqtSys123!")
            acc_hdr = _http_login(http, "acc_sys", "AccSys123!")
            trs_hdr = _http_login(http, "trs_sys", "TrsSys123!")

            hh_pay = _create_apt_hh_via_api(http, bqt_hdr, "SYS-201", "HO-SYS-201", "001088009201", area_m2=100.0)
            hh_tx = _create_apt_hh_via_api(http, bqt_hdr, "SYS-202", "HO-SYS-202", "001088009202", area_m2=75.0)

            ft_mgt = http.post(
                "/api/v1/fee-types",
                json={"code": "PQL_SYS2", "name": "Phí QL Race", "fee_group": "MANAGEMENT", "calc_method": "PER_HOUSEHOLD", "unit_label": "hộ", "is_mandatory": True, "cycle": "MONTHLY"},
                headers=acc_hdr,
            ).json()
            assert http.post(f"/api/v1/fee-types/{ft_mgt['id']}/rates", json={"unit_price": 500000, "effective_from": "2026-01-01"}, headers=acc_hdr).status_code == 201

            bp = http.post(
                "/api/v1/billing-periods",
                json={"period_month": "2026-06-01", "name": "Kỳ 06/2026 Race", "cycle": "MONTHLY", "due_date": "2026-06-25"},
                headers=acc_hdr,
            ).json()
            assert http.post(f"/api/v1/billing-periods/{bp['id']}/generate", headers=acc_hdr).status_code == 200

            p_elec = http.post("/api/v1/service-providers", json={"name": "EVN SYS2", "service_type": "ELECTRIC"}, headers=acc_hdr).json()
            ft_elec = http.post(
                "/api/v1/fee-types",
                json={"code": "DIEN_SYS2", "name": "Điện Race", "fee_group": "UTILITY", "calc_method": "METERED", "unit_label": "kWh", "is_mandatory": True, "is_pass_through": True, "provider_id": p_elec["id"], "cycle": "MONTHLY"},
                headers=acc_hdr,
            ).json()
            assert http.post(f"/api/v1/fee-types/{ft_elec['id']}/rates", json={"unit_price": 3000, "effective_from": "2026-01-01"}, headers=acc_hdr).status_code == 201
            assert http.post(
                "/api/v1/utility-readings",
                json={"household_id": hh_pay["id"], "fee_type_id": ft_elec["id"], "billing_month": "2026-06-01", "previous_index": 0, "current_index": 100},
                headers=acc_hdr,
            ).status_code == 201
            assert http.post("/api/v1/utility-bills/generate", json={"billing_month": "2026-06-01"}, headers=acc_hdr).status_code == 200
            ub = http.get(f"/api/v1/utility-bills?household_id={hh_pay['id']}", headers=acc_hdr).json()["items"][0]

            # Tất toán hh_tx trước để mở khóa race transfer
            assert http.post(
                "/api/v1/payments",
                json={"household_id": hh_tx["id"], "amount": 500000, "method": "CASH"},
                headers={**trs_hdr, "Idempotency-Key": "sys02-settle-tx"},
            ).status_code == 201

            # Race 1: 5 request cùng Idempotency-Key thu 500k cho hh_pay
            def _race_idem_payment():
                with httpx.Client(base_url=base_url, timeout=15.0) as c:
                    return c.post(
                        "/api/v1/payments",
                        json={"household_id": hh_pay["id"], "amount": 500000, "method": "CASH"},
                        headers={**trs_hdr, "Idempotency-Key": "sys02-double-click-key"},
                    )

            with ThreadPoolExecutor(max_workers=5) as ex:
                idem_resps = [f.result() for f in [ex.submit(_race_idem_payment) for _ in range(5)]]

            assert all(r.status_code in (200, 201) for r in idem_resps), [(r.status_code, r.text) for r in idem_resps]
            receipt_nos = {r.json()["receipt_no"] for r in idem_resps}
            assert len(receipt_nos) == 1
            assert http.get(f"/api/v1/households/{hh_pay['id']}/credit", headers=trs_hdr).json()["credit_balance"] == 0

            # Race 2: 4 thủ quỹ dùng 4 Idempotency-Key KHÁC NHAU cùng thu hóa đơn điện 300k đồng thời
            def _race_utility_bill(idx: int):
                with httpx.Client(base_url=base_url, timeout=15.0) as c:
                    return c.post(
                        "/api/v1/utility-payments",
                        json={
                            "household_id": hh_pay["id"],
                            "provider_id": p_elec["id"],
                            "amount": 300000,
                            "method": "CASH",
                            "allocations": [{"utility_bill_id": ub["id"], "amount": 300000}],
                        },
                        headers={**trs_hdr, "Idempotency-Key": f"sys02-util-race-{idx}"},
                    )

            with ThreadPoolExecutor(max_workers=4) as ex:
                util_resps = [f.result() for f in [ex.submit(_race_utility_bill, idx) for idx in range(4)]]

            winners = [r for r in util_resps if r.status_code == 201]
            losers = [r for r in util_resps if r.status_code != 201]
            assert len(winners) == 1, f"Expected 1 winner, got {[r.status_code for r in util_resps]}"
            assert all(r.status_code in (400, 409) for r in losers), [(r.status_code, r.text) for r in losers]
            ub_final = http.get(f"/api/v1/utility-bills/{ub['id']}", headers=acc_hdr).json()
            assert ub_final["paid_amount"] == 300000 and ub_final["status"] == "PAID"

            # Race 3: 3 request chuyển nhượng đồng thời trên cùng 1 căn hộ đã tất toán sạch nợ
            def _race_transfer(idx: int):
                with httpx.Client(base_url=base_url, timeout=15.0) as c:
                    return c.post(
                        f"/api/v1/households/{hh_tx['id']}/transfer",
                        json={
                            "effective_date": "2026-07-01",
                            "reason": f"Chuyển nhượng đồng thời #{idx}",
                            "new_household": {
                                "household_code": f"HO-SYS-TXNEW-{idx}",
                                "contact_phone": f"090800000{idx}",
                                "head": {
                                    "full_name": f"Chủ Mới {idx}",
                                    "date_of_birth": "1991-02-02",
                                    "gender": "NAM",
                                    "cccd": f"00109100990{idx}",
                                    "permanent_address": "Bluemoon SYS-202",
                                    "phone": f"090800000{idx}",
                                    "relationship_to_head": "CHỦ HỘ",
                                    "is_head": True,
                                },
                            },
                        },
                        headers=bqt_hdr,
                    )

            with ThreadPoolExecutor(max_workers=3) as ex:
                tx_resps = [f.result() for f in [ex.submit(_race_transfer, i) for i in range(3)]]

            tx_winners = [r for r in tx_resps if r.status_code == 200]
            tx_losers = [r for r in tx_resps if r.status_code != 200]
            assert len(tx_winners) == 1, [(r.status_code, r.text) for r in tx_resps]
            assert all(r.status_code == 409 for r in tx_losers), [(r.status_code, r.text) for r in tx_losers]

    def test_sys_03_account_lockout_and_admin_unlock_over_live_uvicorn(self, live_system_env):
        """
        SYS-03: Kiểm chứng khóa tài khoản khi sai mật khẩu 5 lần (`423 ACCOUNT_LOCKED`)
                và mở khóa bởi Quản trị viên kỹ thuật trên HTTP server thực.
        """
        with httpx.Client(base_url=live_system_env["base_url"], timeout=15.0) as http:
            adm_hdr = _http_login(http, "admin_sys", "AdminSys123!")
            r_roles = http.get("/api/v1/roles", headers=adm_hdr).json()
            bqt_role_id = next(r["id"] for r in r_roles if r["code"] == "BQT")

            r_create = http.post(
                "/api/v1/users",
                json={
                    "username": "lockout_user_sys",
                    "full_name": "Lockout Test",
                    "email": "lockout.sys@bluemoon.local",
                    "role_id": bqt_role_id,
                },
                headers=adm_hdr,
            )
            assert r_create.status_code == 201
            uid = r_create.json()["id"]
            temp_pw = r_create.json()["temporary_password"]

            # 4 lần đầu trả 401 INVALID_CREDENTIALS, lần thứ 5 khóa & trả 423 ACCOUNT_LOCKED
            codes = []
            for _ in range(6):
                r_bad = http.post("/api/v1/auth/login", json={"username": "lockout_user_sys", "password": "WrongPass!1"})
                codes.append(r_bad.status_code)
            assert 423 in codes

            # Mở khóa từ ADMIN -> đăng nhập lại thành công
            assert http.post(f"/api/v1/users/{uid}/unlock", headers=adm_hdr).status_code == 200
            r_ok = http.post("/api/v1/auth/login", json={"username": "lockout_user_sys", "password": temp_pw})
            assert r_ok.status_code == 200

    def test_sys_04_backup_and_restore_pa_b_with_counter_high_water_mark(self, live_system_env):
        """
        SYS-04: Kiểm chứng quy trình PA B Sao lưu & Phục hồi thực tế qua HTTP API:
                Tạo giao dịch -> POST /backups -> poll SUCCEEDED -> kiểm .dump & .sha256 ->
                Phát sinh giao dịch mới tăng counter sau khi backup ->
                POST /backups/{id}/restore -> poll SUCCEEDED ->
                Xác minh DB đích bluemoon_restored_* và document_counters đồng bộ high-water mark (AC-46.2).
        """
        with httpx.Client(base_url=live_system_env["base_url"], timeout=15.0) as http:
            adm_hdr = _http_login(http, "admin_sys", "AdminSys123!")
            bqt_hdr = _http_login(http, "bqt_sys", "BqtSys123!")
            acc_hdr = _http_login(http, "acc_sys", "AccSys123!")
            trs_hdr = _http_login(http, "trs_sys", "TrsSys123!")

            hh = _create_apt_hh_via_api(http, bqt_hdr, "SYS-401", "HO-SYS-401", "001088009401")
            ft = http.post(
                "/api/v1/fee-types",
                json={"code": "PQL_SYS4", "name": "Phí QL Backup", "fee_group": "MANAGEMENT", "calc_method": "PER_HOUSEHOLD", "unit_label": "hộ", "is_mandatory": True, "cycle": "MONTHLY"},
                headers=acc_hdr,
            ).json()
            assert http.post(f"/api/v1/fee-types/{ft['id']}/rates", json={"unit_price": 400000, "effective_from": "2026-01-01"}, headers=acc_hdr).status_code == 201
            bp = http.post(
                "/api/v1/billing-periods",
                json={"period_month": "2026-04-01", "name": "Kỳ 04/2026 Backup", "cycle": "MONTHLY", "due_date": "2026-04-25"},
                headers=acc_hdr,
            ).json()
            assert http.post(f"/api/v1/billing-periods/{bp['id']}/generate", headers=acc_hdr).status_code == 200

            assert http.post(
                "/api/v1/payments",
                json={"household_id": hh["id"], "amount": 200000, "method": "CASH"},
                headers={**trs_hdr, "Idempotency-Key": "sys04-pre-backup"},
            ).status_code == 201

            # 1. Kích hoạt sao lưu thật PA B qua BackgroundTasks -> pg_dump + pg_restore --list + sha256
            r_bk = http.post("/api/v1/system/backups", headers=adm_hdr)
            assert r_bk.status_code == 202
            bk_id = r_bk.json()["id"]

            bk_job = None
            for _ in range(40):
                bk_job = http.get(f"/api/v1/system/backups/{bk_id}", headers=adm_hdr).json()
                if bk_job["status"] in ("SUCCEEDED", "FAILED"):
                    break
                time.sleep(0.3)
            assert bk_job is not None and bk_job["status"] == "SUCCEEDED", bk_job
            assert bk_job["size_bytes"] > 0
            dump_path = Path(bk_job["storage_location"])
            assert dump_path.exists() and Path(f"{dump_path}.sha256").exists()

            # 2. Sau khi backup, tiếp tục phát sinh thanh toán mới làm tăng high-water mark RECEIPT
            assert http.post(
                "/api/v1/payments",
                json={"household_id": hh["id"], "amount": 200000, "method": "CASH"},
                headers={**trs_hdr, "Idempotency-Key": "sys04-post-backup"},
            ).status_code == 201

            with psycopg.connect(live_system_env["psycopg_dsn"]) as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT last_no FROM document_counters WHERE counter_code = 'RECEIPT'")
                    live_receipt_counter = cur.fetchone()[0]

            # 3. Kích hoạt phục hồi sang CSDL đích độc lập (AC-46.2 đồng bộ bộ đếm)
            r_rst = http.post(f"/api/v1/system/backups/{bk_id}/restore", headers=adm_hdr)
            assert r_rst.status_code == 202
            rst_id = r_rst.json()["id"]

            rst_job = None
            for _ in range(60):
                rst_job = http.get(f"/api/v1/system/backups/{rst_id}", headers=adm_hdr).json()
                if rst_job["status"] in ("SUCCEEDED", "FAILED"):
                    break
                time.sleep(0.5)
            assert rst_job is not None and rst_job["status"] == "SUCCEEDED", rst_job

            restored_db = rst_job["storage_location"]
            assert restored_db.startswith("bluemoon_restored_")
            restored_dsn = f"postgresql://{live_system_env['pg_user']}:{live_system_env['pg_pass']}@127.0.0.1:{live_system_env['pg_port']}/{restored_db}"
            with psycopg.connect(restored_dsn) as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT last_no FROM document_counters WHERE counter_code = 'RECEIPT'")
                    restored_counter = cur.fetchone()[0]
                    assert restored_counter >= live_receipt_counter
                    cur.execute("SELECT count(*) FROM audit_logs WHERE action = 'RESTORE_BACKUP'")
                    assert cur.fetchone()[0] >= 1
