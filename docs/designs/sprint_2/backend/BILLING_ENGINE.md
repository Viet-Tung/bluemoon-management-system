# Thiết kế Backend cụm Động cơ Tính phí

## Phiên bản hiện tại
`v2.1`

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [BILLING_ENGINE.md](../../../specs/sprint_2/BILLING_ENGINE.md) (`v2.0`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)
- Lược đồ cơ sở dữ liệu chuẩn: [01_schema.sql](../../../../database/01_schema.sql)

### Kiến trúc gói
Cụm Động cơ Tính phí đặt trong `models/billing.py`, `schemas/billing.py`, `routers/billing.py`, dùng dịch vụ kết xuất giấy báo nộp phí PDF (`render_invoice_notice_pdf` tại `services/receipt_pdf.py`) và kết xuất bảng Excel (`build_tabular_xlsx` tại `services/report_export.py`):

```text
backend/app/
├── models/
│   └── billing.py               # BillingPeriod (có cycle, due_date NOT NULL), Invoice (billing_period_id NOT NULL), InvoiceItem (có credit_applied, exemption_reason), HouseholdCreditLedger
├── schemas/
│   └── billing.py               # BillingPeriodCreate (+ cycle), BillingPeriod, GenerateResult, Invoice (+ OVERDUE, days_overdue), InvoiceItem, InvoiceDetail, InvoicePage
├── services/
│   ├── receipt_pdf.py           # render_invoice_notice_pdf: Kết xuất PDF đơn lẻ (/invoices/{id}/notice) và hàng loạt PDF (/billing-periods/{id}/notices)
│   └── report_export.py         # build_tabular_xlsx: Kết xuất bảng Excel hàng loạt (/billing-periods/{id}/notices?format=xlsx)
└── routers/
    └── billing.py               # billing-periods/*, invoices/* (GET: BQT/ACCOUNTANT; POST: ACCOUNTANT)
```

### Sơ đồ lớp thiết kế

```mermaid
classDiagram
    class BillingPeriod {
        +int id
        +date period_month
        +str name
        +str cycle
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
        +int fee_amount
        +int discount_amount
        +int previous_debt
        +int credit_applied
        +int total_due
        +int paid_amount
        +str status
        +date due_date
        +int days_overdue
        +household_code() str
        +apartment_code() str
    }
    class InvoiceItem {
        +int id
        +int invoice_id
        +int fee_type_id
        +Decimal quantity
        +int unit_price
        +int gross_amount
        +int discount_amount
        +int net_amount
        +int credit_applied
        +int paid_amount
        +str exemption_reason
        +str description
        +fee_name() str
    }
    class HouseholdCreditLedger {
        +int id
        +int household_id
        +str entry_type
        +int amount
        +int payment_id
        +int invoice_id
        +str note
    }
    class BillingRouter {
        +list_billing_periods(...) BillingPeriodPage
        +create_billing_period(...) BillingPeriod
        +get_billing_period(id, db, current_user) BillingPeriod
        +generate_invoices(id, request, db, current_user) GenerateResult
        +close_billing_period(id, request, db, current_user) BillingPeriod
        +list_invoices(...) InvoicePage
        +get_invoice(id, db, current_user) InvoiceDetail
        +get_invoice_notice_pdf(id, db, current_user) Response
        +export_billing_period_notices(id, format, db, current_user) Response
    }
    BillingPeriod "1" --o "many" Invoice : "contains"
    Invoice "1" *-- "many" InvoiceItem : "items"
    Invoice "1" --o "many" HouseholdCreditLedger : "APPLIED ledger"
    BillingRouter --> BillingPeriod : "manages lifecycle"
    BillingRouter --> Invoice : "generates snapshots"
```

#### BillingPeriod

##### Thuộc tính
- `id`, `period_month` (`DATE UK`), `name`, `cycle` (`MONTHLY` | `QUARTERLY` | `YEARLY`, default `MONTHLY`), `due_date` (`DATE NOT NULL`), `status` (`DRAFT` | `OPEN` | `CLOSED`), `generated_at`, `closed_at`, `created_by` *(hai cột `cycle` và `due_date NOT NULL` tuân thủ `openapi.yaml` và gói nâng cấp `CR-DB-04` bổ sung lên `database/01_schema.sql`)*.

##### Phương thức
- Ràng buộc `due_date >= period_month`, chuẩn hóa ngày `01` của tháng trên `BillingPeriodCreate` và bắt buộc `cycle`, `due_date`.

#### Invoice

##### Thuộc tính
- `id`, `billing_period_id` (`NOT NULL`), `household_id`, `apartment_id`, `apartment_area` (`> 0`), `fee_amount`, `discount_amount`, `previous_debt`, `credit_applied`, `total_due`, `paid_amount`, `status` (lưu CSDL `UNPAID` | `PARTIAL` | `PAID`; khi tuần tự hóa trả API tính thêm trạng thái `OVERDUE` + `due_date` + `days_overdue` nếu `due_date < current_date` và chưa nộp đủ).

##### Phương thức
- `paid_amount` chỉ phản ánh thực thu gạch nợ vào các `InvoiceItem` thuộc chính kỳ đó (`<= fee_amount - discount_amount - credit_applied`) để khớp 1-1 với công thức `AC-17.1` và không cộng trùng `previous_debt`; làm tròn `ROUND_HALF_UP` sang `int` VNĐ.

#### InvoiceItem

##### Thuộc tính
- `id`, `invoice_id`, `fee_type_id`, `quantity`, `unit_price`, `gross_amount`, `discount_amount`, `net_amount`, `credit_applied`, `paid_amount`, `exemption_reason` (nullable), `description`.

##### Phương thức
- Bảo đảm ràng buộc `paid_amount + credit_applied <= net_amount` (`01_schema.sql`); đọc `fee_name` từ `fee_type` (`TD-06`); duy nhất `(invoice_id, fee_type_id)`.

#### HouseholdCreditLedger

##### Thuộc tính
- `id`, `household_id`, `entry_type` (`OVERPAYMENT` | `APPLIED` | `REVERSAL` | `ADJUSTMENT`), `amount` (`!= 0`), `payment_id`, `invoice_id`, `note`, `created_by`, `created_at`.

##### Phương thức
- Ghi nhận bút toán âm (`-credit_used`) `entry_type = 'APPLIED'` gắn `invoice_id` khi khấu trừ Số dư có vào kỳ mới; khi chạy lại `generate_invoices`, xóa các dòng `APPLIED` của kỳ trước khi tính lại.

#### BillingRouter

##### Thuộc tính
- `router`: `APIRouter(tags=["Billing"])` gắn tại `/api/v1`: `GET` cho `BQT` & `ACCOUNTANT`; `POST` (`/billing-periods`, `/generate`, `/close`) chỉ cho `ACCOUNTANT`; `ADMIN` bị chặn `403`.

##### Phương thức
- `generate_invoices(...)`: chạy trong 1 giao dịch ACID, pre-fetch toàn bộ dữ liệu đầu vào tránh `N+1` (đáp ứng $\le 10\text{s}$ cho `1.000` Hộ), chỉ lọc các `FeeType` bắt buộc (`is_mandatory == True AND is_pass_through == False`) khớp chu kỳ kỳ thu (`MONTHLY` / `QUARTERLY` / `YEARLY`), tính đủ 4 phương thức (`PER_VEHICLE`, `PER_M2`, `PER_HOUSEHOLD`, `PER_PERSON`), áp dụng `FeeExemption (ACTIVE)` kèm `exemption_reason`, tính `previous_debt` không cộng trùng, phân bổ & khấu trừ `credit_applied` từ `household_credit_ledger` xuống từng `InvoiceItem` và `Invoice` (`total_due == 0` $\rightarrow$ `status = 'PAID'`), cập nhật kỳ sang `OPEN` và ghi `AuditLog (GENERATE_INVOICES)`. *(Không nạp `UtilityReading` hay khoản tự nguyện vào hóa đơn kỳ thu).*
- `close_billing_period(...)`: chặn kỳ chưa sinh (`409 PERIOD_NOT_GENERATED`) hoặc đã `CLOSED` (`409 PERIOD_CLOSED`), đặt `status = 'CLOSED'`, `closed_at = now()`, ghi `AuditLog (CLOSE_BILLING_PERIOD)`.
- `list_invoices` / `get_invoice`: tra cứu phân trang (hỗ trợ lọc `status = OVERDUE`) và chi tiết hóa đơn kèm `items` (`credit_applied`, `exemption_reason`).
- `export_invoice_notice` (`GET /invoices/{id}/notice`) & `export_period_notices` (`GET /billing-periods/{id}/notices?format=pdf|xlsx`): kết xuất PDF đơn lẻ hoặc PDF/Excel hàng loạt cho tới `1.000` Hộ hiển thị đầy đủ căn cứ tính, đơn giá, miễn giảm, nợ cũ, Số dư có, tổng phải nộp và hạn nộp (`AC-47.1`).

### Sơ đồ trình tự

```mermaid
sequenceDiagram
    participant C as Accountant
    participant R as BillingRouter
    participant DB as PostgreSQL

    C->>R: POST /api/v1/billing-periods/{id}/generate
    R->>DB: Check period status != CLOSED & no paid_amount > 0
    R->>DB: DELETE Ledger(APPLIED), InvoiceItem, Invoice cua ky (if re-gen)
    R->>DB: Batch SELECT Households, Mandatory FeeTypes, Rates, Occupancies, Vehicles, Exemptions, Debt, Credit, Residents
    loop Moi ho ACTIVE co can ho area > 0
        R->>R: Tinh PER_VEHICLE + PER_M2 + PER_HOUSEHOLD + PER_PERSON (bo qua thu ho & tu nguyen)
        R->>R: Ap dung FeeExemption + previous_debt - credit_applied (phan bo xuong InvoiceItem)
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
        text name
        text cycle
        date due_date
        text status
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
        text status
    }
    invoice_items {
        bigint id PK
        bigint invoice_id FK
        bigint fee_type_id FK
        numeric quantity
        numeric unit_price
        numeric gross_amount
        numeric discount_amount
        numeric net_amount
        numeric credit_applied
        numeric paid_amount
        text exemption_reason
        text description
    }
    household_credit_ledger {
        bigint id PK
        bigint household_id FK
        text entry_type
        numeric amount
        bigint invoice_id FK
    }
```

#### Danh sách bảng
- **`billing_periods`**: Mỗi tháng `period_month` duy nhất, bắt buộc `cycle` và `due_date` (đồng bộ `openapi.yaml` & `CR-DB-04` trên `01_schema.sql`); đóng băng các kỳ `CLOSED`.
- **`invoices` & `invoice_items`**: Lưu snapshot diện tích, đơn giá, miễn giảm, khấu trừ Số dư có (`credit_applied`) và `exemption_reason` tại thời điểm tính phí (`billing_period_id NOT NULL`).
- **`household_credit_ledger`**: Sổ cái ghi kép giữ cân đối Số dư có của từng Hộ.

## Truy vết Tiêu chí nghiệm thu (AC Traceability)

| US / AC | Thành phần thiết kế | Ghi chú |
| :--- | :--- | :--- |
| `AC-17.1` | `BillingRouter.generate_invoices`, `Invoice`, `InvoiceItem`, `HouseholdCreditLedger` | Tính 4 nhóm phí bắt buộc (`is_mandatory=true`, `is_pass_through=false`), phân bổ `credit_applied` xuống `InvoiceItem`, ghi bút toán âm `APPLIED`, giữ `paid_amount` chỉ cho kỳ hiện tại |
| `AC-17.2` | `BillingRouter.create_billing_period`, `BillingPeriod.period_month` (`DATE UK`) | Ràng buộc duy nhất `period_month` từ chối trùng tháng với `409 DUPLICATE_PERIOD` |
| `AC-17.3` | `BillingRouter.generate_invoices` | Batch pre-fetch tránh `N+1` trên `1.000` Hộ trong giới hạn `<= 10s` (`NFR-005`) |
| `AC-17.4` | `BillingRouter.generate_invoices`, `Invoice.total_due`, `Invoice.status`, `HouseholdCreditLedger` | Khi Số dư có lớn hơn tổng phí + nợ cũ, `total_due = 0`, `status = 'PAID'`, phần dư còn lưu trong sổ cái |
| `AC-17.5` | `BillingRouter.close_billing_period`, `BillingRouter.generate_invoices` | Chốt kỳ sang `CLOSED` khóa tính lại (`PERIOD_CLOSED`); chặn tính lại khi `paid_amount > 0` (`PERIOD_HAS_PAYMENTS`) và chặn chốt kỳ chưa sinh (`PERIOD_NOT_GENERATED`) |
| `AC-47.1` | `BillingRouter.list_invoices`, `get_invoice`, `get_invoice_notice_pdf`, `export_billing_period_notices`, `render_invoice_notice_pdf`, `build_tabular_xlsx` | Tra cứu `Invoice`/`InvoiceDetail` (gồm `credit_applied`, `exemption_reason`, `OVERDUE`, `days_overdue`); xuất PDF đơn lẻ (`/invoices/{id}/notice`) và PDF/Excel hàng loạt (`/billing-periods/{id}/notices`) tối đa `1.000` Hộ |

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Kiến trúc `models/billing.py` & `routers/billing.py` | Chưa có mô hình và router tính phí | Thiết lập `BillingPeriod`, `Invoice`, `InvoiceItem` và `schemas/billing.py` | Khởi tạo phiên bản |
| `generate_invoices` & API `/invoices` | Chưa có quy trình tính phí và tra cứu hóa đơn | Thiết lập `generate_invoices`, `GET /api/v1/invoices` và `GET /api/v1/invoices/{id}` | Khởi tạo phiên bản |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| `HouseholdCreditLedger` | `credit_applied` gán cứng `0`, thiếu ORM sổ cái | Bổ sung `HouseholdCreditLedger`, hạch toán âm `APPLIED` và hoàn tác khi chạy lại | `BUG_BE_US_17_BILLING_GAPS_04` |
| Chu kỳ khoản thu | Thiếu lọc chu kỳ `QUARTERLY`/`YEARLY` | Thêm `_is_fee_applicable_for_period` lọc chu kỳ khoản thu | `BUG_BE_US_17_BILLING_GAPS_04` |
| Nhánh `PER_PERSON` | Chưa tính nhánh phí theo nhân khẩu | Bổ sung nhánh tính phí `PER_PERSON` | `BUG_BE_US_17_BILLING_GAPS_04` |
| `parking_fee_types` | Ghi đè map khi có nhiều khoản phí cùng loại xe | Đổi sang `Dict[str, List[FeeType]]` | `BUG_BE_US_17_BILLING_GAPS_04` |
| Lọc occupancy & IP `AuditLog` | Thiếu lọc `apartment_area > 0` / `start_date` và IP thô | Lọc occupancy hợp lệ (`start_date <= period_end_date`) và gọi `sanitize_ip_address` | `BUG_BE_US_17_BILLING_GAPS_04` |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Tham số `year` | `docs/openapi.yaml` thiếu bộ lọc `year` | Bổ sung `year` trên `GET /api/v1/billing-periods` khớp `list_billing_periods` | `docs/openapi.yaml` |

### v1.3

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Kiểm chứng tích hợp Sprint 3 | Chưa kiểm chứng đồng bộ `credit_applied` khi thu tiền/hủy biên lai | Xác nhận tương tác ACID với phân hệ Thu ngân, giữ ổn định động cơ Sprint 2 | Đồng bộ theo phiên bản |
| Đối chiếu cuối Sprint | Chưa rà soát đối chiếu cuối Sprint | Đối chiếu `BILLING_ENGINE.md` (`v1.3`), `docs/openapi.yaml`, CSDL và kiểm thử | Đồng bộ theo phiên bản |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| RBAC kỳ thu | Chưa phân tách chặt `ACCOUNTANT` vs `BQT` | `ACCOUNTANT` ghi, `BQT` chỉ xem, chặn `ADMIN` (`403`) | `CR-BE-01` |
| Phạm vi `generate_invoices` | Gộp `UtilityReading` vào kỳ thu bắt buộc | Loại bỏ thu hộ tiện ích và khoản tự nguyện khỏi `generate_invoices` | `CR-DB-01`, `CR-BE-01` |
| `BillingPeriod.cycle` & `due_date` | Thiếu `cycle`, chưa bắt buộc `due_date` | Bổ sung `cycle` và đặt `due_date NOT NULL` | `CR-DB-01`, `CR-BE-01` |
| `Invoice.billing_period_id` | Khai báo `nullable=True` | Đặt `NOT NULL` | `CR-DB-01` |
| `InvoiceItem` | Thiếu `credit_applied` và `exemption_reason` | Bổ sung `credit_applied` và `exemption_reason` trên `InvoiceItem` | `CR-DB-01`, `CR-BE-01` |
| Trạng thái `OVERDUE` | Thiếu `OVERDUE` và `days_overdue` | Bổ sung tính `OVERDUE` kèm `days_overdue` khi tuần tự hóa trả API | `CR-BE-01` |
| Endpoint `/notice` & `/notices` | Thiếu dịch vụ xuất giấy báo đơn lẻ & hàng loạt | Bổ sung `/invoices/{id}/notice` và `/billing-periods/{id}/notices` (PDF/Excel) | `CR-BE-01` |
| `API_CONTRACT.md` & văn phong | Còn `API_CONTRACT.md`, helper nội bộ và `hộ gia đình` | Đã gỡ và chuẩn hóa thuật ngữ `Hộ` | `CR-BE-01` |

### v2.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Module kết xuất PDF/Excel | Ghi tên file dự kiến `services/notice_service.py` | Đồng bộ hàm thật `render_invoice_notice_pdf` (`receipt_pdf.py`) và `build_tabular_xlsx` (`report_export.py`) | `3bdb557` |
| Tên handler `routers/billing.py` | Ghi `export_invoice_notice` / `export_period_notices` | Đồng bộ tên thật `get_invoice_notice_pdf` và `export_billing_period_notices` | `3bdb557` |
