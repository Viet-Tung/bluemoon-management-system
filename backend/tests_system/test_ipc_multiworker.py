"""Multi-worker Product IPC System Test Suite (4 Uvicorn workers + PostgreSQL 18).

Verifies real production-like multi-process concurrency, transactional isolation,
idempotency race safety, PA B Backup/Restore alongside live traffic, CORS/security
headers under DEBUG=False, and core NFR latency SLAs over real TCP sockets.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
from urllib.parse import quote_plus

import httpx
import psycopg
import pytest


REPO_ROOT = Path(__file__).resolve().parent.parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
SCHEMA_SQL = REPO_ROOT / "database" / "01_schema.sql"
SEED_SQL = BACKEND_DIR / "sql" / "seed_demo_data.sql"

IPC_DB_NAME = "bluemoon_ipc_test"
IPC_PORTS = [18081, 18082, 18083, 18084]
IPC_BASE_URLS = [f"http://127.0.0.1:{p}" for p in IPC_PORTS]
IPC_BASE_URL = IPC_BASE_URLS[0]


def _pg_creds() -> tuple[str, str, str, str]:
    user = os.getenv("POSTGRES_USER", "postgres")
    password = os.getenv("POSTGRES_PASSWORD", "xabialonso123")
    host = os.getenv("POSTGRES_HOST", "127.0.0.1")
    port = os.getenv("POSTGRES_PORT", "5432")
    return user, password, host, port


def _pg_dsn(dbname: str) -> str:
    user, password, host, port = _pg_creds()
    auth = f"{quote_plus(user)}:{quote_plus(password)}@" if password else f"{quote_plus(user)}@"
    return f"postgresql://{auth}{host}:{port}/{dbname}"


def _sa_url(dbname: str) -> str:
    user, password, host, port = _pg_creds()
    auth = f"{quote_plus(user)}:{quote_plus(password)}@" if password else f"{quote_plus(user)}@"
    return f"postgresql+psycopg://{auth}{host}:{port}/{dbname}"


def _drop_db_force(dbname: str) -> None:
    with psycopg.connect(_pg_dsn("postgres"), autocommit=True) as conn:
        conn.execute(f'DROP DATABASE IF EXISTS "{dbname}" WITH (FORCE)')


def _prepare_ipc_database() -> None:
    """Creates an isolated PostgreSQL 18 database loaded from 01_schema.sql + seed_demo_data.sql."""
    user, password, host, port = _pg_creds()
    _drop_db_force(IPC_DB_NAME)
    with psycopg.connect(_pg_dsn("postgres"), autocommit=True) as conn:
        conn.execute(f'CREATE DATABASE "{IPC_DB_NAME}"')

    env = os.environ.copy()
    if password:
        env["PGPASSWORD"] = password

    for sql_file in (SCHEMA_SQL, SEED_SQL):
        proc = subprocess.run(
            ["psql", "-h", host, "-p", port, "-U", user, "-d", IPC_DB_NAME, "-X", "-v", "ON_ERROR_STOP=1", "-f", str(sql_file)],
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"Failed loading {sql_file.name}: {proc.stderr or proc.stdout}")


def _login(base_url: str, username: str, password: str = "BlueMoon@2026") -> dict[str, str]:
    with httpx.Client(base_url=base_url, timeout=15.0) as c:
        r = c.post("/api/v1/auth/login", json={"username": username, "password": password})
        assert r.status_code == 200, f"Login failed for {username}: {r.status_code} {r.text}"
        return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.fixture(scope="module")
def multiworker_server(tmp_path_factory):
    """Spawns 4 independent Uvicorn OS worker processes (DEBUG=False) backed by isolated PG18 bluemoon_ipc_test."""
    _prepare_ipc_database()
    backup_dir = tmp_path_factory.mktemp("ipc_backups")
    log_dir = tmp_path_factory.mktemp("ipc_logs")

    env = os.environ.copy()
    env["DATABASE_URL"] = _sa_url(IPC_DB_NAME)
    env["DEBUG"] = "False"
    env["APP_ENV"] = "production"
    env["BACKUP_DIR"] = str(backup_dir)
    env["PYTHONPATH"] = str(BACKEND_DIR)

    procs: list[subprocess.Popen] = []
    log_files = []
    for port in IPC_PORTS:
        lp = log_dir / f"uvicorn_{port}.log"
        lf = lp.open("w+", encoding="utf-8")
        log_files.append((lp, lf))
        procs.append(
            subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    "app.main:app",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(port),
                    "--log-level",
                    "warning",
                ],
                cwd=str(BACKEND_DIR),
                env=env,
                stdout=lf,
                stderr=subprocess.STDOUT,
            )
        )

    deadline = time.time() + 30.0
    for idx, base_url in enumerate(IPC_BASE_URLS):
        healthy = False
        while time.time() < deadline:
            if procs[idx].poll() is not None:
                log_files[idx][1].flush()
                raise RuntimeError(
                    f"Uvicorn worker {IPC_PORTS[idx]} exited early: "
                    f"{log_files[idx][0].read_text(encoding='utf-8', errors='ignore')}"
                )
            try:
                r = httpx.get(f"{base_url}/api/v1/health", timeout=2.0)
                if r.status_code == 200 and r.json().get("status") == "ok":
                    healthy = True
                    break
            except httpx.HTTPError:
                pass
            time.sleep(0.2)
        if not healthy:
            for p in procs:
                p.terminate()
            raise RuntimeError(f"Worker {base_url} failed to become healthy within 30s.")

    restored_dbs: list[str] = []
    try:
        yield {
            "base_url": IPC_BASE_URL,
            "base_urls": IPC_BASE_URLS,
            "backup_dir": backup_dir,
            "restored_dbs": restored_dbs,
        }
    finally:
        for p in procs:
            p.terminate()
        for p in procs:
            try:
                p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait(timeout=5)
        for _, lf in log_files:
            lf.close()
        for rdb in restored_dbs:
            _drop_db_force(rdb)
        _drop_db_force(IPC_DB_NAME)


def test_ipc_01_concurrent_distinct_households_across_4_workers(multiworker_server):
    """Fires 10 concurrent payments across 4 OS workers on distinct households + bulk billing SLA <= 10s."""
    base_url = multiworker_server["base_url"]
    base_urls = multiworker_server["base_urls"]
    acc_headers = _login(base_url, "ketoan_01")
    tr_headers = _login(base_url, "thuquy_01")

    with httpx.Client(base_url=base_url, timeout=30.0) as c:
        r_bp = c.post(
            "/api/v1/billing-periods",
            headers=acc_headers,
            json={
                "period_month": "2027-01-01",
                "name": "Kỳ IPC 01/2027",
                "cycle": "MONTHLY",
                "due_date": "2027-01-20",
            },
        )
        assert r_bp.status_code == 201, r_bp.text
        bp_id = r_bp.json()["id"]

        t0 = time.perf_counter()
        r_gen = c.post(f"/api/v1/billing-periods/{bp_id}/generate", headers=acc_headers)
        gen_elapsed = time.perf_counter() - t0
        assert r_gen.status_code == 200, r_gen.text
        assert gen_elapsed <= 10.0, f"Bulk invoice generation exceeded 10s SLA: {gen_elapsed:.2f}s"

        r_invs = c.get(f"/api/v1/invoices?billing_period_id={bp_id}&page=1&page_size=20", headers=acc_headers)
        assert r_invs.status_code == 200
        invs = [inv for inv in r_invs.json()["items"] if inv["total_due"] >= 400000]
        assert len(invs) >= 11, f"Expected >= 11 invoices with total_due >= 400k, got {len(invs)}"

    distinct_targets = invs[:10]
    barrier_a = threading.Barrier(len(distinct_targets))

    def _pay_distinct(idx: int, inv: dict):
        barrier_a.wait(timeout=15)
        worker_url = base_urls[idx % len(base_urls)]
        with httpx.Client(base_url=worker_url, timeout=20.0) as c:
            return c.post(
                "/api/v1/payments",
                headers={**tr_headers, "Idempotency-Key": f"ipc01-distinct-{idx:02d}-{inv['household_id']}"},
                json={
                    "household_id": inv["household_id"],
                    "amount": 50000,
                    "method": "CASH",
                    "note": f"Thu đồng thời đa worker #{idx}",
                },
            )

    with ThreadPoolExecutor(max_workers=10) as pool:
        resps_a = list(pool.map(lambda pair: _pay_distinct(pair[0], pair[1]), enumerate(distinct_targets)))

    assert all(r.status_code == 201 for r in resps_a), [(r.status_code, r.text) for r in resps_a if r.status_code != 201]
    receipts_a = [r.json()["receipt_no"] for r in resps_a]
    assert len(set(receipts_a)) == len(distinct_targets), f"Duplicate receipt numbers detected: {receipts_a}"


@pytest.mark.xfail(
    strict=True,
    reason="BUG-S4-09: Concurrent AUTO FIFO POST /api/v1/payments for the same household causes PostgreSQL DeadlockDetected (HTTP 500) due to unordered FOR UPDATE OF invoice_items without locking parent household.",
)
def test_ipc_01b_concurrent_same_household_fifo_no_deadlock(multiworker_server):
    """Fires 6 simultaneous partial payments onto the SAME household across 4 OS workers."""
    base_url = multiworker_server["base_url"]
    base_urls = multiworker_server["base_urls"]
    acc_headers = _login(base_url, "ketoan_01")
    tr_headers = _login(base_url, "thuquy_01")

    with httpx.Client(base_url=base_url, timeout=15.0) as c:
        r_before = c.get("/api/v1/reports/debt", headers=acc_headers)
        assert r_before.status_code == 200
        hot_row = next(row for row in r_before.json()["rows"] if row["total_debt"] >= 350000)
        hot_hh_id = hot_row["household_id"]
        debt_before = hot_row["total_debt"]

    barrier_b = threading.Barrier(6)

    def _pay_same_hh(idx: int):
        barrier_b.wait(timeout=15)
        worker_url = base_urls[idx % len(base_urls)]
        with httpx.Client(base_url=worker_url, timeout=20.0) as c:
            return c.post(
                "/api/v1/payments",
                headers={**tr_headers, "Idempotency-Key": f"ipc01b-samehh-{hot_hh_id}-{idx:02d}"},
                json={
                    "household_id": hot_hh_id,
                    "amount": 50000,
                    "method": "CASH",
                    "note": f"Gạch nợ đồng thời cùng hộ #{idx}",
                },
            )

    with ThreadPoolExecutor(max_workers=6) as pool:
        resps_b = list(pool.map(_pay_same_hh, range(6)))

    assert all(r.status_code == 201 for r in resps_b), [(r.status_code, r.text) for r in resps_b if r.status_code != 201]
    receipts_b = [r.json()["receipt_no"] for r in resps_b]
    assert len(set(receipts_b)) == 6

    with httpx.Client(base_url=base_url, timeout=15.0) as c:
        r_after = c.get("/api/v1/reports/debt", headers=acc_headers)
        assert r_after.status_code == 200
        debt_after = sum(row["total_debt"] for row in r_after.json()["rows"] if row["household_id"] == hot_hh_id)

    total_allocated = sum(r.json()["allocated_amount"] for r in resps_b)
    assert debt_after >= 0
    assert debt_after == debt_before - total_allocated


def test_ipc_02_concurrent_idempotency_key_race_creates_exactly_one_payment(multiworker_server):
    """Fires 8 simultaneous POST /payments with the exact same Idempotency-Key across 4 workers."""
    base_url = multiworker_server["base_url"]
    acc_headers = _login(base_url, "ketoan_01")
    tr_headers = _login(base_url, "thuquy_01")

    with httpx.Client(base_url=base_url, timeout=15.0) as c:
        r_debt = c.get("/api/v1/reports/debt", headers=acc_headers)
        assert r_debt.status_code == 200
        target_row = next(row for row in r_debt.json()["rows"] if row["total_debt"] >= 100000)
        target_hh_id = target_row["household_id"]

    shared_key = f"ipc02-race-key-{target_hh_id}-99999"
    payload = {
        "household_id": target_hh_id,
        "amount": 50000,
        "method": "CASH",
        "note": "Kiểm thử tranh chấp Idempotency-Key đồng thời",
    }
    barrier = threading.Barrier(8)

    def _fire_same_key(idx: int):
        barrier.wait(timeout=15)
        worker_url = multiworker_server["base_urls"][idx % len(multiworker_server["base_urls"])]
        with httpx.Client(base_url=worker_url, timeout=20.0) as c:
            return c.post(
                "/api/v1/payments",
                headers={**tr_headers, "Idempotency-Key": shared_key},
                json=payload,
            )

    with ThreadPoolExecutor(max_workers=8) as pool:
        resps = list(pool.map(_fire_same_key, range(8)))

    statuses = [r.status_code for r in resps]
    assert all(s in (200, 201) for s in statuses), [(r.status_code, r.text) for r in resps]
    assert statuses.count(201) == 1, f"Expected exactly 1 HTTP 201 Created, got {statuses}"
    payment_ids = {r.json()["id"] for r in resps}
    receipt_nos = {r.json()["receipt_no"] for r in resps}
    assert len(payment_ids) == 1 and len(receipt_nos) == 1


def test_ipc_03_concurrent_backup_and_restore_pa_b_with_live_traffic(multiworker_server):
    """Executes real pg_dump + PA B pg_restore concurrently with live API traffic across 4 workers."""
    base_url = multiworker_server["base_url"]
    backup_dir = multiworker_server["backup_dir"]
    admin_headers = _login(base_url, "admin_bqt")
    acc_headers = _login(base_url, "ketoan_01")
    bqt_headers = _login(base_url, "bqt_01")

    with httpx.Client(base_url=base_url, timeout=30.0) as c:
        r_pol = c.patch(
            "/api/v1/system/backup-policy",
            headers=admin_headers,
            json={"storage_target": str(backup_dir), "retention_days": 30, "enabled": True},
        )
        assert r_pol.status_code == 200, r_pol.text

        # Trigger real pg_dump backup job while concurrent read traffic hits other workers
        r_bk = c.post("/api/v1/system/backups", headers=admin_headers)
        assert r_bk.status_code == 202, r_bk.text
        bk_id = r_bk.json()["id"]

    def _live_reads(idx: int):
        worker_url = multiworker_server["base_urls"][idx % len(multiworker_server["base_urls"])]
        with httpx.Client(base_url=worker_url, timeout=15.0) as c:
            r1 = c.get("/api/v1/dashboard", headers=bqt_headers)
            r2 = c.get("/api/v1/reports/revenue", headers=acc_headers)
            return r1.status_code, r2.status_code

    with ThreadPoolExecutor(max_workers=6) as pool:
        read_results = list(pool.map(_live_reads, range(6)))
    assert all(r == (200, 200) for r in read_results), read_results

    # Poll backup job until SUCCEEDED
    bk_final = None
    deadline = time.time() + 60.0
    with httpx.Client(base_url=base_url, timeout=15.0) as c:
        while time.time() < deadline:
            r_st = c.get(f"/api/v1/system/backups/{bk_id}", headers=admin_headers)
            assert r_st.status_code == 200
            bk_final = r_st.json()
            if bk_final["status"] in ("SUCCEEDED", "FAILED"):
                break
            time.sleep(0.5)

    assert bk_final is not None and bk_final["status"] == "SUCCEEDED", bk_final
    dump_path = Path(bk_final["storage_location"] or bk_final["file_path"])
    assert dump_path.exists() and Path(f"{dump_path}.sha256").exists()

    # Capture current high-water mark before PA B restore
    with psycopg.connect(_pg_dsn(IPC_DB_NAME)) as conn:
        prior_receipt_no = conn.execute("SELECT last_no FROM document_counters WHERE counter_code = 'RECEIPT'").fetchone()[0]

    # Trigger PA B safe restore into an independent target DB alongside live reads
    with httpx.Client(base_url=base_url, timeout=30.0) as c:
        r_rst = c.post(
            f"/api/v1/system/backups/{bk_id}/restore",
            headers=admin_headers,
            json={"confirm": True},
        )
        assert r_rst.status_code == 202, r_rst.text
        rst_id = r_rst.json()["id"]

    rst_final = None
    deadline = time.time() + 90.0
    with httpx.Client(base_url=base_url, timeout=15.0) as c:
        while time.time() < deadline:
            r_st = c.get(f"/api/v1/system/backups/{rst_id}", headers=admin_headers)
            assert r_st.status_code == 200
            rst_final = r_st.json()
            if rst_final["status"] in ("SUCCEEDED", "FAILED"):
                break
            time.sleep(0.5)

    assert rst_final is not None and rst_final["status"] == "SUCCEEDED", rst_final
    target_db = rst_final["storage_location"]
    assert target_db and target_db != IPC_DB_NAME
    multiworker_server["restored_dbs"].append(target_db)

    # Verify restored database integrity, counter synchronization, and RESTORE_BACKUP audit log
    with psycopg.connect(_pg_dsn(target_db)) as conn:
        roles_cnt = conn.execute("SELECT count(*) FROM roles").fetchone()[0]
        apts_cnt = conn.execute("SELECT count(*) FROM apartments").fetchone()[0]
        restored_receipt_no = conn.execute("SELECT last_no FROM document_counters WHERE counter_code = 'RECEIPT'").fetchone()[0]
        restore_audit_cnt = conn.execute("SELECT count(*) FROM audit_logs WHERE action = 'RESTORE_BACKUP'").fetchone()[0]

    assert roles_cnt == 5
    assert apts_cnt == 100
    assert restored_receipt_no >= prior_receipt_no
    assert restore_audit_cnt >= 1


def test_ipc_04_production_cors_security_headers_and_sla_checks(multiworker_server):
    """Verifies CORS policy, invalid JWT rejection, DEBUG=False safety, and NFR-005 single-request SLAs."""
    base_url = multiworker_server["base_url"]
    bqt_headers = _login(base_url, "bqt_01")

    with httpx.Client(base_url=base_url, timeout=15.0) as c:
        # 1. Allowed CORS preflight
        r_cors_ok = c.options(
            "/api/v1/health",
            headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"},
        )
        assert r_cors_ok.status_code == 200
        assert r_cors_ok.headers.get("access-control-allow-origin") == "http://localhost:5173"

        # 2. Disallowed origin must not be reflected
        r_cors_bad = c.options(
            "/api/v1/health",
            headers={"Origin": "http://malicious.example", "Access-Control-Request-Method": "GET"},
        )
        assert r_cors_bad.headers.get("access-control-allow-origin") is None

        # 3. Tampered JWT rejected cleanly with 401 and no traceback leakage
        r_unauth = c.get("/api/v1/dashboard", headers={"Authorization": "Bearer invalid.jwt.token"})
        assert r_unauth.status_code == 401
        assert "Traceback" not in r_unauth.text

        # 4. NFR-005 real-TCP SLA checks (Omnibox <= 1s, Dashboard <= 2s, Reports <= 3s)
        t0 = time.perf_counter()
        assert c.get("/api/v1/search?q=nguyen", headers=bqt_headers).status_code == 200
        assert (time.perf_counter() - t0) <= 1.0

        t0 = time.perf_counter()
        assert c.get("/api/v1/dashboard", headers=bqt_headers).status_code == 200
        assert (time.perf_counter() - t0) <= 2.0

        t0 = time.perf_counter()
        assert c.get("/api/v1/reports/revenue?format=xlsx", headers=bqt_headers).status_code == 200
        assert (time.perf_counter() - t0) <= 3.0
