import unicodedata
from typing import List, Optional, Tuple
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.database import get_db
from app.core.rbac_middleware import AppAPIException, require_roles
from app.models.fee import FeeType
from app.models.property import Apartment, ApartmentOccupancy, Household, Resident
from app.models.user import User
from app.models.vehicle import Vehicle
from app.schemas.search import SearchEntityType, SearchHit, SearchResult

router = APIRouter(tags=["Search & Reports"])


def _normalize_text(value: Optional[str]) -> str:
    """Chuẩn hóa chuỗi tiếng Việt không dấu, chữ thường phục vụ tìm kiếm AC-23.1."""
    if not value:
        return ""
    replaced = value.replace("đ", "d").replace("Đ", "D")
    nfd = unicodedata.normalize("NFD", replaced)
    without_marks = "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")
    return without_marks.lower().strip()


def _calc_relevance_score(fields: List[Optional[str]], q_norm: str, q_raw_lower: str) -> int:
    """0 = khớp chính xác, 1 = khớp tiền tố, 2 = khớp chuỗi con, 3 = khác."""
    best = 3
    for field in fields:
        if not field:
            continue
        raw_val = field.lower()
        norm_val = _normalize_text(field)
        if raw_val == q_raw_lower or norm_val == q_norm:
            return 0
        if raw_val.startswith(q_raw_lower) or norm_val.startswith(q_norm):
            best = min(best, 1)
        elif q_raw_lower in raw_val or q_norm in norm_val:
            best = min(best, 2)
    return best


def _matches_any(fields: List[Optional[str]], q_norm: str, q_raw_lower: str) -> bool:
    for field in fields:
        if not field:
            continue
        if q_raw_lower in field.lower() or q_norm in _normalize_text(field):
            return True
    return False


@router.get(
    "/search",
    response_model=SearchResult,
    status_code=status.HTTP_200_OK,
    summary="Tìm kiếm đa tiêu chí (Omnibox)",
    description=(
        "Tìm kiếm tức thời theo tên không dấu/có dấu, CCCD, mã căn hộ, mã hộ, SĐT, biển số xe hoặc khoản thu (US-23). "
        "Phân quyền: BQT, ACCOUNTANT (ACCOUNTANT bị giới hạn PII theo NFR-011)."
    ),
    operation_id="globalSearch",
)
def global_search(
    q: str = Query(
        ...,
        min_length=1,
        max_length=255,
        description="Từ khóa tìm kiếm (tên, CCCD, mã căn, mã hộ, SĐT, biển số, khoản thu...)",
    ),
    limit: int = Query(
        default=10,
        ge=1,
        le=50,
        description="Giới hạn số lượng kết quả trả về (1-50, mặc định 10)",
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("BQT", "ACCOUNTANT")),
) -> SearchResult:
    """Omnibox multi-entity search endpoint satisfying AC-23.1, AC-23.4, AC-23.5 & NFR-011."""
    q_clean = q.strip()
    if not q_clean:
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message="Từ khóa tìm kiếm không được để trống.",
            details=[
                {
                    "field": "q",
                    "message": "Từ khóa tìm kiếm không được chỉ chứa khoảng trắng.",
                }
            ],
        )

    q_raw_lower = q_clean.lower()
    q_norm = _normalize_text(q_clean)
    role_code = current_user.role.code if current_user.role else ""
    is_accountant = role_code == "ACCOUNTANT"

    scored_hits: List[Tuple[int, SearchHit]] = []

    # 1. Tìm kiếm Hộ gia đình (HOUSEHOLD)
    household_stmt = (
        select(Household)
        .options(
            selectinload(Household.occupancies).joinedload(ApartmentOccupancy.apartment),
            selectinload(Household.residents),
        )
        .order_by(Household.id.asc())
    )
    households = db.execute(household_stmt).scalars().all()
    for h in households:
        active_occ = next((occ for occ in h.occupancies if occ.end_date is None), None)
        apt_code = active_occ.apartment.code if (active_occ and active_occ.apartment) else None
        head = next(
            (
                res
                for res in h.residents
                if res.is_head and not res.is_deleted and res.residence_status in ("THUONG_TRU", "TAM_VANG")
            ),
            None,
        )
        head_name = head.full_name if head else None

        # NFR-011 / AC-23.5: ACCOUNTANT tìm hộ theo mã hộ, mã căn hoặc tên chủ hộ (không theo SĐT cá nhân/CCCD)
        candidate_fields: List[Optional[str]] = [h.household_code, apt_code, head_name]
        if not is_accountant:
            candidate_fields.append(h.contact_phone)

        if not _matches_any(candidate_fields, q_norm, q_raw_lower):
            continue

        sub_parts: List[str] = []
        if apt_code:
            sub_parts.append(f"Căn hộ: {apt_code}")
        if head_name:
            sub_parts.append(f"Chủ hộ: {head_name}")
        if not is_accountant and h.contact_phone:
            sub_parts.append(f"SĐT: {h.contact_phone}")
        if h.status != "ACTIVE":
            sub_parts.append(f"Trạng thái: {h.status}")

        score = _calc_relevance_score(candidate_fields, q_norm, q_raw_lower)
        scored_hits.append(
            (
                score,
                SearchHit(
                    entity_type=SearchEntityType.HOUSEHOLD,
                    entity_id=h.id,
                    household_id=h.id,
                    title=f"Hộ {h.household_code}",
                    subtitle=" - ".join(sub_parts) if sub_parts else None,
                ),
            )
        )

    # 2. Tìm kiếm Cư dân (RESIDENT): Chỉ dành cho BQT (ACCOUNTANT bị chặn theo NFR-011 / AC-23.5)
    if not is_accountant:
        resident_stmt = (
            select(Resident)
            .options(joinedload(Resident.household))
            .where(Resident.is_deleted.is_(False))
            .order_by(Resident.id.asc())
        )
        residents = db.execute(resident_stmt).scalars().all()
        for r in residents:
            candidate_fields = [r.full_name, r.cccd, r.phone]
            if not _matches_any(candidate_fields, q_norm, q_raw_lower):
                continue

            sub_parts = []
            if r.cccd:
                sub_parts.append(f"CCCD: {r.cccd}")
            if r.phone:
                sub_parts.append(f"SĐT: {r.phone}")
            if r.household:
                sub_parts.append(f"Hộ: {r.household.household_code}")
            role_str = r.relationship_to_head or ("Chủ hộ" if r.is_head else "Thành viên")
            sub_parts.append(role_str)

            score = _calc_relevance_score(candidate_fields, q_norm, q_raw_lower)
            scored_hits.append(
                (
                    score,
                    SearchHit(
                        entity_type=SearchEntityType.RESIDENT,
                        entity_id=r.id,
                        household_id=r.household_id,
                        title=r.full_name,
                        subtitle=" - ".join(sub_parts) if sub_parts else None,
                    ),
                )
            )

    # 3. Tìm kiếm Căn hộ (APARTMENT): code, address
    apt_stmt = (
        select(Apartment)
        .options(selectinload(Apartment.occupancies).joinedload(ApartmentOccupancy.household))
        .order_by(Apartment.id.asc())
    )
    apartments = db.execute(apt_stmt).scalars().all()
    for a in apartments:
        candidate_fields = [a.code, a.address]
        if not _matches_any(candidate_fields, q_norm, q_raw_lower):
            continue

        sub_parts = [f"Tầng {a.floor}", f"{a.area_m2:g}m²", f"Trạng thái: {a.status}"]
        active_occ = next((occ for occ in a.occupancies if occ.end_date is None), None)
        h_id: Optional[int] = None
        if active_occ and active_occ.household:
            sub_parts.append(f"Hộ: {active_occ.household.household_code}")
            h_id = active_occ.household_id

        score = _calc_relevance_score(candidate_fields, q_norm, q_raw_lower)
        scored_hits.append(
            (
                score,
                SearchHit(
                    entity_type=SearchEntityType.APARTMENT,
                    entity_id=a.id,
                    household_id=h_id,
                    title=f"Căn hộ {a.code}",
                    subtitle=" - ".join(sub_parts),
                ),
            )
        )

    # 4. Tìm kiếm Phương tiện (VEHICLE): Chỉ BQT (ACCOUNTANT giới hạn về HOUSEHOLD, APARTMENT, FEE_TYPE)
    if not is_accountant:
        q_canon = "".join(q_clean.split()).replace("-", "").replace(".", "").lower()
        vehicle_stmt = (
            select(Vehicle)
            .options(joinedload(Vehicle.household))
            .where(Vehicle.plate_number.is_not(None))
            .order_by(Vehicle.id.asc())
        )
        vehicles = db.execute(vehicle_stmt).scalars().all()
        for v in vehicles:
            plate = v.plate_number or ""
            canon_plate = "".join(plate.split()).replace("-", "").replace(".", "").lower()
            if q_raw_lower not in plate.lower() and (not q_canon or q_canon not in canon_plate):
                continue

            sub_parts = [f"Loại: {v.vehicle_type}"]
            brand_color = " ".join(filter(None, [v.brand, v.color]))
            if brand_color:
                sub_parts.append(brand_color)
            if v.household:
                sub_parts.append(f"Hộ: {v.household.household_code}")
            sub_parts.append(f"Trạng thái: {v.status}")

            score = _calc_relevance_score([plate, canon_plate], q_norm, q_raw_lower)
            scored_hits.append(
                (
                    score,
                    SearchHit(
                        entity_type=SearchEntityType.VEHICLE,
                        entity_id=v.id,
                        household_id=v.household_id,
                        title=f"Biển số {plate}",
                        subtitle=" - ".join(sub_parts),
                    ),
                )
            )

    # 5. Tìm kiếm Khoản thu (FEE_TYPE): code, name (AC-23.4)
    fee_stmt = select(FeeType).order_by(FeeType.id.asc())
    fee_types = db.execute(fee_stmt).scalars().all()
    for ft in fee_types:
        candidate_fields = [ft.code, ft.name]
        if not _matches_any(candidate_fields, q_norm, q_raw_lower):
            continue

        sub_parts = [
            f"Mã: {ft.code}",
            f"Nhóm: {ft.fee_group}",
            f"Trạng thái: {ft.status}",
        ]
        score = _calc_relevance_score(candidate_fields, q_norm, q_raw_lower)
        scored_hits.append(
            (
                score,
                SearchHit(
                    entity_type=SearchEntityType.FEE_TYPE,
                    entity_id=ft.id,
                    household_id=None,
                    title=ft.name,
                    subtitle=" - ".join(sub_parts),
                ),
            )
        )

    scored_hits.sort(key=lambda pair: pair[0])
    return SearchResult(items=[hit for _, hit in scored_hits[:limit]])
