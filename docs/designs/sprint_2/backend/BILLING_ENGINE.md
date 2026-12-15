# Thiết kế Backend cụm Động cơ Tính phí

## Phiên bản hiện tại
v1.3

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [BILLING_ENGINE.md](../../../specs/sprint_2/BILLING_ENGINE.md) (`v1.3`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml) và [API_CONTRACT.md](../../../API_CONTRACT.md)
- Lược đồ cơ sở dữ liệu chuẩn: [01_schema.sql](../../../../database/01_schema.sql)

### Kiến trúc gói
Cụm Động cơ Tính phí nằm tập trung trong `models/billing.py`, `schemas/billing.py` và `routers/billing.py`:

```text
backend/app/
├── models/
│   └── billing.py               # BillingPeriod, Invoice, InvoiceItem, UtilityReading, HouseholdCreditLedger
├── schemas/
│   └── billing.py               # _round_vnd, BillingPeriodCreate/Page, GenerateResult, Invoice, InvoiceDetail, InvoicePage
└── routers/
    └── billing.py               # _is_fee_applicable_for_period, billing-periods/* (list/create/get/generate/close), invoices/*
```

### Sơ đồ lớp thiết kế

```mermaid
classDiagram
    class BillingPeriod {
        +int id
        +date period_month
        +str name
        +date due_date
        +str status
        +datetime generated_at
        +datetime closed_at
    }
    class Invoice {
        +int id
        +int billing_period_id
        +int household_id
        +int apartment_id
        +Decimal apartment_area
        +Decimal fee_amount
        +Decimal discount_amount
        +Decimal previous_debt
        +Decimal credit_applied
        +Decimal total_due
        +Decimal paid_amount
        +str status
        +household_code() str
        +apartment_code() str
    }
    class InvoiceItem {
        +int id
        +int invoice_id
        +int fee_type_id
        +Decimal quantity
        +Decimal unit_price
        +Decimal gross_amount
        +Decimal discount_amount
        +Decimal net_amount
        +Decimal paid_amount
        +str description
        +fee_name() str
    }
    class HouseholdCreditLedger {
        +int id
        +int household_id
        +str entry_type
        +Decimal amount
        +int payment_id
        +int invoice_id
        +str note
    }
    class BillingRouter {
        -_is_fee_applicable_for_period(cycle, period_month) bool
        +list_billing_periods(...) BillingPeriodPage
        +create_billing_period(...) BillingPeriod
        +get_billing_period(id, db) BillingPeriod
        +generate_invoices(id, request, db, current_user) GenerateResult
        +close_billing_period(id, request, db, current_user) BillingPeriod
        +list_invoices(...) InvoicePage
        +get_invoice(id, db) InvoiceDetail
    }
    BillingPeriod "1" --o "many" Invoice : "contains"
    Invoice "1" *-- "many" InvoiceItem : "items"
    Invoice "1" --o "many" HouseholdCreditLedger : "APPLIED ledger"
    BillingRouter --> BillingPeriod : "manages lifecycle"
    BillingRouter --> Invoice : "generates snapshots"
```

#### BillingPeriod

##### Thuộc tính
- `id`, `period_month` (`DATE UK`), `name`, `due_date`, `status` (`DRAFT` | `OPEN` | `CLOSED`), `generated_at`, `closed_at`, `created_by`.

##### Phương thức
- Ràng buộc `due_date >= period_month` và chuẩn hóa ngày 01 tháng kỳ thu trên `BillingPeriodCreate`.

#### Invoice

##### Thuộc tính
- `id`, `billing_period_id` (`NOT NULL` trên `01_schema.sql`, `nullable=True` trên ORM), `household_id`, `apartment_id`, `apartment_area` (`CHECK > 0` trên `01_schema.sql`, `chk_invoices_apartment_area_nonneg` `>= 0` trên ORM và lọc `> 0` ở router), `fee_amount`, `discount_amount`, `previous_debt`, `credit_applied`, `total_due`, `paid_amount`, `status` (`UNPAID` | `PARTIAL` | `PAID`).

##### Phương thức
- `household_code` và `apartment_code` tính qua relation `household`/`apartment`; làm tròn `ROUND_HALF_UP` sang `int` VNĐ trên schema thông qua `_round_vnd`.

#### InvoiceItem

##### Thuộc tính
- `id`, `invoice_id`, `fee_type_id`, `quantity`, `unit_price`, `gross_amount`, `discount_amount`, `net_amount`, `paid_amount`, `description`.

##### Phương thức
- `fee_name` đọc từ relation `fee_type`; bảo đảm duy nhất `(invoice_id, fee_type_id)` trong mỗi hóa đơn.

#### HouseholdCreditLedger

##### Thuộc tính
- `id`, `household_id`, `entry_type` (`OVERPAYMENT` | `APPLIED` | `REVERSAL` | `ADJUSTMENT`), `amount` (`!= 0`), `payment_id`, `invoice_id`, `note`, `created_by`, `created_at`.

##### Phương thức
- Ghi nhận bút toán âm (`-credit_used`) `entry_type = 'APPLIED'` gắn `invoice_id` khi khấu trừ số dư có vào kỳ mới; khi chạy lại `generate_invoices`, các dòng `APPLIED` của `old_inv_ids` bị xóa hoàn trả số dư khả dụng trước khi tính lại.

#### BillingRouter

##### Thuộc tính
- `router`: `APIRouter(tags=["Billing"])` gắn tại `/api/v1`.

##### Phương thức
- `_is_fee_applicable_for_period(cycle, period_month)`: `MONTHLY` (mọi tháng), `QUARTERLY` (tháng `1, 4, 7, 10`), `YEARLY` (tháng `1`).
- `generate_invoices(...)`: chạy trong 1 giao dịch ACID, pre-fetch toàn bộ dữ liệu đầu vào tránh `N+1`, tính đủ 5 nguồn phí (`PER_VEHICLE`, `PER_M2`, `PER_HOUSEHOLD`, `PER_PERSON`, `UtilityReading`), tính `previous_debt`, khấu trừ `credit_applied`, cập nhật kỳ sang `OPEN` và ghi `AuditLog (GENERATE_INVOICES)`.
- `close_billing_period(...)`: chặn kỳ chưa sinh hoặc đã `CLOSED`, đặt `status = 'CLOSED'` và `closed_at`.
- `list_invoices` / `get_invoice`: tra cứu phân trang và chi tiết hóa đơn kèm `items`.

### Sơ đồ trình tự

```mermaid
sequenceDiagram
    participant C as Accountant
    participant R as BillingRouter
    participant DB as PostgreSQL

    C->>R: POST /api/v1/billing-periods/{id}/generate
    R->>DB: Check period status != CLOSED & no paid_amount > 0
    R->>DB: DELETE Ledger(APPLIED), InvoiceItem, Invoice cua ky (if re-gen)
    R->>DB: Batch SELECT Households, FeeTypes, FeeRates, Occupancies, Vehicles, Exemptions, Readings, Debt, Credit, Residents
    loop Moi ho ACTIVE co can ho area > 0
        R->>R: Tinh PER_VEHICLE + PER_M2 + PER_HOUSEHOLD + PER_PERSON + METERED
        R->>R: Ap dung FeeExemption + previous_debt - credit_applied
    end
    R->>DB: INSERT Invoices, InvoiceItems, Ledger(APPLIED), UPDATE Period OPEN, AuditLog
    R->>DB: COMMIT
    R-->>C: 200 OK (GenerateResult)
```

### Thiết kế cơ sở dữ liệu

#### Sơ đồ thực thể

```mermaid
erDiagram
    billing_periods ||--o{ invoices : "sinh"
    invoices ||--o{ invoice_items : "chi tiet"
    households ||--o{ invoices : "nhan"
    households ||--o{ household_credit_ledger : "so du co"
    invoices ||--o{ household_credit_ledger : "khau tru"
    fee_types ||--o{ invoice_items : "khoan thu"
    billing_periods {
        bigint id PK
        date period_month UK
        varchar name
        varchar status
    }
    invoices {
        bigint id PK
        bigint billing_period_id FK
        bigint household_id FK
        bigint apartment_id FK
        numeric apartment_area
        numeric fee_amount
        numeric discount_amount
        numeric previous_debt
        numeric credit_applied
        numeric total_due
        numeric paid_amount
        varchar status
    }
    household_credit_ledger {
        bigint id PK
        bigint household_id FK
        varchar entry_type
        numeric amount
        bigint invoice_id FK
    }
```

#### Danh sách bảng
- **`billing_periods`**: Mỗi tháng `period_month` duy nhất; đóng băng các kỳ `CLOSED`.
- **`invoices` & `invoice_items`**: Chứa dữ liệu snapshot bất biến tại thời điểm tính phí; tổng tiền và nợ cũ không bị thay đổi khi cập nhật `fee_rates` sau này.
- **`household_credit_ledger`**: Sổ cái ghi kép giữ cân đối số dư ứng trước của từng hộ gia đình.

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
- Chưa có kiến trúc động cơ tính phí tổng hợp và sổ cái số dư có.

#### Nội dung mới
- Thiết lập kiến trúc gói `models/billing.py`, `schemas/billing.py`, `routers/billing.py` cùng các mô hình `BillingPeriod`, `Invoice`, `InvoiceItem`.
- Xây dựng quy trình tổng hợp tính phí bước đầu (`generate_invoices`) và các endpoint tra cứu hóa đơn chi tiết (`GET /api/v1/invoices`, `GET /api/v1/invoices/{id}`).

### v1.1

#### Nội dung cũ
- Qua kiểm thử động cơ tính phí (`BUG_BE_US_17_BILLING_GAPS_04`), phát hiện các lỗ hổng công thức và thiếu `HouseholdCreditLedger` ORM: `generate_invoices` còn gán cứng `credit_applied = 0`, thiếu kiểm tra chu kỳ `QUARTERLY`/`YEARLY`, chưa tính nhánh `PER_PERSON`, ghi đè map nhiều phí xe và thiếu lọc `apartment_area > 0`.

#### Nội dung mới
- Bổ sung mô hình `HouseholdCreditLedger`, hạch toán bút toán âm `APPLIED` khi khấu trừ số dư có và hoàn tác các dòng `APPLIED` cũ khi chạy lại tính phí.
- Bổ sung `_is_fee_applicable_for_period` lọc chu kỳ khoản thu, thêm nhánh tính phí `PER_PERSON` và đổi `parking_fee_types` thành `Dict[str, List[FeeType]]`.
- Lọc occupancy hợp lệ (`apartment_area > 0`, `start_date <= period_end_date`) và chuẩn hóa gọi `sanitize_ip_address` khi ghi `AuditLog`.

### v1.2

#### Nội dung cũ
- Hợp đồng OpenAPI chưa khai báo bộ lọc `year` cho endpoint `GET /api/v1/billing-periods`.

#### Nội dung mới
- Đồng bộ tham số lọc `year` vào `docs/openapi.yaml` khớp với thiết kế `BillingRouter.list_billing_periods`.

### v1.3

#### Nội dung cũ
- Chưa kiểm chứng đồng bộ khấu trừ `credit_applied` cùng luồng thu tiền mặt/chuyển khoản và hoàn trả hóa đơn khi hủy biên lai ở Sprint 3.

#### Nội dung mới
- Hoàn tất kiểm chứng tương tác ACID với phân hệ Thu ngân khi thanh toán và hủy biên lai, bảo toàn thiết kế cốt lõi động cơ tính phí Sprint 2.
- Rà soát hoàn thiện tài liệu thiết kế Backend cuối Sprint, đồng bộ với đặc tả `BILLING_ENGINE.md` (`v1.3`), `docs/openapi.yaml`, lược đồ CSDL và kiểm thử tích hợp.
