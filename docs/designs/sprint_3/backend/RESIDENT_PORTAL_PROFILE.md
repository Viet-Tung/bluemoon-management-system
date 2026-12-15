# Thiết kế Backend cụm Cổng Cư dân Hồ sơ

## Phiên bản hiện tại
v1.2

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [RESIDENT_PORTAL_PROFILE.md](../../../specs/sprint_3/RESIDENT_PORTAL_PROFILE.md) (`v1.3`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml) và [API_CONTRACT.md](../../../API_CONTRACT.md)
- Lược đồ cơ sở dữ liệu chuẩn: [01_schema.sql](../../../../database/01_schema.sql)

### Kiến trúc gói
Cụm Cổng Cư dân và Hồ sơ nằm tại `models/portal.py`, `schemas/portal.py` và `routers/portal.py` (đồng thời `portal.py` mount hai endpoint phục vụ `US-20` và `US-40` dành cho `RESIDENT`):

```text
backend/app/
├── main.py                       # Mount portal_router tại /api/v1
├── models/
│   └── portal.py                 # ProfileChangeRequest (household_code, apartment_code properties)
├── schemas/
│   └── portal.py                 # ChangeRequestType/Status, PortalHousehold, ChangeRequestCreate/Reject/Page
└── routers/
    └── portal.py                 # /portal/household, /portal/change-requests, /change-requests/{id}/{approve,reject}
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
- `household_code` và `apartment_code` tính động qua các quan hệ `household`/`occupancies`; schema `ChangeRequest` chuẩn hóa `evidence_files` bằng `normalize_evidence_files`.

#### PortalRouter

##### Thuộc tính
- Tách hai nhóm tag trên `router`: `Portal` (`require_roles("RESIDENT")`) và `Change requests` (`require_roles("ADMIN")`).
- Bộ whitelist trường hợp lệ `_RESIDENT_ALLOWED_FIELDS` và `_HOUSEHOLD_ALLOWED_FIELDS`.

##### Phương thức
- `_require_resident_household`: bắt buộc user gắn `household_id` tồn tại và hộ hợp lệ.
- `_is_head_relationship`: chuẩn hóa dấu Unicode (`NFD` -> ASCII) chặn đặt/gỡ nhãn `'CHỦ HỘ'` trái luồng Đổi chủ hộ.
- `_validate_and_normalize_proposed_data`: kiểm chuẩn trường được phép, ngày sinh, giới tính, `CCCD` (`9..12` chữ số, bắt buộc nếu `>= 14` tuổi), email.
- `approve_change_request`: khóa dòng `ProfileChangeRequest` qua `.with_for_update()`, kiểm tra `status == 'PENDING'`, kiểm tra `household.status == 'ACTIVE'` và `resident.residence_status IN ('THUONG_TRU', 'TAM_VANG')`, áp dụng cập nhật + kiểm tra trùng CCCD + ghi `AuditLog`.
- `reject_change_request`: khóa dòng `ProfileChangeRequest` qua `.with_for_update()`, kiểm tra tồn tại (`404 NOT_FOUND`) và `status == 'PENDING'` (`409 REQUEST_ALREADY_PROCESSED`), lưu `status = 'REJECTED'`, `reject_reason`, `reviewed_by`, `reviewed_at` và ghi `AuditLog (REJECT_CHANGE_REQUEST)`.

### Sơ đồ trình tự

```mermaid
sequenceDiagram
    participant A as Admin
    participant P as PortalRouter
    participant DB as PostgreSQL

    A->>P: PUT /api/v1/change-requests/{id}/approve
    P->>DB: SELECT ProfileChangeRequest FOR UPDATE
    alt Khong ton tai hoac khac PENDING
        P-->>A: 404 NOT_FOUND hoac 409 REQUEST_ALREADY_PROCESSED
    else PENDING
        P->>DB: Check Household ACTIVE & Resident THUONG_TRU/TAM_VANG & CCCD unique
        P->>DB: UPDATE Resident / Household + UPDATE change_req APPROVED
        P->>DB: INSERT AuditLog (APPROVE_CHANGE_REQUEST)
        P->>DB: COMMIT
        P-->>A: 200 OK (ChangeRequest)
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

### v1.0

#### Nội dung cũ
- Chưa có thiết kế mô hình, schema và router Backend cho Cổng Cư dân và Xét duyệt thay đổi hồ sơ.

#### Nội dung mới
- Thiết lập thiết kế Backend ban đầu cho cụm Cổng Cư dân và Hồ sơ với `models/portal.py` (`ProfileChangeRequest`), `schemas/portal.py` và `routers/portal.py` (tách nhóm tag `Portal` cho `RESIDENT` và `Change requests` cho `ADMIN`).
- Quy định cơ chế suy xuất hộ duy nhất từ JWT token (`_require_resident_household`) và chuẩn hóa kiểm duyệt whitelist trường hợp lệ (`_validate_and_normalize_proposed_data`).

### v1.1

#### Nội dung cũ
- Qua rà soát bảo mật và kiểm thử tích hợp Backend, phát hiện thiếu các chốt bảo vệ hộ `INACTIVE`, nhân khẩu `DA_CHUYEN_DI`/`DA_QUA_DOI` và thiếu chặn đổi quan hệ `'CHỦ HỘ'` qua `proposed_data` (`BUG_BE_US_34_PORTAL_ROLE_GUARD_03`), đồng thời `get_portal_payment_receipt` kết thúc giao dịch tăng `print_count` trước khi dựng PDF (`BUG_BE_US_20_PDF_SNAPSHOT_SPAN_04`).

#### Nội dung mới
- Bổ sung `_is_head_relationship` (chuẩn hóa Unicode `NFD` -> ASCII) cùng các kiểm tra trạng thái hộ `ACTIVE` và nhân khẩu `THUONG_TRU`/`TAM_VANG` ở cả `create_change_request` lẫn `approve_change_request` nhằm khóa thao tác sai quy trình.
- Giữ khóa dòng `.with_for_update()` xuyên suốt quá trình dựng PDF trên `get_portal_payment_receipt` thông qua `build_receipt_pdf_response(..., print_count_override=...)` để bảo toàn snapshot `print_count` và watermark `BẢN SAO`.

### v1.2

#### Nội dung cũ
- Thiết kế Backend cần được rà soát toàn diện cho cụm `US-33`, `US-34`, tách bạch rõ với các route liên thông (`US-20`, `US-40`) và hạng mục `US-35` thuộc Sprint 4 trước khi nghiệm thu.

#### Nội dung mới
- Hoàn thiện và đóng băng tài liệu Thiết kế Backend cụm Cổng Cư dân Hồ sơ cho giai đoạn nghiệm thu cuối Sprint 3, giữ rõ ranh giới `US-33`/`US-34` với các route liên thông (`US-20`, `US-40`) và `US-35` ở Sprint 4.
- Xác nhận đồng bộ nhất quán giữa thiết kế lớp/trình tự/CSDL với đặc tả `RESIDENT_PORTAL_PROFILE.md`, hợp đồng API `docs/openapi.yaml`, lược đồ `database/01_schema.sql` và bộ kiểm thử tích hợp `test_us33_34_resident_portal.py`.
