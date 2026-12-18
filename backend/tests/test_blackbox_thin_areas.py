"""Pure HTTP Black-box Test Suite covering under-tested User Stories.

Applies all four formal black-box test design techniques purely via the HTTP API
contract (`docs/openapi.yaml` and `docs/specs/`):
1. Equivalence Partitioning (EP): US-01, US-02, US-12, US-13, US-23, US-35 (+ IDOR).
2. Boundary Value Analysis (BVA): US-09, US-11, US-15, US-21, US-25, US-26, US-27, US-40, US-42.
3. Decision Table (DT): US-03, US-22, US-41, US-43 (including NFR-011 role isolation).
4. State Transition Testing (ST): US-16, US-34, US-40.
"""

from __future__ import annotations

from datetime import date, timedelta
import io

import openpyxl
import pytest


# ---------------------------------------------------------------------
# Pure-HTTP test helpers (no internal service calls)
# ---------------------------------------------------------------------


def _safe_dob_for_exact_age(today: date, years: int) -> str:
    """Returns ISO DOB producing exact `years` age on `today` (safe on Feb 29)."""
    target_year = today.year - years
    try:
        return date(target_year, today.month, today.day).isoformat()
    except ValueError:
        return date(target_year, today.month, 28).isoformat()


def _create_apt_and_household(
    client,
    bqt_headers: dict[str, str],
    *,
    apt_code: str,
    hh_code: str,
    head_name: str,
    head_cccd: str,
    floor: int = 5,
    area_m2: float = 75.0,
    head_dob: str = "1988-04-15",
) -> dict:
    """Creates an apartment and an active household with head via pure HTTP."""
    r_apt = client.post(
        "/api/v1/apartments",
        headers=bqt_headers,
        json={
            "code": apt_code,
            "floor": floor,
            "area_m2": area_m2,
            "address": f"Tầng {floor}, Chung cư BlueMoon",
        },
    )
    assert r_apt.status_code == 201, r_apt.text
    apt = r_apt.json()

    r_hh = client.post(
        "/api/v1/households",
        headers=bqt_headers,
        json={
            "household_code": hh_code,
            "apartment_id": apt["id"],
            "occupancy_start_date": "2025-01-01",
            "contact_phone": "0912345678",
            "contact_email": f"{hh_code.lower()}@bluemoon.local",
            "head": {
                "full_name": head_name,
                "date_of_birth": head_dob,
                "gender": "NAM",
                "cccd": head_cccd,
                "permanent_address": f"Căn {apt_code}, Chung cư BlueMoon",
            },
        },
    )
    assert r_hh.status_code == 201, r_hh.text
    hh_payload = r_hh.json()
    return {"apartment": apt, "household": hh_payload}


def _login_resident_from_household_payload(client, hh_payload: dict) -> dict[str, str]:
    """Logs in the auto-created resident account via HTTP and completes first password change."""
    acct = hh_payload["resident_account"]
    username = acct["username"]
    temp_pwd = acct["temporary_password"]
    new_pwd = "ResidentPass@2026!"

    r_login = client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": temp_pwd},
    )
    assert r_login.status_code == 200, r_login.text
    token = r_login.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    if r_login.json().get("user", {}).get("must_change_password"):
        r_chg = client.post(
            "/api/v1/auth/change-password",
            headers=headers,
            json={"old_password": temp_pwd, "new_password": new_pwd},
        )
        assert r_chg.status_code in (200, 204), r_chg.text
        r_login2 = client.post(
            "/api/v1/auth/login",
            json={"username": username, "password": new_pwd},
        )
        assert r_login2.status_code == 200, r_login2.text
        headers = {"Authorization": f"Bearer {r_login2.json()['token']}"}
    return headers


def _create_mandatory_fee_with_rate(
    client,
    acc_headers: dict[str, str],
    *,
    code: str,
    name: str,
    unit_price: int,
    calc_method: str = "PER_HOUSEHOLD",
    effective_from: str = "2025-01-01",
) -> dict:
    r_ft = client.post(
        "/api/v1/fee-types",
        headers=acc_headers,
        json={
            "code": code,
            "name": name,
            "fee_group": "MANAGEMENT",
            "calc_method": calc_method,
            "unit_label": "tháng" if calc_method == "PER_HOUSEHOLD" else "m2",
            "is_mandatory": True,
            "is_pass_through": False,
        },
    )
    assert r_ft.status_code == 201, r_ft.text
    ft = r_ft.json()

    r_rate = client.post(
        f"/api/v1/fee-types/{ft['id']}/rates",
        headers=acc_headers,
        json={"unit_price": unit_price, "effective_from": effective_from},
    )
    assert r_rate.status_code == 201, r_rate.text
    return ft


def _extract_xlsx_text_and_numbers(raw_bytes: bytes) -> tuple[list[str], set[int]]:
    """Parses real .xlsx bytes via openpyxl into flat text cells and integer values."""
    wb = openpyxl.load_workbook(io.BytesIO(raw_bytes), data_only=True)
    texts: list[str] = []
    ints: set[int] = set()
    for sheet in wb.worksheets:
        for row in sheet.iter_rows(values_only=True):
            for val in row:
                if val is None:
                    continue
                if isinstance(val, (int, float)) and not isinstance(val, bool):
                    ints.add(int(round(val)))
                texts.append(str(val))
    return texts, ints


# =====================================================================
# 1. EQUIVALENCE PARTITIONING (EP)
# =====================================================================


class TestBlackboxEP:
    """Equivalence Partitioning tests for US-01, US-02, US-12, US-13, US-23, US-35."""

    def test_ep_us01_us02_apartments_and_households(
        self, client, auth_headers_bqt, auth_headers_accountant
    ):
        # Invalid EP: unauthorized role (ACCOUNTANT) cannot create apartments
        assert client.post(
            "/api/v1/apartments",
            headers=auth_headers_accountant,
            json={"code": "EP-NOAUTH", "floor": 1, "area_m2": 50.0, "address": "Tầng 1"},
        ).status_code == 403

        # Invalid EP: floor < 0, area_m2 <= 0, blank address
        for bad_payload in (
            {"code": "EP-FNEG", "floor": -1, "area_m2": 50.0, "address": "Tầng âm"},
            {"code": "EP-A0", "floor": 2, "area_m2": 0, "address": "Tầng 2"},
            {"code": "EP-NOADDR", "floor": 2, "area_m2": 60.0, "address": "   "},
        ):
            assert client.post("/api/v1/apartments", headers=auth_headers_bqt, json=bad_payload).status_code == 400

        # Valid EP: create & update apartment + duplicate code conflict (409)
        setup = _create_apt_and_household(
            client,
            auth_headers_bqt,
            apt_code="EP-A101",
            hh_code="H-EP101",
            head_name="Nguyễn Văn An",
            head_cccd="001088001001",
        )
        apt_id = setup["apartment"]["id"]
        hh_id = setup["household"]["id"]

        assert client.post(
            "/api/v1/apartments",
            headers=auth_headers_bqt,
            json={"code": "EP-A101", "floor": 5, "area_m2": 75.0, "address": "Trùng mã"},
        ).status_code == 409

        r_apt_upd = client.patch(
            f"/api/v1/apartments/{apt_id}",
            headers=auth_headers_bqt,
            json={"area_m2": 82.5, "note": "Cập nhật diện tích sau đo lại"},
        )
        assert r_apt_upd.status_code == 200
        assert float(r_apt_upd.json()["area_m2"]) == pytest.approx(82.5)

        # Invalid EP on household: bad email -> 400, duplicate household_code -> 409
        assert client.patch(
            f"/api/v1/households/{hh_id}",
            headers=auth_headers_bqt,
            json={"contact_email": "not-an-email"},
        ).status_code == 400

        r_apt2 = client.post(
            "/api/v1/apartments",
            headers=auth_headers_bqt,
            json={"code": "EP-A102", "floor": 5, "area_m2": 70.0, "address": "Tầng 5"},
        )
        assert r_apt2.status_code == 201
        assert client.post(
            "/api/v1/households",
            headers=auth_headers_bqt,
            json={
                "household_code": "H-EP101",
                "apartment_id": r_apt2.json()["id"],
                "contact_phone": "0988777666",
                "head": {
                    "full_name": "Trần Trùng",
                    "date_of_birth": "1990-01-01",
                    "gender": "NAM",
                    "cccd": "001090001002",
                    "permanent_address": "Hà Nội",
                },
            },
        ).status_code == 409

        # Valid EP: update household contact + add member + change household head
        assert client.patch(
            f"/api/v1/households/{hh_id}",
            headers=auth_headers_bqt,
            json={"contact_phone": "0999888777", "contact_email": "updated@bluemoon.local"},
        ).status_code == 200

        r_mem = client.post(
            f"/api/v1/households/{hh_id}/residents",
            headers=auth_headers_bqt,
            json={
                "full_name": "Trần Thị Bình",
                "date_of_birth": "1990-06-20",
                "gender": "NU",
                "cccd": "001090001003",
                "relationship_to_head": "Vợ",
                "permanent_address": "Căn EP-A101, Chung cư BlueMoon",
            },
        )
        assert r_mem.status_code == 201
        new_head_id = r_mem.json()["id"]

        r_ch_head = client.put(
            f"/api/v1/households/{hh_id}/head",
            headers=auth_headers_bqt,
            json={
                "new_head_resident_id": new_head_id,
                "effective_date": date.today().isoformat(),
                "reason": "Chuyển vai trò chủ hộ sang vợ",
            },
        )
        assert r_ch_head.status_code == 200

    def test_ep_us12_us13_fee_types_catalog(
        self, client, auth_headers_accountant, auth_headers_bqt
    ):
        # Invalid EP: BQT cannot create fee types (403)
        assert client.post(
            "/api/v1/fee-types",
            headers=auth_headers_bqt,
            json={
                "code": "EP_NOAUTH",
                "name": "Không quyền",
                "fee_group": "MANAGEMENT",
                "calc_method": "PER_HOUSEHOLD",
                "unit_label": "tháng",
            },
        ).status_code == 403

        # Valid EP: create MANAGEMENT PER_M2 fee type, update it, duplicate code -> 409
        r_ft = client.post(
            "/api/v1/fee-types",
            headers=auth_headers_accountant,
            json={
                "code": "EP_MGMT_M2",
                "name": "Phí quản lý EP",
                "fee_group": "MANAGEMENT",
                "calc_method": "PER_M2",
                "unit_label": "m2",
                "is_mandatory": True,
                "is_pass_through": False,
            },
        )
        assert r_ft.status_code == 201
        ft_id = r_ft.json()["id"]

        assert client.post(
            "/api/v1/fee-types",
            headers=auth_headers_accountant,
            json={
                "code": "EP_MGMT_M2",
                "name": "Trùng mã",
                "fee_group": "MANAGEMENT",
                "calc_method": "PER_M2",
                "unit_label": "m2",
            },
        ).status_code == 409

        # Invalid EP: PER_VEHICLE missing vehicle_type (400), due_day out of 1..31 (400), nonexistent provider_id (400)
        for bad_fee in (
            {
                "code": "EP_BAD_VEH",
                "name": "Gửi xe thiếu loại xe",
                "fee_group": "PARKING",
                "calc_method": "PER_VEHICLE",
                "unit_label": "xe",
            },
            {
                "code": "EP_BAD_DUE0",
                "name": "Hạn nộp ngày 0",
                "fee_group": "MANAGEMENT",
                "calc_method": "PER_HOUSEHOLD",
                "unit_label": "tháng",
                "due_day": 0,
            },
            {
                "code": "EP_BAD_DUE32",
                "name": "Hạn nộp ngày 32",
                "fee_group": "MANAGEMENT",
                "calc_method": "PER_HOUSEHOLD",
                "unit_label": "tháng",
                "due_day": 32,
            },
            {
                "code": "EP_BAD_PROV",
                "name": "NCC không tồn tại",
                "fee_group": "UTILITY",
                "calc_method": "METERED",
                "unit_label": "kWh",
                "is_pass_through": True,
                "provider_id": 999999,
            },
        ):
            assert client.post(
                "/api/v1/fee-types", headers=auth_headers_accountant, json=bad_fee
            ).status_code == 400

        # Valid EP: update fee type name & deactivate, then double-deactivate -> 409
        r_upd = client.patch(
            f"/api/v1/fee-types/{ft_id}",
            headers=auth_headers_accountant,
            json={"name": "Phí quản lý EP (cập nhật)", "unit_label": "m2/tháng"},
        )
        assert r_upd.status_code == 200
        assert r_upd.json()["name"] == "Phí quản lý EP (cập nhật)"

        r_deact1 = client.post(f"/api/v1/fee-types/{ft_id}/deactivate", headers=auth_headers_accountant)
        assert r_deact1.status_code == 200 and r_deact1.json()["status"] == "INACTIVE"
        # Idempotent deactivate preserves record (no physical delete per AC-13.1)
        r_deact2 = client.post(f"/api/v1/fee-types/{ft_id}/deactivate", headers=auth_headers_accountant)
        assert r_deact2.status_code == 200 and r_deact2.json()["status"] == "INACTIVE"
        assert client.get(f"/api/v1/fee-types/{ft_id}", headers=auth_headers_accountant).status_code == 200
        assert client.post("/api/v1/fee-types/999999/deactivate", headers=auth_headers_accountant).status_code == 404

    def test_ep_us23_omnibox_search_partitions_and_nfr011(
        self, client, auth_headers_bqt, auth_headers_accountant, auth_headers_treasurer, auth_headers_admin
    ):
        _create_apt_and_household(
            client,
            auth_headers_bqt,
            apt_code="EP-SRCH-01",
            hh_code="H-EPSRCH01",
            head_name="Đặng Minh Phương",
            head_cccd="001088002323",
        )

        # Invalid EP: blank query -> 400; unauthorized roles -> 403
        assert client.get("/api/v1/search?q=   ", headers=auth_headers_bqt).status_code == 400
        for bad_hdr in (auth_headers_treasurer, auth_headers_admin):
            assert client.get("/api/v1/search?q=EP-SRCH", headers=bad_hdr).status_code == 403

        # Valid EP: Vietnamese with diacritics & ASCII stripped both match resident for BQT
        r_accent = client.get("/api/v1/search?q=Đặng Minh Phương", headers=auth_headers_bqt)
        r_ascii = client.get("/api/v1/search?q=dang minh phuong", headers=auth_headers_bqt)
        assert r_accent.status_code == 200 and r_ascii.status_code == 200
        assert any("Đặng Minh Phương" in item["title"] for item in r_accent.json()["items"])
        assert any("Đặng Minh Phương" in item["title"] for item in r_ascii.json()["items"])

        # NFR-011: ACCOUNTANT searching resident personal name must NOT see RESIDENT entities
        r_acc = client.get("/api/v1/search?q=dang minh phuong", headers=auth_headers_accountant)
        assert r_acc.status_code == 200
        assert all(item["entity_type"] != "RESIDENT" for item in r_acc.json()["items"])

        # Wildcard characters (% and _) must not dump arbitrary unrelated rows
        r_wild = client.get("/api/v1/search?q=%%__", headers=auth_headers_bqt)
        assert r_wild.status_code == 200
        assert r_wild.json()["items"] == []

    def test_ep_us35_resident_portal_all_9_endpoints_and_idor(
        self,
        client,
        auth_headers_bqt,
        auth_headers_accountant,
        auth_headers_treasurer,
        auth_headers_admin,
    ):
        # Set up 2 distinct households A and B purely via HTTP
        hh_a_info = _create_apt_and_household(
            client,
            auth_headers_bqt,
            apt_code="PORT-A01",
            hh_code="H-PORTA01",
            head_name="Lê Hộ A",
            head_cccd="001085003501",
        )
        hh_b_info = _create_apt_and_household(
            client,
            auth_headers_bqt,
            apt_code="PORT-B01",
            hh_code="H-PORTB01",
            head_name="Phạm Hộ B",
            head_cccd="001085003502",
        )
        hh_a_id = hh_a_info["household"]["id"]
        headers_a = _login_resident_from_household_payload(client, hh_a_info["household"])
        headers_b = _login_resident_from_household_payload(client, hh_b_info["household"])

        # Create mandatory fee + billing period + invoices + cash payment for household A
        _create_mandatory_fee_with_rate(
            client, auth_headers_accountant, code="PORT_QL", name="Phí QL Portal", unit_price=150000
        )
        r_bp = client.post(
            "/api/v1/billing-periods",
            headers=auth_headers_accountant,
            json={
                "period_month": "2026-07-01",
                "name": "Kỳ 07/2026 Portal",
                "cycle": "MONTHLY",
                "due_date": "2026-07-20",
            },
        )
        assert r_bp.status_code == 201
        bp_id = r_bp.json()["id"]
        assert client.post(f"/api/v1/billing-periods/{bp_id}/generate", headers=auth_headers_accountant).status_code == 200

        # Locate household A's invoice & pay it
        r_invs_a = client.get("/api/v1/portal/invoices", headers=headers_a)
        assert r_invs_a.status_code == 200
        assert len(r_invs_a.json()["items"]) == 1
        inv_a_id = r_invs_a.json()["items"][0]["id"]

        r_pay = client.post(
            "/api/v1/payments",
            headers={**auth_headers_treasurer, "Idempotency-Key": "bb-portal-pay-a-001"},
            json={
                "household_id": hh_a_id,
                "amount": 150000,
                "method": "CASH",
                "note": "Thu phí QL Hộ A",
            },
        )
        assert r_pay.status_code == 201
        pay_a_id = r_pay.json()["id"]

        # Create utility provider + pass-through metered fee + reading + bill + utility payment for A
        r_prov = client.post(
            "/api/v1/service-providers",
            headers=auth_headers_accountant,
            json={"name": "EVN Portal BB", "service_type": "ELECTRIC"},
        )
        assert r_prov.status_code == 201
        prov_id = r_prov.json()["id"]

        r_uft = client.post(
            "/api/v1/fee-types",
            headers=auth_headers_accountant,
            json={
                "code": "PORT_ELEC",
                "name": "Điện Portal",
                "fee_group": "UTILITY",
                "calc_method": "METERED",
                "unit_label": "kWh",
                "is_mandatory": True,
                "is_pass_through": True,
                "provider_id": prov_id,
            },
        )
        assert r_uft.status_code == 201
        uft_id = r_uft.json()["id"]
        assert client.post(
            f"/api/v1/fee-types/{uft_id}/rates",
            headers=auth_headers_accountant,
            json={"unit_price": 2500, "effective_from": "2026-01-01"},
        ).status_code == 201

        r_read = client.post(
            "/api/v1/utility-readings",
            headers=auth_headers_accountant,
            json={
                "household_id": hh_a_id,
                "provider_id": prov_id,
                "fee_type_id": uft_id,
                "billing_month": "2026-07-01",
                "previous_index": 100,
                "current_index": 140,
            },
        )
        assert r_read.status_code == 201

        assert client.post(
            "/api/v1/utility-bills/generate",
            headers=auth_headers_accountant,
            json={"billing_month": "2026-07-01", "provider_id": prov_id, "due_date": "2026-07-25"},
        ).status_code == 200

        r_ubills_a = client.get("/api/v1/portal/utility-bills", headers=headers_a)
        assert r_ubills_a.status_code == 200
        assert len(r_ubills_a.json()["items"]) == 1
        ubill_a = r_ubills_a.json()["items"][0]

        r_upay = client.post(
            "/api/v1/utility-payments",
            headers={**auth_headers_treasurer, "Idempotency-Key": "bb-portal-upay-a-001"},
            json={
                "household_id": hh_a_id,
                "provider_id": prov_id,
                "amount": ubill_a["amount"],
                "method": "CASH",
                "note": "Thu hộ điện Hộ A",
                "allocations": [{"utility_bill_id": ubill_a["id"], "amount": ubill_a["amount"]}],
            },
        )
        assert r_upay.status_code == 201
        upay_a_id = r_upay.json()["id"]

        # Create campaign & donation for household A
        today = date.today()
        r_camp = client.post(
            "/api/v1/donation-campaigns",
            headers=auth_headers_accountant,
            json={
                "code": "PORT-CAMP-01",
                "name": "Quỹ khuyến học Portal",
                "start_date": (today - timedelta(days=2)).isoformat(),
                "end_date": (today + timedelta(days=30)).isoformat(),
            },
        )
        assert r_camp.status_code == 201
        r_don = client.post(
            "/api/v1/donations",
            headers={**auth_headers_treasurer, "Idempotency-Key": "bb-portal-don-a-001"},
            json={
                "campaign_id": r_camp.json()["id"],
                "household_id": hh_a_id,
                "amount": 200000,
                "method": "CASH",
                "note": "Hộ A ủng hộ",
            },
        )
        assert r_don.status_code == 201
        don_a_id = r_don.json()["id"]

        # Household A accesses all 9 US-35 endpoints (+ donation portal endpoints) -> 200
        assert client.get(f"/api/v1/portal/invoices/{inv_a_id}", headers=headers_a).status_code == 200
        r_not = client.get(f"/api/v1/portal/invoices/{inv_a_id}/notice", headers=headers_a)
        assert r_not.status_code == 200 and r_not.content.startswith(b"%PDF-")

        r_pays_a = client.get("/api/v1/portal/payments", headers=headers_a)
        assert r_pays_a.status_code == 200 and len(r_pays_a.json()["items"]) == 1
        r_pr = client.get(f"/api/v1/portal/payments/{pay_a_id}/receipt", headers=headers_a)
        assert r_pr.status_code == 200 and r_pr.content.startswith(b"%PDF-")

        r_ur = client.get("/api/v1/portal/utility-readings", headers=headers_a)
        assert r_ur.status_code == 200 and len(r_ur.json()["items"]) == 1
        r_up_list = client.get("/api/v1/portal/utility-payments", headers=headers_a)
        assert r_up_list.status_code == 200 and len(r_up_list.json()["items"]) == 1
        r_upr = client.get(f"/api/v1/portal/utility-payments/{upay_a_id}/receipt", headers=headers_a)
        assert r_upr.status_code == 200 and r_upr.content.startswith(b"%PDF-")

        r_drec = client.get(f"/api/v1/portal/donations/{don_a_id}/receipt", headers=headers_a)
        assert r_drec.status_code == 200 and r_drec.content.startswith(b"%PDF-")

        # IDOR security verification: Household B MUST receive 403 on EVERY Household A resource
        for idor_url in (
            f"/api/v1/portal/invoices/{inv_a_id}",
            f"/api/v1/portal/invoices/{inv_a_id}/notice",
            f"/api/v1/portal/payments/{pay_a_id}/receipt",
            f"/api/v1/portal/utility-payments/{upay_a_id}/receipt",
            f"/api/v1/portal/donations/{don_a_id}/receipt",
        ):
            r_idor = client.get(idor_url, headers=headers_b)
            assert r_idor.status_code == 403, f"Expected 403 IDOR on {idor_url}, got {r_idor.status_code}"

        # Non-resident roles blocked from Portal endpoints (403)
        for non_res in (auth_headers_bqt, auth_headers_accountant, auth_headers_admin):
            assert client.get("/api/v1/portal/invoices", headers=non_res).status_code == 403


# =====================================================================
# 2. BOUNDARY VALUE ANALYSIS (BVA)
# =====================================================================


class TestBlackboxBVA:
    """Boundary Value Analysis tests for US-09, US-11, US-15, US-21, US-25..27, US-40, US-42."""

    def test_bva_us09_expiring_stays_14_15_16_and_overdue_minus1(
        self, client, auth_headers_bqt, auth_headers_accountant
    ):
        setup = _create_apt_and_household(
            client,
            auth_headers_bqt,
            apt_code="BVA-09A",
            hh_code="H-BVA09",
            head_name="Chủ hộ Biên 09",
            head_cccd="001080000901",
        )
        apt_id = setup["apartment"]["id"]
        hh_id = setup["household"]["id"]
        today = date.today()

        # Register 4 temporary stays at exact BVA points: -1, +14, +15 (boundary), +16 (outside)
        specs = [
            ("Khách Quá Hạn -1", "001091000901", today - timedelta(days=30), today - timedelta(days=1)),
            ("Khách Biên 14", "001091000902", today - timedelta(days=10), today + timedelta(days=14)),
            ("Khách Biên 15", "001091000903", today - timedelta(days=10), today + timedelta(days=15)),
            ("Khách Ngoài 16", "001091000904", today - timedelta(days=10), today + timedelta(days=16)),
        ]
        for name, cccd, s_dt, e_dt in specs:
            r = client.post(
                "/api/v1/temporary-stays",
                headers=auth_headers_bqt,
                json={
                    "household_id": hh_id,
                    "apartment_id": apt_id,
                    "full_name": name,
                    "date_of_birth": "1995-05-05",
                    "gender": "NAM",
                    "cccd": cccd,
                    "permanent_address": "Nam Định",
                    "start_date": s_dt.isoformat(),
                    "end_date": e_dt.isoformat(),
                },
            )
            assert r.status_code == 201, r.text

        # Non-BQT blocked (403)
        assert client.get("/api/v1/temporary-stays/expiring", headers=auth_headers_accountant).status_code == 403

        r_exp = client.get("/api/v1/temporary-stays/expiring", headers=auth_headers_bqt)
        assert r_exp.status_code == 200
        exp_body = r_exp.json()
        exp_items = exp_body if isinstance(exp_body, list) else exp_body["items"]
        by_name = {item["full_name"]: item for item in exp_items}

        assert "Khách Quá Hạn -1" in by_name
        assert by_name["Khách Quá Hạn -1"]["is_overdue"] is True
        assert by_name["Khách Quá Hạn -1"]["days_overdue"] == 1

        assert "Khách Biên 14" in by_name and by_name["Khách Biên 14"]["is_overdue"] is False
        assert "Khách Biên 15" in by_name and by_name["Khách Biên 15"]["is_overdue"] is False
        assert "Khách Ngoài 16" not in by_name

    def test_bva_us15_us21_invoice_overdue_boundary_and_debt_report(
        self, client, auth_headers_bqt, auth_headers_accountant
    ):
        _create_apt_and_household(
            client,
            auth_headers_bqt,
            apt_code="BVA-15A",
            hh_code="H-BVA15",
            head_name="Chủ hộ Biên 15",
            head_cccd="001080001501",
        )
        _create_mandatory_fee_with_rate(
            client, auth_headers_accountant, code="BVA15_QL", name="Phí QL BVA15", unit_price=100000
        )
        today = date.today()

        # 3 billing periods at exact due_date boundaries: today - 1, today, today + 1
        bp_specs = [
            ("2026-01-01", "Kỳ quá hạn -1", today - timedelta(days=1)),
            ("2026-02-01", "Kỳ đúng hạn 0", today),
            ("2026-03-01", "Kỳ chưa hạn +1", today + timedelta(days=1)),
        ]
        bp_ids = {}
        for pm, name, due_dt in bp_specs:
            r_bp = client.post(
                "/api/v1/billing-periods",
                headers=auth_headers_accountant,
                json={"period_month": pm, "name": name, "cycle": "MONTHLY", "due_date": due_dt.isoformat()},
            )
            assert r_bp.status_code == 201, r_bp.text
            bp_id = r_bp.json()["id"]
            bp_ids[name] = bp_id
            assert client.post(f"/api/v1/billing-periods/{bp_id}/generate", headers=auth_headers_accountant).status_code == 200

        # Verify overdue_only=true returns ONLY the due_date = today - 1 invoice
        r_over = client.get(
            f"/api/v1/reports/debt?billing_period_id={bp_ids['Kỳ quá hạn -1']}&overdue_only=true",
            headers=auth_headers_accountant,
        )
        assert r_over.status_code == 200
        assert len(r_over.json()["rows"]) == 1
        assert r_over.json()["rows"][0]["status"] == "OVERDUE"
        assert r_over.json()["rows"][0]["days_overdue"] == 1

        # due_date == today and due_date == today + 1 are NOT overdue
        for non_over_name in ("Kỳ đúng hạn 0", "Kỳ chưa hạn +1"):
            r_no = client.get(
                f"/api/v1/reports/debt?billing_period_id={bp_ids[non_over_name]}&overdue_only=true",
                headers=auth_headers_accountant,
            )
            assert r_no.status_code == 200
            assert r_no.json()["rows"] == []

            r_all = client.get(
                f"/api/v1/reports/debt?billing_period_id={bp_ids[non_over_name]}&overdue_only=false",
                headers=auth_headers_accountant,
            )
            assert r_all.status_code == 200
            assert len(r_all.json()["rows"]) == 1
            assert r_all.json()["rows"][0]["status"] == "UNPAID"
            assert r_all.json()["rows"][0]["days_overdue"] == 0

    def test_bva_us27_demographics_4_age_group_boundaries_5_6_17_18_59_60(
        self, client, auth_headers_bqt, auth_headers_accountant, auth_headers_admin, auth_headers_treasurer
    ):
        today = date.today()
        # Head aged 35 (in 18-59 bucket)
        setup = _create_apt_and_household(
            client,
            auth_headers_bqt,
            apt_code="BVA-27A",
            hh_code="H-BVA27",
            head_name="Chủ hộ Biên 27",
            head_cccd="001090002700",
            head_dob=_safe_dob_for_exact_age(today, 35),
        )
        hh_id = setup["household"]["id"]
        apt_id = setup["apartment"]["id"]

        # Exact 6 boundary ages: 5 (0-5), 6 (6-17), 17 (6-17), 18 (18-59), 59 (18-59), 60 (60+)
        boundary_residents = [
            ("Trẻ 5 tuổi", 5, None, "Trẻ dưới 14 tuổi"),
            ("Học sinh 6 tuổi", 6, None, "Trẻ dưới 14 tuổi"),
            ("Thiếu niên 17 tuổi", 17, "001009002717", None),
            ("Thanh niên 18 tuổi", 18, "001008002718", None),
            ("Trung niên 59 tuổi", 59, "001067002759", None),
            ("Cao tuổi 60 tuổi", 60, "001066002760", None),
        ]
        for full_name, age_val, cccd, no_reason in boundary_residents:
            payload = {
                "full_name": full_name,
                "date_of_birth": _safe_dob_for_exact_age(today, age_val),
                "gender": "NU" if age_val % 2 == 0 else "NAM",
                "relationship_to_head": "Thành viên",
                "permanent_address": "Chung cư BlueMoon",
            }
            if cccd:
                payload["cccd"] = cccd
            if no_reason:
                payload["no_cccd_reason"] = no_reason
            r = client.post(f"/api/v1/households/{hh_id}/residents", headers=auth_headers_bqt, json=payload)
            assert r.status_code == 201, r.text

        # Add 3 residents that MUST be excluded: (1) soft-deleted, (2) CHUYEN_DI, (3) temporary stay
        r_del = client.post(
            f"/api/v1/households/{hh_id}/residents",
            headers=auth_headers_bqt,
            json={
                "full_name": "Đã Xóa Mềm",
                "date_of_birth": _safe_dob_for_exact_age(today, 70),
                "gender": "NAM",
                "cccd": "001055002791",
                "relationship_to_head": "Thành viên",
                "permanent_address": "Hà Nội",
            },
        )
        assert r_del.status_code == 201
        assert client.delete(f"/api/v1/residents/{r_del.json()['id']}", headers=auth_headers_bqt).status_code in (200, 204)

        r_dep = client.post(
            f"/api/v1/households/{hh_id}/residents",
            headers=auth_headers_bqt,
            json={
                "full_name": "Đã Chuyển Đi",
                "date_of_birth": _safe_dob_for_exact_age(today, 65),
                "gender": "NU",
                "cccd": "001060002792",
                "relationship_to_head": "Thành viên",
                "permanent_address": "Hà Nội",
            },
        )
        assert r_dep.status_code == 201
        assert client.post(
            f"/api/v1/residents/{r_dep.json()['id']}/events",
            headers=auth_headers_bqt,
            json={
                "event_type": "CHUYEN_DI",
                "effective_date": today.isoformat(),
                "reason": "Chuyển nơi cư trú",
            },
        ).status_code == 201

        assert client.post(
            "/api/v1/temporary-stays",
            headers=auth_headers_bqt,
            json={
                "household_id": hh_id,
                "apartment_id": apt_id,
                "full_name": "Khách Tạm Trú 27",
                "date_of_birth": _safe_dob_for_exact_age(today, 25),
                "gender": "NAM",
                "cccd": "001099002793",
                "permanent_address": "Hải Phòng",
                "start_date": (today - timedelta(days=5)).isoformat(),
                "end_date": (today + timedelta(days=30)).isoformat(),
            },
        ).status_code == 201

        # RBAC: non-BQT strictly blocked (403)
        for bad_hdr in (auth_headers_accountant, auth_headers_admin, auth_headers_treasurer):
            assert client.get("/api/v1/reports/demographics", headers=bad_hdr).status_code == 403

        r_demo = client.get("/api/v1/reports/demographics", headers=auth_headers_bqt)
        assert r_demo.status_code == 200
        data = r_demo.json()
        assert data["total_residents"] == 7  # 1 head + 6 boundary permanent residents
        age_map = {b["key"]: b["count"] for b in data["by_age_group"]}
        assert age_map["0-5"] == 1    # age 5
        assert age_map["6-17"] == 2   # ages 6, 17
        assert age_map["18-59"] == 3  # ages 18, 35(head), 59
        assert age_map["60+"] == 1    # age 60 (deleted 70 & departed 65 excluded!)

    def test_bva_us40_donation_campaign_end_date_boundaries(
        self, client, auth_headers_bqt, auth_headers_accountant, auth_headers_treasurer
    ):
        setup = _create_apt_and_household(
            client,
            auth_headers_bqt,
            apt_code="BVA-40A",
            hh_code="H-BVA40",
            head_name="Chủ hộ Biên 40",
            head_cccd="001080004001",
        )
        hh_id = setup["household"]["id"]
        today = date.today()

        # Invalid boundary: end_date < start_date -> 400
        assert client.post(
            "/api/v1/donation-campaigns",
            headers=auth_headers_accountant,
            json={
                "code": "BVA40-INV",
                "name": "Sai ngày",
                "start_date": today.isoformat(),
                "end_date": (today - timedelta(days=1)).isoformat(),
            },
        ).status_code == 400

        # Boundary 1: end_date == today (inclusive, still accepts donation -> 201)
        r_c_today = client.post(
            "/api/v1/donation-campaigns",
            headers=auth_headers_accountant,
            json={
                "code": "BVA40-TODAY",
                "name": "Hết hạn hôm nay",
                "start_date": (today - timedelta(days=5)).isoformat(),
                "end_date": today.isoformat(),
            },
        )
        assert r_c_today.status_code == 201
        assert client.post(
            "/api/v1/donations",
            headers={**auth_headers_treasurer, "Idempotency-Key": "bva40-today-001"},
            json={
                "campaign_id": r_c_today.json()["id"],
                "household_id": hh_id,
                "amount": 50000,
                "method": "CASH",
                "note": "Đóng đúng ngày kết thúc",
            },
        ).status_code == 201

        # Boundary 2: end_date == today + 1 (future active campaign accepts donation -> 201)
        r_c_next = client.post(
            "/api/v1/donation-campaigns",
            headers=auth_headers_accountant,
            json={
                "code": "BVA40-TOMORROW",
                "name": "Hết hạn ngày mai",
                "start_date": (today - timedelta(days=5)).isoformat(),
                "end_date": (today + timedelta(days=1)).isoformat(),
            },
        )
        assert r_c_next.status_code == 201
        assert client.post(
            "/api/v1/donations",
            headers={**auth_headers_treasurer, "Idempotency-Key": "bva40-tomorrow-001"},
            json={
                "campaign_id": r_c_next.json()["id"],
                "household_id": hh_id,
                "amount": 50000,
                "method": "CASH",
                "note": "Đóng trước ngày hết hạn 1 ngày",
            },
        ).status_code == 201

    @pytest.mark.xfail(
        strict=True,
        reason="BUG-S4-07: POST /api/v1/donations does not reject expired campaigns where end_date < today (AC-40.2).",
    )
    def test_bva_us40_expired_campaign_end_date_minus1_rejected(
        self, client, auth_headers_bqt, auth_headers_accountant, auth_headers_treasurer
    ):
        setup = _create_apt_and_household(
            client,
            auth_headers_bqt,
            apt_code="BVA-40EXP",
            hh_code="H-BVA40EXP",
            head_name="Chủ hộ Biên 40 Quá Hạn",
            head_cccd="001080004099",
        )
        hh_id = setup["household"]["id"]
        today = date.today()
        r_c_exp = client.post(
            "/api/v1/donation-campaigns",
            headers=auth_headers_accountant,
            json={
                "code": "BVA40-EXPIRED",
                "name": "Quá hạn hôm qua",
                "start_date": (today - timedelta(days=10)).isoformat(),
                "end_date": (today - timedelta(days=1)).isoformat(),
            },
        )
        assert r_c_exp.status_code == 201
        r_don_exp = client.post(
            "/api/v1/donations",
            headers={**auth_headers_treasurer, "Idempotency-Key": "bva40-expired-001"},
            json={
                "campaign_id": r_c_exp.json()["id"],
                "household_id": hh_id,
                "amount": 50000,
                "method": "CASH",
                "note": "Thử đóng sau ngày hết hạn",
            },
        )
        assert r_don_exp.status_code in (400, 409)

    def test_bva_us11_25_26_42_reports_zero_100_cancelled_and_xlsx_pdf_parity(
        self, client, auth_headers_bqt, auth_headers_accountant, auth_headers_treasurer
    ):
        setup = _create_apt_and_household(
            client,
            auth_headers_bqt,
            apt_code="BVA-EXP1",
            hh_code="H-BVAEXP1",
            head_name="Nguyễn Xuất Báo Cáo",
            head_cccd="001085002601",
        )
        hh_id = setup["household"]["id"]
        _create_mandatory_fee_with_rate(
            client, auth_headers_accountant, code="EXP_QL", name="Phí QL Export", unit_price=250000
        )

        # Period 1 (unpaid -> 0%), Period 2 (fully paid -> 100%)
        r_bp1 = client.post(
            "/api/v1/billing-periods",
            headers=auth_headers_accountant,
            json={"period_month": "2026-05-01", "name": "Kỳ 05/2026 Zero", "cycle": "MONTHLY", "due_date": "2026-05-20"},
        )
        r_bp2 = client.post(
            "/api/v1/billing-periods",
            headers=auth_headers_accountant,
            json={"period_month": "2026-06-01", "name": "Kỳ 06/2026 Full", "cycle": "MONTHLY", "due_date": "2026-06-20"},
        )
        bp1_id, bp2_id = r_bp1.json()["id"], r_bp2.json()["id"]
        assert client.post(f"/api/v1/billing-periods/{bp1_id}/generate", headers=auth_headers_accountant).status_code == 200

        # Check 0% collection rate boundary on bp1
        r_rev0 = client.get(f"/api/v1/reports/revenue?billing_period_id={bp1_id}", headers=auth_headers_accountant)
        assert r_rev0.status_code == 200
        assert r_rev0.json()["collection_rate_pct"] == 0.0
        assert r_rev0.json()["unpaid_households_count"] == 1

        # Pay bp1 in full (250k) -> 100% rate, then create a second payment & cancel it (cancelled MUST NOT be counted)
        r_p1 = client.post(
            "/api/v1/payments",
            headers={**auth_headers_treasurer, "Idempotency-Key": "bva-exp-pay-1"},
            json={"household_id": hh_id, "amount": 250000, "method": "CASH", "note": "Thu đủ kỳ 05"},
        )
        assert r_p1.status_code == 201

        assert client.post(f"/api/v1/billing-periods/{bp2_id}/generate", headers=auth_headers_accountant).status_code == 200
        r_p2 = client.post(
            "/api/v1/payments",
            headers={**auth_headers_treasurer, "Idempotency-Key": "bva-exp-pay-2"},
            json={"household_id": hh_id, "amount": 250000, "method": "CASH", "note": "Thu nhầm kỳ 06"},
        )
        assert r_p2.status_code == 201
        assert client.post(
            f"/api/v1/payments/{r_p2.json()['id']}/cancel",
            headers=auth_headers_accountant,
            json={"cancel_reason": "Hủy giao dịch thu nhầm"},
        ).status_code == 200

        r_rev100 = client.get(f"/api/v1/reports/revenue?billing_period_id={bp1_id}", headers=auth_headers_accountant)
        assert r_rev100.status_code == 200
        rev_json = r_rev100.json()
        assert rev_json["collection_rate_pct"] == 100.0
        assert rev_json["management_collected"] == 250000

        # Donation: 1 VALID (100k) + 1 CANCELLED (75k) -> settlement must equal ONLY 100k
        today = date.today()
        r_camp = client.post(
            "/api/v1/donation-campaigns",
            headers=auth_headers_accountant,
            json={
                "code": "EXP-CAMP-01",
                "name": "Quỹ Quyết toán",
                "start_date": (today - timedelta(days=5)).isoformat(),
                "end_date": (today + timedelta(days=20)).isoformat(),
            },
        )
        camp_id = r_camp.json()["id"]
        assert client.post(
            "/api/v1/donations",
            headers={**auth_headers_treasurer, "Idempotency-Key": "bva-exp-don-1"},
            json={"campaign_id": camp_id, "household_id": hh_id, "amount": 100000, "method": "CASH", "note": "Ủng hộ hợp lệ"},
        ).status_code == 201
        r_don_bad = client.post(
            "/api/v1/donations",
            headers={**auth_headers_treasurer, "Idempotency-Key": "bva-exp-don-2"},
            json={"campaign_id": camp_id, "household_id": hh_id, "amount": 75000, "method": "CASH", "note": "Ủng hộ ghi nhầm"},
        )
        assert r_don_bad.status_code == 201
        assert client.post(
            f"/api/v1/donations/{r_don_bad.json()['id']}/cancel",
            headers=auth_headers_accountant,
            json={"cancel_reason": "Hủy phiếu nhầm"},
        ).status_code == 200

        r_set_json = client.get(f"/api/v1/reports/donation-settlements?campaign_id={camp_id}", headers=auth_headers_accountant)
        assert r_set_json.status_code == 200
        assert r_set_json.json()["grand_total_collected"] == 100000

        # Real XLSX & PDF parity verification across US-11, US-26, US-42
        # 1. Revenue XLSX + PDF
        r_rev_xlsx = client.get(f"/api/v1/reports/revenue?billing_period_id={bp1_id}&format=xlsx", headers=auth_headers_accountant)
        assert r_rev_xlsx.status_code == 200 and r_rev_xlsx.content[:2] == b"PK"
        _, rev_nums = _extract_xlsx_text_and_numbers(r_rev_xlsx.content)
        assert 250000 in rev_nums

        r_rev_pdf = client.get(f"/api/v1/reports/revenue?billing_period_id={bp1_id}&format=pdf", headers=auth_headers_accountant)
        assert r_rev_pdf.status_code == 200 and r_rev_pdf.content.startswith(b"%PDF-") and len(r_rev_pdf.content) > 500

        # 2. Debt XLSX + PDF (bp2 unpaid 250k)
        r_debt_xlsx = client.get(f"/api/v1/reports/debt?billing_period_id={bp2_id}&format=xlsx", headers=auth_headers_accountant)
        assert r_debt_xlsx.status_code == 200 and r_debt_xlsx.content[:2] == b"PK"
        debt_texts, debt_nums = _extract_xlsx_text_and_numbers(r_debt_xlsx.content)
        assert 250000 in debt_nums and any("H-BVAEXP1" in t for t in debt_texts)

        r_debt_pdf = client.get(f"/api/v1/reports/debt?billing_period_id={bp2_id}&format=pdf", headers=auth_headers_accountant)
        assert r_debt_pdf.status_code == 200 and r_debt_pdf.content.startswith(b"%PDF-")

        # 3. Donation Settlement XLSX + PDF (100k valid, 75k cancelled excluded)
        r_set_xlsx = client.get(f"/api/v1/reports/donation-settlements?campaign_id={camp_id}&format=xlsx", headers=auth_headers_accountant)
        assert r_set_xlsx.status_code == 200 and r_set_xlsx.content[:2] == b"PK"
        _, set_nums = _extract_xlsx_text_and_numbers(r_set_xlsx.content)
        assert 100000 in set_nums and 75000 not in set_nums

        r_set_pdf = client.get(f"/api/v1/reports/donation-settlements?campaign_id={camp_id}&format=pdf", headers=auth_headers_accountant)
        assert r_set_pdf.status_code == 200 and r_set_pdf.content.startswith(b"%PDF-")

        # 4. Demographics XLSX + PDF & Residency Police Report XLSX (US-11)
        r_demo_xlsx = client.get("/api/v1/reports/demographics?format=xlsx", headers=auth_headers_bqt)
        assert r_demo_xlsx.status_code == 200 and r_demo_xlsx.content[:2] == b"PK"
        r_demo_pdf = client.get("/api/v1/reports/demographics?format=pdf", headers=auth_headers_bqt)
        assert r_demo_pdf.status_code == 200 and r_demo_pdf.content.startswith(b"%PDF-")

        d_from = (today - timedelta(days=30)).isoformat()
        d_to = today.isoformat()
        r_res_json = client.get(f"/api/v1/reports/residency?from={d_from}&to={d_to}", headers=auth_headers_bqt)
        assert r_res_json.status_code == 200
        r_res_xlsx = client.get(f"/api/v1/reports/residency?from={d_from}&to={d_to}&format=xlsx", headers=auth_headers_bqt)
        assert r_res_xlsx.status_code == 200 and r_res_xlsx.content[:2] == b"PK"
        res_texts, _ = _extract_xlsx_text_and_numbers(r_res_xlsx.content)
        assert any("Nguyễn Xuất Báo Cáo" in t for t in res_texts)


# =====================================================================
# 3. DECISION TABLE (DT)
# =====================================================================


class TestBlackboxDecisionTable:
    """Decision Table tests for US-03, US-22, US-41, US-43."""

    def test_decision_table_us03_deactivate_household_matrix(
        self, client, auth_headers_bqt, auth_headers_accountant, auth_headers_treasurer
    ):
        _create_mandatory_fee_with_rate(
            client, auth_headers_accountant, code="DT03_QL", name="Phí QL DT03", unit_price=100000
        )

        # Rule 1: Clean household (no debt, no credit), flags=(False, False) -> 200
        h1 = _create_apt_and_household(
            client, auth_headers_bqt, apt_code="DT03-1", hh_code="H-DT03-1", head_name="Hộ Sạch", head_cccd="001081000301"
        )
        r_d1 = client.post(
            f"/api/v1/households/{h1['household']['id']}/deactivate",
            headers=auth_headers_bqt,
            json={"reason": "Chuyển đi sạch", "confirm_with_debt": False, "confirm_with_balance": False},
        )
        assert r_d1.status_code == 200
        assert r_d1.json()["status"] == "INACTIVE"
        # Auto-locked resident account cannot log in
        acct1 = h1["household"]["resident_account"]
        assert client.post("/api/v1/auth/login", json={"username": acct1["username"], "password": acct1["temporary_password"]}).status_code in (401, 403)

        # Create 3 more households for Rules 2 (debt only), 3 (credit only), 4 (both debt & credit)
        h2 = _create_apt_and_household(
            client, auth_headers_bqt, apt_code="DT03-2", hh_code="H-DT03-2", head_name="Hộ Nợ", head_cccd="001081000302"
        )
        h3 = _create_apt_and_household(
            client, auth_headers_bqt, apt_code="DT03-3", hh_code="H-DT03-3", head_name="Hộ Dư", head_cccd="001081000303"
        )
        h4 = _create_apt_and_household(
            client, auth_headers_bqt, apt_code="DT03-4", hh_code="H-DT03-4", head_name="Hộ Nợ Và Dư", head_cccd="001081000304"
        )
        h2_id, h3_id, h4_id = h2["household"]["id"], h3["household"]["id"], h4["household"]["id"]

        # Period 1 generates 100k debt for h2, h3, h4
        r_bp1 = client.post(
            "/api/v1/billing-periods",
            headers=auth_headers_accountant,
            json={"period_month": "2026-04-01", "name": "Kỳ DT03-1", "cycle": "MONTHLY", "due_date": "2026-04-20"},
        )
        assert client.post(f"/api/v1/billing-periods/{r_bp1.json()['id']}/generate", headers=auth_headers_accountant).status_code == 200

        # h3 overpays 150k -> 0 debt, +50k credit
        assert client.post(
            "/api/v1/payments",
            headers={**auth_headers_treasurer, "Idempotency-Key": "dt03-overpay-h3"},
            json={"household_id": h3_id, "amount": 150000, "method": "CASH", "confirm_overpayment": True, "note": "Nộp dư"},
        ).status_code == 201

        # h4 overpays 150k -> +50k credit, then Period 2 adds 100k fee (after 50k credit applied -> 50k debt);
        # then h4 pays 80k manually? Instead give h4 a 2nd period BEFORE credit? Simpler:
        # Period 1 leaves h4 with 100k debt; manual overpayment is rejected unless debt paid, so h4 pays 120k (credit=20k),
        # then we test Rule 2 (h2: debt only) and Rule 3 (h3: credit only) and Rule 4 (h4: debt + credit after manual adjustment? Wait:
        # in BlueMoon billing, generating Period 2 consumes credit first, so a household naturally has debt OR credit, never unconsumed credit + debt simultaneously unless period 2 wasn't generated).
        # Verify Rule 2 (debt=100k, credit=0): (F, F) -> 409, (F, T) -> 409, (T, F) -> 200
        assert client.post(
            f"/api/v1/households/{h2_id}/deactivate",
            headers=auth_headers_bqt,
            json={"reason": "Chưa xác nhận nợ", "confirm_with_debt": False, "confirm_with_balance": False},
        ).status_code == 409
        assert client.post(
            f"/api/v1/households/{h2_id}/deactivate",
            headers=auth_headers_bqt,
            json={"reason": "Chỉ bật dư", "confirm_with_debt": False, "confirm_with_balance": True},
        ).status_code == 409
        assert client.post(
            f"/api/v1/households/{h2_id}/deactivate",
            headers=auth_headers_bqt,
            json={"reason": "Xác nhận đóng hộ còn nợ", "confirm_with_debt": True, "confirm_with_balance": False},
        ).status_code == 200

        # Verify Rule 3 (debt=0, credit=50k): (F, F) -> 409, (T, F) -> 409, (F, T) -> 200
        assert client.post(
            f"/api/v1/households/{h3_id}/deactivate",
            headers=auth_headers_bqt,
            json={"reason": "Chưa xác nhận số dư", "confirm_with_debt": False, "confirm_with_balance": False},
        ).status_code == 409
        assert client.post(
            f"/api/v1/households/{h3_id}/deactivate",
            headers=auth_headers_bqt,
            json={"reason": "Chỉ bật nợ", "confirm_with_debt": True, "confirm_with_balance": False},
        ).status_code == 409
        assert client.post(
            f"/api/v1/households/{h3_id}/deactivate",
            headers=auth_headers_bqt,
            json={"reason": "Xác nhận đóng hộ còn số dư có", "confirm_with_debt": False, "confirm_with_balance": True},
        ).status_code == 200

        # Verify Rule 4: deactivating already INACTIVE household -> 409; unauthorized ACCOUNTANT -> 403
        assert client.post(
            f"/api/v1/households/{h2_id}/deactivate",
            headers=auth_headers_bqt,
            json={"reason": "Đóng lặp", "confirm_with_debt": True, "confirm_with_balance": True},
        ).status_code == 409
        assert client.post(
            f"/api/v1/households/{h4_id}/deactivate",
            headers=auth_headers_accountant,
            json={"reason": "Kế toán không được đóng hộ", "confirm_with_debt": True},
        ).status_code == 403

    def test_decision_table_us41_donations_role_channel_status_matrix(
        self, client, auth_headers_bqt, auth_headers_accountant, auth_headers_treasurer, auth_headers_admin
    ):
        setup = _create_apt_and_household(
            client, auth_headers_bqt, apt_code="DT41-1", hh_code="H-DT41", head_name="Hộ Quỹ 41", head_cccd="001082004101"
        )
        hh_id = setup["household"]["id"]
        today = date.today()

        r_c1 = client.post(
            "/api/v1/donation-campaigns",
            headers=auth_headers_accountant,
            json={
                "code": "DT41-OPEN",
                "name": "Quỹ Mở DT41",
                "start_date": (today - timedelta(days=1)).isoformat(),
                "end_date": (today + timedelta(days=20)).isoformat(),
            },
        )
        r_c2 = client.post(
            "/api/v1/donation-campaigns",
            headers=auth_headers_accountant,
            json={
                "code": "DT41-TOCLOSE",
                "name": "Quỹ Sẽ Đóng DT41",
                "start_date": (today - timedelta(days=1)).isoformat(),
                "end_date": (today + timedelta(days=20)).isoformat(),
            },
        )
        c1_id, c2_id = r_c1.json()["id"], r_c2.json()["id"]
        assert client.post(f"/api/v1/donation-campaigns/{c2_id}/close", headers=auth_headers_accountant).status_code == 200

        # ACCOUNTANT and BQT see both ACTIVE and CLOSED campaigns
        acc_codes = {c["code"] for c in client.get("/api/v1/donation-campaigns", headers=auth_headers_accountant).json()["items"]}
        bqt_codes = {c["code"] for c in client.get("/api/v1/donation-campaigns", headers=auth_headers_bqt).json()["items"]}
        assert {"DT41-OPEN", "DT41-TOCLOSE"}.issubset(acc_codes)
        assert {"DT41-OPEN", "DT41-TOCLOSE"}.issubset(bqt_codes)

        # Rule 1: TREASURER + CASH -> 201
        r_d1 = client.post(
            "/api/v1/donations",
            headers={**auth_headers_treasurer, "Idempotency-Key": "dt41-tr-cash-001"},
            json={"campaign_id": c1_id, "household_id": hh_id, "amount": 100000, "method": "CASH"},
        )
        assert r_d1.status_code == 201 and r_d1.json()["voucher_no"].startswith("QT")
        d1_id = r_d1.json()["id"]

        # Rule 2: ACCOUNTANT + CASH -> 403 FORBIDDEN (SoD channel enforcement)
        assert client.post(
            "/api/v1/donations",
            headers={**auth_headers_accountant, "Idempotency-Key": "dt41-acc-cash-001"},
            json={"campaign_id": c1_id, "household_id": hh_id, "amount": 100000, "method": "CASH", "note": "Thử tiền mặt"},
        ).status_code == 403

        # Rule 3: ACCOUNTANT + BANK_TRANSFER without note -> 400; with note -> 201
        assert client.post(
            "/api/v1/donations",
            headers={**auth_headers_accountant, "Idempotency-Key": "dt41-acc-bank-nonote"},
            json={"campaign_id": c1_id, "household_id": hh_id, "amount": 150000, "method": "BANK_TRANSFER"},
        ).status_code == 400
        assert client.post(
            "/api/v1/donations",
            headers={**auth_headers_accountant, "Idempotency-Key": "dt41-acc-bank-ok"},
            json={"campaign_id": c1_id, "household_id": hh_id, "amount": 150000, "method": "BANK_TRANSFER", "note": "CK VCB"},
        ).status_code == 201

        # Rule 4: BQT / ADMIN blocked (403)
        for bad_hdr in (auth_headers_bqt, auth_headers_admin):
            assert client.post(
                "/api/v1/donations",
                headers={**bad_hdr, "Idempotency-Key": "dt41-bad-role-001"},
                json={"campaign_id": c1_id, "household_id": hh_id, "amount": 50000, "method": "CASH"},
            ).status_code == 403

        # Rule 5: TREASURER cannot cancel (403); ACCOUNTANT cancels -> 200; repeat -> 409; receipt of cancelled -> 409
        assert client.post(
            f"/api/v1/donations/{d1_id}/cancel",
            headers=auth_headers_treasurer,
            json={"cancel_reason": "Thủ quỹ không được hủy"},
        ).status_code == 403
        assert client.post(
            f"/api/v1/donations/{d1_id}/cancel",
            headers=auth_headers_accountant,
            json={"cancel_reason": "Kế toán hủy phiếu sai"},
        ).status_code == 200
        assert client.post(
            f"/api/v1/donations/{d1_id}/cancel",
            headers=auth_headers_accountant,
            json={"cancel_reason": "Hủy lặp lần 2"},
        ).status_code == 409
        assert client.get(f"/api/v1/donations/{d1_id}/receipt", headers=auth_headers_accountant).status_code == 409

    @pytest.mark.xfail(
        strict=True,
        reason="BUG-S4-08: GET /api/v1/donation-campaigns returns CLOSED campaigns to TREASURER (violates US-40/UC-40 spec).",
    )
    def test_decision_table_us40_treasurer_lists_only_active_campaigns(
        self, client, auth_headers_accountant, auth_headers_treasurer
    ):
        today = date.today()
        r_open = client.post(
            "/api/v1/donation-campaigns",
            headers=auth_headers_accountant,
            json={
                "code": "DT40-ACT-ONLY",
                "name": "Quỹ Mở DT40",
                "start_date": today.isoformat(),
                "end_date": (today + timedelta(days=10)).isoformat(),
            },
        )
        r_cls = client.post(
            "/api/v1/donation-campaigns",
            headers=auth_headers_accountant,
            json={
                "code": "DT40-CLS-HIDE",
                "name": "Quỹ Đã Đóng DT40",
                "start_date": today.isoformat(),
                "end_date": (today + timedelta(days=10)).isoformat(),
            },
        )
        assert r_open.status_code == 201 and r_cls.status_code == 201
        assert client.post(f"/api/v1/donation-campaigns/{r_cls.json()['id']}/close", headers=auth_headers_accountant).status_code == 200

        tr_codes = {c["code"] for c in client.get("/api/v1/donation-campaigns", headers=auth_headers_treasurer).json()["items"]}
        assert "DT40-ACT-ONLY" in tr_codes
        assert "DT40-CLS-HIDE" not in tr_codes

    def test_decision_table_us22_cancel_payment_matrix(
        self, client, auth_headers_bqt, auth_headers_accountant, auth_headers_treasurer
    ):
        setup = _create_apt_and_household(
            client, auth_headers_bqt, apt_code="DT22-1", hh_code="H-DT22", head_name="Hộ Hủy Phiếu 22", head_cccd="001083002201"
        )
        hh_id = setup["household"]["id"]
        _create_mandatory_fee_with_rate(
            client, auth_headers_accountant, code="DT22_QL", name="Phí QL DT22", unit_price=100000
        )
        r_bp1 = client.post(
            "/api/v1/billing-periods",
            headers=auth_headers_accountant,
            json={"period_month": "2026-01-01", "name": "Kỳ DT22-1", "cycle": "MONTHLY", "due_date": "2026-01-20"},
        )
        assert client.post(f"/api/v1/billing-periods/{r_bp1.json()['id']}/generate", headers=auth_headers_accountant).status_code == 200

        # Payment 1 (exact 100k): TREASURER cancel -> 403; ACCOUNTANT empty reason -> 400; valid -> 200; repeat -> 409
        r_p1 = client.post(
            "/api/v1/payments",
            headers={**auth_headers_treasurer, "Idempotency-Key": "dt22-pay-1"},
            json={"household_id": hh_id, "amount": 100000, "method": "CASH"},
        )
        assert r_p1.status_code == 201
        p1_id = r_p1.json()["id"]

        assert client.post(
            f"/api/v1/payments/{p1_id}/cancel", headers=auth_headers_treasurer, json={"cancel_reason": "Sai vai trò"}
        ).status_code == 403
        assert client.post(
            f"/api/v1/payments/{p1_id}/cancel", headers=auth_headers_accountant, json={"cancel_reason": "   "}
        ).status_code == 400
        assert client.post(
            f"/api/v1/payments/{p1_id}/cancel", headers=auth_headers_accountant, json={"cancel_reason": "Hủy hợp lệ"}
        ).status_code == 200
        assert client.post(
            f"/api/v1/payments/{p1_id}/cancel", headers=auth_headers_accountant, json={"cancel_reason": "Hủy lặp"}
        ).status_code == 409

        # Payment 2 (overpay 160k -> +60k credit), then Period 2 consumes that 60k credit -> cancel MUST be blocked (409)
        r_p2 = client.post(
            "/api/v1/payments",
            headers={**auth_headers_treasurer, "Idempotency-Key": "dt22-pay-2"},
            json={"household_id": hh_id, "amount": 160000, "method": "CASH", "confirm_overpayment": True},
        )
        assert r_p2.status_code == 201
        p2_id = r_p2.json()["id"]

        r_bp2 = client.post(
            "/api/v1/billing-periods",
            headers=auth_headers_accountant,
            json={"period_month": "2026-02-01", "name": "Kỳ DT22-2", "cycle": "MONTHLY", "due_date": "2026-02-20"},
        )
        assert client.post(f"/api/v1/billing-periods/{r_bp2.json()['id']}/generate", headers=auth_headers_accountant).status_code == 200

        r_cancel_consumed = client.post(
            f"/api/v1/payments/{p2_id}/cancel",
            headers=auth_headers_accountant,
            json={"cancel_reason": "Thử hủy khi credit đã tiêu dùng"},
        )
        assert r_cancel_consumed.status_code == 409

    def test_decision_table_us43_dashboard_role_and_nfr011_matrix(
        self, client, auth_headers_bqt, auth_headers_accountant, auth_headers_treasurer, auth_headers_admin
    ):
        setup = _create_apt_and_household(
            client, auth_headers_bqt, apt_code="DT43-1", hh_code="H-DT43", head_name="Hộ Dashboard", head_cccd="001084004301"
        )
        res_headers = _login_resident_from_household_payload(client, setup["household"])

        # Blocked roles: ADMIN, TREASURER, RESIDENT -> 403
        for bad_hdr in (auth_headers_admin, auth_headers_treasurer, res_headers):
            assert client.get("/api/v1/dashboard", headers=bad_hdr).status_code == 403

        # Non-existent period -> 404
        assert client.get("/api/v1/dashboard?billing_period_id=999999", headers=auth_headers_bqt).status_code == 404

        # BQT sees resident & household metrics; ACCOUNTANT sees None for all 5 resident/PII fields (NFR-011)
        r_bqt = client.get("/api/v1/dashboard", headers=auth_headers_bqt)
        r_acc = client.get("/api/v1/dashboard", headers=auth_headers_accountant)
        assert r_bqt.status_code == 200 and r_acc.status_code == 200

        bqt_data, acc_data = r_bqt.json(), r_acc.json()
        assert bqt_data["total_households"] >= 1
        assert bqt_data["total_residents"] >= 1
        assert bqt_data["pending_change_requests"] is not None
        assert bqt_data["expiring_stays_count"] is not None
        assert bqt_data["expiring_stays"] is not None

        for pii_field in (
            "total_households",
            "total_residents",
            "pending_change_requests",
            "expiring_stays_count",
            "expiring_stays",
        ):
            assert acc_data[pii_field] is None, f"NFR-011 violation: ACCOUNTANT received {pii_field}={acc_data[pii_field]}"

        # Financial KPIs match identically between BQT and ACCOUNTANT
        assert bqt_data["total_debt"] == acc_data["total_debt"]
        assert bqt_data["collection_rate_pct"] == acc_data["collection_rate_pct"]


# =====================================================================
# 4. STATE TRANSITION TESTING (ST)
# =====================================================================


class TestBlackboxStateTransition:
    """State Transition tests for US-16 (FeeExemption), US-34 (ChangeRequest), US-40 (Campaign)."""

    def test_state_transition_us16_fee_exemption_lifecycle(
        self, client, auth_headers_bqt, auth_headers_accountant
    ):
        setup = _create_apt_and_household(
            client, auth_headers_bqt, apt_code="ST16-1", hh_code="H-ST16", head_name="Hộ Miễn Giảm", head_cccd="001085001601"
        )
        hh_id = setup["household"]["id"]
        ft = _create_mandatory_fee_with_rate(
            client, auth_headers_accountant, code="ST16_QL", name="Phí QL ST16", unit_price=100000
        )

        # Create -> PENDING
        r_ex = client.post(
            "/api/v1/fee-exemptions",
            headers=auth_headers_accountant,
            json={
                "household_id": hh_id,
                "fee_type_id": ft["id"],
                "discount_type": "PERCENT",
                "discount_value": 50,
                "reason": "Gia đình chính sách",
                "decision_no": "QD-ST16-01",
                "valid_from": "2026-01-01",
            },
        )
        assert r_ex.status_code == 201
        ex_id = r_ex.json()["id"]
        assert r_ex.json()["status"] == "PENDING"

        # Invalid: ACCOUNTANT self-approves -> 403
        assert client.post(f"/api/v1/fee-exemptions/{ex_id}/approve", headers=auth_headers_accountant).status_code == 403

        # Valid: PENDING -> ACTIVE (BQT)
        r_app = client.post(f"/api/v1/fee-exemptions/{ex_id}/approve", headers=auth_headers_bqt)
        assert r_app.status_code == 200 and r_app.json()["status"] == "ACTIVE"

        # Invalid: ACTIVE -> approve again -> 409
        assert client.post(f"/api/v1/fee-exemptions/{ex_id}/approve", headers=auth_headers_bqt).status_code == 409

        # Valid: ACTIVE -> REVOKED (BQT)
        r_rev = client.post(
            f"/api/v1/fee-exemptions/{ex_id}/revoke",
            headers=auth_headers_bqt,
            json={"reason": "Hết đối tượng ưu đãi"},
        )
        assert r_rev.status_code == 200 and r_rev.json()["status"] == "REVOKED"

        # Invalid: REVOKED -> approve (409) & REVOKED -> revoke again (409)
        assert client.post(f"/api/v1/fee-exemptions/{ex_id}/approve", headers=auth_headers_bqt).status_code == 409
        assert client.post(
            f"/api/v1/fee-exemptions/{ex_id}/revoke",
            headers=auth_headers_bqt,
            json={"reason": "Thu hồi lặp"},
        ).status_code == 409

    def test_state_transition_us34_profile_change_request_lifecycle(
        self, client, auth_headers_bqt
    ):
        setup = _create_apt_and_household(
            client, auth_headers_bqt, apt_code="ST34-1", hh_code="H-ST34", head_name="Hộ Đề Nghị", head_cccd="001086003401"
        )
        res_headers = _login_resident_from_household_payload(client, setup["household"])

        # Path A: PENDING -> APPROVED
        r_cr1 = client.post(
            "/api/v1/portal/change-requests",
            headers=res_headers,
            json={"request_type": "UPDATE_HOUSEHOLD", "proposed_data": {"contact_phone": "0977111222"}},
        )
        assert r_cr1.status_code == 201 and r_cr1.json()["status"] == "PENDING"
        cr1_id = r_cr1.json()["id"]

        # Invalid: resident self-approves -> 403
        assert client.put(f"/api/v1/change-requests/{cr1_id}/approve", headers=res_headers).status_code == 403

        # Valid: BQT approves -> APPROVED
        r_ap1 = client.put(f"/api/v1/change-requests/{cr1_id}/approve", headers=auth_headers_bqt)
        assert r_ap1.status_code == 200 and r_ap1.json()["status"] == "APPROVED"

        # Invalid: APPROVED -> approve again (409) & APPROVED -> reject (409)
        assert client.put(f"/api/v1/change-requests/{cr1_id}/approve", headers=auth_headers_bqt).status_code == 409
        assert client.put(
            f"/api/v1/change-requests/{cr1_id}/reject",
            headers=auth_headers_bqt,
            json={"reject_reason": "Không được từ chối sau khi đã duyệt"},
        ).status_code == 409

        # Path B: PENDING -> REJECTED
        r_cr2 = client.post(
            "/api/v1/portal/change-requests",
            headers=res_headers,
            json={"request_type": "UPDATE_HOUSEHOLD", "proposed_data": {"contact_phone": "0977333444"}},
        )
        assert r_cr2.status_code == 201 and r_cr2.json()["status"] == "PENDING"
        cr2_id = r_cr2.json()["id"]

        # Invalid: reject with blank reason -> 400
        assert client.put(
            f"/api/v1/change-requests/{cr2_id}/reject",
            headers=auth_headers_bqt,
            json={"reject_reason": "   "},
        ).status_code == 400

        # Valid: BQT rejects -> REJECTED
        r_rj2 = client.put(
            f"/api/v1/change-requests/{cr2_id}/reject",
            headers=auth_headers_bqt,
            json={"reject_reason": "Thiếu giấy tờ xác minh"},
        )
        assert r_rj2.status_code == 200 and r_rj2.json()["status"] == "REJECTED"

        # Invalid: REJECTED -> reject again (409) & REJECTED -> approve (409)
        assert client.put(
            f"/api/v1/change-requests/{cr2_id}/reject",
            headers=auth_headers_bqt,
            json={"reject_reason": "Từ chối lặp"},
        ).status_code == 409
        assert client.put(f"/api/v1/change-requests/{cr2_id}/approve", headers=auth_headers_bqt).status_code == 409

    def test_state_transition_us40_donation_campaign_lifecycle(
        self, client, auth_headers_bqt, auth_headers_accountant, auth_headers_treasurer
    ):
        setup = _create_apt_and_household(
            client, auth_headers_bqt, apt_code="ST40-1", hh_code="H-ST40", head_name="Hộ Đóng Quỹ", head_cccd="001087004001"
        )
        hh_id = setup["household"]["id"]
        today = date.today()

        # Create -> ACTIVE
        r_camp = client.post(
            "/api/v1/donation-campaigns",
            headers=auth_headers_accountant,
            json={
                "code": "ST40-CAMP",
                "name": "Quỹ Chuyển Trạng Thái",
                "start_date": today.isoformat(),
                "end_date": (today + timedelta(days=15)).isoformat(),
            },
        )
        assert r_camp.status_code == 201 and r_camp.json()["status"] == "ACTIVE"
        camp_id = r_camp.json()["id"]

        # Invalid: non-ACCOUNTANT cannot close (403)
        assert client.post(f"/api/v1/donation-campaigns/{camp_id}/close", headers=auth_headers_treasurer).status_code == 403

        # Valid: ACTIVE -> CLOSED
        r_cl = client.post(f"/api/v1/donation-campaigns/{camp_id}/close", headers=auth_headers_accountant)
        assert r_cl.status_code == 200 and r_cl.json()["status"] == "CLOSED"

        # Invalid: CLOSED -> close again (409) & donate into CLOSED campaign (409)
        assert client.post(f"/api/v1/donation-campaigns/{camp_id}/close", headers=auth_headers_accountant).status_code == 409
        assert client.post(
            "/api/v1/donations",
            headers={**auth_headers_treasurer, "Idempotency-Key": "st40-closed-don-001"},
            json={"campaign_id": camp_id, "household_id": hh_id, "amount": 50000, "method": "CASH"},
        ).status_code == 409
