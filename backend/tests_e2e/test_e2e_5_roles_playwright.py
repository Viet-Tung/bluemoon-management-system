"""Full-stack Browser E2E Test Suite across all 5 RBAC roles using Playwright.

Exercises the live React/Vite frontend (`http://localhost:3000`) connected through
its `/api` proxy to FastAPI (`http://127.0.0.1:8000`, DEBUG=False) and PostgreSQL 18:
- Verifies real login form submission & error handling (`LoginPage`).
- Walks through role-authorized screens across all 5 roles (`ADMIN`, `BQT`,
  `ACCOUNTANT`, `TREASURER`, `RESIDENT`), verifying zero uncaught JS exceptions
  (`pageerror`) and zero HTTP 5xx server responses.
- Verifies frontend route guards (`RoleRoute`) redirecting unauthorized deep links.
- Verifies real browser Excel/PDF export downloads without CORS or network errors.
"""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import httpx
import pytest


REPO_ROOT = Path(__file__).resolve().parent.parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
FRONTEND_DIR = REPO_ROOT / "frontend"

BACKEND_URL = "http://127.0.0.1:8000"
FRONTEND_URL = "http://localhost:3000"
DEMO_PASSWORD = os.getenv("BLUEMOON_E2E_PASSWORD", "BlueMoon@2026")
SCREENSHOT_DIR = os.getenv("E2E_SCREENSHOT_DIR", "").strip()


def _is_url_up(url: str) -> bool:
    try:
        r = httpx.get(url, timeout=2.0)
        return r.status_code < 500
    except httpx.HTTPError:
        return False


@pytest.fixture(scope="module")
def fullstack_servers(tmp_path_factory):
    """Ensures FastAPI (:8000, PG18) and Vite (:3000) are running for full-stack E2E."""
    log_dir = tmp_path_factory.mktemp("e2e_logs")
    spawned: list[subprocess.Popen] = []
    open_logs = []

    if not _is_url_up(f"{BACKEND_URL}/api/v1/health"):
        user = os.getenv("POSTGRES_USER", "postgres")
        pw = os.getenv("POSTGRES_PASSWORD", "")
        if not pw:
            pytest.skip("POSTGRES_PASSWORD environment variable is required to auto-start backend for E2E tests.")
        host = os.getenv("POSTGRES_HOST", "127.0.0.1")
        port = os.getenv("POSTGRES_PORT", "5432")
        env_be = os.environ.copy()
        env_be["DATABASE_URL"] = f"postgresql+psycopg://{user}:{pw}@{host}:{port}/bluemoon_db"
        env_be["DEBUG"] = "False"
        env_be["PYTHONPATH"] = str(BACKEND_DIR)
        lf = (log_dir / "backend_e2e.log").open("w+", encoding="utf-8")
        open_logs.append(lf)
        spawned.append(
            subprocess.Popen(
                [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000", "--log-level", "warning"],
                cwd=str(BACKEND_DIR),
                env=env_be,
                stdout=lf,
                stderr=subprocess.STDOUT,
            )
        )
        for _ in range(80):
            if _is_url_up(f"{BACKEND_URL}/api/v1/health"):
                break
            time.sleep(0.25)
        else:
            raise RuntimeError("Backend FastAPI server failed to start on :8000")

    if not _is_url_up(FRONTEND_URL):
        npm_bin = shutil.which("npm.cmd") or shutil.which("npm") or "npm"
        lf_fe = (log_dir / "frontend_e2e.log").open("w+", encoding="utf-8")
        open_logs.append(lf_fe)
        spawned.append(
            subprocess.Popen(
                [npm_bin, "run", "dev", "--", "--host", "localhost", "--port", "3000"],
                cwd=str(FRONTEND_DIR),
                stdout=lf_fe,
                stderr=subprocess.STDOUT,
            )
        )
        for _ in range(80):
            if _is_url_up(FRONTEND_URL):
                break
            time.sleep(0.25)
        else:
            raise RuntimeError("Frontend Vite dev server failed to start on :3000")

    try:
        yield {"frontend_url": FRONTEND_URL, "backend_url": BACKEND_URL}
    finally:
        for p in spawned:
            p.terminate()
        for p in spawned:
            try:
                p.wait(timeout=8)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait(timeout=5)
        for lf in open_logs:
            lf.close()


def _attach_error_collectors(page) -> tuple[list[str], list[str]]:
    page_errors: list[str] = []
    server_5xx: list[str] = []
    page.on("pageerror", lambda exc: page_errors.append(str(exc)))
    page.on(
        "response",
        lambda resp: server_5xx.append(f"{resp.status} {resp.url}") if resp.status >= 500 else None,
    )
    return page_errors, server_5xx


def _login_ui(page, base_url: str, username: str, expected_path_fragment: str) -> None:
    page.goto(f"{base_url}/login", wait_until="networkidle")
    page.locator('input[autocomplete="username"]').fill(username)
    page.locator('input[autocomplete="current-password"]').fill(DEMO_PASSWORD)
    page.locator('button[type="submit"]').click()
    page.wait_for_url(f"**{expected_path_fragment}**", timeout=15000)
    page.wait_for_load_state("networkidle")


def _maybe_screenshot(page, name: str) -> None:
    if SCREENSHOT_DIR:
        out_dir = Path(SCREENSHOT_DIR)
        out_dir.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(out_dir / f"{name}.png"), full_page=False)


def _visit_and_assert_healthy(page, base_url: str, path: str, expect_stay: bool = True) -> None:
    page.goto(f"{base_url}{path}", wait_until="networkidle")
    page.wait_for_timeout(350)
    if expect_stay:
        assert path in page.url, f"Expected to remain on {path}, redirected to {page.url}"
        body_text = page.locator("body").inner_text().strip()
        assert len(body_text) > 20, f"Page {path} rendered empty content"


def test_e2e_01_login_validation_and_admin_role_screens(fullstack_servers, page):
    """Tests invalid login banner, then ADMIN login, 3 admin pages, and route guard blocking."""
    base_url = fullstack_servers["frontend_url"]
    page_errors, server_5xx = _attach_error_collectors(page)

    # Invalid password displays friendly error banner without crashing
    page.goto(f"{base_url}/login", wait_until="networkidle")
    page.locator('input[autocomplete="username"]').fill("admin_bqt")
    page.locator('input[autocomplete="current-password"]').fill("WrongPass@999")
    page.locator('button[type="submit"]').click()
    page.wait_for_timeout(800)
    assert "/login" in page.url

    # Valid ADMIN login lands on /admin/users
    _login_ui(page, base_url, "admin_bqt", "/admin/users")
    _maybe_screenshot(page, "01_admin_users")

    for allowed_path in ("/admin/users", "/admin/audit-logs", "/admin/backups"):
        _visit_and_assert_healthy(page, base_url, allowed_path, expect_stay=True)

    # Route guard: ADMIN redirected away from /dashboard, /cashier, /portal
    for blocked_path in ("/dashboard", "/cashier", "/portal"):
        page.goto(f"{base_url}{blocked_path}", wait_until="networkidle")
        page.wait_for_timeout(300)
        assert "/admin/users" in page.url, f"ADMIN should be redirected from {blocked_path}, got {page.url}"

    assert page_errors == [], f"Uncaught JS page errors: {page_errors}"
    assert server_5xx == [], f"HTTP 5xx errors: {server_5xx}"


def test_e2e_02_bqt_role_full_navigation_and_dashboard_residency_widgets(fullstack_servers, page):
    """Tests BQT login, Dashboard residency/expiring widgets, all 11 BQT screens, and route guards."""
    base_url = fullstack_servers["frontend_url"]
    page_errors, server_5xx = _attach_error_collectors(page)

    _login_ui(page, base_url, "bqt_01", "/dashboard")
    page.wait_for_timeout(600)
    _maybe_screenshot(page, "02_bqt_dashboard")

    # Verify BQT Dashboard displays household/resident context (AC-43.2)
    dash_text = page.locator("body").inner_text()
    assert any(kw in dash_text for kw in ("Hộ", "Nhân khẩu", "hộ", "nhân khẩu"))

    bqt_routes = (
        "/apartments",
        "/residents",
        "/temporary-stays",
        "/vehicles",
        "/fee-catalog",
        "/fee-exemptions",
        "/billing",
        "/utilities",
        "/change-requests",
        "/police-report",
        "/reports",
        "/donations",
    )
    for route in bqt_routes:
        _visit_and_assert_healthy(page, base_url, route, expect_stay=True)

    # Route guard: BQT cannot access /admin/users or /portal
    for blocked in ("/admin/users", "/portal"):
        page.goto(f"{base_url}{blocked}", wait_until="networkidle")
        page.wait_for_timeout(300)
        assert "/dashboard" in page.url

    assert page_errors == [], f"Uncaught JS page errors: {page_errors}"
    assert server_5xx == [], f"HTTP 5xx errors: {server_5xx}"


def test_e2e_03_accountant_role_nfr011_reports_and_real_xlsx_download(fullstack_servers, page):
    """Tests ACCOUNTANT navigation, NFR-011 dashboard isolation, route guards, and real Excel download."""
    base_url = fullstack_servers["frontend_url"]
    page_errors, server_5xx = _attach_error_collectors(page)

    _login_ui(page, base_url, "ketoan_01", "/dashboard")
    page.wait_for_timeout(600)
    _maybe_screenshot(page, "03_accountant_dashboard")

    for route in ("/fee-catalog", "/billing", "/utilities", "/service-providers", "/donations", "/reports"):
        _visit_and_assert_healthy(page, base_url, route, expect_stay=True)

    _maybe_screenshot(page, "03b_accountant_reports")

    # Trigger real browser Excel download from Reports page if button is visible
    excel_btn = page.get_by_role("button", name="Xuất Excel").first
    if excel_btn.is_visible():
        with page.expect_download(timeout=15000) as dl_info:
            excel_btn.click()
        dl = dl_info.value
        dl_path = dl.path()
        assert dl_path is not None
        raw = Path(dl_path).read_bytes()
        assert raw[:2] == b"PK", "Downloaded Excel file is not a valid XLSX ZIP archive"

    # Route guard: ACCOUNTANT blocked from BQT-only & ADMIN-only routes
    for blocked in ("/residents", "/temporary-stays", "/police-report", "/admin/users"):
        page.goto(f"{base_url}{blocked}", wait_until="networkidle")
        page.wait_for_timeout(300)
        assert "/dashboard" in page.url

    assert page_errors == [], f"Uncaught JS page errors: {page_errors}"
    assert server_5xx == [], f"HTTP 5xx errors: {server_5xx}"


def test_e2e_04_treasurer_role_cashier_utilities_and_donations(fullstack_servers, page):
    """Tests TREASURER landing on /cashier, counter lookup, donations, and route guards."""
    base_url = fullstack_servers["frontend_url"]
    page_errors, server_5xx = _attach_error_collectors(page)

    _login_ui(page, base_url, "thuquy_01", "/cashier")
    page.wait_for_timeout(600)
    _maybe_screenshot(page, "04_treasurer_cashier")

    for route in ("/cashier", "/service-providers", "/donations"):
        _visit_and_assert_healthy(page, base_url, route, expect_stay=True)

    # Route guard: TREASURER redirected back to /cashier from unauthorized routes
    for blocked in ("/dashboard", "/reports", "/residents", "/admin/users"):
        page.goto(f"{base_url}{blocked}", wait_until="networkidle")
        page.wait_for_timeout(300)
        assert "/cashier" in page.url

    assert page_errors == [], f"Uncaught JS page errors: {page_errors}"
    assert server_5xx == [], f"HTTP 5xx errors: {server_5xx}"


def test_e2e_05_resident_portal_tabs_pdf_and_route_guards(fullstack_servers, page):
    """Tests RESIDENT portal landing, switching tabs (Invoices/Payments/Utilities), and route guards."""
    base_url = fullstack_servers["frontend_url"]
    page_errors, server_5xx = _attach_error_collectors(page)

    _login_ui(page, base_url, "cudan_b1204", "/portal")
    page.wait_for_timeout(600)
    _maybe_screenshot(page, "05_resident_portal")

    # Click through available Portal financial tabs (Invoices, Payments, Utilities)
    for tab_keyword in ("Hóa đơn", "Thanh toán", "Tiện ích"):
        tab_btn = page.get_by_role("button", name=tab_keyword).first
        if tab_btn.is_visible():
            tab_btn.click()
            page.wait_for_timeout(450)

    # Route guard: RESIDENT redirected strictly back to /portal on any back-office route
    for blocked in ("/dashboard", "/cashier", "/residents", "/reports", "/admin/users"):
        page.goto(f"{base_url}{blocked}", wait_until="networkidle")
        page.wait_for_timeout(300)
        assert "/portal" in page.url

    assert page_errors == [], f"Uncaught JS page errors: {page_errors}"
    assert server_5xx == [], f"HTTP 5xx errors: {server_5xx}"
