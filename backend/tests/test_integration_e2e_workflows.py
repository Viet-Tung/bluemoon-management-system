"""
Tier 3 — Cross-Module End-to-End Integration Tests (System Integration Testing - SIT).

Author Role: [QA Agent, Backend Developer, Team]
Scope: 6 luồng nghiệp vụ liên module khép kín qua HTTP API thực tế (/api/v1/auth/login -> thao tác đa vai trò ->
       đối chiếu sổ cái/hóa đơn/cổng cư dân/AuditLog -> xuất và parse nội dung XLSX/PDF thực tế),
       KHÔNG dùng ORM seeding cho dữ liệu nghiệp vụ (chỉ dùng tài khoản nền tảng sẵn có).
"""

from datetime import date, datetime, timedelta, timezone
import io
import re
from typing import Dict

from openpyxl import Workbook, load_workbook

from app.core.security import decode_access_token


_BL_RE = re.compile(r"^BL\d{8,}$")
_TH_RE = re.compile(r"^TH\d{8,}$")
_QT_RE = re.compile(r"^QT\d{8,}$")


def _api_login(client, username: str, password: str) -> tuple[Dict[str, str], dict]:
    """Đăng nhập qua API thực tế và trả về (Authorization headers, response JSON)."""
    resp = client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": password},
    )
    assert resp.status_code == 200, f"Login failed for {username}: {resp.status_code} {resp.text}"
    body = resp.json()
    headers = {"Authorization": f"Bearer {body['token']}"}
    return headers, body


def _onboard_resident_login(
    client, resident_account: dict, new_password: str = "ResidentPass@2026"
) -> Dict[str, str]:
    """Đăng nhập lần đầu bằng mật khẩu tạm, đổi mật khẩu (D-12 / AC-29.1) và trả về token sạch."""
    tmp_hdr, login_tmp = _api_login(
        client, resident_account["username"], resident_account["temporary_password"]
    )
    assert login_tmp["user"]["must_change_password"] is True
    r_chpw = client.post(
        "/api/v1/auth/change-password",
        json={"old_password": resident_account["temporary_password"], "new_password": new_password},
        headers=tmp_hdr,
    )
    assert r_chpw.status_code == 204
    res_hdr, login_after = _api_login(client, resident_account["username"], new_password)
    assert login_after["user"]["must_change_password"] is False
    return res_hdr


def _make_import_xlsx(rows: list[list]) -> bytes:
    """Tạo file Excel (.xlsx) chuẩn cột DOC-01 để kiểm thử API Import."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Residents"
    ws.append([
        "Mã căn hộ",
        "Tầng",
        "Diện tích (m2)",
        "Địa chỉ căn hộ",
        "Mã hộ gia đình",
        "SĐT liên hệ",
        "Email liên hệ",
        "Họ và tên",
        "Ngày sinh",
        "Giới tính",
        "Số CCCD",
        "Lý do chưa có CCCD",
        "Địa chỉ thường trú",
        "Quan hệ với chủ hộ",
        "Là chủ hộ",
    ])
    for r in rows:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _create_apt_and_household(
    client,
    bqt_headers: Dict[str, str],
    *,
    apt_code: str,
    floor: int,
    area_m2: float,
    hh_code: str,
    head_name: str,
    head_cccd: str,
    head_dob: str = "1986-05-15",
    phone: str = "0901000111",
) -> dict:
    """Khởi tạo 1 căn hộ + 1 hộ gia đình thuần qua HTTP API (chức năng BQT)."""
    r_apt = client.post(
        "/api/v1/apartments",
        json={
            "code": apt_code,
            "address": f"Tòa S1 - Tầng {floor} - {apt_code}",
            "floor": floor,
            "area_m2": area_m2,
        },
        headers=bqt_headers,
    )
    assert r_apt.status_code == 201, r_apt.text
    apt = r_apt.json()

    r_hh = client.post(
        "/api/v1/households",
        json={
            "household_code": hh_code,
            "apartment_id": apt["id"],
            "occupancy_start_date": "2026-01-01",
            "contact_phone": phone,
            "contact_email": f"{hh_code.lower()}@bluemoon.local",
            "head": {
                "full_name": head_name,
                "date_of_birth": head_dob,
                "gender": "NAM",
                "cccd": head_cccd,
                "permanent_address": f"Bluemoon {apt_code}",
                "phone": phone,
                "relationship_to_head": "CHỦ HỘ",
                "is_head": True,
            },
        },
        headers=bqt_headers,
    )
    assert r_hh.status_code == 201, r_hh.text
    return r_hh.json()


class TestCrossModuleE2EWorkflows:
    """6 kịch bản Integration Test E2E xuyên suốt nhiều module thông qua REST API thực tế."""

    def test_e2e_01_import_resident_onboarding_vehicles_residency_portal_doc03_search(self, client):
        """
        E2E-01: BQT Import Excel (preview -> commit) -> cấp tài khoản cư dân -> cư dân đổi mật khẩu lần đầu ->
                đăng ký phương tiện + tạm trú/tạm vắng -> tải minh chứng & gửi Change Request -> BQT duyệt ->
                xuất DOC-03 XLSX/PDF & kiểm tra Search NFR-011 phân quyền đa vai trò.
        """
        today = date.today()
        child_dob = (today - timedelta(days=365 * 6)).isoformat()

        bqt_headers, _ = _api_login(client, "bqt_test", "BqtPass123!")
        acc_headers, _ = _api_login(client, "accountant_test", "AccPass123!")

        xlsx_bytes = _make_import_xlsx([
            [
                "E2E-A101", 1, 80.5, "Tầng 1 Bluemoon", "HO-E2E-01",
                "0911222333", "e2e01@bluemoon.local", "Nguyễn Văn An",
                "1985-04-12", "NAM", "001085001122", None,
                "Phường Mỗ Lao, Hà Đông", "CHỦ HỘ", "CÓ",
            ],
            [
                "E2E-A101", 1, 80.5, "Tầng 1 Bluemoon", "HO-E2E-01",
                "0911222333", "e2e01@bluemoon.local", "Nguyễn Bé Bình",
                child_dob, "NAM", None, "Dưới 14 tuổi chưa cấp CCCD",
                "Phường Mỗ Lao, Hà Đông", "CON", "KHÔNG",
            ],
        ])

        # 1. Preview & Commit Import Excel
        r_prev = client.post(
            "/api/v1/import/excel/preview",
            files={"file": ("residents_e2e.xlsx", xlsx_bytes, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            headers=bqt_headers,
        )
        assert r_prev.status_code == 200
        prev = r_prev.json()
        assert prev["total_rows"] == 2 and prev["valid_rows"] == 2 and prev["error_rows"] == 0

        r_imp = client.post(
            "/api/v1/import/excel",
            files={"file": ("residents_e2e.xlsx", xlsx_bytes, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            headers=bqt_headers,
        )
        assert r_imp.status_code == 200
        imp = r_imp.json()
        assert imp["imported_rows"] == 2 and imp["households_created"] == 1 and imp["residents_created"] == 2
        assert len(imp["created_accounts"]) == 1
        acc_info = imp["created_accounts"][0]

        # 2. Cư dân mới đăng nhập -> bắt buộc đổi mật khẩu -> thu hồi token khi logout -> đăng nhập lại
        res_hdr_tmp, res_login_tmp = _api_login(client, acc_info["username"], acc_info["temporary_password"])
        assert res_login_tmp["user"]["must_change_password"] is True

        r_chpw = client.post(
            "/api/v1/auth/change-password",
            json={"old_password": acc_info["temporary_password"], "new_password": "NewResPass@2026"},
            headers=res_hdr_tmp,
        )
        assert r_chpw.status_code == 204
        assert client.post("/api/v1/auth/logout", headers=res_hdr_tmp).status_code == 204
        assert client.get("/api/v1/auth/me", headers=res_hdr_tmp).status_code == 401

        res_hdr, res_login = _api_login(client, acc_info["username"], "NewResPass@2026")
        assert res_login["user"]["must_change_password"] is False
        hh_id = res_login["user"]["household_id"]

        # Lấy thông tin hộ/căn hộ/chủ hộ qua API
        r_portal_init = client.get("/api/v1/portal/household", headers=res_hdr)
        assert r_portal_init.status_code == 200
        p_init = r_portal_init.json()
        apt_id = p_init["household"]["apartment_id"]
        head_res = next(r for r in p_init["residents"] if r["is_head"])

        # 3. Đăng ký 2 xe đạp (không biển số AC-36.3) + 1 ô tô
        for idx in range(2):
            rv_bike = client.post(
                "/api/v1/vehicles",
                json={"household_id": hh_id, "vehicle_type": "BICYCLE", "plate_number": None, "brand": f"Thống Nhất #{idx+1}"},
                headers=bqt_headers,
            )
            assert rv_bike.status_code == 201 and rv_bike.json()["plate_number"] is None
        rv_car = client.post(
            "/api/v1/vehicles",
            json={"household_id": hh_id, "vehicle_type": "CAR", "plate_number": "30A-999.88", "brand": "Mazda"},
            headers=bqt_headers,
        )
        assert rv_car.status_code == 201

        # 4. Đăng ký Tạm trú sắp hết hạn -> cảnh báo D-04 -> gia hạn PATCH
        stay_start = (today - timedelta(days=5)).isoformat()
        stay_expiring = (today + timedelta(days=5)).isoformat()
        stay_extended = (today + timedelta(days=60)).isoformat()
        r_stay = client.post(
            "/api/v1/temporary-stays",
            json={
                "household_id": hh_id,
                "apartment_id": apt_id,
                "full_name": "Trần Khách Thuê",
                "date_of_birth": "1996-08-20",
                "gender": "NU",
                "cccd": "034196009988",
                "permanent_address": "TP. Thái Bình",
                "start_date": stay_start,
                "end_date": stay_expiring,
                "note": "Thuê 2 tuần",
            },
            headers=bqt_headers,
        )
        assert r_stay.status_code == 201
        stay_id = r_stay.json()["id"]

        r_exp = client.get("/api/v1/temporary-stays/expiring", headers=bqt_headers)
        assert r_exp.status_code == 200
        assert any(it["record_id"] == stay_id and it["stay_type"] == "TAM_TRU" for it in r_exp.json())

        r_stay_patch = client.patch(
            f"/api/v1/temporary-stays/{stay_id}",
            json={"end_date": stay_extended, "note": "Gia hạn 2 tháng"},
            headers=bqt_headers,
        )
        assert r_stay_patch.status_code == 200 and r_stay_patch.json()["end_date"] == stay_extended

        # 5. Đăng ký Tạm vắng -> chuyển trạng thái -> báo về sớm /return -> TRO_VE THUONG_TRU
        abs_start = (today - timedelta(days=2)).isoformat()
        r_abs = client.post(
            "/api/v1/temporary-absences",
            json={
                "resident_id": head_res["id"],
                "start_date": abs_start,
                "end_date": (today + timedelta(days=15)).isoformat(),
                "destination": "Đà Nẵng",
                "reason": "Công tác dài ngày",
            },
            headers=bqt_headers,
        )
        assert r_abs.status_code == 201
        abs_id = r_abs.json()["id"]
        assert client.get(f"/api/v1/residents/{head_res['id']}", headers=bqt_headers).json()["residence_status"] == "TAM_VANG"

        r_ret = client.post(
            f"/api/v1/temporary-absences/{abs_id}/return",
            json={"returned_date": today.isoformat()},
            headers=bqt_headers,
        )
        assert r_ret.status_code == 200 and r_ret.json()["status"] == "RETURNED"
        assert client.get(f"/api/v1/residents/{head_res['id']}", headers=bqt_headers).json()["residence_status"] == "THUONG_TRU"

        # 6. Cư dân tải ảnh minh chứng -> gửi ChangeRequest -> BQT duyệt -> phản ánh vào Portal & Resident
        fake_png = b"\x89PNG\r\n\x1a\n" + b"0" * 64
        r_ev = client.post(
            "/api/v1/portal/change-requests/evidence",
            files={"file": ("cccd_mat_truoc.png", fake_png, "image/png")},
            headers=res_hdr,
        )
        assert r_ev.status_code == 201
        ev_url = r_ev.json()["file_url"]

        r_cr = client.post(
            "/api/v1/portal/change-requests",
            json={
                "request_type": "UPDATE_RESIDENT",
                "resident_id": head_res["id"],
                "proposed_data": {"phone": "0999888777"},
                "evidence_files": [ev_url],
            },
            headers=res_hdr,
        )
        assert r_cr.status_code == 201
        cr_id = r_cr.json()["id"]

        r_app = client.put(f"/api/v1/change-requests/{cr_id}/approve", headers=bqt_headers)
        assert r_app.status_code == 200 and r_app.json()["status"] == "APPROVED"

        r_portal_after = client.get("/api/v1/portal/household", headers=res_hdr).json()
        assert len(r_portal_after["vehicles"]) == 3
        assert len(r_portal_after["temporary_stays"]) == 1
        assert len(r_portal_after["temporary_absences"]) == 1
        updated_head = next(r for r in r_portal_after["residents"] if r["id"] == head_res["id"])
        assert updated_head["phone"] == "0999888777"

        # 7. Xuất báo cáo nhân khẩu DOC-03 (parse XLSX thực & kiểm PDF)
        q_from = (today - timedelta(days=10)).isoformat()
        q_to = (today + timedelta(days=90)).isoformat()
        r_doc03_xlsx = client.get(
            "/api/v1/reports/residency",
            params={"from": q_from, "to": q_to, "format": "xlsx"},
            headers=bqt_headers,
        )
        assert r_doc03_xlsx.status_code == 200
        wb_doc03 = load_workbook(io.BytesIO(r_doc03_xlsx.content))
        assert wb_doc03.active.title == "BaoCaoCongAn_DOC03"
        cells_doc03 = [str(v) for row in wb_doc03.active.iter_rows(values_only=True) for v in row if v is not None]
        assert any("Nguyễn Văn An" in c for c in cells_doc03)
        assert any("Trần Khách Thuê" in c for c in cells_doc03)

        r_doc03_pdf = client.get(
            "/api/v1/reports/residency",
            params={"from": q_from, "to": q_to, "format": "pdf"},
            headers=bqt_headers,
        )
        assert r_doc03_pdf.status_code == 200 and r_doc03_pdf.content.startswith(b"%PDF-")

        # 8. Omnibox Search NFR-011: BQT tìm thấy nhân khẩu/xe, Kế toán bị cách ly nhân khẩu & phương tiện
        r_search_bqt = client.get("/api/v1/search?q=Nguyen Van An", headers=bqt_headers)
        assert r_search_bqt.status_code == 200
        assert any(it["entity_type"] == "RESIDENT" for it in r_search_bqt.json()["items"])

        r_search_acc_res = client.get("/api/v1/search?q=30A-999", headers=acc_headers)
        assert r_search_acc_res.status_code == 200
        assert all(it["entity_type"] not in ("RESIDENT", "VEHICLE") for it in r_search_acc_res.json()["items"])

        r_search_acc_hh = client.get("/api/v1/search?q=HO-E2E-01", headers=acc_headers)
        assert r_search_acc_hh.status_code == 200
        assert any(it["entity_type"] == "HOUSEHOLD" for it in r_search_acc_hh.json()["items"])

    def test_e2e_02_mandatory_billing_exemption_overpayment_credit_and_reversal(self, client):
        """
        E2E-02: Kỳ thu 2 tháng liên tiếp:
                Tạo phí + BQT duyệt miễn giảm SoD -> Sinh kỳ tháng 1 & DOC-01 PDF/XLSX ->
                Thủ quỹ thu nộp thừa (409 confirm -> 201) -> Kỳ tháng 2 tự động cấn trừ Số dư có ->
                Chốt kỳ tháng 2 -> Kế toán thu chuyển khoản sau chốt kỳ (D-01) -> In bản sao & Hủy hoàn tác.
        """
        bqt_hdr, _ = _api_login(client, "bqt_test", "BqtPass123!")
        acc_hdr, _ = _api_login(client, "accountant_test", "AccPass123!")
        trs_hdr, _ = _api_login(client, "treasurer_test", "TreasPass123!")
        adm_hdr, _ = _api_login(client, "admin_test", "AdminPass123!")

        hh_data = _create_apt_and_household(
            client, bqt_hdr,
            apt_code="E2E-B201", floor=2, area_m2=100.0,
            hh_code="HO-E2E-02", head_name="Lê Minh Hoàng", head_cccd="001086002201",
        )
        hh_id = hh_data["id"]
        res_hdr = _onboard_resident_login(client, hh_data["resident_account"])

        # Đăng ký 1 ô tô
        assert client.post(
            "/api/v1/vehicles",
            json={"household_id": hh_id, "vehicle_type": "CAR", "plate_number": "30E-222.01"},
            headers=bqt_hdr,
        ).status_code == 201

        # Kế toán tạo khoản thu Quản lý (8k/m2 = 800k) + Xe ô tô (1.200k)
        ft_mgt = client.post(
            "/api/v1/fee-types",
            json={"code": "PQL_E2E_02", "name": "Phí quản lý E2E", "fee_group": "MANAGEMENT", "calc_method": "PER_M2", "unit_label": "m2", "is_mandatory": True, "cycle": "MONTHLY"},
            headers=acc_hdr,
        )
        assert ft_mgt.status_code == 201
        ft_mgt_id = ft_mgt.json()["id"]
        assert client.post(
            f"/api/v1/fee-types/{ft_mgt_id}/rates",
            json={"unit_price": 8000, "effective_from": "2026-01-01"},
            headers=acc_hdr,
        ).status_code == 201

        ft_car = client.post(
            "/api/v1/fee-types",
            json={"code": "PXE_OTO_E2E", "name": "Phí gửi ô tô E2E", "fee_group": "PARKING", "calc_method": "PER_VEHICLE", "vehicle_type": "CAR", "unit_label": "xe", "is_mandatory": True, "cycle": "MONTHLY"},
            headers=acc_hdr,
        )
        assert ft_car.status_code == 201
        ft_car_id = ft_car.json()["id"]
        assert client.post(
            f"/api/v1/fee-types/{ft_car_id}/rates",
            json={"unit_price": 1200000, "effective_from": "2026-01-01"},
            headers=acc_hdr,
        ).status_code == 201

        # SoD Miễn giảm: Kế toán tạo 25% miễn giảm (200k/800k), chỉ BQT mới được approve
        r_ex = client.post(
            "/api/v1/fee-exemptions",
            json={
                "household_id": hh_id,
                "fee_type_id": ft_mgt_id,
                "discount_type": "PERCENT",
                "discount_value": 25,
                "decision_no": "QD-E2E-02/2026",
                "reason": "Gia đình chính sách",
                "valid_from": "2026-01-01",
            },
            headers=acc_hdr,
        )
        assert r_ex.status_code == 201 and r_ex.json()["status"] == "PENDING"
        ex_id = r_ex.json()["id"]
        assert client.post(f"/api/v1/fee-exemptions/{ex_id}/approve", headers=acc_hdr).status_code == 403
        assert client.post(f"/api/v1/fee-exemptions/{ex_id}/approve", headers=bqt_hdr).json()["status"] == "ACTIVE"

        # Tháng 1 (kỳ tương lai để status = UNPAID rõ ràng)
        m1 = (date.today().replace(day=1) + timedelta(days=32)).replace(day=1)
        m2 = (m1 + timedelta(days=32)).replace(day=1)

        bp1 = client.post(
            "/api/v1/billing-periods",
            json={"period_month": m1.isoformat(), "name": "Kỳ 1 E2E", "cycle": "MONTHLY", "due_date": (m1 + timedelta(days=24)).isoformat()},
            headers=acc_hdr,
        )
        assert bp1.status_code == 201
        bp1_id = bp1.json()["id"]

        r_gen1 = client.post(f"/api/v1/billing-periods/{bp1_id}/generate", headers=acc_hdr)
        assert r_gen1.status_code == 200 and r_gen1.json()["invoices_created"] == 1
        assert r_gen1.json()["total_fee_amount"] == 1800000

        r_ex_period = client.get(f"/api/v1/fee-exemptions?billing_period_id={bp1_id}", headers=bqt_hdr)
        assert r_ex_period.status_code == 200
        assert r_ex_period.json()["total_exempted_amount"] == 200000

        inv1 = client.get(f"/api/v1/invoices?billing_period_id={bp1_id}", headers=acc_hdr).json()["items"][0]
        assert inv1["fee_amount"] == 2000000 and inv1["discount_amount"] == 200000 and inv1["total_due"] == 1800000

        # DOC-01 PDF đơn lẻ + Batch XLSX (parse openpyxl) + Cổng cư dân
        assert client.get(f"/api/v1/invoices/{inv1['id']}/notice", headers=acc_hdr).content.startswith(b"%PDF-")
        r_batch_xlsx = client.get(f"/api/v1/billing-periods/{bp1_id}/notices?format=xlsx", headers=acc_hdr)
        assert r_batch_xlsx.status_code == 200
        wb1 = load_workbook(io.BytesIO(r_batch_xlsx.content))
        sheet1_vals = [str(v) for row in wb1.active.iter_rows(values_only=True) for v in row if v is not None]
        assert any("HO-E2E-02" in s for s in sheet1_vals)

        r_p_inv = client.get("/api/v1/portal/invoices", headers=res_hdr)
        assert r_p_inv.status_code == 200 and r_p_inv.json()["total_debt"] == 1800000
        assert client.get(f"/api/v1/portal/invoices/{inv1['id']}/notice", headers=res_hdr).content.startswith(b"%PDF-")

        # Thủ quỹ thu nộp thừa 2.500.000 đ (dư 700.000 đ -> yêu cầu confirm_overpayment)
        pay1_body = {"household_id": hh_id, "amount": 2500000, "method": "CASH", "note": "Thu dư tháng 1"}
        r_over_block = client.post("/api/v1/payments", json=pay1_body, headers={**trs_hdr, "Idempotency-Key": "e2e02-p1-block"})
        assert r_over_block.status_code == 409 and r_over_block.json()["code"] == "OVERPAYMENT_CONFIRMATION_REQUIRED"

        r_pay1_tmp = client.post(
            "/api/v1/payments",
            json={**pay1_body, "confirm_overpayment": True},
            headers={**trs_hdr, "Idempotency-Key": "e2e02-p1-tmp"},
        )
        assert r_pay1_tmp.status_code == 201 and r_pay1_tmp.json()["credit_amount"] == 700000
        # Hủy ngay trước khi cấn trừ kỳ sau -> tạo bút toán REVERSAL CreditLedger & trả credit về 0
        assert client.post(
            f"/api/v1/payments/{r_pay1_tmp.json()['id']}/cancel",
            json={"cancel_reason": "Kiểm thử hoàn trừ REVERSAL"},
            headers=acc_hdr,
        ).status_code == 200
        rev_ledger = client.get(f"/api/v1/households/{hh_id}/credit", headers=trs_hdr).json()
        assert rev_ledger["credit_balance"] == 0
        assert any(e["entry_type"] == "REVERSAL" and e["amount"] == -700000 for e in rev_ledger["entries"])

        r_pay1 = client.post(
            "/api/v1/payments",
            json={**pay1_body, "confirm_overpayment": True},
            headers={**trs_hdr, "Idempotency-Key": "e2e02-p1-ok"},
        )
        assert r_pay1.status_code == 201
        pay1 = r_pay1.json()
        assert _BL_RE.match(pay1["receipt_no"])
        assert pay1["allocated_amount"] == 1800000 and pay1["credit_amount"] == 700000

        credit_after_m1 = client.get(f"/api/v1/households/{hh_id}/credit", headers=trs_hdr).json()
        assert credit_after_m1["credit_balance"] == 700000
        assert any(e["entry_type"] == "OVERPAYMENT" and e["amount"] == 700000 for e in credit_after_m1["entries"])

        # Tháng 2: Tự động trích 700k Số dư có -> tổng phải thu = 1.800k - 700k = 1.100k
        bp2 = client.post(
            "/api/v1/billing-periods",
            json={"period_month": m2.isoformat(), "name": "Kỳ 2 E2E", "cycle": "MONTHLY", "due_date": (m2 + timedelta(days=24)).isoformat()},
            headers=acc_hdr,
        ).json()
        assert client.post(f"/api/v1/billing-periods/{bp2['id']}/generate", headers=acc_hdr).status_code == 200

        inv2 = client.get(f"/api/v1/invoices?billing_period_id={bp2['id']}", headers=acc_hdr).json()["items"][0]
        assert inv2["credit_applied"] == 700000 and inv2["total_due"] == 1100000 and inv2["paid_amount"] == 0 and inv2["status"] == "UNPAID"
        credit_after_m2 = client.get(f"/api/v1/households/{hh_id}/credit", headers=acc_hdr).json()
        assert credit_after_m2["credit_balance"] == 0
        assert any(e["entry_type"] == "APPLIED" and e["amount"] == -700000 for e in credit_after_m2["entries"])

        # Chốt kỳ 2 -> Kế toán vẫn thu chuyển khoản cho kỳ CLOSED (D-01)
        assert client.post(f"/api/v1/billing-periods/{bp2['id']}/close", headers=acc_hdr).json()["status"] == "CLOSED"
        r_pay2 = client.post(
            "/api/v1/payments",
            json={"household_id": hh_id, "amount": 1100000, "method": "BANK_TRANSFER", "reference_no": "VCB-E2E-02", "note": "CK sau chot ky"},
            headers={**acc_hdr, "Idempotency-Key": "e2e02-p2-ok"},
        )
        assert r_pay2.status_code == 201
        pay2 = r_pay2.json()
        assert client.get(f"/api/v1/invoices/{inv2['id']}", headers=acc_hdr).json()["status"] == "PAID"

        # In biên lai 2 lần (x-receipt-print-count 1 -> 2) -> Kế toán hủy biên lai -> khôi phục nợ -> chặn in 409
        r_rec1 = client.get(f"/api/v1/payments/{pay2['id']}/receipt", headers=trs_hdr)
        r_rec2 = client.get(f"/api/v1/payments/{pay2['id']}/receipt", headers=acc_hdr)
        assert r_rec1.headers["x-receipt-print-count"] == "1" and r_rec2.headers["x-receipt-print-count"] == "2"

        r_canc2 = client.post(
            f"/api/v1/payments/{pay2['id']}/cancel",
            json={"cancel_reason": "Sai số tài khoản đối chiếu"},
            headers=acc_hdr,
        )
        assert r_canc2.status_code == 200 and r_canc2.json()["status"] == "CANCELLED"
        # Kế toán vẫn in được bản lưu biên lai đã hủy (200), còn Cổng cư dân bị chặn (409 PAYMENT_CANCELLED)
        assert client.get(f"/api/v1/payments/{pay2['id']}/receipt", headers=acc_hdr).content.startswith(b"%PDF-")
        r_portal_canc = client.get(f"/api/v1/portal/payments/{pay2['id']}/receipt", headers=res_hdr)
        assert r_portal_canc.status_code == 409 and r_portal_canc.json()["code"] == "PAYMENT_CANCELLED"
        inv2_after = client.get(f"/api/v1/invoices/{inv2['id']}", headers=acc_hdr).json()
        assert inv2_after["paid_amount"] == 0 and inv2_after["status"] == "UNPAID"

        # Không cho phép hủy biên lai kỳ 1 vì 700k Số dư có đã được cấn trừ vào kỳ 2 (409 CREDIT_ALREADY_APPLIED)
        r_canc1_blk = client.post(
            f"/api/v1/payments/{pay1['id']}/cancel",
            json={"cancel_reason": "Thử hoàn tác sau khi đã cấn trừ"},
            headers=acc_hdr,
        )
        assert r_canc1_blk.status_code == 409 and r_canc1_blk.json()["code"] == "CREDIT_ALREADY_APPLIED"

        # Kiểm tra AuditLog đầy đủ cho các tác vụ nhạy cảm (US-32)
        logs = client.get("/api/v1/audit-logs?page=1&page_size=50", headers=adm_hdr).json()["items"]
        actions = {log["action"] for log in logs}
        assert {"GENERATE_INVOICES", "CLOSE_BILLING_PERIOD", "CREATE_PAYMENT", "CANCEL_RECEIPT"}.issubset(actions)

    def test_e2e_03_utility_passthrough_separation_settlement_and_reconcile_lock(self, client):
        """
        E2E-03 (CR-BE-06): NCC Điện/Nước/Internet -> Biểu giá đồng giá & bậc thang ->
                Đăng ký gói cước + Nhập chỉ số -> Tách biệt khỏi Hóa đơn bắt buộc ->
                Sinh hóa đơn thu hộ -> Thủ quỹ thu hộ TH + Idempotency + Portal ->
                Đối soát ProviderSettlement (XLSX/PDF + Reconcile) -> Khóa hủy 409 ALREADY_RECONCILED.
        """
        bqt_hdr, _ = _api_login(client, "bqt_test", "BqtPass123!")
        acc_hdr, _ = _api_login(client, "accountant_test", "AccPass123!")
        trs_hdr, _ = _api_login(client, "treasurer_test", "TreasPass123!")

        hh_data = _create_apt_and_household(
            client, bqt_hdr,
            apt_code="E2E-C301", floor=3, area_m2=75.0,
            hh_code="HO-E2E-03", head_name="Phạm Thanh Tùng", head_cccd="001087003301",
        )
        hh_id = hh_data["id"]
        res_hdr = _onboard_resident_login(client, hh_data["resident_account"])

        # Tạo Nhà cung cấp & Khoản thu hộ + 1 Khoản phí quản lý để chứng minh tách biệt kỳ thu
        p_elec = client.post("/api/v1/service-providers", json={"name": "EVN E2E", "service_type": "ELECTRIC"}, headers=acc_hdr).json()
        p_water = client.post("/api/v1/service-providers", json={"name": "BIWASE E2E", "service_type": "WATER"}, headers=acc_hdr).json()
        p_net = client.post("/api/v1/service-providers", json={"name": "FPT E2E", "service_type": "INTERNET"}, headers=acc_hdr).json()

        ft_mgt = client.post(
            "/api/v1/fee-types",
            json={"code": "PQL_E2E_03", "name": "Phí QL E2E 03", "fee_group": "MANAGEMENT", "calc_method": "PER_HOUSEHOLD", "unit_label": "hộ", "is_mandatory": True, "cycle": "MONTHLY"},
            headers=acc_hdr,
        ).json()
        assert client.post(f"/api/v1/fee-types/{ft_mgt['id']}/rates", json={"unit_price": 200000, "effective_from": "2026-01-01"}, headers=acc_hdr).status_code == 201

        ft_elec = client.post(
            "/api/v1/fee-types",
            json={"code": "DIEN_E2E", "name": "Điện sinh hoạt", "fee_group": "UTILITY", "calc_method": "METERED", "unit_label": "kWh", "is_mandatory": True, "is_pass_through": True, "provider_id": p_elec["id"], "cycle": "MONTHLY"},
            headers=acc_hdr,
        ).json()
        assert client.post(f"/api/v1/fee-types/{ft_elec['id']}/rates", json={"unit_price": 3000, "effective_from": "2026-01-01"}, headers=acc_hdr).status_code == 201

        ft_water = client.post(
            "/api/v1/fee-types",
            json={"code": "NUOC_E2E", "name": "Nước bậc thang", "fee_group": "UTILITY", "calc_method": "METERED", "unit_label": "m3", "is_mandatory": True, "is_pass_through": True, "provider_id": p_water["id"], "cycle": "MONTHLY"},
            headers=acc_hdr,
        ).json()
        assert client.post(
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

        ft_net = client.post(
            "/api/v1/fee-types",
            json={"code": "NET_E2E", "name": "Internet cáp quang", "fee_group": "UTILITY", "calc_method": "PER_HOUSEHOLD", "unit_label": "gói", "is_mandatory": True, "is_pass_through": True, "provider_id": p_net["id"], "cycle": "MONTHLY"},
            headers=acc_hdr,
        ).json()
        assert client.post(f"/api/v1/fee-types/{ft_net['id']}/rates", json={"unit_price": 250000, "effective_from": "2026-01-01"}, headers=acc_hdr).status_code == 201

        b_month = "2026-10-01"
        # Đăng ký gói Internet + nhập chỉ số Điện (300k) & Nước bậc thang (15m3 = 140k)
        assert client.post(
            "/api/v1/utility-subscriptions",
            json={"household_id": hh_id, "provider_id": p_net["id"], "fee_type_id": ft_net["id"], "package_name": "Fiber E2E", "effective_from": "2026-01-01"},
            headers=acc_hdr,
        ).status_code == 201
        assert client.post(
            "/api/v1/utility-readings",
            json={"household_id": hh_id, "fee_type_id": ft_elec["id"], "billing_month": b_month, "previous_index": 100, "current_index": 200},
            headers=acc_hdr,
        ).json()["amount"] == 300000
        assert client.post(
            "/api/v1/utility-readings",
            json={"household_id": hh_id, "fee_type_id": ft_water["id"], "billing_month": b_month, "previous_index": 0, "current_index": 15},
            headers=acc_hdr,
        ).json()["amount"] == 140000

        # Kỳ thu bắt buộc CHỈ tính Phí QL (200k), TUYỆT ĐỐI loại trừ Điện/Nước/Internet (CR-BE-06)
        bp = client.post(
            "/api/v1/billing-periods",
            json={"period_month": b_month, "name": "Kỳ 10/2026", "cycle": "MONTHLY", "due_date": "2026-10-25"},
            headers=acc_hdr,
        ).json()
        r_gen_mgt = client.post(f"/api/v1/billing-periods/{bp['id']}/generate", headers=acc_hdr).json()
        assert r_gen_mgt["total_fee_amount"] == 200000

        # Sinh hóa đơn thu hộ -> 3 hóa đơn: EVN 300k + Nước 140k + Net 250k = 690k
        r_gen_util = client.post(
            "/api/v1/utility-bills/generate",
            json={"billing_month": b_month, "due_date": "2026-10-25"},
            headers=acc_hdr,
        )
        assert r_gen_util.status_code == 200
        assert r_gen_util.json()["bills_created"] == 3 and r_gen_util.json()["total_amount"] == 690000

        # Quầy thu ngân nhìn thấy tách biệt 200k bắt buộc vs 690k thu hộ
        search_cashier = client.get("/api/v1/cashier/search?q=HO-E2E-03", headers=trs_hdr).json()[0]
        assert search_cashier["total_debt"] == 200000 and search_cashier["total_utility_debt"] == 690000

        bills = search_cashier["unpaid_utility_bills"]
        b_elec = next(b for b in bills if b["provider_id"] == p_elec["id"])
        b_water = next(b for b in bills if b["provider_id"] == p_water["id"])

        # Thu hộ EVN & Nước với Idempotency-Key
        r_pay_e = client.post(
            "/api/v1/utility-payments",
            json={"household_id": hh_id, "provider_id": p_elec["id"], "amount": 300000, "method": "CASH", "allocations": [{"utility_bill_id": b_elec["id"], "amount": 300000}]},
            headers={**trs_hdr, "Idempotency-Key": "e2e03-up-elec"},
        )
        assert r_pay_e.status_code == 201 and _TH_RE.match(r_pay_e.json()["receipt_no"])
        # Idempotency replay -> 200 cùng ID
        assert client.post(
            "/api/v1/utility-payments",
            json={"household_id": hh_id, "provider_id": p_elec["id"], "amount": 300000, "method": "CASH", "allocations": [{"utility_bill_id": b_elec["id"], "amount": 300000}]},
            headers={**trs_hdr, "Idempotency-Key": "e2e03-up-elec"},
        ).json()["id"] == r_pay_e.json()["id"]

        r_pay_w = client.post(
            "/api/v1/utility-payments",
            json={"household_id": hh_id, "provider_id": p_water["id"], "amount": 140000, "method": "CASH", "allocations": [{"utility_bill_id": b_water["id"], "amount": 140000}]},
            headers={**trs_hdr, "Idempotency-Key": "e2e03-up-water"},
        )
        assert r_pay_w.status_code == 201

        # Kiểm tra Portal cư dân thấy đầy đủ chỉ số, hóa đơn, biên lai thu hộ
        assert client.get("/api/v1/portal/utility-readings", headers=res_hdr).json()["total"] == 2
        assert client.get("/api/v1/portal/utility-bills", headers=res_hdr).json()["total"] == 3
        assert client.get(f"/api/v1/portal/utility-payments/{r_pay_e.json()['id']}/receipt", headers=res_hdr).content.startswith(b"%PDF-")

        # Đối soát NCC & Chốt RECONCILED khóa hủy
        r_set_list = client.get(f"/api/v1/provider-settlements?billing_month={b_month}", headers=acc_hdr).json()["items"]
        set_evn = next(s for s in r_set_list if s["provider_id"] == p_elec["id"])
        set_wat = next(s for s in r_set_list if s["provider_id"] == p_water["id"])
        assert set_evn["total_collected"] == 300000 and set_wat["total_collected"] == 140000

        r_set_xlsx = client.get(f"/api/v1/provider-settlements?billing_month={b_month}&format=xlsx", headers=acc_hdr)
        wb_set = load_workbook(io.BytesIO(r_set_xlsx.content))
        set_cells = [str(v) for row in wb_set.active.iter_rows(values_only=True) for v in row if v is not None]
        assert any("EVN E2E" in c for c in set_cells)

        r_rec_evn = client.post(
            f"/api/v1/provider-settlements/{set_evn['id']}/reconcile",
            json={"amount_remitted": 300000, "remitted_date": "2026-10-30", "note": "CK EVN T10"},
            headers=acc_hdr,
        )
        assert r_rec_evn.status_code == 200 and r_rec_evn.json()["status"] == "RECONCILED"

        # Biên lai EVN đã đối soát -> Cấm hủy (409 ALREADY_RECONCILED); biên lai Nước chưa đối soát -> được hủy
        r_blk = client.post(
            f"/api/v1/utility-payments/{r_pay_e.json()['id']}/cancel",
            json={"cancel_reason": "Thử hủy sau đối soát"},
            headers=acc_hdr,
        )
        assert r_blk.status_code == 409 and r_blk.json()["code"] == "ALREADY_RECONCILED"

        assert client.post(
            f"/api/v1/utility-payments/{r_pay_w.json()['id']}/cancel",
            json={"cancel_reason": "Thu nhầm tiền nước"},
            headers=acc_hdr,
        ).status_code == 200
        set_wat_after = client.get(
            f"/api/v1/provider-settlements?billing_month={b_month}&provider_id={p_water['id']}",
            headers=acc_hdr,
        ).json()["items"][0]
        assert set_wat_after["total_collected"] == 0

    def test_e2e_04_atomic_household_transfer_and_deactivate(self, client):
        """
        E2E-04: Chuyển nhượng căn hộ 1 bước (bị chặn 409 khi còn nợ hoặc dư có -> tất toán về 0 ->
                transfer đóng gói cước thu hộ & tài khoản cũ, tạo hộ mới + tài khoản mới) & Ngừng quản lý hộ có nợ.
        """
        bqt_hdr, _ = _api_login(client, "bqt_test", "BqtPass123!")
        acc_hdr, _ = _api_login(client, "accountant_test", "AccPass123!")
        trs_hdr, _ = _api_login(client, "treasurer_test", "TreasPass123!")

        old_hh = _create_apt_and_household(
            client, bqt_hdr,
            apt_code="E2E-D401", floor=4, area_m2=90.0,
            hh_code="HO-E2E-OLD", head_name="Trần Chủ Cũ", head_cccd="001080004401",
        )
        old_id = old_hh["id"]
        old_user = old_hh["resident_account"]

        p_net = client.post("/api/v1/service-providers", json={"name": "VNPT D4", "service_type": "INTERNET"}, headers=acc_hdr).json()
        ft_net = client.post(
            "/api/v1/fee-types",
            json={"code": "NET_D4", "name": "Net D4", "fee_group": "UTILITY", "calc_method": "PER_HOUSEHOLD", "unit_label": "gói", "is_mandatory": True, "is_pass_through": True, "provider_id": p_net["id"], "cycle": "MONTHLY"},
            headers=acc_hdr,
        ).json()
        assert client.post(f"/api/v1/fee-types/{ft_net['id']}/rates", json={"unit_price": 200000, "effective_from": "2026-01-01"}, headers=acc_hdr).status_code == 201
        assert client.post(
            "/api/v1/utility-subscriptions",
            json={"household_id": old_id, "provider_id": p_net["id"], "fee_type_id": ft_net["id"], "effective_from": "2026-01-01"},
            headers=acc_hdr,
        ).status_code == 201

        ft_mgt = client.post(
            "/api/v1/fee-types",
            json={"code": "PQL_D4", "name": "Phí QL D4", "fee_group": "MANAGEMENT", "calc_method": "PER_HOUSEHOLD", "unit_label": "hộ", "is_mandatory": True, "cycle": "MONTHLY"},
            headers=acc_hdr,
        ).json()
        assert client.post(f"/api/v1/fee-types/{ft_mgt['id']}/rates", json={"unit_price": 500000, "effective_from": "2026-01-01"}, headers=acc_hdr).status_code == 201

        bp1 = client.post(
            "/api/v1/billing-periods",
            json={"period_month": "2026-08-01", "name": "Kỳ 08/2026", "cycle": "MONTHLY", "due_date": "2026-08-25"},
            headers=acc_hdr,
        ).json()
        assert client.post(f"/api/v1/billing-periods/{bp1['id']}/generate", headers=acc_hdr).status_code == 200

        transfer_payload = {
            "effective_date": "2026-09-01",
            "reason": "Bán căn hộ E2E-D401",
            "new_household": {
                "household_code": "HO-E2E-NEW",
                "contact_phone": "0988777111",
                "head": {
                    "full_name": "Vũ Chủ Mới",
                    "date_of_birth": "1990-07-07",
                    "gender": "NAM",
                    "cccd": "001090004402",
                    "permanent_address": "Bluemoon E2E-D401",
                    "phone": "0988777111",
                    "relationship_to_head": "CHỦ HỘ",
                    "is_head": True,
                },
            },
        }

        # Còn nợ 500k -> Transfer 409 DEBT_NOT_SETTLED
        r_t1 = client.post(f"/api/v1/households/{old_id}/transfer", json=transfer_payload, headers=bqt_hdr)
        assert r_t1.status_code == 409 and r_t1.json()["code"] == "DEBT_NOT_SETTLED"

        # Thu dư 600k (dư 100k credit) -> Vẫn bị chặn 409 DEBT_NOT_SETTLED
        p_over = client.post(
            "/api/v1/payments",
            json={"household_id": old_id, "amount": 600000, "method": "CASH", "confirm_overpayment": True},
            headers={**trs_hdr, "Idempotency-Key": "e2e04-over"},
        ).json()
        assert client.post(f"/api/v1/households/{old_id}/transfer", json=transfer_payload, headers=bqt_hdr).status_code == 409

        # Hủy biên lai nộp dư, thu đúng 500k -> nợ = 0 & credit = 0 -> Transfer thành công 200
        assert client.post(f"/api/v1/payments/{p_over['id']}/cancel", json={"cancel_reason": "Tất toán đúng số dư"}, headers=acc_hdr).status_code == 200
        assert client.post(
            "/api/v1/payments",
            json={"household_id": old_id, "amount": 500000, "method": "CASH"},
            headers={**trs_hdr, "Idempotency-Key": "e2e04-exact"},
        ).status_code == 201

        r_tx = client.post(f"/api/v1/households/{old_id}/transfer", json=transfer_payload, headers=bqt_hdr)
        assert r_tx.status_code == 200
        new_hh = r_tx.json()
        assert new_hh["household_code"] == "HO-E2E-NEW" and new_hh["status"] == "ACTIVE"

        # Xác nhận hộ cũ chuyển INACTIVE, gói cước bị đóng, tài khoản cũ bị khóa, lịch sử biên lai giữ nguyên
        assert client.get(f"/api/v1/households/{old_id}", headers=bqt_hdr).json()["status"] == "INACTIVE"
        old_subs = client.get(f"/api/v1/utility-subscriptions?household_id={old_id}", headers=acc_hdr).json()["items"]
        assert len(old_subs) == 1 and old_subs[0]["status"] == "INACTIVE"
        assert client.post("/api/v1/auth/login", json={"username": old_user["username"], "password": old_user["temporary_password"]}).status_code == 403
        assert client.get(f"/api/v1/payments?household_id={old_id}", headers=acc_hdr).json()["total"] == 2

        # Tài khoản mới đăng nhập sạch công nợ
        new_res_hdr = _onboard_resident_login(client, new_hh["resident_account"])
        assert client.get("/api/v1/portal/invoices", headers=new_res_hdr).json()["total_debt"] == 0

        # Ngừng quản lý hộ mới khi phát sinh nợ mới -> yêu cầu confirm_with_debt
        bp2 = client.post(
            "/api/v1/billing-periods",
            json={"period_month": "2026-09-01", "name": "Kỳ 09/2026", "cycle": "MONTHLY", "due_date": "2026-09-25"},
            headers=acc_hdr,
        ).json()
        assert client.post(f"/api/v1/billing-periods/{bp2['id']}/generate", headers=acc_hdr).status_code == 200

        r_deact_blk = client.post(
            f"/api/v1/households/{new_hh['id']}/deactivate",
            json={"reason": "Dọn đi", "confirm_with_debt": False},
            headers=bqt_hdr,
        )
        assert r_deact_blk.status_code == 409 and r_deact_blk.json()["code"] == "DEBT_CONFIRMATION_REQUIRED"
        r_deact_ok = client.post(
            f"/api/v1/households/{new_hh['id']}/deactivate",
            json={"reason": "Dọn đi", "confirm_with_debt": True},
            headers=bqt_hdr,
        )
        assert r_deact_ok.status_code == 200 and r_deact_ok.json()["status"] == "INACTIVE"

    def test_e2e_05_voluntary_donation_campaign_vouchers_doc02_and_settlement_report(self, client):
        """
        E2E-05: Mở đợt vận động (end_date NOT NULL) -> Thu tiền mặt (Thủ quỹ) & Chuyển khoản (Kế toán) ->
                In phiếu QT... DOC-02 -> Hủy 1 phiếu (chặn in 409) -> Đóng đợt vận động ->
                Portal Cư dân & Báo cáo quyết toán Phường/MTTQ (JSON/XLSX/PDF).
        """
        bqt_hdr, _ = _api_login(client, "bqt_test", "BqtPass123!")
        acc_hdr, _ = _api_login(client, "accountant_test", "AccPass123!")
        trs_hdr, _ = _api_login(client, "treasurer_test", "TreasPass123!")

        hh1 = _create_apt_and_household(client, bqt_hdr, apt_code="E2E-E501", floor=5, area_m2=70.0, hh_code="HO-E2E-D1", head_name="Hộ Đóng Góp 1", head_cccd="001088005501")
        hh2 = _create_apt_and_household(client, bqt_hdr, apt_code="E2E-E502", floor=5, area_m2=70.0, hh_code="HO-E2E-D2", head_name="Hộ Đóng Góp 2", head_cccd="001088005502")
        res1_hdr = _onboard_resident_login(client, hh1["resident_account"])

        r_camp = client.post(
            "/api/v1/donation-campaigns",
            json={"code": "QUY-E2E-2026", "name": "Quỹ Khuyến Học Bluemoon", "description": "Ủng hộ học sinh giỏi", "start_date": "2026-01-01", "end_date": "2026-12-31"},
            headers=acc_hdr,
        )
        assert r_camp.status_code == 201 and r_camp.json()["status"] == "ACTIVE"
        cid = r_camp.json()["id"]

        d1 = client.post(
            "/api/v1/donations",
            json={"campaign_id": cid, "household_id": hh1["id"], "amount": 300000, "method": "CASH"},
            headers={**trs_hdr, "Idempotency-Key": "e2e05-don-1"},
        )
        d2 = client.post(
            "/api/v1/donations",
            json={"campaign_id": cid, "household_id": hh2["id"], "amount": 500000, "method": "BANK_TRANSFER", "reference_no": "TCB-500", "note": "CK khuyến học"},
            headers={**acc_hdr, "Idempotency-Key": "e2e05-don-2"},
        )
        d3 = client.post(
            "/api/v1/donations",
            json={"campaign_id": cid, "household_id": hh1["id"], "amount": 200000, "method": "CASH"},
            headers={**trs_hdr, "Idempotency-Key": "e2e05-don-3"},
        )
        assert d1.status_code == 201 and d2.status_code == 201 and d3.status_code == 201
        assert _QT_RE.match(d1.json()["voucher_no"])

        # In phiếu QT (lần 1 -> 2), hủy phiếu d3 -> tổng đợt giảm còn 800k
        assert client.get(f"/api/v1/donations/{d1.json()['id']}/receipt", headers=trs_hdr).headers["x-receipt-print-count"] == "1"
        assert client.get(f"/api/v1/donations/{d1.json()['id']}/receipt", headers=acc_hdr).headers["x-receipt-print-count"] == "2"

        assert client.post(
            f"/api/v1/donations/{d3.json()['id']}/cancel",
            json={"cancel_reason": "Nhập trùng phiếu"},
            headers=acc_hdr,
        ).status_code == 200
        assert client.get(f"/api/v1/donations/{d3.json()['id']}/receipt", headers=acc_hdr).status_code == 409

        # Đóng đợt vận động -> chặn thu tiếp 409
        assert client.post(f"/api/v1/donation-campaigns/{cid}/close", headers=acc_hdr).json()["status"] == "CLOSED"
        assert client.post(
            "/api/v1/donations",
            json={"campaign_id": cid, "household_id": hh1["id"], "amount": 100000, "method": "CASH"},
            headers={**trs_hdr, "Idempotency-Key": "e2e05-after-close"},
        ).status_code == 409

        # Quyết toán Phường/MTTQ & Cổng cư dân
        r_set = client.get("/api/v1/reports/donation-settlements", params={"campaign_id": cid}, headers=bqt_hdr)
        assert r_set.status_code == 200
        set_data = r_set.json()
        assert set_data["grand_total_collected"] == 800000
        assert set_data["rows"][0]["contributing_households"] == 2
        assert set_data["rows"][0]["valid_voucher_count"] == 2

        r_xlsx = client.get("/api/v1/reports/donation-settlements", params={"campaign_id": cid, "format": "xlsx"}, headers=acc_hdr)
        wb_don = load_workbook(io.BytesIO(r_xlsx.content))
        assert any("Quỹ Khuyến Học" in str(v) for row in wb_don.active.iter_rows(values_only=True) for v in row if v is not None)
        assert client.get("/api/v1/reports/donation-settlements", params={"campaign_id": cid, "format": "pdf"}, headers=acc_hdr).content.startswith(b"%PDF-")

        assert client.get("/api/v1/portal/donation-campaigns", headers=res1_hdr).json()["total"] == 1
        assert client.get("/api/v1/portal/donations", headers=res1_hdr).json()["total"] == 2

    def test_e2e_06_cross_report_reconciliation_and_portal_idor_audit(self, client):
        """
        E2E-06: Đối chiếu chéo toàn diện Dashboard (BQT vs Kế toán) <-> Báo cáo Tổng thu 3 luồng <->
                Báo cáo Công nợ <-> Nhân khẩu học + Chặn IDOR Cổng cư dân & kiểm tra AuditLog ACCESS_DENIED.
        """
        today = date.today()
        bqt_hdr, _ = _api_login(client, "bqt_test", "BqtPass123!")
        acc_hdr, _ = _api_login(client, "accountant_test", "AccPass123!")
        trs_hdr, _ = _api_login(client, "treasurer_test", "TreasPass123!")
        adm_hdr, _ = _api_login(client, "admin_test", "AdminPass123!")

        senior_dob = date(today.year - 68, 3, 15).isoformat()
        infant_dob = date(today.year - 3, 7, 10).isoformat()

        hh1 = _create_apt_and_household(client, bqt_hdr, apt_code="E2E-F601", floor=6, area_m2=60.0, hh_code="HO-E2E-R1", head_name="Cụ Ông 68 Tuổi", head_cccd="001058006601", head_dob=senior_dob)
        hh2 = _create_apt_and_household(client, bqt_hdr, apt_code="E2E-F602", floor=6, area_m2=80.0, hh_code="HO-E2E-R2", head_name="Chủ Hộ R2", head_cccd="001085006602")

        # Thêm cháu 3 tuổi vào hh1 -> Tổng 2 hộ, 3 nhân khẩu (1: 0-5t, 1: 18-59t, 1: 60+t)
        r_child = client.post(
            f"/api/v1/households/{hh1['id']}/residents",
            json={
                "full_name": "Cháu Bé 3 Tuổi",
                "date_of_birth": infant_dob,
                "gender": "NU",
                "cccd": None,
                "no_cccd_reason": "Trẻ nhỏ dưới 14 tuổi",
                "permanent_address": "Bluemoon E2E-F601",
                "relationship_to_head": "CHÁU",
                "is_head": False,
            },
            headers=bqt_hdr,
        )
        assert r_child.status_code == 201

        res1_hdr = _onboard_resident_login(client, hh1["resident_account"])

        # Setup 3 luồng tài chính
        ft_mgt = client.post(
            "/api/v1/fee-types",
            json={"code": "PQL_F6", "name": "Phí QL F6", "fee_group": "MANAGEMENT", "calc_method": "PER_M2", "unit_label": "m2", "is_mandatory": True, "cycle": "MONTHLY"},
            headers=acc_hdr,
        ).json()
        assert client.post(f"/api/v1/fee-types/{ft_mgt['id']}/rates", json={"unit_price": 10000, "effective_from": "2026-01-01"}, headers=acc_hdr).status_code == 201

        p_elec = client.post("/api/v1/service-providers", json={"name": "EVN F6", "service_type": "ELECTRIC"}, headers=acc_hdr).json()
        ft_elec = client.post(
            "/api/v1/fee-types",
            json={"code": "DIEN_F6", "name": "Điện F6", "fee_group": "UTILITY", "calc_method": "METERED", "unit_label": "kWh", "is_mandatory": True, "is_pass_through": True, "provider_id": p_elec["id"], "cycle": "MONTHLY"},
            headers=acc_hdr,
        ).json()
        assert client.post(f"/api/v1/fee-types/{ft_elec['id']}/rates", json={"unit_price": 2000, "effective_from": "2026-01-01"}, headers=acc_hdr).status_code == 201

        # Kỳ quá hạn (due_date < today): hh1 = 600k, hh2 = 800k -> Tổng phải thu = 1.400k
        bp = client.post(
            "/api/v1/billing-periods",
            json={"period_month": "2026-07-01", "name": "Kỳ 07/2026", "cycle": "MONTHLY", "due_date": "2026-07-25"},
            headers=acc_hdr,
        ).json()
        assert client.post(f"/api/v1/billing-periods/{bp['id']}/generate", headers=acc_hdr).json()["total_fee_amount"] == 1400000

        # HH1 nộp đủ 600k (VALID), đồng thời tạo 1 phiếu thu nháp rồi hủy trên HH2 để kiểm tra lọc VALID
        assert client.post(
            "/api/v1/payments",
            json={"household_id": hh1["id"], "amount": 600000, "method": "CASH"},
            headers={**trs_hdr, "Idempotency-Key": "e2e06-mgt-hh1"},
        ).status_code == 201
        p_canc = client.post(
            "/api/v1/payments",
            json={"household_id": hh2["id"], "amount": 100000, "method": "CASH"},
            headers={**trs_hdr, "Idempotency-Key": "e2e06-mgt-hh2-canc"},
        ).json()
        assert client.post(f"/api/v1/payments/{p_canc['id']}/cancel", json={"cancel_reason": "Hủy kiểm đối chiếu"}, headers=acc_hdr).status_code == 200

        # Thu hộ 150k + Đóng góp tự nguyện 250k
        assert client.post(
            "/api/v1/utility-readings",
            json={"household_id": hh1["id"], "fee_type_id": ft_elec["id"], "billing_month": "2026-07-01", "previous_index": 0, "current_index": 75},
            headers=acc_hdr,
        ).status_code == 201
        assert client.post("/api/v1/utility-bills/generate", json={"billing_month": "2026-07-01"}, headers=acc_hdr).status_code == 200
        ub1 = client.get(f"/api/v1/utility-bills?household_id={hh1['id']}", headers=trs_hdr).json()["items"][0]
        assert client.post(
            "/api/v1/utility-payments",
            json={"household_id": hh1["id"], "provider_id": p_elec["id"], "amount": 150000, "method": "CASH", "allocations": [{"utility_bill_id": ub1["id"], "amount": 150000}]},
            headers={**trs_hdr, "Idempotency-Key": "e2e06-util-1"},
        ).status_code == 201

        camp = client.post(
            "/api/v1/donation-campaigns",
            json={"code": "QUY-F6", "name": "Quỹ F6", "start_date": "2026-01-01", "end_date": "2026-12-31"},
            headers=acc_hdr,
        ).json()
        assert client.post(
            "/api/v1/donations",
            json={"campaign_id": camp["id"], "household_id": hh1["id"], "amount": 250000, "method": "CASH"},
            headers={**trs_hdr, "Idempotency-Key": "e2e06-don-1"},
        ).status_code == 201

        # Đối chiếu chéo số liệu 4 báo cáo
        dash_bqt = client.get(f"/api/v1/dashboard?billing_period_id={bp['id']}", headers=bqt_hdr).json()
        dash_acc = client.get(f"/api/v1/dashboard?billing_period_id={bp['id']}", headers=acc_hdr).json()
        rev_all = client.get("/api/v1/reports/revenue", headers=acc_hdr).json()
        rev_bp = client.get(f"/api/v1/reports/revenue?billing_period_id={bp['id']}", headers=acc_hdr).json()
        debt = client.get("/api/v1/reports/debt?overdue_only=true", headers=acc_hdr).json()
        demo = client.get("/api/v1/reports/demographics", headers=bqt_hdr).json()

        # Dashboard BQT vs ACCOUNTANT (NFR-011)
        assert dash_bqt["receivable_current_period"] == 1400000 == dash_acc["receivable_current_period"]
        assert dash_bqt["collected_current_period"] == 600000 == dash_acc["collected_current_period"]
        assert dash_bqt["total_debt"] == 800000 == dash_acc["total_debt"]
        assert dash_bqt["total_households"] == 2 and dash_bqt["total_residents"] == 3
        assert dash_acc["total_households"] is None and dash_acc["total_residents"] is None

        # Revenue 3 luồng tách bạch (tổng hợp + lọc kỳ)
        assert rev_all["management_collected"] == 600000
        assert rev_all["utility_collected"] == 150000
        assert rev_all["donation_collected"] == 250000
        assert rev_all["total_collected"] == 1000000
        assert rev_bp["management_collected"] == 600000
        assert rev_bp["paid_households_count"] == 1 and rev_bp["unpaid_households_count"] == 1
        assert rev_bp["total_debt"] == debt["total_debt"] == 800000

        wb_rev = load_workbook(io.BytesIO(client.get("/api/v1/reports/revenue?format=xlsx", headers=acc_hdr).content))
        assert wb_rev.active.title == "BaoCaoTongThu"

        # Debt report JSON & XLSX khớp
        assert len(debt["rows"]) == 1 and debt["rows"][0]["household_code"] == "HO-E2E-R2" and debt["rows"][0]["status"] == "OVERDUE"
        wb_debt = load_workbook(io.BytesIO(client.get("/api/v1/reports/debt?format=xlsx", headers=acc_hdr).content))
        assert any("HO-E2E-R2" in str(v) for row in wb_debt.active.iter_rows(values_only=True) for v in row if v is not None)

        # Demographics age buckets khớp 3 người
        assert demo["total_households"] == 2 and demo["total_residents"] == 3
        age_map = {b["key"]: b["count"] for b in demo["by_age_group"]}
        assert age_map == {"0-5": 1, "6-17": 0, "18-59": 1, "60+": 1}

        # Portal IDOR chống xem trộm hóa đơn & sửa nhân khẩu hộ R2 + kiểm AuditLog ACCESS_DENIED
        inv_r2 = client.get(f"/api/v1/invoices?household_id={hh2['id']}", headers=acc_hdr).json()["items"][0]
        r_idor_inv = client.get(f"/api/v1/portal/invoices/{inv_r2['id']}", headers=res1_hdr)
        assert r_idor_inv.status_code == 403 and r_idor_inv.json()["code"] == "FORBIDDEN"

        r_idor_res = client.post(
            "/api/v1/portal/change-requests",
            json={"request_type": "UPDATE_RESIDENT", "resident_id": hh2["head_resident_id"], "proposed_data": {"phone": "0900000000"}},
            headers=res1_hdr,
        )
        assert r_idor_res.status_code == 403 and r_idor_res.json()["code"] == "FORBIDDEN"

        access_denied_logs = client.get("/api/v1/audit-logs?action=ACCESS_DENIED", headers=adm_hdr).json()["items"]
        assert len(access_denied_logs) >= 2
