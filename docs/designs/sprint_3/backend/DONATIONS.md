# Thiết kế Backend cụm Quỹ Đóng góp Tự nguyện

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [DONATIONS.md](../../../specs/sprint_3/DONATIONS.md) (`v2.0`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)
- Lược đồ cơ sở dữ liệu chuẩn: [01_schema.sql](../../../../database/01_schema.sql)

### Kiến trúc gói
Cụm Quỹ Đóng góp Tự nguyện nằm trong `models/donation.py`, `schemas/donation.py`, `routers/donations.py`, sử dụng bộ sinh mã `DocumentCounter` từ `models/payment.py`, hỗ trợ `Idempotency-Key`, kết xuất PDF phiếu xác nhận và liên thông dữ liệu riêng tư cho cư dân tại `routers/portal.py`:

```text
backend/app/
├── models/
│   ├── donation.py               # DonationCampaign, Donation
│   └── payment.py                # generate_next_document_no (counter_code="DONATION", prefix="QT")
├── schemas/
│   └── donation.py               # DonationCampaignCreate/Page, DonationCreate/Cancel/Page
└── routers/
    ├── donations.py              # /donation-campaigns*, /donations*, /donations/{id}/receipt (PDF)
    └── portal.py                 # /portal/donation-campaigns, /portal/donations, /portal/donations/{id}/receipt
```

### Sơ đồ lớp thiết kế

```mermaid
classDiagram
    class DonationCampaign {
        +int id
        +str code
        +str name
        +str description
        +date start_date
        +date end_date
        +str status
        +int created_by
    }
    class Donation {
        +int id
        +int campaign_id
        +int household_id
        +str voucher_no
        +Decimal amount
        +datetime donated_at
        +str method
        +str reference_no
        +int collected_by
        +str status
        +str cancel_reason
        +int cancelled_by
        +datetime cancelled_at
        +int print_count
        +campaign_name() str
        +household_code() str
        +apartment_code() str
        +collector_name() str
    }
    class DonationsRouter {
        -_fetch_campaign_aggregates(db, campaign_ids) Dict
        +load_campaigns_page(db, page, page_size, status_filter, active_only) DonationCampaignPage
        +list_campaigns(...) DonationCampaignPage
        +create_campaign(...) DonationCampaign
        +close_campaign(...) DonationCampaign
        +list_donations(...) DonationPage
        +create_donation(...) Donation
        +get_donation_receipt(...) PDF
        +cancel_donation(...) Donation
    }
    DonationCampaign "1" --o "many" Donation : "collects"
    DonationsRouter --> DonationCampaign : "manages ACTIVE/CLOSED"
    DonationsRouter --> Donation : "issues QT00000001, PDF & cancels"
```

#### DonationCampaign

##### Thuộc tính
- `id`, `code` (`UK`), `name`, `description`, `start_date`, `end_date`, `status` (`ACTIVE` | `CLOSED`), `created_by`.

##### Phương thức
- Kiểm chuẩn `end_date >= start_date` trong `DonationCampaignCreate`. Trạng thái chỉ gồm `ACTIVE` và `CLOSED` theo `database/01_schema.sql`.

#### Donation

##### Thuộc tính
- `id`, `campaign_id`, `household_id`, `voucher_no` (`UK`, dạng `QT00000001`), `amount` (`> 0`), `donated_at`, `method` (`CASH` | `BANK_TRANSFER`), `reference_no`, `collected_by`, `status` (`VALID` | `CANCELLED`), `cancel_reason`, `cancelled_by`, `cancelled_at`, `print_count`, `note`.

##### Phương thức
- `campaign_name`, `household_code`, `apartment_code`, `collector_name`; bảo vệ số nguyên dương trên `DonationCreate` (`amount > 0`), và giữ `print_count` nguyên tử qua `.with_for_update()` khi dựng PDF (`BẢN SAO` khi `print_count >= 2` sau khi tăng `print_count += 1`).

#### DonationsRouter

##### Thuộc tính
- Kiểm soát phân quyền chặt chẽ từng endpoint:
  - `GET /donation-campaigns`: `require_roles("BQT", "ACCOUNTANT", "TREASURER")` (`TREASURER` tự động lọc chỉ thấy `status == 'ACTIVE'`; `ADMIN` bị chặn `403`).
  - `POST /donation-campaigns` & `/close`: `require_roles("ACCOUNTANT")`.
  - `GET /donations` & `GET /donations/{id}/receipt`: `require_roles("ACCOUNTANT", "TREASURER")`.
  - `POST /donations`: `require_roles("TREASURER", "ACCOUNTANT")` (kiểm tra `ACCOUNTANT` chỉ nhập `BANK_TRANSFER`; gửi `CASH` trả `403 FORBIDDEN`).
  - `POST /donations/{id}/cancel`: `require_roles("ACCOUNTANT")` (`TREASURER` bị chặn `403 FORBIDDEN` theo `AC-41.5`).

##### Phương thức
- `_fetch_campaign_aggregates`: tính tổng `amount` và số lượt đóng góp chỉ trên `Donation.status == 'VALID'`.
- `create_donation(...)`: kiểm tra `Idempotency-Key` (`200` nếu replay giống nội dung, `409 IDEMPOTENCY_KEY_REUSED` nếu khác nội dung), khóa chiến dịch `.with_for_update()`, kiểm tra `ACTIVE` và `end_date >= today` (`AC-40.2`, trả `409 CAMPAIGN_CLOSED` hoặc `400 VALIDATION_ERROR`), kiểm tra hộ tồn tại (`404 NOT_FOUND`) và `ACTIVE` (`409 HOUSEHOLD_INACTIVE`), sinh `QT...` từ `DocumentCounter`, ghi `AuditLog` trong 1 transaction ACID.
- `get_donation_receipt` & `get_portal_donation_receipt` (`portal.py`): khóa dòng `.with_for_update()`, kiểm tra `status == 'VALID'` (nếu hủy trả `409 DONATION_CANCELLED`), riêng Portal kiểm tra quyền sở hữu hộ (`403 FORBIDDEN` + `AuditLog (ACCESS_DENIED)` nếu khác hộ theo `AC-41.3`/`AC-41.6`), tăng `print_count` và trả file PDF phiếu xác nhận.
- `cancel_donation(...)`: khóa phiếu `.with_for_update()`, bắt buộc `cancel_reason`, từ chối nếu đã hủy (`409 ALREADY_CANCELLED`), chuyển `status = 'CANCELLED'`, ghi `cancelled_by`, `cancelled_at` và `AuditLog (CANCEL_DONATION)`.

### Sơ đồ trình tự

```mermaid
sequenceDiagram
    participant R as Resident / Staff
    participant P as PortalRouter
    participant D as DonationsRouter
    participant DB as PostgreSQL

    R->>P: GET /api/v1/portal/donations/{id}/receipt
    P->>DB: SELECT Donation WHERE id = {id} FOR UPDATE
    alt Khac ho (IDOR)
        P->>DB: INSERT AuditLog (ACCESS_DENIED)
        P-->>R: 403 FORBIDDEN
    else Da huy
        P-->>R: 409 DONATION_CANCELLED
    else Hop le
        P->>DB: UPDATE print_count = print_count + 1
        P-->>R: 200 OK (application/pdf)
    end
```

### Thiết kế cơ sở dữ liệu

#### Sơ đồ thực thể

```mermaid
erDiagram
    donation_campaigns ||--o{ donations : "gom phieu"
    households ||--o{ donations : "dong gop"
    users ||--o{ donations : "thu tien"
    donation_campaigns {
        bigint id PK
        text code UK
        text name
        date start_date
        date end_date
        text status
    }
    donations {
        bigint id PK
        bigint campaign_id FK
        bigint household_id FK
        text voucher_no UK
        numeric amount
        text method
        text reference_no
        text status
        integer print_count
    }
```

#### Danh sách bảng
- **`donation_campaigns`** & **`donations`**: Cô lập hoàn toàn với `invoices`, `payments` và `household_credit_ledger`; bổ sung `reference_no`, `cancelled_by`, `cancelled_at`, `print_count`; phiếu hủy chỉ chuyển `status = 'CANCELLED'` để bảo toàn mã phiếu `QT...` và kiểm toán.

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Thay đổi #1 | Chưa có thiết kế mô hình, schema và API Backend quản lý đợt vận động và phiếu đóng góp tự nguyện. | Thiết lập thiết kế Backend ban đầu cho cụm Quỹ Đóng góp Tự nguyện với `models/donation.py`, `schemas/donation.py`, `routers/donations.py` và hàm `load_campaigns_page(..., exclude_draft=True)` phục vụ `list_portal_campaigns` trong `routers/portal.py`. | Khởi tạo phiên bản |
| Thay đổi #2 | — | Thiết kế tách biệt dữ liệu `donation_campaigns`/`donations` khỏi bảng công nợ và tích hợp bộ sinh số chứng từ `DocumentCounter` (`counter_code="DONATION"`, `prefix="QT"`). | Khởi tạo phiên bản |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Nhật ký kiểm toán | Qua rà soát xử lý ngoại lệ và kiểm thử tích hợp Backend, phát hiện hàm `create_donation` chưa bắt `IntegrityError` quanh thao tác `flush()`, ghi `AuditLog` và hoàn tất giao dịch CSDL (`BUG_BE_US_41_DONATION_CONFLICT_04`). | Bổ sung khối `try/except IntegrityError` bao quanh thao tác `flush()`, `_write_audit_log` và hoàn tất giao dịch trong `routers/donations.py` để hoàn tác an toàn và trả về `409 CONFLICT` khi phát sinh xung đột dữ liệu. | `BUG_BE_US_41_DONATION_CONFLICT_04` |
| Phạm vi kiểm thử | — | Bổ sung kịch bản kiểm thử xung đột đồng thời tương ứng trong `test_us40_41_donations.py`. | Đồng bộ theo phiên bản |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Thay đổi #1 | Thiết kế Backend cần được rà soát đối chiếu với đặc tả tính năng và hợp đồng API trước khi nghiệm thu cuối Sprint 3. | chốt phiên bản tài liệu Thiết kế Backend cụm Quỹ Đóng góp Tự nguyện cho giai đoạn nghiệm thu cuối Sprint 3. | Đồng bộ theo phiên bản |
| Bảo mật | — | Xác nhận đồng bộ nhất quán giữa thiết kế lớp/trình tự/CSDL với đặc tả `DONATIONS.md`, hợp đồng API `docs/openapi.yaml`, lược đồ `database/01_schema.sql`, quy tắc bảo mật `WL-026` và bộ kiểm thử tích hợp `test_us40_41_donations.py`. | Đồng bộ theo phiên bản |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phân quyền (RBAC) | Phân quyền dùng chung `_STAFF_ROLES = ("ADMIN", "ACCOUNTANT", "TREASURER")` cho mọi endpoint, giữ trạng thái `DRAFT`, chưa có kiểm tra kênh `BANK_TRANSFER`, `HOUSEHOLD_INACTIVE`, `end_date`, `Idempotency-Key`, chưa có PDF `/donations/{id}/receipt` và `/portal/donations*`, liên kết dead link `API_CONTRACT.md`. | Chuyển phân quyền chi tiết theo từng endpoint SSOT (chặn `ADMIN`, lọc `ACTIVE` cho `TREASURER`, giới hạn hủy cho riêng `ACCOUNTANT`, giới hạn `ACCOUNTANT` thu `BANK_TRANSFER`), bỏ trạng thái `DRAFT`, bổ sung xuất PDF `/donations/{id}/receipt` & `/portal/donations*`, `print_count`, `Idempotency-Key` và cập nhật sơ đồ lớp/CSDL đồng bộ `database/01_schema.sql`. | Đồng bộ theo phiên bản |
