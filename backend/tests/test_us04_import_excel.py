"""Black-box tests for US-04: Import residents from Excel (AC-04.1..AC-04.4)."""

from datetime import date, timedelta
import io
from pathlib import Path
import openpyxl
import pytest
from sqlalchemy import func, select

from app.core.security import create_access_token
from app.models.property import Apartment, ApartmentOccupancy, Household, Resident
from app.models.user import AuditLog, User


# ==============================================================================
# HELPERS & FIXTURES
# ==============================================================================

DEFAULT_HEADERS = [
    "Mã căn hộ",
    "Tầng",
    "Diện tích (m2)",
    "Mã hộ gia đình",
    "SĐT liên hệ",
    "Email liên hệ",
    "Họ và tên",
    "Ngày sinh",
    "Giới tính",
    "Số CCCD",
    "Quan hệ với chủ hộ",
    "Là chủ hộ",
]

XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def create_excel_bytes(rows: list, headers: list | None = None) -> bytes:
    """Create an in-memory .xlsx file as bytes."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Import_Cu_Dan"
    ws.append(headers if headers is not None else DEFAULT_HEADERS)
    for r in rows:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def post_import(client, content: bytes, filename: str = "test.xlsx", headers=None, mime: str = XLSX_MIME, preview: bool = False):
    url = "/api/v1/import/excel/preview" if preview else "/api/v1/import/excel"
    return client.post(url, files={"file": (filename, content, mime)}, headers=headers)


def assert_no_import_persisted(db_session):
    """Verify ACID rollback left zero imported domain or audit records."""
    assert db_session.scalar(select(func.count(Apartment.id))) == 0
    assert db_session.scalar(select(func.count(Household.id))) == 0
    assert db_session.scalar(select(func.count(Resident.id))) == 0
    assert db_session.scalar(select(func.count(User.id)).where(User.id > 6)) == 0
    assert db_session.scalar(select(func.count(AuditLog.id)).where(AuditLog.action == "IMPORT_EXCEL")) == 0


@pytest.fixture(autouse=True)
def clean_import_tables(db_session):
    """Ensure clean tables before and after every test case."""
    def _cleanup():
        try:
            db_session.query(Resident).delete()
            db_session.query(ApartmentOccupancy).delete()
            db_session.query(Household).delete()
            db_session.query(Apartment).delete()
            db_session.query(User).filter(User.id > 6).delete()
            db_session.query(AuditLog).delete()
            db_session.commit()
        except Exception:
            db_session.rollback()

    _cleanup()
    yield
    _cleanup()


@pytest.fixture
def auth_headers_accountant():
    token = create_access_token({
        "sub": "2",
        "username": "accountant_test",
        "role": "ACCOUNTANT",
        "must_change_password": False,
    })
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def auth_headers_resident():
    token = create_access_token({
        "sub": "3",
        "username": "resident_101",
        "role": "RESIDENT",
        "household_id": 101,
        "must_change_password": False,
    })
    return {"Authorization": f"Bearer {token}"}


# ==============================================================================
# 1. SUCCESS / HAPPY PATH TESTS (AC-04.3)
# ==============================================================================

class TestImportExcelSuccess:
    """Verify full synchronous import of valid Excel payloads."""

    def test_ac04_3_import_valid_file_creates_all_entities(self, client, auth_headers_bqt, db_session):
        """AC-04.3: Valid Excel creates apartments, households, occupancies, residents, users, and AuditLog."""
        rows = [
            ["A101", 1, 75.5, "H101", "0901234567", "h101@gmail.com", "Nguyễn Văn A", "1985-05-15", "NAM", "001085001234", "CHỦ HỘ", "CÓ"],
            ["A101", 1, 75.5, "H101", "0901234567", "h101@gmail.com", "Nguyễn Văn B", "2015-08-20", "NAM", None, "CON", "KHÔNG"],
            ["B202", 2, 90.0, "H202", "0912345678", "h202@gmail.com", "Trần Thị C", "1990-10-10", "NU", "123456789", "CHỦ HỘ", "X"],
        ]
        response = post_import(client, create_excel_bytes(rows), "residents.xlsx", auth_headers_bqt)

        assert response.status_code == 200
        data = response.json()
        assert data["total_rows"] == 3
        assert data["imported_rows"] == 3

        apts = db_session.scalars(select(Apartment).order_by(Apartment.code)).all()
        assert len(apts) == 2
        assert (apts[0].code, apts[0].floor, apts[0].area_m2, apts[0].status) == ("A101", 1, 75.5, "ACTIVE")
        assert (apts[1].code, apts[1].floor, apts[1].area_m2) == ("B202", 2, 90.0)

        hhs = db_session.scalars(select(Household).order_by(Household.household_code)).all()
        assert len(hhs) == 2
        assert (hhs[0].household_code, hhs[0].contact_phone, hhs[0].contact_email, hhs[0].status) == (
            "H101", "0901234567", "h101@gmail.com", "ACTIVE",
        )

        occs = db_session.scalars(select(ApartmentOccupancy)).all()
        assert len(occs) == 2
        for occ in occs:
            assert occ.start_date == date.today()
            assert occ.end_date is None

        residents = db_session.scalars(select(Resident).order_by(Resident.full_name)).all()
        assert len(residents) == 3
        r_a = next(r for r in residents if r.full_name == "Nguyễn Văn A")
        assert (r_a.cccd, r_a.is_head, r_a.residence_status, r_a.is_deleted) == (
            "001085001234", True, "THUONG_TRU", False,
        )
        r_b = next(r for r in residents if r.full_name == "Nguyễn Văn B")
        assert (r_b.cccd, r_b.is_head) == (None, False)

        users = db_session.scalars(select(User).where(User.id > 6)).all()
        assert len(users) == 2
        assert {"res_h101", "res_h202"} == {u.username for u in users}
        for u in users:
            assert u.must_change_password is True
            assert u.is_active is True
            assert u.failed_login_count == 0

        audits = db_session.scalars(select(AuditLog).where(AuditLog.action == "IMPORT_EXCEL")).all()
        assert len(audits) == 1
        assert audits[0].entity_type == "SYSTEM"
        assert audits[0].new_value["total_rows"] == 3
        assert audits[0].new_value["imported_rows"] == 3
        assert audits[0].new_value["apartments_count"] == 2
        assert audits[0].new_value["households_count"] == 2

    def test_ac04_3_import_official_template_file(self, client, auth_headers_bqt, db_session):
        """AC-04.3: Official project template DOC-01_MAU_IMPORT_CU_DAN.xlsx imports cleanly."""
        template_path = Path(__file__).resolve().parents[2] / "docs" / "DOC-01_MAU_IMPORT_CU_DAN.xlsx"
        assert template_path.exists(), "File mẫu docs/DOC-01_MAU_IMPORT_CU_DAN.xlsx không tồn tại."

        response = post_import(client, template_path.read_bytes(), "DOC-01_MAU_IMPORT_CU_DAN.xlsx", auth_headers_bqt)
        assert response.status_code == 200
        data = response.json()
        assert data["total_rows"] == 5
        assert data["imported_rows"] == 5
        assert db_session.scalar(select(func.count(Resident.id))) == 5
        assert db_session.scalar(select(func.count(Household.id))) == 2
        assert db_session.scalar(select(func.count(Apartment.id))) == 2

    def test_ac04_3_import_reuses_existing_vacant_apartment(self, client, auth_headers_bqt, db_session):
        """AC-04.3: Existing vacant apartment is reused instead of duplicated."""
        db_session.add(Apartment(code="A303", address="A303 BlueMoon", floor=3, area_m2=80.0, status="ACTIVE"))
        db_session.commit()

        rows = [
            ["A303", 3, 80.0, "H303", "0933333333", "h303@gmail.com", "Lê Văn C", "1992-03-03", "NAM", "001092003333", "CHỦ HỘ", "1"],
        ]
        response = post_import(client, create_excel_bytes(rows), "reuse.xlsx", auth_headers_bqt)
        assert response.status_code == 200
        assert len(db_session.scalars(select(Apartment).where(Apartment.code == "A303")).all()) == 1


# ==============================================================================
# 2. ACID TRANSACTION ROLLBACK TESTS (AC-04.2, AC-04.4)
# ==============================================================================

class TestImportExcelACIDRollback:
    """Verify ACID rollback: any validation or DB conflict aborts the whole import."""

    @pytest.mark.parametrize("rows, expected_field, expected_msg_substr", [
        (
            [
                ["A101", 1, 75.0, "H101", "0901234567", "h101@gmail.com", "Nguyễn Văn A", "1985-01-01", "NAM", "001085001111", "CHỦ HỘ", "CÓ"],
                ["A102", 1, -50.0, "H102", "0901234568", "h102@gmail.com", "Trần Văn B", "1988-02-02", "NAM", "001088002222", "CHỦ HỘ", "CÓ"],
            ],
            "area_m2",
            None,
        ),
        (
            [["A101", 5.5, 70.0, "H101", "0901111111", "h1@test.com", "Nguyễn Văn A", "1990-01-01", "NAM", "001090001111", "CHỦ HỘ", "1"]],
            "floor",
            None,
        ),
        (
            [
                ["A101", 1, 70.0, "H101", "0901111111", "h1@test.com", "Nguyễn Văn A", "1980-01-01", "NAM", "001080001111", "CHỦ HỘ", "1"],
                ["A101", 1, 70.0, "H101", "0901111111", "h1@test.com", "Nguyễn Văn Con", (date.today() - timedelta(days=15 * 365 + 30)).strftime("%Y-%m-%d"), "NAM", None, "CON", "0"],
            ],
            None,
            "từ 14 tuổi trở lên bắt buộc",
        ),
        (
            [["A101", 1, 70.0, "H101", "0901111111", "h1@test.com", "Nguyễn Văn A", (date.today() + timedelta(days=1)).strftime("%Y-%m-%d"), "NAM", "001090001111", "CHỦ HỘ", "1"]],
            None,
            "tương lai",
        ),
        (
            [["A101", 1, 70.0, "H101", "0901111111", "h1@test.com", "Nguyễn Văn A", "1990-01-01", "INVALID_GENDER", "001090001111", "CHỦ HỘ", "1"]],
            "gender",
            None,
        ),
        (
            [["A101", 1, 70.0, "H101", "0901111111", "not-an-email", "Nguyễn Văn A", "1990-01-01", "NAM", "001090001111", "CHỦ HỘ", "1"]],
            "contact_email",
            None,
        ),
    ])
    def test_ac04_2_rollback_row_level_validation_errors(
        self, client, auth_headers_bqt, db_session, rows, expected_field, expected_msg_substr
    ):
        """AC-04.2 / AC-04.4: Row-level validation errors return 422 IMPORT_FAILED and rollback all writes."""
        response = post_import(client, create_excel_bytes(rows), "invalid_row.xlsx", auth_headers_bqt)
        assert response.status_code == 422
        data = response.json()
        assert data["code"] == "IMPORT_FAILED"
        details = data.get("details", [])
        if expected_field:
            assert any(d["field"] == expected_field for d in details)
        if expected_msg_substr:
            assert any(expected_msg_substr in d["message"].lower() for d in details)
        assert_no_import_persisted(db_session)

    @pytest.mark.parametrize("rows, expected_field, expected_msg_substr", [
        (
            [
                ["A101", 1, 70.0, "H101", "0901111111", "h1@test.com", "Nguyễn Văn A", "1990-01-01", "NAM", "001090001111", "CHỦ HỘ", "1"],
                ["A102", 1, 80.0, "H102", "0902222222", "h2@test.com", "Trần Văn B", "1992-02-02", "NAM", "001090001111", "CHỦ HỘ", "1"],
            ],
            "cccd",
            "trùng lặp",
        ),
        (
            [["A101", 1, 70.0, "H101", "0901111111", "h1@test.com", "Nguyễn Văn A", "1990-01-01", "NAM", "001090001111", "THÀNH VIÊN", "KHÔNG"]],
            "is_head",
            "đúng 1 chủ hộ",
        ),
        (
            [
                ["A101", 1, 70.0, "H101", "0901111111", "h1@test.com", "Nguyễn Văn A", "1990-01-01", "NAM", "001090001111", "CHỦ HỘ", "CÓ"],
                ["A101", 1, 70.0, "H101", "0901111111", "h1@test.com", "Trần Thị B", "1992-02-02", "NU", "001092002222", "CHỦ HỘ", "CÓ"],
            ],
            "is_head",
            "đúng 1 chủ hộ",
        ),
        (
            [
                ["A101", 1, 70.0, "H101", "0901111111", "h1@test.com", "Nguyễn Văn A", "1990-01-01", "NAM", "001090001111", "CHỦ HỘ", "1"],
                ["A101", 1, 70.0, "H102", "0902222222", "h2@test.com", "Trần Văn B", "1992-02-02", "NAM", "001092002222", "CHỦ HỘ", "1"],
            ],
            None,
            "không thể gán thêm cho hộ",
        ),
        (
            [
                ["A101", 1, 70.0, "H101", "0901111111", "h1@test.com", "Nguyễn Văn A", "1990-01-01", "NAM", "001090001111", "CHỦ HỘ", "1"],
                ["A101", 2, 70.0, "H101", "0901111111", "h1@test.com", "Nguyễn Văn B", "2018-05-05", "NAM", None, "CON", "0"],
            ],
            None,
            "không đồng nhất",
        ),
    ])
    def test_ac04_2_rollback_file_consistency_errors(
        self, client, auth_headers_bqt, db_session, rows, expected_field, expected_msg_substr
    ):
        """AC-04.2 / AC-04.4: Cross-row consistency violations return 422 IMPORT_FAILED and rollback."""
        response = post_import(client, create_excel_bytes(rows), "inconsistent.xlsx", auth_headers_bqt)
        assert response.status_code == 422
        data = response.json()
        assert data["code"] == "IMPORT_FAILED"
        details = data.get("details", [])
        if expected_field:
            assert any(d["field"] == expected_field and expected_msg_substr in d["message"].lower() for d in details)
        else:
            assert any(expected_msg_substr in d["message"].lower() for d in details)
        assert_no_import_persisted(db_session)

    @pytest.mark.parametrize("conflict_kind, row, expected_field, expected_msg_substr", [
        (
            "duplicate_cccd",
            ["A101", 1, 70.0, "H101", "0901111111", "h1@test.com", "Nguyễn Văn A", "1990-01-01", "NAM", "001080009999", "CHỦ HỘ", "1"],
            "cccd",
            "đã tồn tại trên hệ thống",
        ),
        (
            "duplicate_household_code",
            ["A101", 1, 70.0, "H101", "0901111111", "h1@test.com", "Nguyễn Văn A", "1990-01-01", "NAM", "001090001111", "CHỦ HỘ", "1"],
            "household_code",
            "đã tồn tại trên hệ thống",
        ),
        (
            "occupied_apartment",
            ["A101", 1, 70.0, "H_NEW", "0901111111", "h@new.com", "Nguyễn Văn A", "1990-01-01", "NAM", "001090001111", "CHỦ HỘ", "1"],
            "apartment_code",
            "đang có người cư trú",
        ),
    ])
    def test_ac04_2_rollback_database_conflicts(
        self, client, auth_headers_bqt, db_session, conflict_kind, row, expected_field, expected_msg_substr
    ):
        """AC-04.2 / AC-04.4: Existing DB conflicts (CCCD, household_code, occupied apartment) trigger 422 rollback."""
        if conflict_kind == "duplicate_cccd":
            hh = Household(household_code="EXISTING_H", status="ACTIVE")
            db_session.add(hh)
            db_session.flush()
            db_session.add(Resident(
                household_id=hh.id,
                full_name="Người Đã Tồn Tại",
                date_of_birth=date(1980, 1, 1),
                gender="NAM",
                cccd="001080009999",
                residence_status="THUONG_TRU",
                status_effective_date=date.today(),
                is_head=True,
                is_deleted=False,
            ))
            db_session.commit()
        elif conflict_kind == "duplicate_household_code":
            db_session.add(Household(household_code="H101", status="ACTIVE"))
            db_session.commit()
        else:
            apt = Apartment(code="A101", address="A101 BlueMoon", floor=1, area_m2=70.0, status="ACTIVE")
            db_session.add(apt)
            db_session.flush()
            hh = Household(household_code="H_OLD", status="ACTIVE")
            db_session.add(hh)
            db_session.flush()
            db_session.add(ApartmentOccupancy(apartment_id=apt.id, household_id=hh.id, start_date=date(2025, 1, 1), end_date=None))
            db_session.commit()

        before_apts = db_session.scalar(select(func.count(Apartment.id)))
        before_hhs = db_session.scalar(select(func.count(Household.id)))
        before_res = db_session.scalar(select(func.count(Resident.id)))

        response = post_import(client, create_excel_bytes([row]), f"{conflict_kind}.xlsx", auth_headers_bqt)
        assert response.status_code == 422
        data = response.json()
        assert data["code"] == "IMPORT_FAILED"
        assert any(d["field"] == expected_field and expected_msg_substr in d["message"].lower() for d in data.get("details", []))
        assert db_session.scalar(select(func.count(Apartment.id))) == before_apts
        assert db_session.scalar(select(func.count(Household.id))) == before_hhs
        assert db_session.scalar(select(func.count(Resident.id))) == before_res


# ==============================================================================
# 3. FILE FORMAT & INTEGRITY VALIDATION TESTS (AC-04.2)
# ==============================================================================

class TestImportExcelValidation:
    """Verify file extension, size, corruption, header, and empty-sheet guards."""

    @pytest.mark.parametrize("filename, content_factory, mime, expected_substrings", [
        ("data.csv", lambda: b"col1,col2\nval1,val2", "text/csv", [".xlsx"]),
        ("empty.xlsx", lambda: b"", XLSX_MIME, ["rỗng"]),
        ("large.xlsx", lambda: b"x" * (10 * 1024 * 1024 + 1), XLSX_MIME, ["10mb"]),
        ("corrupt.xlsx", lambda: b"not-a-valid-excel-file", XLSX_MIME, ["bị hỏng", "không phải là file excel"]),
        ("missing_cols.xlsx", lambda: create_excel_bytes([["1", "70", "Nguyễn Văn A"]], headers=["Tầng", "Diện tích", "Họ tên"]), XLSX_MIME, ["thiếu các cột bắt buộc"]),
        ("no_data.xlsx", lambda: create_excel_bytes([]), XLSX_MIME, ["không có dòng dữ liệu nào"]),
    ])
    def test_ac04_2_invalid_file_rejected_400(
        self, client, auth_headers_bqt, filename, content_factory, mime, expected_substrings
    ):
        """AC-04.2: Invalid file format, size, corruption, headers, or empty data rows return 400 VALIDATION_ERROR."""
        response = post_import(client, content_factory(), filename, auth_headers_bqt, mime=mime)
        assert response.status_code == 400
        data = response.json()
        assert data["code"] == "VALIDATION_ERROR"
        msg = data["message"].lower()
        assert any(s in msg for s in expected_substrings)


# ==============================================================================
# 4. RBAC TESTS
# ==============================================================================

class TestImportExcelRBAC:
    """Verify only ADMIN may invoke Excel import endpoints."""

    def test_import_excel_unauthenticated_401(self, client):
        """Missing Authorization header returns 401 UNAUTHENTICATED."""
        excel_bytes = create_excel_bytes([["A101", 1, 70.0, "H101", "0901", "a@a.com", "A", "1990-01-01", "NAM", "001090001111", "CHỦ HỘ", "1"]])
        assert post_import(client, excel_bytes).status_code == 401

    @pytest.mark.parametrize("role_fixture", [
        "auth_headers_accountant",
        "auth_headers_treasurer",
        "auth_headers_resident",
    ])
    def test_import_excel_forbidden_roles_403(self, client, request, role_fixture):
        """ACCOUNTANT, TREASURER, and RESIDENT receive 403 FORBIDDEN on import."""
        excel_bytes = create_excel_bytes([["A101", 1, 70.0, "H101", "0901", "a@a.com", "A", "1990-01-01", "NAM", "001090001111", "CHỦ HỘ", "1"]])
        headers = request.getfixturevalue(role_fixture)
        assert post_import(client, excel_bytes, headers=headers).status_code == 403


# ==============================================================================
# 5. PREVIEW ENDPOINT TESTS (AC-04.1)
# ==============================================================================

class TestImportExcelPreview:
    """Verify POST /api/v1/import/excel/preview validates without persisting."""

    def test_ac04_1_preview_valid_and_invalid_without_persisting(self, client, auth_headers_bqt, db_session):
        """AC-04.1: Preview reports valid/error rows and details without writing to DB."""
        valid_bytes = create_excel_bytes(
            [["A901", 9, 72.5, "HO-PREV-901", "0901234567", "prev@test.vn", "Nguyễn Preview", "1990-01-01", "NAM", "001090009901", "CHỦ HỘ", "1"]]
        )
        res_ok = post_import(client, valid_bytes, "preview_ok.xlsx", auth_headers_bqt, preview=True)
        assert res_ok.status_code == 200
        data_ok = res_ok.json()
        assert (data_ok["total_rows"], data_ok["valid_rows"], data_ok["error_rows"], data_ok["errors"]) == (1, 1, 0, [])
        assert db_session.scalar(select(Apartment).where(Apartment.code == "A901")) is None
        assert db_session.scalar(select(Household).where(Household.household_code == "HO-PREV-901")) is None

        bad_bytes = create_excel_bytes(
            [["A902", 9, -10.0, "HO-PREV-902", "0901234568", "bad@test.vn", "Trần Lỗi", "1990-01-01", "NAM", "001090009902", "CHỦ HỘ", "1"]]
        )
        res_err = post_import(client, bad_bytes, "preview_bad.xlsx", auth_headers_bqt, preview=True)
        assert res_err.status_code == 200
        data_err = res_err.json()
        assert (data_err["total_rows"], data_err["valid_rows"], data_err["error_rows"]) == (1, 0, 1)
        assert len(data_err["errors"]) >= 1

    def test_ac04_1_preview_accountant_forbidden_403(self, client, auth_headers_accountant):
        """AC-04.1: ACCOUNTANT receives 403 FORBIDDEN on preview endpoint."""
        excel_bytes = create_excel_bytes(
            [["A903", 9, 70.0, "HO-PREV-903", "0901", "a@a.com", "A", "1990-01-01", "NAM", "001090009903", "CHỦ HỘ", "1"]]
        )
        assert post_import(client, excel_bytes, "preview.xlsx", auth_headers_accountant, preview=True).status_code == 403
