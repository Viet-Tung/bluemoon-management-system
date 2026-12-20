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

## Truy vết Tiêu chí nghiệm thu (AC Traceability)

| US / AC | Thành phần thiết kế | Ghi chú |
| :--- | :--- | :--- |
| `US-40` / `AC-40.1` | `DonationsRouter.create_campaign`, `DonationCampaign`, `DonationCampaignCreate` | Tạo đợt `ACTIVE`, kiểm mã duy nhất và `end_date >= start_date`, tách khỏi công nợ |
| `US-40` / `AC-40.2` | `DonationsRouter.create_donation` (`POST /api/v1/donations`) | Khóa chiến dịch, chặn đợt `CLOSED` hoặc quá `end_date` |
| `US-40` / `AC-40.3` | `DonationsRouter.close_campaign` (`POST /api/v1/donation-campaigns/{id}/close`) | Chuyển `CLOSED`, chặn đóng lặp `409 ALREADY_CLOSED` |
| `US-41` / `AC-41.1` | `DonationsRouter.create_donation`, `generate_next_document_no` | SoD kênh (`ACCOUNTANT` chỉ `BANK_TRANSFER`), sinh `QT...`, ghi `AuditLog` |
| `US-41` / `AC-41.2` | `DonationsRouter.get_donation_receipt` (`GET /api/v1/donations/{id}/receipt`) | Khóa dòng tăng `print_count`, đánh dấu `BẢN SAO`, chặn `409 DONATION_CANCELLED` |
| `US-41` / `AC-41.3` | `PortalRouter` (`/portal/donation-campaigns`, `/portal/donations`, `/portal/donations/{id}/receipt`) | Chỉ trả tổng hợp chung và phiếu của chính hộ; khác hộ `403` + `ACCESS_DENIED` |
| `US-41` / `AC-41.4` | `DonationsRouter.cancel_donation` (`POST /api/v1/donations/{id}/cancel`) | `ACCOUNTANT` hủy kèm `cancel_reason`, chặn `409 ALREADY_CANCELLED`, ghi `AuditLog` |
| `US-41` / `AC-41.5` | `DonationsRouter.cancel_donation` (`require_roles("ACCOUNTANT")`) | Chặn `TREASURER` hủy phiếu với `403 FORBIDDEN` |
| `US-41` / `AC-41.6` | `get_portal_donation_receipt` (`GET /api/v1/portal/donations/{id}/receipt`) | Tải PDF phiếu chính chủ hộ; chặn `409 DONATION_CANCELLED` |

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Module Quỹ tự nguyện | Chưa có thiết kế mô hình, schema và API Backend quản lý quỹ | Khởi tạo `models/donation.py`, `schemas/donation.py`, `routers/donations.py` và `load_campaigns_page` cho `portal.py` | Khởi tạo phiên bản |
| Tách biệt dữ liệu & `DocumentCounter` | Chưa có thiết kế tách bảng quỹ và bộ sinh mã `QT...` | Cô lập `donation_campaigns`/`donations` khỏi công nợ và dùng `DocumentCounter` (`prefix="QT"`) | Khởi tạo phiên bản |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| `IntegrityError` tại `create_donation` | Chưa bắt `IntegrityError` quanh `flush()`, `_write_audit_log` và commit | Bổ sung `try/except IntegrityError` trả `409 CONFLICT` trong `routers/donations.py` | `BUG_BE_US_41_DONATION_CONFLICT_04` |
| Kiểm thử xung đột | Chưa có kịch bản kiểm thử xung đột tạo phiếu thu | Bổ sung kiểm thử trong `test_us40_41_donations.py` | `BUG_BE_US_41_DONATION_CONFLICT_04` |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Chốt thiết kế cuối Sprint 3 | Chưa xác nhận đối chiếu cuối kỳ | Chốt tài liệu khớp `DONATIONS.md`, `docs/openapi.yaml`, `database/01_schema.sql`, `WL-026`, `test_us40_41_donations.py` | Nghiệm thu cuối Sprint 3 |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| RBAC theo endpoint | Dùng chung `_STAFF_ROLES = ("ADMIN", "ACCOUNTANT", "TREASURER")` | Tách quyền theo endpoint: chặn `ADMIN`, lọc `ACTIVE` cho `TREASURER`, hủy riêng `ACCOUNTANT` | Đồng bộ SSOT |
| Kênh thu `ACCOUNTANT` | Chưa kiểm tra kênh `BANK_TRANSFER` | Ràng buộc `ACCOUNTANT` chỉ thu `BANK_TRANSFER`; gửi `CASH` trả `403` | Đồng bộ SSOT |
| Trạng thái `DRAFT → ACTIVE` | Giữ trạng thái `DRAFT` không có trên DB | Đã gỡ `DRAFT`; chỉ dùng `ACTIVE` \| `CLOSED` | `database/01_schema.sql` |
| `HOUSEHOLD_INACTIVE` & `end_date` | Thiếu kiểm tra hộ `INACTIVE` và ngày hết hạn đợt | Chặn hộ `INACTIVE` và đợt quá `end_date` trong `create_donation` | Đồng bộ SSOT |
| `Idempotency-Key` | Thiếu xử lý replay idempotency | Bổ sung `Idempotency-Key` (`200` replay, `409 IDEMPOTENCY_KEY_REUSED`) | Đồng bộ SSOT |
| PDF `/donations/{id}/receipt` & `print_count` | Chưa thiết kế xuất PDF và bộ đếm in | Bổ sung endpoint PDF nhân sự và khóa dòng tăng `print_count` | Đồng bộ SSOT |
| `/portal/donations` & `/receipt` | Chưa thiết kế endpoint lịch sử và PDF trên Portal | Bổ sung 2 endpoint Portal riêng hộ (`403` + `ACCESS_DENIED` khi IDOR) | Đồng bộ SSOT |
| Liên kết `API_CONTRACT.md` | Còn dead link `API_CONTRACT.md` | Đã gỡ dead link `API_CONTRACT.md` | Đồng bộ SSOT |
