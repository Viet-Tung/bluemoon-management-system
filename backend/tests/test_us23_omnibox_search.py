"""
Kiểm thử US-23: Công cụ Tìm kiếm đa tiêu chí (Omnibox) theo BQT & ACCOUNTANT (NFR-011, AC-23.4/23.5).
"""

from datetime import date, datetime, timezone
import time
import pytest

from app.models.fee import FeeType
from app.models.property import Apartment, ApartmentOccupancy, Household, Resident
from app.models.vehicle import Vehicle
from app.schemas.search import SearchEntityType


@pytest.fixture(autouse=True)
def setup_us23_data(db_session):
    apt1 = Apartment(code="APT_US23_101", address="Tầng 1, P101", floor=1, area_m2=85.5, status="ACTIVE")
    apt2 = Apartment(code="APT_US23_102", address="Tầng 2, P102", floor=2, area_m2=60.0, status="ACTIVE")
    apt_vacant = Apartment(code="APT_US23_VACANT", address="Tầng 3, P103", floor=3, area_m2=100.0, status="ACTIVE")
    apt_special = Apartment(code="APT_US23_X01", address="Tầng 4, P104", floor=4, area_m2=75.0, status="ACTIVE")

    hh1 = Household(household_code="HH_US23_001", contact_phone="0911223344", status="ACTIVE")
    hh2 = Household(household_code="HH_US23_002", contact_phone="0988776655", status="ACTIVE")
    hh_inactive = Household(household_code="HH_US23_INACTIVE", contact_phone="0933445566", status="INACTIVE")
    hh_wildcard = Household(household_code="HH_US23X001", contact_phone="0977889900", status="ACTIVE")
    db_session.add_all([apt1, apt2, apt_vacant, apt_special, hh1, hh2, hh_inactive, hh_wildcard])
    db_session.flush()

    db_session.add_all([
        ApartmentOccupancy(apartment_id=apt1.id, household_id=hh1.id, start_date=date(2025, 1, 1)),
        ApartmentOccupancy(apartment_id=apt2.id, household_id=hh2.id, start_date=date(2025, 1, 1)),
    ])

    db_session.add_all([
        Resident(household_id=hh1.id, full_name="Nguyễn Văn An", date_of_birth=date(1985, 5, 20), gender="NAM", cccd="001202000001", phone="0911223344", is_head=True, relationship_to_head="Chủ hộ", residence_status="THUONG_TRU", is_deleted=False),
        Resident(household_id=hh1.id, full_name="Trần Thị Bình", date_of_birth=date(1988, 8, 15), gender="NU", cccd="001202000002", phone="0922334455", is_head=False, relationship_to_head="Vợ", residence_status="THUONG_TRU", is_deleted=False),
        Resident(household_id=hh2.id, full_name="Lê Văn Cường", date_of_birth=date(1990, 10, 10), gender="NAM", cccd="001202000003", phone="0988776655", is_head=True, relationship_to_head="Chủ hộ", residence_status="THUONG_TRU", is_deleted=False),
        Resident(household_id=hh1.id, full_name="Phạm Đã Xóa", date_of_birth=date(1992, 1, 1), gender="NAM", cccd="001202999999", phone="0999999999", is_head=False, relationship_to_head="Em trai", residence_status="DA_CHUYEN_DI", is_deleted=True, deleted_at=datetime(2025, 1, 2, tzinfo=timezone.utc)),
    ])

    db_session.add_all([
        Vehicle(household_id=hh1.id, plate_number="29A-888.88", vehicle_type="CAR", brand="Toyota", color="Đen", status="ACTIVE"),
        Vehicle(household_id=hh2.id, plate_number="29B-999.99", vehicle_type="MOTORBIKE", brand="Honda", color="Đỏ", status="ACTIVE"),
        Vehicle(household_id=hh1.id, plate_number="30F-111.11", vehicle_type="CAR", brand="Mazda", color="Trắng", status="INACTIVE"),
    ])

    db_session.add(
        FeeType(code="PHI_VS_23", name="Phí Vệ Sinh Tìm Kiếm", fee_group="MANAGEMENT", calc_method="PER_M2", unit_label="m2", is_mandatory=True, status="ACTIVE")
    )
    db_session.commit()
    return {"hh1_id": hh1.id}


@pytest.mark.parametrize("bad_query", ["", "?q=", "?q=%20%20%20", "?q=Nguyen&limit=0", "?q=Nguyen&limit=51"])
def test_search_validation_errors_400(client, auth_headers_bqt, bad_query):
    res = client.get(f"/api/v1/search{bad_query}", headers=auth_headers_bqt)
    assert res.status_code == 400
    assert res.json()["code"] == "VALIDATION_ERROR"


def test_search_bqt_finds_residents_cccd_phone_and_excludes_soft_deleted(client, auth_headers_bqt, setup_us23_data):
    # Tìm theo tên nhân khẩu (chủ hộ có thể khớp cả HOUSEHOLD và RESIDENT)
    res = client.get("/api/v1/search?q=Nguyễn Văn An", headers=auth_headers_bqt)
    assert res.status_code == 200
    res_hits = [h for h in res.json()["items"] if h["entity_type"] == SearchEntityType.RESIDENT]
    assert res_hits
    assert res_hits[0]["household_id"] == setup_us23_data["hh1_id"]
    assert "001202000001" in res_hits[0]["subtitle"]

    # Tìm theo CCCD và SĐT
    r_cccd = client.get("/api/v1/search?q=001202000002", headers=auth_headers_bqt)
    assert any(h["entity_type"] == SearchEntityType.RESIDENT and h["title"] == "Trần Thị Bình" for h in r_cccd.json()["items"])

    r_phone = client.get("/api/v1/search?q=0922334455", headers=auth_headers_bqt)
    assert any(h["entity_type"] == SearchEntityType.RESIDENT and h["title"] == "Trần Thị Bình" for h in r_phone.json()["items"])

    # Nhân khẩu xóa mềm bị loại
    assert not any(h["title"] == "Phạm Đã Xóa" for h in client.get("/api/v1/search?q=Phạm Đã Xóa", headers=auth_headers_bqt).json()["items"])
    assert not any(h["entity_type"] == SearchEntityType.RESIDENT for h in client.get("/api/v1/search?q=001202999999", headers=auth_headers_bqt).json()["items"])


def test_search_nfr011_accountant_hides_residents_and_cccd_allows_fee_type_household_apartment(client, auth_headers_accountant):
    # Không lộ RESIDENT khi tra CCCD hoặc tên
    r_cccd = client.get("/api/v1/search?q=001202000002", headers=auth_headers_accountant)
    assert r_cccd.status_code == 200
    assert all(h["entity_type"] != SearchEntityType.RESIDENT for h in r_cccd.json()["items"])

    # SĐT cá nhân của hộ cũng không được tìm kiếm bởi ACCOUNTANT (NFR-011)
    r_phone = client.get("/api/v1/search?q=0988776655", headers=auth_headers_accountant)
    assert r_phone.status_code == 200
    assert r_phone.json()["items"] == []

    # Tìm được HOUSEHOLD theo mã hộ/mã căn/tên chủ hộ & FEE_TYPE (AC-23.4, NFR-011)
    r_hh = client.get("/api/v1/search?q=HH_US23_002", headers=auth_headers_accountant)
    assert any(h["entity_type"] == SearchEntityType.HOUSEHOLD and "HH_US23_002" in h["title"] for h in r_hh.json()["items"])
    r_hh_by_apt = client.get("/api/v1/search?q=APT_US23_102", headers=auth_headers_accountant)
    assert any(h["entity_type"] == SearchEntityType.HOUSEHOLD and "APT_US23_102" in (h["subtitle"] or "") for h in r_hh_by_apt.json()["items"])

    r_fee = client.get("/api/v1/search?q=PHI_VS_23", headers=auth_headers_accountant)
    assert r_fee.status_code == 200
    assert any(h["entity_type"] == SearchEntityType.FEE_TYPE and "PHI_VS_23" in (h["subtitle"] or "") for h in r_fee.json()["items"])


def test_search_households_apartments_vehicles_ranking_and_wildcard_escaping(client, auth_headers_bqt):
    # Căn hộ trống và hộ INACTIVE
    r_vacant = client.get("/api/v1/search?q=APT_US23_VACANT", headers=auth_headers_bqt)
    assert r_vacant.json()["items"][0]["household_id"] is None

    r_inact = client.get("/api/v1/search?q=HH_US23_INACTIVE", headers=auth_headers_bqt)
    assert "INACTIVE" in r_inact.json()["items"][0]["subtitle"]

    # Biển số xe (cả ACTIVE và INACTIVE)
    assert client.get("/api/v1/search?q=29A-888.88", headers=auth_headers_bqt).json()["items"][0]["entity_type"] == SearchEntityType.VEHICLE
    assert "INACTIVE" in client.get("/api/v1/search?q=30F-111.11", headers=auth_headers_bqt).json()["items"][0]["subtitle"]

    # Ranking khớp chính xác đứng đầu + thoát ký tự wildcard '_' và '%'
    r_exact = client.get("/api/v1/search?q=HH_US23_001", headers=auth_headers_bqt)
    hh_titles = [h["title"] for h in r_exact.json()["items"] if h["entity_type"] == SearchEntityType.HOUSEHOLD]
    assert hh_titles[0] == "Hộ HH_US23_001"
    assert "Hộ HH_US23X001" not in hh_titles
    assert client.get("/api/v1/search?q=HH%US23", headers=auth_headers_bqt).json()["items"] == []
    assert len(client.get("/api/v1/search?q=US23&limit=3", headers=auth_headers_bqt).json()["items"]) == 3


def test_search_performance_benchmark_scale_dataset(client, db_session, auth_headers_bqt):
    """AC-23.1 & NFR-005: Tốc độ phản hồi <= 1.0 giây trên tập dữ liệu 1.000 hộ & 5.000 nhân khẩu."""
    bulk_households = [
        Household(household_code=f"HH_BENCH_{i:04d}", contact_phone=f"09{i:08d}", status="ACTIVE")
        for i in range(1000)
    ]
    db_session.add_all(bulk_households)
    db_session.flush()
    bulk_residents = []
    res_seq = 10000
    for hh_obj in bulk_households:
        for r_idx in range(5):
            res_seq += 1
            bulk_residents.append(Resident(
                household_id=hh_obj.id, full_name=f"Cư Dân Bench {res_seq}",
                date_of_birth=date(1990, 1, 1), gender="NAM" if r_idx % 2 == 0 else "NU",
                cccd=f"001{res_seq:09d}", phone=f"08{res_seq:08d}",
                is_head=(r_idx == 0), relationship_to_head="Chủ hộ" if r_idx == 0 else "Thành viên",
                residence_status="THUONG_TRU", is_deleted=False,
            ))
    db_session.add_all(bulk_residents)
    db_session.commit()

    for q in ["BENCH_0500", "001000012500", "0900000500", "Cư Dân Bench 10500"]:
        t0 = time.perf_counter()
        res = client.get(f"/api/v1/search?q={q}&limit=10", headers=auth_headers_bqt)
        elapsed = time.perf_counter() - t0
        assert res.status_code == 200 and len(res.json()["items"]) >= 1
        assert elapsed <= 1.0, f"Query '{q}' took {elapsed:.3f}s > 1.0s"
