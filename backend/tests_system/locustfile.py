"""Locust Load & Performance Test Suite across all 5 RBAC roles (NFR-005, NFR-010).

Simulates realistic concurrent multi-user traffic hitting a live BlueMoon API server
backed by PostgreSQL 18:
- ResidentPortalUser (weight=4): Portal household, invoices, payments, utility bills, campaigns.
- BqtStaffUser (weight=3): Dashboard, Omnibox search, apartments, households, expiring stays, demographics.
- AccountantStaffUser (weight=2): Dashboard, revenue report (JSON & XLSX), debt report, invoices, fee catalog.
- TreasurerStaffUser (weight=2): Cashier quick search, payments, utility bills, active donation campaigns.
- AdminStaffUser (weight=1): Users list, audit logs, system backups, healthcheck.

Usage (Web UI):
    locust -f backend/tests_system/locustfile.py --host http://127.0.0.1:8000

Usage (Headless SLA run):
    locust -f backend/tests_system/locustfile.py --host http://127.0.0.1:8000 --headless -u 30 -r 5 -t 45s
"""

from __future__ import annotations

import os
import random

from locust import HttpUser, between, task


DEMO_PASSWORD = os.getenv("BLUEMOON_LOAD_PASSWORD", "BlueMoon@2026")


class _BaseAuthenticatedUser(HttpUser):
    abstract = True
    wait_time = between(0.3, 1.0)
    username: str = ""

    def on_start(self) -> None:
        self.auth_headers: dict[str, str] = {}
        with self.client.post(
            "/api/v1/auth/login",
            json={"username": self.username, "password": DEMO_PASSWORD},
            name="POST /api/v1/auth/login",
            catch_response=True,
        ) as resp:
            if resp.status_code == 200 and "token" in resp.json():
                self.auth_headers = {"Authorization": f"Bearer {resp.json()['token']}"}
                resp.success()
            else:
                resp.failure(f"Login failed for {self.username}: {resp.status_code}")


class ResidentPortalUser(_BaseAuthenticatedUser):
    """Simulates residents checking household profile, invoices, payments, and utilities."""

    weight = 4
    username = "cudan_b1204"

    @task(3)
    def view_portal_household(self) -> None:
        self.client.get("/api/v1/portal/household", headers=self.auth_headers, name="GET /api/v1/portal/household")

    @task(3)
    def view_portal_invoices(self) -> None:
        self.client.get("/api/v1/portal/invoices?page=1&page_size=20", headers=self.auth_headers, name="GET /api/v1/portal/invoices")

    @task(2)
    def view_portal_payments(self) -> None:
        self.client.get("/api/v1/portal/payments?page=1&page_size=20", headers=self.auth_headers, name="GET /api/v1/portal/payments")

    @task(2)
    def view_portal_utility_bills(self) -> None:
        self.client.get("/api/v1/portal/utility-bills?page=1&page_size=20", headers=self.auth_headers, name="GET /api/v1/portal/utility-bills")

    @task(1)
    def view_portal_campaigns(self) -> None:
        self.client.get("/api/v1/portal/donation-campaigns", headers=self.auth_headers, name="GET /api/v1/portal/donation-campaigns")


class BqtStaffUser(_BaseAuthenticatedUser):
    """Simulates BQT officers monitoring dashboard, searching residents, and checking expiring stays."""

    weight = 3
    username = "bqt_01"
    _queries = ("nguyen", "tran", "le", "B12", "A01", "29A")

    @task(3)
    def view_dashboard(self) -> None:
        self.client.get("/api/v1/dashboard", headers=self.auth_headers, name="GET /api/v1/dashboard [BQT]")

    @task(4)
    def omnibox_search(self) -> None:
        q = random.choice(self._queries)
        self.client.get(f"/api/v1/search?q={q}", headers=self.auth_headers, name="GET /api/v1/search (Omnibox)")

    @task(2)
    def list_households(self) -> None:
        self.client.get("/api/v1/households?page=1&page_size=20", headers=self.auth_headers, name="GET /api/v1/households")

    @task(2)
    def list_apartments(self) -> None:
        self.client.get("/api/v1/apartments?page=1&page_size=20", headers=self.auth_headers, name="GET /api/v1/apartments")

    @task(2)
    def check_expiring_stays(self) -> None:
        self.client.get("/api/v1/temporary-stays/expiring", headers=self.auth_headers, name="GET /api/v1/temporary-stays/expiring")

    @task(1)
    def view_demographics(self) -> None:
        self.client.get("/api/v1/reports/demographics", headers=self.auth_headers, name="GET /api/v1/reports/demographics")


class AccountantStaffUser(_BaseAuthenticatedUser):
    """Simulates accountants inspecting financial dashboards, revenue/debt reports, and Excel exports."""

    weight = 2
    username = "ketoan_01"

    @task(3)
    def view_dashboard(self) -> None:
        self.client.get("/api/v1/dashboard", headers=self.auth_headers, name="GET /api/v1/dashboard [ACCOUNTANT]")

    @task(3)
    def view_revenue_report(self) -> None:
        self.client.get("/api/v1/reports/revenue", headers=self.auth_headers, name="GET /api/v1/reports/revenue")

    @task(2)
    def view_debt_report(self) -> None:
        self.client.get("/api/v1/reports/debt", headers=self.auth_headers, name="GET /api/v1/reports/debt")

    @task(1)
    def export_revenue_xlsx(self) -> None:
        self.client.get("/api/v1/reports/revenue?format=xlsx", headers=self.auth_headers, name="GET /api/v1/reports/revenue?format=xlsx")

    @task(2)
    def list_invoices(self) -> None:
        self.client.get("/api/v1/invoices?page=1&page_size=20", headers=self.auth_headers, name="GET /api/v1/invoices")

    @task(1)
    def list_fee_types(self) -> None:
        self.client.get("/api/v1/fee-types", headers=self.auth_headers, name="GET /api/v1/fee-types")


class TreasurerStaffUser(_BaseAuthenticatedUser):
    """Simulates cashiers performing counter lookups and reviewing payments/campaigns."""

    weight = 2
    username = "thuquy_01"
    _queries = ("B12", "A01", "H-", "Nguyen", "Tran")

    @task(4)
    def cashier_quick_search(self) -> None:
        q = random.choice(self._queries)
        self.client.get(f"/api/v1/cashier/search?q={q}", headers=self.auth_headers, name="GET /api/v1/cashier/search")

    @task(2)
    def list_payments(self) -> None:
        self.client.get("/api/v1/payments?page=1&page_size=20", headers=self.auth_headers, name="GET /api/v1/payments")

    @task(2)
    def list_utility_bills(self) -> None:
        self.client.get("/api/v1/utility-bills?page=1&page_size=20", headers=self.auth_headers, name="GET /api/v1/utility-bills")

    @task(1)
    def list_active_campaigns(self) -> None:
        self.client.get("/api/v1/donation-campaigns", headers=self.auth_headers, name="GET /api/v1/donation-campaigns [TREASURER]")


class AdminStaffUser(_BaseAuthenticatedUser):
    """Simulates technical administrators auditing logs, users, backups, and health."""

    weight = 1
    username = "admin_bqt"

    @task(2)
    def list_users(self) -> None:
        self.client.get("/api/v1/users?page=1&page_size=20", headers=self.auth_headers, name="GET /api/v1/users")

    @task(2)
    def list_audit_logs(self) -> None:
        self.client.get("/api/v1/audit-logs?page=1&page_size=20", headers=self.auth_headers, name="GET /api/v1/audit-logs")

    @task(1)
    def list_backups(self) -> None:
        self.client.get("/api/v1/system/backups", headers=self.auth_headers, name="GET /api/v1/system/backups")

    @task(2)
    def healthcheck(self) -> None:
        self.client.get("/api/v1/health", name="GET /api/v1/health")
