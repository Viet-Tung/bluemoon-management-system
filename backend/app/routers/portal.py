from datetime import date, datetime, timezone
import re
import unicodedata
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.database import get_db
from app.core.rbac_middleware import AppAPIException, require_roles, sanitize_ip_address
from app.models.payment import Payment
from app.models.portal import ProfileChangeRequest
from app.models.property import ApartmentOccupancy, Household, Resident
from app.models.user import AuditLog, User
from app.models.vehicle import Vehicle
from app.routers.cashier import build_receipt_pdf_response, load_payment_for_receipt
from app.routers.donations import load_campaigns_page
from app.routers.households import build_household_schema
from app.routers.residents import calculate_age
from app.schemas.donation import DonationCampaignPage
from app.schemas.portal import (
    ChangeRequest as ChangeRequestSchema,
    ChangeRequestCreate,
    ChangeRequestPage,
    ChangeRequestReject,
    ChangeRequestStatus,
    ChangeRequestType,
    PortalHousehold,
)
from app.schemas.resident import ResidentResponse
from app.schemas.vehicle import Vehicle as VehicleSchema

router = APIRouter()

_CCCD_REGEX = re.compile(r"^[0-9]{9,12}$")
_EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)+$")

_RESIDENT_ALLOWED_FIELDS = {
    "full_name",
    "date_of_birth",
    "gender",
    "cccd",
    "phone",
    "email",
    "relationship_to_head",
}
_HOUSEHOLD_ALLOWED_FIELDS = {
    "contact_phone",
    "contact_email",
    "note",
}


def _is_head_relationship(value: Optional[str]) -> bool:
    if not value:
        return False
    normalized = (
        unicodedata.normalize("NFD", value.strip())
        .encode("ascii", "ignore")
        .decode("ascii")
        .upper()
    )
    return " ".join(normalized.split()) == "CHU HO"


def _write_audit_log(
    db: Session,
    request: Request,
    user_id: int,
    action: str,
    entity_type: str,
    entity_id: int,
    old_value: Optional[dict[str, Any]],
    new_value: Optional[dict[str, Any]],
    reason: str,
) -> None:
    client_ip = sanitize_ip_address(request.client.host if request.client else None)
    user_agent = request.headers.get("user-agent")
    db.add(
        AuditLog(
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id),
            old_value=old_value,
            new_value=new_value,
            reason=reason,
            ip_address=client_ip,
            user_agent=user_agent,
        )
    )


def _require_resident_household(db: Session, current_user: User) -> Household:
    """
    Xác định hộ gia đình 100% từ current_user.household_id (chống IDOR — US-33, AC-33.1).
    Không bao giờ nhận household_id từ client cho các endpoint /portal/*.
    """
    if not current_user.household_id:
        raise AppAPIException(
            status_code=status.HTTP_403_FORBIDDEN,
            code="FORBIDDEN",
            message="Tài khoản cư dân chưa được liên kết với hộ gia đình nào.",
        )

    household = db.scalar(
        select(Household).where(Household.id == current_user.household_id)
    )
    if not household:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message="Không tìm thấy hồ sơ hộ gia đình liên kết với tài khoản.",
        )
    return household


def _parse_iso_date(raw: Any, field_name: str) -> date:
    if isinstance(raw, date) and not isinstance(raw, datetime):
        return raw
    if isinstance(raw, str):
        try:
            return date.fromisoformat(raw.strip())
        except ValueError:
            pass
    raise AppAPIException(
        status_code=status.HTTP_400_BAD_REQUEST,
        code="VALIDATION_ERROR",
        message=f"Trường '{field_name}' phải có định dạng ngày hợp lệ (YYYY-MM-DD).",
        details=[{"field": f"proposed_data.{field_name}", "message": "Định dạng ngày không hợp lệ."}],
    )


def _validate_and_normalize_proposed_data(
    request_type: ChangeRequestType,
    proposed_data: Dict[str, Any],
    resident: Optional[Resident] = None,
) -> Dict[str, Any]:
    """
    Kiểm tra allowlist (chống mass-assignment) và chuẩn hóa từng trường trong proposed_data.
    """
    if not isinstance(proposed_data, dict) or not proposed_data:
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message="Dữ liệu đề nghị chỉnh sửa (proposed_data) không được để trống.",
            details=[{"field": "proposed_data", "message": "Phải có ít nhất một trường dữ liệu."}],
        )

    allowed = (
        _HOUSEHOLD_ALLOWED_FIELDS
        if request_type == ChangeRequestType.UPDATE_HOUSEHOLD
        else _RESIDENT_ALLOWED_FIELDS
    )
    disallowed = sorted(set(proposed_data.keys()) - allowed)
    if disallowed:
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message=f"Các trường không được phép đề nghị chỉnh sửa: {', '.join(disallowed)}.",
            details=[
                {"field": f"proposed_data.{k}", "message": "Trường này không nằm trong danh mục cho phép chỉnh sửa."}
                for k in disallowed
            ],
        )

    normalized: Dict[str, Any] = {}

    if request_type == ChangeRequestType.UPDATE_HOUSEHOLD:
        if "contact_phone" in proposed_data:
            raw = proposed_data["contact_phone"]
            if raw is None or (isinstance(raw, str) and not raw.strip()):
                normalized["contact_phone"] = None
            elif isinstance(raw, str):
                cleaned = raw.strip()
                if len(cleaned) > 50:
                    raise AppAPIException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        code="VALIDATION_ERROR",
                        message="Số điện thoại liên hệ tối đa 50 ký tự.",
                        details=[{"field": "proposed_data.contact_phone", "message": "Tối đa 50 ký tự."}],
                    )
                normalized["contact_phone"] = cleaned
            else:
                raise AppAPIException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="VALIDATION_ERROR",
                    message="Số điện thoại liên hệ phải là chuỗi ký tự.",
                    details=[{"field": "proposed_data.contact_phone", "message": "Kiểu dữ liệu không hợp lệ."}],
                )

        if "contact_email" in proposed_data:
            raw = proposed_data["contact_email"]
            if raw is None or (isinstance(raw, str) and not raw.strip()):
                normalized["contact_email"] = None
            elif isinstance(raw, str):
                cleaned = raw.strip()
                if len(cleaned) > 255 or not _EMAIL_REGEX.match(cleaned):
                    raise AppAPIException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        code="VALIDATION_ERROR",
                        message="Email liên hệ không đúng định dạng.",
                        details=[{"field": "proposed_data.contact_email", "message": "Email không hợp lệ."}],
                    )
                normalized["contact_email"] = cleaned
            else:
                raise AppAPIException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="VALIDATION_ERROR",
                    message="Email liên hệ phải là chuỗi ký tự.",
                    details=[{"field": "proposed_data.contact_email", "message": "Kiểu dữ liệu không hợp lệ."}],
                )

        if "note" in proposed_data:
            raw = proposed_data["note"]
            if raw is None or (isinstance(raw, str) and not raw.strip()):
                normalized["note"] = None
            elif isinstance(raw, str):
                cleaned = raw.strip()
                if len(cleaned) > 1000:
                    raise AppAPIException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        code="VALIDATION_ERROR",
                        message="Ghi chú tối đa 1000 ký tự.",
                        details=[{"field": "proposed_data.note", "message": "Tối đa 1000 ký tự."}],
                    )
                normalized["note"] = cleaned
            else:
                raise AppAPIException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="VALIDATION_ERROR",
                    message="Ghi chú phải là chuỗi ký tự.",
                    details=[{"field": "proposed_data.note", "message": "Kiểu dữ liệu không hợp lệ."}],
                )

        return normalized

    # ADD_RESIDENT bắt buộc đủ họ tên, ngày sinh, giới tính
    if request_type == ChangeRequestType.ADD_RESIDENT:
        for req_field in ("full_name", "date_of_birth", "gender"):
            if req_field not in proposed_data or proposed_data[req_field] is None:
                raise AppAPIException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="VALIDATION_ERROR",
                    message=f"Thiếu trường bắt buộc '{req_field}' khi thêm mới nhân khẩu.",
                    details=[{"field": f"proposed_data.{req_field}", "message": "Trường bắt buộc."}],
                )

    if "full_name" in proposed_data:
        raw = proposed_data["full_name"]
        if not isinstance(raw, str) or not raw.strip() or len(raw.strip()) > 255:
            raise AppAPIException(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="VALIDATION_ERROR",
                message="Họ và tên nhân khẩu không được để trống và tối đa 255 ký tự.",
                details=[{"field": "proposed_data.full_name", "message": "Họ và tên không hợp lệ."}],
            )
        normalized["full_name"] = raw.strip()

    parsed_dob: Optional[date] = None
    if "date_of_birth" in proposed_data:
        parsed_dob = _parse_iso_date(proposed_data["date_of_birth"], "date_of_birth")
        if parsed_dob > date.today():
            raise AppAPIException(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="VALIDATION_ERROR",
                message="Ngày sinh không được lớn hơn ngày hiện tại.",
                details=[{"field": "proposed_data.date_of_birth", "message": "Ngày sinh nằm ở tương lai."}],
            )
        normalized["date_of_birth"] = parsed_dob.isoformat()

    if "gender" in proposed_data:
        raw = proposed_data["gender"]
        if not isinstance(raw, str) or raw.strip().upper() not in ("NAM", "NU", "KHAC"):
            raise AppAPIException(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="VALIDATION_ERROR",
                message="Giới tính chỉ có thể là NAM, NU hoặc KHAC.",
                details=[{"field": "proposed_data.gender", "message": "Giới tính không hợp lệ."}],
            )
        normalized["gender"] = raw.strip().upper()

    if "cccd" in proposed_data:
        raw = proposed_data["cccd"]
        if raw is None or (isinstance(raw, str) and not raw.strip()):
            normalized["cccd"] = None
        elif isinstance(raw, str):
            cleaned = raw.strip()
            if not _CCCD_REGEX.match(cleaned):
                raise AppAPIException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="VALIDATION_ERROR",
                    message="Số CCCD/CMND phải gồm từ 9 đến 12 chữ số hợp lệ.",
                    details=[{"field": "proposed_data.cccd", "message": "Định dạng CCCD/CMND không hợp lệ."}],
                )
            normalized["cccd"] = cleaned
        else:
            raise AppAPIException(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="VALIDATION_ERROR",
                message="Số CCCD/CMND phải là chuỗi ký tự.",
                details=[{"field": "proposed_data.cccd", "message": "Kiểu dữ liệu không hợp lệ."}],
            )

    if "phone" in proposed_data:
        raw = proposed_data["phone"]
        if raw is None or (isinstance(raw, str) and not raw.strip()):
            normalized["phone"] = None
        elif isinstance(raw, str) and len(raw.strip()) <= 50:
            normalized["phone"] = raw.strip()
        else:
            raise AppAPIException(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="VALIDATION_ERROR",
                message="Số điện thoại không hợp lệ (tối đa 50 ký tự).",
                details=[{"field": "proposed_data.phone", "message": "Số điện thoại không hợp lệ."}],
            )

    if "email" in proposed_data:
        raw = proposed_data["email"]
        if raw is None or (isinstance(raw, str) and not raw.strip()):
            normalized["email"] = None
        elif isinstance(raw, str) and len(raw.strip()) <= 255 and _EMAIL_REGEX.match(raw.strip()):
            normalized["email"] = raw.strip()
        else:
            raise AppAPIException(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="VALIDATION_ERROR",
                message="Địa chỉ email không đúng định dạng.",
                details=[{"field": "proposed_data.email", "message": "Email không hợp lệ."}],
            )

    if "relationship_to_head" in proposed_data:
        raw = proposed_data["relationship_to_head"]
        if raw is None or (isinstance(raw, str) and not raw.strip()):
            normalized["relationship_to_head"] = None
        elif isinstance(raw, str) and len(raw.strip()) <= 100:
            normalized["relationship_to_head"] = raw.strip()
        else:
            raise AppAPIException(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="VALIDATION_ERROR",
                message="Quan hệ với chủ hộ tối đa 100 ký tự.",
                details=[{"field": "proposed_data.relationship_to_head", "message": "Giá trị không hợp lệ."}],
            )

        rel_val = normalized["relationship_to_head"]
        if request_type == ChangeRequestType.ADD_RESIDENT and _is_head_relationship(rel_val):
            raise AppAPIException(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="VALIDATION_ERROR",
                message="Không thể đặt quan hệ 'CHỦ HỘ' cho nhân khẩu mới thêm qua cổng thông tin.",
                details=[
                    {
                        "field": "proposed_data.relationship_to_head",
                        "message": "Nhân khẩu mới không thể là Chủ hộ; vui lòng thực hiện nghiệp vụ Đổi chủ hộ.",
                    }
                ],
            )
        if request_type == ChangeRequestType.UPDATE_RESIDENT and resident is not None:
            if resident.is_head and not _is_head_relationship(rel_val):
                raise AppAPIException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="VALIDATION_ERROR",
                    message="Không thể thay đổi quan hệ của Chủ hộ hiện tại khỏi 'CHỦ HỘ'.",
                    details=[
                        {
                            "field": "proposed_data.relationship_to_head",
                            "message": "Chủ hộ phải giữ quan hệ 'CHỦ HỘ'; vui lòng dùng luồng Đổi chủ hộ.",
                        }
                    ],
                )
            if not resident.is_head and _is_head_relationship(rel_val):
                raise AppAPIException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="VALIDATION_ERROR",
                    message="Không thể đặt quan hệ 'CHỦ HỘ' cho nhân khẩu không phải Chủ hộ.",
                    details=[
                        {
                            "field": "proposed_data.relationship_to_head",
                            "message": "Vui lòng sử dụng nghiệp vụ Đổi chủ hộ để thay đổi Chủ hộ.",
                        }
                    ],
                )

    # Kiểm tra ràng buộc tuổi >= 14 bắt buộc có CCCD (AC-05.3 & ADR-001)
    if request_type == ChangeRequestType.ADD_RESIDENT:
        assert parsed_dob is not None
        if calculate_age(parsed_dob) >= 14 and not normalized.get("cccd"):
            raise AppAPIException(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="VALIDATION_ERROR",
                message="Nhân khẩu từ 14 tuổi trở lên bắt buộc phải có số CCCD/CMND.",
                details=[{"field": "proposed_data.cccd", "message": "Bắt buộc đối với nhân khẩu từ 14 tuổi trở lên."}],
            )
    elif request_type == ChangeRequestType.UPDATE_RESIDENT and resident is not None:
        if "date_of_birth" in normalized or "cccd" in normalized:
            target_dob = parsed_dob if parsed_dob is not None else resident.date_of_birth
            target_cccd = normalized["cccd"] if "cccd" in normalized else resident.cccd
            if calculate_age(target_dob) >= 14 and not target_cccd:
                raise AppAPIException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="VALIDATION_ERROR",
                    message="Nhân khẩu từ 14 tuổi trở lên bắt buộc phải có số CCCD/CMND.",
                    details=[{"field": "proposed_data.cccd", "message": "Bắt buộc đối với nhân khẩu từ 14 tuổi trở lên."}],
                )

    return normalized


def _load_change_request_eager(db: Session, request_id: int) -> Optional[ProfileChangeRequest]:
    return db.scalar(
        select(ProfileChangeRequest)
        .options(
            joinedload(ProfileChangeRequest.household)
            .selectinload(Household.occupancies)
            .joinedload(ApartmentOccupancy.apartment)
        )
        .where(ProfileChangeRequest.id == request_id)
    )


# =====================================================================
# US-33: GET /portal/household — Xem thông tin hộ và nhân khẩu của mình
# =====================================================================
@router.get(
    "/portal/household",
    response_model=PortalHousehold,
    status_code=status.HTTP_200_OK,
    tags=["Portal"],
    summary="Xem thông tin hộ và nhân khẩu của mình",
    description=(
        "Cư dân tra cứu thông tin hộ gia đình, căn hộ, danh sách nhân khẩu và phương tiện đã đăng ký của chính hộ mình "
        "(US-33, AC-33.1, ADR-005). Hộ được xác định từ token, chống IDOR. Phân quyền: RESIDENT."
    ),
    operation_id="getPortalHousehold",
)
def get_portal_household(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("RESIDENT")),
) -> PortalHousehold:
    household = _require_resident_household(db, current_user)
    household_dto = build_household_schema(db, household)

    residents = db.scalars(
        select(Resident)
        .where(
            Resident.household_id == household.id,
            Resident.is_deleted.is_(False),
        )
        .order_by(Resident.is_head.desc(), Resident.id.asc())
    ).all()

    vehicles = db.scalars(
        select(Vehicle)
        .where(
            Vehicle.household_id == household.id,
            Vehicle.status == "ACTIVE",
        )
        .order_by(Vehicle.id.asc())
    ).all()

    return PortalHousehold(
        household=household_dto,
        residents=[ResidentResponse.model_validate(r) for r in residents],
        vehicles=[VehicleSchema.model_validate(v) for v in vehicles],
    )


# =====================================================================
# US-34: GET /portal/change-requests — Các đề nghị chỉnh sửa đã gửi
# =====================================================================
@router.get(
    "/portal/change-requests",
    response_model=ChangeRequestPage,
    status_code=status.HTTP_200_OK,
    tags=["Portal"],
    summary="Các đề nghị chỉnh sửa đã gửi",
    description="Cư dân xem danh sách các đề nghị chỉnh sửa thông tin thuộc hộ mình (US-34). Phân quyền: RESIDENT.",
    operation_id="listPortalChangeRequests",
)
def list_portal_change_requests(
    page: int = Query(default=1, ge=1, description="Số trang (bắt đầu từ 1)"),
    page_size: int = Query(default=20, ge=1, le=100, description="Số bản ghi mỗi trang (1-100)"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("RESIDENT")),
) -> ChangeRequestPage:
    household = _require_resident_household(db, current_user)

    base_query = select(ProfileChangeRequest).where(
        ProfileChangeRequest.household_id == household.id
    )
    total = db.scalar(select(func.count()).select_from(base_query.subquery())) or 0

    rows = db.scalars(
        base_query.options(
            joinedload(ProfileChangeRequest.household)
            .selectinload(Household.occupancies)
            .joinedload(ApartmentOccupancy.apartment)
        )
        .order_by(ProfileChangeRequest.created_at.desc(), ProfileChangeRequest.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return ChangeRequestPage(
        items=[ChangeRequestSchema.model_validate(row) for row in rows],
        page=page,
        page_size=page_size,
        total=total,
    )


# =====================================================================
# US-34: POST /portal/change-requests — Gửi đề nghị chỉnh sửa thông tin
# =====================================================================
@router.post(
    "/portal/change-requests",
    response_model=ChangeRequestSchema,
    status_code=status.HTTP_201_CREATED,
    tags=["Portal"],
    summary="Gửi đề nghị chỉnh sửa thông tin",
    description=(
        "Cư dân gửi đề nghị chỉnh sửa thông tin hộ / nhân khẩu kèm danh sách tệp minh chứng lên BQT xét duyệt "
        "(US-34, AC-34.1). Phân quyền: RESIDENT."
    ),
    operation_id="createChangeRequest",
)
def create_change_request(
    req: ChangeRequestCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("RESIDENT")),
) -> ChangeRequestSchema:
    household = _require_resident_household(db, current_user)
    if household.status != "ACTIVE":
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message="Hộ gia đình hiện không ở trạng thái hoạt động, không thể gửi đề nghị chỉnh sửa.",
        )

    target_resident: Optional[Resident] = None
    if req.request_type == ChangeRequestType.UPDATE_RESIDENT:
        # Chống IDOR (AC-33.1, AC-44.2): chỉ chấp nhận resident thuộc chính household_id của cư dân
        candidate_resident = db.scalar(
            select(Resident).where(
                Resident.id == req.resident_id,
                Resident.is_deleted.is_(False),
            )
        )
        if candidate_resident and candidate_resident.household_id != household.id:
            _write_audit_log(
                db=db,
                request=request,
                user_id=current_user.id,
                action="ACCESS_DENIED",
                entity_type="RESIDENT",
                entity_id=candidate_resident.id,
                old_value=None,
                new_value={"attempted_resident_id": candidate_resident.id},
                reason=(
                    f"IDOR attempt: Cư dân hộ {household.id} cố ý gửi đề nghị chỉnh sửa "
                    f"nhân khẩu ID {candidate_resident.id} thuộc hộ {candidate_resident.household_id}."
                ),
            )
            db.commit()
            candidate_resident = None

        if not candidate_resident:
            # Trả cùng một thông báo 404 NOT_FOUND để không rò rỉ sự tồn tại của ID ở hộ khác
            raise AppAPIException(
                status_code=status.HTTP_404_NOT_FOUND,
                code="NOT_FOUND",
                message="Không tìm thấy thông tin nhân khẩu trong hộ gia đình của bạn.",
            )
        target_resident = candidate_resident
        if target_resident.residence_status not in ("THUONG_TRU", "TAM_VANG"):
            raise AppAPIException(
                status_code=status.HTTP_409_CONFLICT,
                code="INVALID_STATE_TRANSITION",
                message=(
                    f"Nhân khẩu '{target_resident.full_name}' đang ở trạng thái "
                    f"'{target_resident.residence_status}', không thể tạo đề nghị chỉnh sửa thông tin."
                ),
            )

    normalized_data = _validate_and_normalize_proposed_data(
        request_type=req.request_type,
        proposed_data=req.proposed_data,
        resident=target_resident,
    )

    change_req = ProfileChangeRequest(
        household_id=household.id,
        resident_id=req.resident_id,
        requested_by=current_user.id,
        request_type=req.request_type.value,
        proposed_data=normalized_data,
        evidence_files=req.evidence_files,
        status=ChangeRequestStatus.PENDING.value,
    )
    db.add(change_req)
    db.flush()

    _write_audit_log(
        db=db,
        request=request,
        user_id=current_user.id,
        action="CREATE_CHANGE_REQUEST",
        entity_type="PROFILE_CHANGE_REQUEST",
        entity_id=change_req.id,
        old_value=None,
        new_value={
            "id": change_req.id,
            "household_id": household.id,
            "resident_id": change_req.resident_id,
            "request_type": change_req.request_type,
            "proposed_data": change_req.proposed_data,
            "status": change_req.status,
        },
        reason=f"Cư dân gửi đề nghị chỉnh sửa loại {change_req.request_type} cho hộ {household.household_code}.",
    )
    db.commit()

    loaded = _load_change_request_eager(db, change_req.id)
    return ChangeRequestSchema.model_validate(loaded)


# =====================================================================
# US-20: GET /portal/payments/{id}/receipt — Cư dân tải biên lai PDF của hộ mình
# =====================================================================
@router.get(
    "/portal/payments/{id}/receipt",
    status_code=status.HTTP_200_OK,
    tags=["Portal"],
    summary="Tải biên lai PDF của hộ mình",
    description=(
        "Cư dân tải biên lai thu tiền điện tử PDF thuộc hộ gia đình của chính mình (US-20). "
        "Biên lai không thuộc hộ của token trả `404` và ghi Audit Log `ACCESS_DENIED` (AC-44.2). "
        "Từ lần tải/in thứ 2 trở đi, biên lai tự động đóng dấu BẢN SAO (AC-20.2). Phân quyền: RESIDENT."
    ),
    operation_id="getPortalPaymentReceipt",
    responses={
        200: {
            "description": "File PDF biên lai thu tiền của hộ gia đình",
            "content": {"application/pdf": {"schema": {"type": "string", "format": "binary"}}},
        }
    },
)
def get_portal_payment_receipt(
    id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("RESIDENT")),
) -> Response:
    household = _require_resident_household(db, current_user)

    locked_payment = db.scalar(
        select(Payment).where(Payment.id == id).with_for_update()
    )
    if not locked_payment:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message="Không tìm thấy biên lai thanh toán.",
            details=[{"field": "id", "message": f"Biên lai với ID {id} không tồn tại."}],
        )

    if locked_payment.household_id != household.id:
        _write_audit_log(
            db=db,
            request=request,
            user_id=current_user.id,
            action="ACCESS_DENIED",
            entity_type="PAYMENT",
            entity_id=id,
            old_value=None,
            new_value={
                "attempted_payment_id": id,
                "resident_household_id": household.id,
            },
            reason=f"Cư dân hộ #{household.id} cố gắng tải biên lai PDF #{id} thuộc hộ khác.",
        )
        db.commit()
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message="Không tìm thấy biên lai thanh toán.",
            details=[{"field": "id", "message": f"Biên lai với ID {id} không tồn tại."}],
        )

    # Giữ khóa dòng FOR UPDATE xuyên suốt quá trình render PDF để bảo toàn snapshot print_count (BE-04)
    next_print_count = int(locked_payment.print_count or 0) + 1
    locked_payment.print_count = next_print_count
    db.flush()

    loaded_payment = load_payment_for_receipt(db, locked_payment.id)
    pdf_response = build_receipt_pdf_response(
        loaded_payment or locked_payment,
        print_count_override=next_print_count,
    )
    db.commit()
    return pdf_response


# =====================================================================
# US-40: GET /portal/donation-campaigns — Cư dân xem tổng hợp đợt vận động (WL-026)
# =====================================================================
@router.get(
    "/portal/donation-campaigns",
    response_model=DonationCampaignPage,
    status_code=status.HTTP_200_OK,
    tags=["Portal"],
    summary="Xem các đợt vận động (chỉ tổng hợp)",
    description=(
        "Cư dân xem danh sách các đợt vận động đóng góp tự nguyện kèm tổng số tiền đã vận động (US-40). "
        "Tuyệt đối không trả danh tính hay số tiền đóng góp chi tiết của hộ khác (WL-026). Phân quyền: RESIDENT."
    ),
    operation_id="listPortalCampaigns",
)
def list_portal_campaigns(
    page: int = Query(default=1, ge=1, description="Số trang (bắt đầu từ 1)"),
    page_size: int = Query(default=20, ge=1, le=100, description="Số bản ghi mỗi trang (1-100)"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("RESIDENT")),
) -> DonationCampaignPage:
    _require_resident_household(db, current_user)
    return load_campaigns_page(
        db=db,
        page=page,
        page_size=page_size,
        status_filter=None,
        exclude_draft=True,
    )


# =====================================================================
# US-34: GET /change-requests — Danh sách đề nghị chỉnh sửa (BQT)
# =====================================================================
@router.get(
    "/change-requests",
    response_model=ChangeRequestPage,
    status_code=status.HTTP_200_OK,
    tags=["Change requests"],
    summary="Danh sách đề nghị chỉnh sửa",
    description="BQT xem và lọc danh sách đề nghị chỉnh sửa thông tin từ cư dân theo trạng thái (US-34). Phân quyền: ADMIN.",
    operation_id="listChangeRequests",
)
def list_change_requests(
    page: int = Query(default=1, ge=1, description="Số trang (bắt đầu từ 1)"),
    page_size: int = Query(default=20, ge=1, le=100, description="Số bản ghi mỗi trang (1-100)"),
    status_param: Optional[str] = Query(
        default=None,
        alias="status",
        description="Lọc theo trạng thái (PENDING, APPROVED, REJECTED)",
    ),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("ADMIN")),
) -> ChangeRequestPage:
    query = select(ProfileChangeRequest)

    if status_param is not None:
        status_clean = status_param.strip().upper()
        valid_statuses = {s.value for s in ChangeRequestStatus}
        if status_clean not in valid_statuses:
            raise AppAPIException(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="VALIDATION_ERROR",
                message="Trạng thái đề nghị chỉnh sửa chỉ có thể là PENDING, APPROVED hoặc REJECTED.",
                details=[{"field": "status", "message": f"Giá trị không hợp lệ: {status_param}"}],
            )
        query = query.where(ProfileChangeRequest.status == status_clean)

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0

    rows = db.scalars(
        query.options(
            joinedload(ProfileChangeRequest.household)
            .selectinload(Household.occupancies)
            .joinedload(ApartmentOccupancy.apartment)
        )
        .order_by(ProfileChangeRequest.created_at.desc(), ProfileChangeRequest.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return ChangeRequestPage(
        items=[ChangeRequestSchema.model_validate(row) for row in rows],
        page=page,
        page_size=page_size,
        total=total,
    )


# =====================================================================
# US-34: PUT /change-requests/{id}/approve — Duyệt đề nghị chỉnh sửa
# =====================================================================
@router.put(
    "/change-requests/{request_id:int}/approve",
    response_model=ChangeRequestSchema,
    status_code=status.HTTP_200_OK,
    tags=["Change requests"],
    summary="Duyệt đề nghị chỉnh sửa",
    description=(
        "BQT phê duyệt đề nghị chỉnh sửa và áp dụng proposed_data vào dữ liệu gốc trong cùng một giao dịch "
        "kèm ghi Audit Log (US-34, AC-34.2). Phân quyền: ADMIN."
    ),
    operation_id="approveChangeRequest",
)
def approve_change_request(
    request_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN")),
) -> ChangeRequestSchema:
    change_req = db.scalar(
        select(ProfileChangeRequest)
        .where(ProfileChangeRequest.id == request_id)
        .with_for_update()
    )
    if not change_req:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message=f"Không tìm thấy đề nghị chỉnh sửa có ID {request_id}.",
        )

    if change_req.status != ChangeRequestStatus.PENDING.value:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="REQUEST_ALREADY_PROCESSED",
            message=f"Đề nghị chỉnh sửa ID {request_id} đã được xử lý trước đó (trạng thái '{change_req.status}').",
        )

    req_type = ChangeRequestType(change_req.request_type)
    household = db.scalar(select(Household).where(Household.id == change_req.household_id))
    if not household:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message=f"Không tìm thấy hộ gia đình ID {change_req.household_id} của đề nghị này.",
        )
    if household.status != "ACTIVE":
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="HOUSEHOLD_INACTIVE",
            message=f"Hộ gia đình '{household.household_code}' đã ngừng hoạt động (INACTIVE), không thể phê duyệt đề nghị.",
        )

    old_snapshot: Dict[str, Any] = {}
    applied_snapshot: Dict[str, Any] = {}

    if req_type == ChangeRequestType.UPDATE_RESIDENT:
        resident = db.scalar(
            select(Resident).where(
                Resident.id == change_req.resident_id,
                Resident.household_id == change_req.household_id,
                Resident.is_deleted.is_(False),
            )
        )
        if not resident:
            raise AppAPIException(
                status_code=status.HTTP_404_NOT_FOUND,
                code="NOT_FOUND",
                message=f"Không tìm thấy nhân khẩu ID {change_req.resident_id} để áp dụng chỉnh sửa.",
            )
        if resident.residence_status not in ("THUONG_TRU", "TAM_VANG"):
            raise AppAPIException(
                status_code=status.HTTP_409_CONFLICT,
                code="INVALID_STATE_TRANSITION",
                message=(
                    f"Nhân khẩu '{resident.full_name}' đang ở trạng thái "
                    f"'{resident.residence_status}', không thể phê duyệt chỉnh sửa thông tin."
                ),
            )

        data = _validate_and_normalize_proposed_data(req_type, change_req.proposed_data, resident=resident)

        if "cccd" in data and data["cccd"] and data["cccd"] != resident.cccd:
            existing_cccd = db.scalar(
                select(Resident).where(
                    Resident.cccd == data["cccd"],
                    Resident.id != resident.id,
                    Resident.is_deleted.is_(False),
                )
            )
            if existing_cccd:
                raise AppAPIException(
                    status_code=status.HTTP_409_CONFLICT,
                    code="DUPLICATE_CCCD",
                    message=f"Số CCCD/CMND '{data['cccd']}' đã tồn tại trên hệ thống.",
                )

        old_snapshot = {
            "resident_id": resident.id,
            "full_name": resident.full_name,
            "date_of_birth": resident.date_of_birth.isoformat() if resident.date_of_birth else None,
            "gender": resident.gender,
            "cccd": resident.cccd,
            "phone": resident.phone,
            "email": resident.email,
            "relationship_to_head": resident.relationship_to_head,
        }

        if "full_name" in data:
            resident.full_name = data["full_name"]
        if "date_of_birth" in data:
            resident.date_of_birth = date.fromisoformat(data["date_of_birth"])
        if "gender" in data:
            resident.gender = data["gender"]
        if "cccd" in data:
            resident.cccd = data["cccd"]
        if "phone" in data:
            resident.phone = data["phone"]
        if "email" in data:
            resident.email = data["email"]
        if "relationship_to_head" in data:
            resident.relationship_to_head = data["relationship_to_head"]

        applied_snapshot = {
            "resident_id": resident.id,
            "full_name": resident.full_name,
            "date_of_birth": resident.date_of_birth.isoformat() if resident.date_of_birth else None,
            "gender": resident.gender,
            "cccd": resident.cccd,
            "phone": resident.phone,
            "email": resident.email,
            "relationship_to_head": resident.relationship_to_head,
        }

    elif req_type == ChangeRequestType.ADD_RESIDENT:
        data = _validate_and_normalize_proposed_data(req_type, change_req.proposed_data)

        if data.get("cccd"):
            existing_cccd = db.scalar(
                select(Resident).where(
                    Resident.cccd == data["cccd"],
                    Resident.is_deleted.is_(False),
                )
            )
            if existing_cccd:
                raise AppAPIException(
                    status_code=status.HTTP_409_CONFLICT,
                    code="DUPLICATE_CCCD",
                    message=f"Số CCCD/CMND '{data['cccd']}' đã tồn tại trên hệ thống.",
                )

        new_resident = Resident(
            household_id=change_req.household_id,
            full_name=data["full_name"],
            date_of_birth=date.fromisoformat(data["date_of_birth"]),
            gender=data["gender"],
            cccd=data.get("cccd"),
            phone=data.get("phone"),
            email=data.get("email"),
            relationship_to_head=data.get("relationship_to_head") or "THÀNH VIÊN",
            is_head=False,
            residence_status="THUONG_TRU",
            status_effective_date=date.today(),
            is_deleted=False,
        )
        db.add(new_resident)
        try:
            db.flush()
        except IntegrityError as exc:
            db.rollback()
            raise AppAPIException(
                status_code=status.HTTP_409_CONFLICT,
                code="DUPLICATE_CCCD",
                message="Số CCCD/CMND bị trùng trên hệ thống khi tạo nhân khẩu mới.",
            ) from exc

        change_req.resident_id = new_resident.id
        old_snapshot = {"action": "ADD_RESIDENT", "household_id": change_req.household_id}
        applied_snapshot = {
            "resident_id": new_resident.id,
            "full_name": new_resident.full_name,
            "date_of_birth": new_resident.date_of_birth.isoformat(),
            "gender": new_resident.gender,
            "cccd": new_resident.cccd,
        }

    else:  # UPDATE_HOUSEHOLD
        data = _validate_and_normalize_proposed_data(req_type, change_req.proposed_data)
        old_snapshot = {
            "household_id": household.id,
            "contact_phone": household.contact_phone,
            "contact_email": household.contact_email,
            "note": household.note,
        }
        if "contact_phone" in data:
            household.contact_phone = data["contact_phone"]
        if "contact_email" in data:
            household.contact_email = data["contact_email"]
        if "note" in data:
            household.note = data["note"]
        applied_snapshot = {
            "household_id": household.id,
            "contact_phone": household.contact_phone,
            "contact_email": household.contact_email,
            "note": household.note,
        }

    change_req.status = ChangeRequestStatus.APPROVED.value
    change_req.reviewed_by = current_user.id
    change_req.reviewed_at = datetime.now(timezone.utc)

    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="DUPLICATE_CCCD",
            message="Xung đột dữ liệu duy nhất (trùng CCCD) khi phê duyệt đề nghị chỉnh sửa.",
        ) from exc

    _write_audit_log(
        db=db,
        request=request,
        user_id=current_user.id,
        action="APPROVE_CHANGE_REQUEST",
        entity_type="PROFILE_CHANGE_REQUEST",
        entity_id=change_req.id,
        old_value={"status": "PENDING", "target": old_snapshot},
        new_value={"status": "APPROVED", "target": applied_snapshot},
        reason=f"BQT phê duyệt đề nghị chỉnh sửa #{change_req.id} ({change_req.request_type}).",
    )
    db.commit()

    loaded = _load_change_request_eager(db, change_req.id)
    return ChangeRequestSchema.model_validate(loaded)


# =====================================================================
# US-34: PUT /change-requests/{id}/reject — Từ chối đề nghị chỉnh sửa
# =====================================================================
@router.put(
    "/change-requests/{request_id:int}/reject",
    response_model=ChangeRequestSchema,
    status_code=status.HTTP_200_OK,
    tags=["Change requests"],
    summary="Từ chối đề nghị chỉnh sửa",
    description="BQT từ chối đề nghị chỉnh sửa với lý do bắt buộc và ghi Audit Log (US-34, AC-34.3). Phân quyền: ADMIN.",
    operation_id="rejectChangeRequest",
)
def reject_change_request(
    request_id: int,
    req: ChangeRequestReject,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN")),
) -> ChangeRequestSchema:
    change_req = db.scalar(
        select(ProfileChangeRequest)
        .where(ProfileChangeRequest.id == request_id)
        .with_for_update()
    )
    if not change_req:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message=f"Không tìm thấy đề nghị chỉnh sửa có ID {request_id}.",
        )

    if change_req.status != ChangeRequestStatus.PENDING.value:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="REQUEST_ALREADY_PROCESSED",
            message=f"Đề nghị chỉnh sửa ID {request_id} đã được xử lý trước đó (trạng thái '{change_req.status}').",
        )

    change_req.status = ChangeRequestStatus.REJECTED.value
    change_req.reject_reason = req.reject_reason
    change_req.reviewed_by = current_user.id
    change_req.reviewed_at = datetime.now(timezone.utc)

    _write_audit_log(
        db=db,
        request=request,
        user_id=current_user.id,
        action="REJECT_CHANGE_REQUEST",
        entity_type="PROFILE_CHANGE_REQUEST",
        entity_id=change_req.id,
        old_value={"status": "PENDING"},
        new_value={"status": "REJECTED", "reject_reason": req.reject_reason},
        reason=req.reject_reason,
    )
    db.commit()

    loaded = _load_change_request_eager(db, change_req.id)
    return ChangeRequestSchema.model_validate(loaded)
