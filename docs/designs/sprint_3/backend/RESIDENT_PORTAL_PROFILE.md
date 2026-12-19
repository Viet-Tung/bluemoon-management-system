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

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Thay đổi #1 | Chưa có thiết kế mô hình, schema và router Backend cho Cổng Cư dân và Xét duyệt thay đổi hồ sơ. | Thiết lập thiết kế Backend ban đầu cho cụm Cổng Cư dân và Hồ sơ với `models/portal.py` (`ProfileChangeRequest`), `schemas/portal.py` và `routers/portal.py` (tách nhóm tag `Portal` cho `RESIDENT` và `Change requests` cho `ADMIN`). | Khởi tạo phiên bản |
| Xuất báo cáo | — | Quy định cơ chế suy xuất hộ duy nhất từ JWT token (`_require_resident_household`) và chuẩn hóa kiểm duyệt whitelist trường hợp lệ (`_validate_and_normalize_proposed_data`). | Khởi tạo phiên bản |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Bảo mật | Qua rà soát bảo mật và kiểm thử tích hợp Backend, phát hiện thiếu các chốt bảo vệ hộ `INACTIVE`, nhân khẩu `DA_CHUYEN_DI`/`DA_QUA_DOI` và thiếu chặn đổi quan hệ `'CHỦ HỘ'` qua `proposed_data` (`BUG_BE_US_34_PORTAL_ROLE_GUARD_03`), đồng thời `get_portal_payment_receipt` kết thúc giao dịch tăng `print_count` trước khi dựng PDF (`BUG_BE_US_20_PDF_SNAPSHOT_SPAN_04`). | Bổ sung `_is_head_relationship` (chuẩn hóa Unicode `NFD` -> ASCII) cùng các kiểm tra trạng thái hộ `ACTIVE` và nhân khẩu `THUONG_TRU`/`TAM_VANG` ở cả `create_change_request` lẫn `approve_change_request` nhằm khóa thao tác sai quy trình. | `BUG_BE_US_34_PORTAL_ROLE_GUARD_03`, `BUG_BE_US_20_PDF_SNAPSHOT_SPAN_04` |
| Thay đổi #2 | — | Giữ khóa dòng `.with_for_update(of=Payment)` xuyên suốt quá trình dựng PDF trên `get_portal_payment_receipt` thông qua `build_receipt_pdf_response(..., print_count_override=...)` để bảo toàn snapshot `print_count` và watermark `BẢN SAO`. | Đồng bộ theo phiên bản |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Thay đổi #1 | Thiết kế Backend cần được rà soát cho cụm `US-33`, `US-34`, tách bạch rõ với các route liên thông (`US-20`, `US-40`) và hạng mục `US-35` thuộc Sprint 4 trước khi nghiệm thu. | chốt phiên bản tài liệu Thiết kế Backend cụm Cổng Cư dân Hồ sơ cho giai đoạn nghiệm thu cuối Sprint 3, giữ rõ ranh giới `US-33`/`US-34` với các route liên thông (`US-20`, `US-40`) và `US-35` ở Sprint 4. | `US-33`, `US-34`, `US-20`, `US-40`, `US-35` |
| Hợp đồng OpenAPI | — | Xác nhận đồng bộ nhất quán giữa thiết kế lớp/trình tự/CSDL với đặc tả `RESIDENT_PORTAL_PROFILE.md`, hợp đồng API `docs/openapi.yaml`, lược đồ `database/01_schema.sql` và bộ kiểm thử tích hợp `test_us33_34_resident_portal.py`. | Đồng bộ theo phiên bản |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phân quyền (RBAC) | `Change requests` phân quyền `require_roles("ADMIN")`, `PortalHousehold` thiếu dữ liệu tạm trú/tạm vắng/biến động, chưa thiết kế `POST /portal/change-requests/evidence` và liệt kê dead link `API_CONTRACT.md`. | Chuyển phân quyền `/change-requests*` sang `require_roles("BQT")`, mở rộng `PortalHousehold` đầy đủ 5 danh sách con theo `AC-33.1`, bổ sung `upload_change_request_evidence`, quy định `403 FORBIDDEN` + `AuditLog (ACCESS_DENIED)` cho IDOR (`AC-33.2`), bảo vệ trường tính phí (`AC-34.4`) và kiểm tra `409 DUPLICATE_CCCD` ở bước `BQT` duyệt (`AC-34.5`). | `AC-33.1`, `AC-33.2`, `AC-34.4`, `AC-34.5` |
| Tham chiếu tài liệu | — | Gỡ bỏ tham chiếu dead link `API_CONTRACT.md` và cập nhật sơ đồ trình tự theo vai trò `BQT`. | Đồng bộ theo phiên bản |
