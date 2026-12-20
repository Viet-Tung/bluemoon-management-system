# Thiết kế Backend cụm Cổng Cư dân Hồ sơ

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [RESIDENT_PORTAL_PROFILE.md](../../../specs/sprint_3/RESIDENT_PORTAL_PROFILE.md) (`v2.0`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)
- Lược đồ cơ sở dữ liệu chuẩn: [01_schema.sql](../../../../database/01_schema.sql)

### Kiến trúc gói
Cụm Cổng Cư dân và Hồ sơ nằm tại `models/portal.py`, `schemas/portal.py` và `routers/portal.py` (kết hợp upload minh chứng và phục vụ các endpoint tài chính/đóng góp liên thông cho `RESIDENT`):

```text
backend/app/
├── main.py                       # Mount portal_router tại /api/v1
├── models/
│   └── portal.py                 # ProfileChangeRequest (household_code, apartment_code properties)
├── schemas/
│   └── portal.py                 # ChangeRequestType/Status, PortalHousehold, ChangeRequestCreate/Reject/Page, EvidenceUploadResult
└── routers/
    └── portal.py                 # /portal/household, /portal/change-requests*, /change-requests/{id}/{approve,reject}
```

### Sơ đồ lớp thiết kế

```mermaid
classDiagram
    class ProfileChangeRequest {
        +int id
        +int household_id
        +int resident_id
        +int requested_by
        +str request_type
        +Dict proposed_data
        +List evidence_files
        +str status
        +str reject_reason
        +int reviewed_by
        +datetime reviewed_at
        +household_code() str
        +apartment_code() str
    }
    class PortalRouter {
        -_is_head_relationship(value) bool
        -_require_resident_household(db, current_user) Household
        -_validate_and_normalize_proposed_data(request_type, proposed_data, resident) Dict
        +get_portal_household(db, current_user) PortalHousehold
        +upload_change_request_evidence(file, current_user) EvidenceUploadResult
        +list_portal_change_requests(...) ChangeRequestPage
        +create_change_request(...) ChangeRequest
        +list_change_requests(...) ChangeRequestPage
        +approve_change_request(...) ChangeRequest
        +reject_change_request(...) ChangeRequest
    }
    PortalRouter --> ProfileChangeRequest : "creates & reviews"
```

#### ProfileChangeRequest

##### Thuộc tính
- `id`, `household_id`, `resident_id`, `requested_by`, `request_type` (`UPDATE_RESIDENT` | `ADD_RESIDENT` | `UPDATE_HOUSEHOLD`), `proposed_data` (`JSON`), `evidence_files` (`JSON`), `status` (`PENDING` | `APPROVED` | `REJECTED`), `reject_reason`, `reviewed_by`, `reviewed_at`, `created_at`.

##### Phương thức
- `household_code` và `apartment_code` tính động qua quan hệ `household`/`occupancies`; schema `PortalHousehold` đóng gói đồng bộ `household`, `residents`, `temporary_stays`, `temporary_absences`, `residency_events` và `vehicles` (`AC-33.1`).

#### PortalRouter

##### Thuộc tính
- Tách hai nhóm tag và phân quyền trên `router`: `Portal` (`require_roles("RESIDENT")`) và `Change requests` (`require_roles("BQT")` — chặn `ADMIN`, `ACCOUNTANT`, `TREASURER`, `RESIDENT` bằng `403 FORBIDDEN`).
- Bộ whitelist trường hợp lệ `_RESIDENT_ALLOWED_FIELDS` và `_HOUSEHOLD_ALLOWED_FIELDS`, loại trừ tuyệt đối các trường tính phí (`area_m2`, `code`, `apartment_code`, `household_code`, `apartment_id` theo `AC-34.4`).

##### Phương thức
- `_require_resident_household`: bắt buộc user gắn `household_id` tồn tại và hộ hợp lệ; khi `RESIDENT` gửi `resident_id` hoặc tham chiếu tài nguyên thuộc hộ khác $\rightarrow$ ghi `AuditLog (ACCESS_DENIED)` và trả **`403 FORBIDDEN`** (`AC-33.2`, `AC-44.2`).
- `_is_head_relationship`: chuẩn hóa dấu Unicode (`NFD` -> ASCII) chặn đặt/gỡ nhãn `'CHỦ HỘ'` trái luồng Đổi chủ hộ.
- `upload_change_request_evidence` (`POST /portal/change-requests/evidence`): tiếp nhận `multipart/form-data`, kiểm tra định dạng/kích thước tệp minh chứng và trả `EvidenceUploadResult` (`file_url`, `file_name`, `201 Created`).
- `create_change_request`: kiểm chuẩn whitelist, không kiểm tra trùng `CCCD` chéo sang hộ khác ở bước gửi đơn để tránh lộ dữ liệu cá nhân (`NFR-011`, `AC-34.5`).
- `approve_change_request`: khóa dòng `ProfileChangeRequest` qua `.with_for_update(of=ProfileChangeRequest)`, kiểm tra `status == 'PENDING'`, kiểm tra `household.status == 'ACTIVE'` và `resident.residence_status IN ('THUONG_TRU', 'TAM_VANG')`, kiểm tra trùng `CCCD` với nhân khẩu đang cư trú ở hộ khác (`409 DUPLICATE_CCCD`, `AC-34.5`), áp dụng cập nhật + ghi `AuditLog (APPROVE_CHANGE_REQUEST)`.
- `reject_change_request`: khóa dòng `ProfileChangeRequest` qua `.with_for_update(of=ProfileChangeRequest)`, kiểm tra tồn tại (`404 NOT_FOUND`) và `status == 'PENDING'` (`409 REQUEST_ALREADY_PROCESSED`), lưu `status = 'REJECTED'`, `reject_reason`, `reviewed_by`, `reviewed_at` và ghi `AuditLog (REJECT_CHANGE_REQUEST)`.

### Sơ đồ trình tự

```mermaid
sequenceDiagram
    participant B as BQT
    participant P as PortalRouter
    participant DB as PostgreSQL

    B->>P: PUT /api/v1/change-requests/{id}/approve
    P->>P: Kiem tra role=BQT (chan ADMIN -> 403)
    P->>DB: SELECT ProfileChangeRequest FOR UPDATE
    alt Khong ton tai hoac khac PENDING
        P-->>B: 404 NOT_FOUND hoac 409 REQUEST_ALREADY_PROCESSED
    else PENDING
        P->>DB: Check Household ACTIVE & Resident THUONG_TRU/TAM_VANG & CCCD unique (AC-34.5)
        P->>DB: UPDATE Resident / Household + UPDATE change_req APPROVED
        P->>DB: INSERT AuditLog (APPROVE_CHANGE_REQUEST)
        P->>DB: COMMIT
        P-->>B: 200 OK (ChangeRequest)
    end
```

### Thiết kế cơ sở dữ liệu

#### Sơ đồ thực thể

```mermaid
erDiagram
    households ||--o{ profile_change_requests : "gui de nghi"
    residents ||--o{ profile_change_requests : "doi tuong"
    users ||--o{ profile_change_requests : "yeu cau / duyet"
    profile_change_requests {
        bigint id PK
        bigint household_id FK
        bigint resident_id FK
        bigint requested_by FK
        varchar request_type
        json proposed_data
        json evidence_files
        varchar status
        text reject_reason
        bigint reviewed_by FK
        timestamptz reviewed_at
    }
```

#### Danh sách bảng
- **`profile_change_requests`**: Lưu vết yêu cầu chỉnh sửa và minh chứng; dữ liệu gốc trong `residents`/`households` chỉ cập nhật tại thời điểm `approve_change_request` thành công trong 1 transaction ACID.

## Truy vết Tiêu chí nghiệm thu (AC Traceability)

| US / AC | Thành phần thiết kế | Ghi chú |
| :--- | :--- | :--- |
| `US-33` / `AC-33.1` | `PortalRouter.get_portal_household`, `PortalHousehold` | Suy hộ từ token, trả đủ 5 danh sách con của hộ |
| `US-33` / `AC-33.2` | `PortalRouter._require_resident_household` | Truy cập chéo hộ trả `403 FORBIDDEN` + `AuditLog (ACCESS_DENIED)` |
| `US-34` / `AC-34.1` | `PortalRouter.upload_change_request_evidence`, `create_change_request`, `ProfileChangeRequest` | Tải minh chứng và tạo đề nghị `PENDING` kèm `AuditLog` |
| `US-34` / `AC-34.2` | `PortalRouter.approve_change_request` (`PUT /change-requests/{id}/approve`) | Khóa `FOR UPDATE`, áp dụng dữ liệu, đặt `APPROVED` + `AuditLog` |
| `US-34` / `AC-34.3` | `PortalRouter.reject_change_request` (`PUT /change-requests/{id}/reject`) | Bắt buộc `reject_reason`, chặn lặp `409 REQUEST_ALREADY_PROCESSED` |
| `US-34` / `AC-34.4` | `_validate_and_normalize_proposed_data`, `_RESIDENT_ALLOWED_FIELDS`, `_HOUSEHOLD_ALLOWED_FIELDS` | Loại trừ trường tính phí (`area_m2`, `apartment_code`, `household_code`...) |
| `US-34` / `AC-34.5` | `PortalRouter.approve_change_request` | Trì hoãn kiểm `409 DUPLICATE_CCCD` tới bước `BQT` duyệt |

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Module Cổng cư dân | Chưa có thiết kế mô hình, schema và router Portal | Khởi tạo `models/portal.py`, `schemas/portal.py`, `routers/portal.py` (`Portal` cho `RESIDENT`, `Change requests` cho `ADMIN`) | Khởi tạo phiên bản |
| Chống IDOR & whitelist | Chưa quy định suy hộ từ token và kiểm duyệt trường | Bổ sung `_require_resident_household` và `_validate_and_normalize_proposed_data` | Khởi tạo phiên bản |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| `_is_head_relationship` | Thiếu chặn đổi quan hệ `'CHỦ HỘ'` qua `proposed_data` | Chuẩn hóa Unicode `NFD` -> ASCII để khóa thao tác sai luồng | `BUG_BE_US_34_PORTAL_ROLE_GUARD_03` |
| Kiểm tra trạng thái hộ/nhân khẩu | Thiếu kiểm tra hộ `ACTIVE` và `THUONG_TRU`/`TAM_VANG` | Bổ sung kiểm tra ở cả `create_change_request` và `approve_change_request` | `BUG_BE_US_34_PORTAL_ROLE_GUARD_03` |
| Khóa dòng `get_portal_payment_receipt` | Kết thúc giao dịch tăng `print_count` trước khi dựng PDF | Giữ `.with_for_update(of=Payment)` qua `build_receipt_pdf_response(..., print_count_override=...)` | `BUG_BE_US_20_PDF_SNAPSHOT_SPAN_04` |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Ranh giới `US-33`/`US-34` & `US-35` | Chưa chốt tách bạch với route liên thông và `US-35` | Chốt tài liệu khớp `RESIDENT_PORTAL_PROFILE.md`, `US-20`, `US-40`, tách `US-35` Sprint 4 | `US-33`, `US-34`, `US-20`, `US-40`, `US-35` |
| Đối chiếu `openapi.yaml` & kiểm thử | Chưa xác nhận đồng bộ cuối kỳ | Xác nhận khớp `docs/openapi.yaml`, `database/01_schema.sql`, `test_us33_34_resident_portal.py` | Nghiệm thu cuối Sprint 3 |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| RBAC `Change requests` | Phân quyền `require_roles("ADMIN")` | Chuyển sang `require_roles("BQT")` và cập nhật sơ đồ trình tự | Đồng bộ SSOT |
| `PortalHousehold` | Thiếu tạm trú, tạm vắng, biến động cư trú | Mở rộng đủ 5 danh sách con theo `AC-33.1` | `AC-33.1` |
| `upload_change_request_evidence` | Chưa thiết kế endpoint `POST /portal/change-requests/evidence` | Bổ sung handler `multipart/form-data` trả `EvidenceUploadResult` | Đồng bộ SSOT |
| IDOR & `DUPLICATE_CCCD` | Chưa nêu rõ mã `403` + log và thời điểm kiểm CCCD | Quy định `403` + `ACCESS_DENIED`, khóa trường tính phí và `409 DUPLICATE_CCCD` khi duyệt | `AC-33.2`, `AC-34.4`, `AC-34.5` |
| Liên kết `API_CONTRACT.md` | Còn dead link `API_CONTRACT.md` | Đã gỡ dead link `API_CONTRACT.md` | Đồng bộ SSOT |
