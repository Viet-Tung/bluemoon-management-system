# Thiết kế Backend cụm Quỹ Đóng góp Tự nguyện

## Phiên bản hiện tại
v1.2

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [DONATIONS.md](../../../specs/sprint_3/DONATIONS.md) (`v1.2`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml) và [API_CONTRACT.md](../../../API_CONTRACT.md)
- Lược đồ cơ sở dữ liệu chuẩn: [01_schema.sql](../../../../database/01_schema.sql)

### Kiến trúc gói
Cụm Quỹ Đóng góp Tự nguyện nằm trong `models/donation.py`, `schemas/donation.py`, `routers/donations.py`, sử dụng chung bộ sinh mã `DocumentCounter` từ `models/payment.py`, và cung cấp endpoint tổng hợp cho cư dân tại `routers/portal.py`:

```text
backend/app/
├── models/
│   ├── donation.py               # DonationCampaign, Donation
│   └── payment.py                # generate_next_document_no (counter_code="DONATION", prefix="QT")
├── schemas/
│   └── donation.py               # DonationCampaignCreate/Page, DonationCreate/Cancel/Page
└── routers/
    ├── donations.py              # _STAFF_ROLES, load_campaigns_page, /donation-campaigns*, /donations*
    └── portal.py                 # GET /api/v1/portal/donation-campaigns (exclude_draft=True)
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
        +int collected_by
        +str status
        +str cancel_reason
        +campaign_name() str
        +household_code() str
        +apartment_code() str
        +collector_name() str
    }
    class DonationsRouter {
        -_fetch_campaign_aggregates(db, campaign_ids) Dict
        +load_campaigns_page(db, page, page_size, status_filter, exclude_draft) DonationCampaignPage
        +list_campaigns(...) DonationCampaignPage
        +create_campaign(...) DonationCampaign
        +close_campaign(...) DonationCampaign
        +list_donations(...) DonationPage
        +create_donation(...) Donation
        +cancel_donation(...) Donation
    }
    DonationCampaign "1" --o "many" Donation : "collects"
    DonationsRouter --> DonationCampaign : "manages"
    DonationsRouter --> Donation : "issues QT00000001 & cancels"
```

#### DonationCampaign

##### Thuộc tính
- `id`, `code` (`UK`), `name`, `description`, `start_date`, `end_date`, `status` (`DRAFT` | `ACTIVE` | `CLOSED`), `created_by`.

##### Phương thức
- Kiểm chuẩn ngày kết thúc `end_date >= start_date` qua `DonationCampaignCreate.validate_date_range`.

#### Donation

##### Thuộc tính
- `id`, `campaign_id`, `household_id`, `voucher_no` (`UK`, dạng `QT00000001`), `amount` (`> 0`), `donated_at`, `method` (`CASH` | `BANK_TRANSFER`), `collected_by`, `status` (`VALID` | `CANCELLED`), `cancel_reason`, `note`.

##### Phương thức
- `campaign_name`, `household_code`, `apartment_code`, `collector_name`; bảo vệ số nguyên dương trên `DonationCreate` bằng `_validate_strict_positive_vnd`.

#### DonationsRouter

##### Thuộc tính
- `_STAFF_ROLES = ("ADMIN", "ACCOUNTANT", "TREASURER")`, cách ly tuyệt đối với `RESIDENT`.

##### Phương thức
- `_fetch_campaign_aggregates`: tính tổng `amount` và số lượt đóng góp chỉ trên các phiếu `Donation.status == 'VALID'`.
- `load_campaigns_page(..., exclude_draft)`: dùng chung giữa `list_campaigns` (nhân sự) và `list_portal_campaigns` (`portal.py`, truyền `exclude_draft=True` chỉ trả số liệu tổng hợp bảo mật `WL-026`).
- `create_donation(...)`: khóa chiến dịch `.with_for_update()`, kiểm tra `ACTIVE`, gọi `generate_next_document_no(db, "DONATION", "QT")`, bọc `flush()` + `_write_audit_log` + `commit()` trong `try/except IntegrityError` trả `409 CONFLICT`.
- `cancel_donation(...)`: khóa phiếu đóng góp `.with_for_update()`, bắt buộc `cancel_reason`, chuyển `status = 'CANCELLED'` và ghi `AuditLog (CANCEL_DONATION)`.

### Sơ đồ trình tự

```mermaid
sequenceDiagram
    participant R as Resident / Staff
    participant P as PortalRouter
    participant D as DonationsRouter
    participant DB as PostgreSQL

    R->>P: GET /api/v1/portal/donation-campaigns
    P->>D: load_campaigns_page(exclude_draft=True)
    D->>DB: SELECT campaigns (ACTIVE/CLOSED) + SUM(VALID donations)
    DB-->>P: DonationCampaignPage (tong hop, an chi tiet tung ho)
    P-->>R: 200 OK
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
        varchar code UK
        varchar name
        date start_date
        date end_date
        varchar status
    }
    donations {
        bigint id PK
        bigint campaign_id FK
        bigint household_id FK
        varchar voucher_no UK
        numeric amount
        varchar method
        varchar status
    }
```

#### Danh sách bảng
- **`donation_campaigns`** & **`donations`**: Cô lập hoàn toàn với `invoices`, `payments` và `household_credit_ledger`; phiếu hủy chỉ chuyển `status = 'CANCELLED'` để bảo toàn mã phiếu `QT...` và kiểm toán.

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
- Chưa có thiết kế mô hình, schema và API Backend quản lý đợt vận động và phiếu đóng góp tự nguyện.

#### Nội dung mới
- Thiết lập thiết kế Backend ban đầu cho cụm Quỹ Đóng góp Tự nguyện với `models/donation.py`, `schemas/donation.py`, `routers/donations.py` và hàm `load_campaigns_page(..., exclude_draft=True)` phục vụ `list_portal_campaigns` trong `routers/portal.py`.
- Thiết kế tách biệt dữ liệu `donation_campaigns`/`donations` khỏi bảng công nợ và tích hợp bộ sinh số chứng từ `DocumentCounter` (`counter_code="DONATION"`, `prefix="QT"`).

### v1.1

#### Nội dung cũ
- Qua rà soát xử lý ngoại lệ và kiểm thử tích hợp Backend, phát hiện hàm `create_donation` chưa bắt `IntegrityError` quanh thao tác `flush()`, ghi `AuditLog` và hoàn tất giao dịch CSDL (`BUG_BE_US_41_DONATION_CONFLICT_04`).

#### Nội dung mới
- Bổ sung khối `try/except IntegrityError` bao quanh thao tác `flush()`, `_write_audit_log` và hoàn tất giao dịch trong `routers/donations.py` để hoàn tác an toàn và trả về `409 CONFLICT` khi phát sinh xung đột dữ liệu.
- Bổ sung kịch bản kiểm thử xung đột đồng thời tương ứng trong `test_us40_41_donations.py`.

### v1.2

#### Nội dung cũ
- Thiết kế Backend cần được rà soát đối chiếu toàn diện với đặc tả tính năng và hợp đồng API trước khi nghiệm thu cuối Sprint 3.

#### Nội dung mới
- Hoàn thiện và đóng băng tài liệu Thiết kế Backend cụm Quỹ Đóng góp Tự nguyện cho giai đoạn nghiệm thu cuối Sprint 3.
- Xác nhận đồng bộ nhất quán giữa thiết kế lớp/trình tự/CSDL với đặc tả `DONATIONS.md`, hợp đồng API `docs/openapi.yaml`, lược đồ `database/01_schema.sql`, quy tắc bảo mật `WL-026` và bộ kiểm thử tích hợp `test_us40_41_donations.py`.
