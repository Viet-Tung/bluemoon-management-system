# Thiết kế Backend cụm Nhà cung cấp Thu hộ

## Phiên bản hiện tại
`v2.1`

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [SERVICE_PROVIDERS.md](../../../specs/sprint_3/SERVICE_PROVIDERS.md) (`v2.0`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)
- Lược đồ cơ sở dữ liệu chuẩn: [01_schema.sql](../../../../database/01_schema.sql)

### Kiến trúc gói
Cụm Nhà cung cấp Thu hộ tách biệt hoàn toàn khỏi kỳ thu bắt buộc (`invoices`/`payments`), tổ chức tại `models/fee.py` (`ServiceProvider`, `ProviderSettlement`), `models/utility.py` (`UtilitySubscription`, `UtilityBill`, `UtilityPayment`, `UtilityPaymentAllocation`), `models/payment.py` (`DocumentCounter` sinh mã `TH...`), `schemas/service_provider.py`, `schemas/utility.py`, và cặp router `routers/service_providers.py` + `routers/utilities.py` (tái sử dụng `services/receipt_pdf.py` và `services/report_export.py`):

```text
backend/app/
├── models/
│   ├── fee.py                       # ServiceProvider, ProviderSettlement (theo billing_month)
│   ├── utility.py                   # UtilitySubscription, UtilityBill, UtilityPayment, UtilityPaymentAllocation
│   └── payment.py                   # generate_next_document_no (counter_code="UTILITY_RECEIPT", prefix="TH")
├── schemas/
│   ├── service_provider.py          # ServiceProvider*, ProviderSettlementCreate/Reconcile/Page
│   └── utility.py                   # UtilitySubscription*, UtilityBill*, UtilityPaymentCreate/Page/Cancel
├── services/
│   ├── utility_service.py           # compute_tiered_utility_charge, compute_utility_collections
│   ├── receipt_pdf.py               # render_utility_payment_receipt_pdf: Kết xuất PDF biên lai thu hộ TH... (BẢN SAO khi print_count >= 2)
│   └── report_export.py             # build_tabular_xlsx / build_tabular_pdf: Dùng chung cho xuất đối soát XLSX / PDF (AC-39.2)
└── routers/
    ├── service_providers.py         # /service-providers*, /provider-settlements* (kèm _export_settlements_xlsx/_pdf)
    └── utilities.py                 # /utility-subscriptions*, /utility-bills*, /utility-payments*
```

### Sơ đồ lớp thiết kế

```mermaid
classDiagram
    class ServiceProvider {
        +int id
        +str name
        +str service_type
        +str contact
        +bool is_active
    }
    class UtilityPayment {
        +int id
        +str receipt_no
        +int household_id
        +int provider_id
        +date billing_month
        +Decimal amount
        +str method
        +str status
        +int print_count
        +str idempotency_key
    }
    class UtilityPaymentAllocation {
        +int utility_payment_id
        +int utility_bill_id
        +Decimal amount
    }
    class ProviderSettlement {
        +int id
        +int provider_id
        +date billing_month
        +Decimal total_collected
        +Decimal amount_remitted
        +date remitted_date
        +str status
        +str note
        +provider_name() str
        +amount_to_remit() int
    }
    class ServiceProvidersRouter {
        +list_service_providers(...) ServiceProviderPage
        +create_service_provider(...) ServiceProvider
        +list_provider_settlements(...) ProviderSettlementPage_or_File
        +create_provider_settlement(...) ProviderSettlement
        +reconcile_provider_settlement(...) ProviderSettlement
    }
    class UtilitiesRouter {
        +list_utility_payments(...) UtilityPaymentPage
        +create_utility_payment(...) UtilityPayment
        +get_utility_payment_receipt(...) PDF
        +cancel_utility_payment(...) UtilityPayment
    }
    ServiceProvider "1" --o "many" UtilityPayment : "collects for"
    UtilityPayment "1" *-- "1..*" UtilityPaymentAllocation : "allocates to utility_bills"
    ServiceProvider "1" --o "many" ProviderSettlement : "settles per billing_month"
    UtilitiesRouter --> UtilityPayment : "ACID TH receipt & cancel"
    ServiceProvidersRouter --> ProviderSettlement : "syncs, exports & reconciles"
```

#### ServiceProvider

##### Thuộc tính
- `id`, `name`, `service_type` (`ELECTRIC` | `WATER` | `INTERNET` | `OTHER`), `contact`, `is_active` (`default=True`).

##### Phương thức
- Bảo vệ `CHECK (service_type IN (...))`, kiểm tra duy nhất (`409 DUPLICATE_PROVIDER`) khi `ACCOUNTANT` tạo mới.

#### UtilityPayment & UtilityPaymentAllocation

##### Thuộc tính
- `utility_payments`: `id`, `receipt_no` (`UK`, dạng `TH00000001`), `household_id`, `provider_id`, `billing_month` (`ngày 01 của tháng`), `paid_at`, `amount` (`> 0`), `method` (`CASH` | `BANK_TRANSFER`), `reference_no`, `collected_by`, `status` (`VALID` | `CANCELLED`), `cancel_reason`, `cancelled_by`, `cancelled_at`, `print_count`, `idempotency_key` (`UK`), `note`.
- `utility_payment_allocations`: khóa chính phức hợp `(utility_payment_id, utility_bill_id)`, `amount > 0`.

##### Phương thức
- `create_utility_payment`: kiểm tra quyền kênh (`ACCOUNTANT` chỉ `BANK_TRANSFER` kèm `note`, `CASH` $\rightarrow$ `403 FORBIDDEN`), `Idempotency-Key` bắt buộc, `SUM(allocations) == amount` (không hạch toán thừa sang Số dư có phí quản lý), khóa các `UtilityBill` mục tiêu, cập nhật `paid_amount` & `status` (`UNPAID`/`PARTIAL`/`PAID`), sinh `TH...` từ `DocumentCounter`, ghi `AuditLog`.
- `cancel_utility_payment`: khóa `UtilityPayment`, kiểm tra không thuộc bảng đối soát tháng đã `RECONCILED` (`409 ALREADY_RECONCILED`), hoàn giảm `UtilityBill.paid_amount`, chuyển `CANCELLED` và ghi `AuditLog`.

#### ProviderSettlement

##### Thuộc tính
- `id`, `provider_id`, `billing_month`, `total_collected`, `amount_remitted`, `remitted_date`, `status` (`PENDING` | `RECONCILED`), `note`, `created_by`. Thuộc tính tính toán `amount_to_remit = total_collected - amount_remitted`.

##### Phương thức
- Ràng buộc duy nhất `(provider_id, billing_month)` (`409 DUPLICATE_SETTLEMENT`). Chỉ tổng hợp từ các giao dịch `UtilityPayment` ở trạng thái `VALID` trong tháng/nhà cung cấp tương ứng (`AC-39.2`).

#### ServiceProvidersRouter & UtilitiesRouter

##### Thuộc tính
- `GET /service-providers`, `GET /provider-settlements`: `require_roles("BQT", "ACCOUNTANT")`.
- `POST /service-providers`, `POST /provider-settlements`, `POST /provider-settlements/{id}/reconcile` (`routers/service_providers.py`) và `POST /utility-payments/{id}/cancel` (`routers/utilities.py`): `require_roles("ACCOUNTANT")`.
- `GET /utility-payments`, `GET /utility-payments/{id}/receipt`, `POST /utility-payments` (`routers/utilities.py`): `require_roles("TREASURER", "ACCOUNTANT")`.

##### Phương thức
- `list_provider_settlements(...)`: đồng bộ `total_collected` từ `utility_payments (status == 'VALID')` cho các bảng `PENDING` (kể cả đưa về `0.00` khi toàn bộ biên lai thu hộ trong tháng đã bị hủy), lọc theo `provider_id`, `billing_month`, `status` và xuất Excel (`.xlsx`) / PDF (`.pdf`) khi `format=xlsx|pdf` (`AC-39.2`).
- `reconcile_provider_settlement(...)`: khóa dòng bảng `provider_settlements` bằng `.with_for_update()`, làm mới `total_collected` (về `0.00` nếu không còn phiếu `VALID`), kiểm tra `ALREADY_RECONCILED`, lưu `amount_remitted`, `remitted_date`, `RECONCILED` và ghi `AuditLog (RECONCILE_PROVIDER_SETTLEMENT)`.

### Sơ đồ trình tự

```mermaid
sequenceDiagram
    participant A as Accountant
    participant R as UtilitiesRouter
    participant DB as PostgreSQL

    A->>R: POST /api/v1/utility-payments/{id}/cancel
    R->>DB: SELECT UtilityPayment FOR UPDATE
    R->>DB: SELECT ProviderSettlement WHERE provider_id & billing_month
    alt Da RECONCILED hoac ALREADY_CANCELLED
        R-->>A: 409 ALREADY_RECONCILED hoac ALREADY_CANCELLED
    else Hop le
        R->>DB: UPDATE UtilityBill paid_amount/status + UtilityPayment CANCELLED
        R->>DB: INSERT AuditLog & COMMIT
        R-->>A: 200 OK (UtilityPayment)
    end
```

### Thiết kế cơ sở dữ liệu

#### Sơ đồ thực thể

```mermaid
erDiagram
    service_providers ||--o{ utility_payments : "thu ho cho"
    utility_payments ||--o{ utility_payment_allocations : "phan bo"
    utility_bills ||--o{ utility_payment_allocations : "gach no"
    service_providers ||--o{ provider_settlements : "doi soat thang"
    service_providers {
        bigint id PK
        text name
        text service_type
        text contact
        boolean is_active
    }
    utility_payments {
        bigint id PK
        text receipt_no UK
        bigint household_id FK
        bigint provider_id FK
        date billing_month
        numeric amount
        text status
        integer print_count
    }
    provider_settlements {
        bigint id PK
        bigint provider_id FK
        date billing_month
        numeric total_collected
        numeric amount_remitted
        date remitted_date
        text status
    }
```

#### Danh sách bảng
- **`service_providers`**, **`utility_payments`**, **`utility_payment_allocations`**, **`provider_settlements`**: Cấu trúc tách biệt 100% khỏi `billing_periods`, `invoices` và `household_credit_ledger`, chuẩn hóa khóa duy nhất `(provider_id, billing_month)` trên `provider_settlements`.

## Truy vết Tiêu chí nghiệm thu (AC Traceability)

| US / AC | Thành phần thiết kế | Ghi chú |
| :--- | :--- | :--- |
| `US-39` / `AC-39.1` | `UtilitiesRouter` (`create_utility_payment`, `get_utility_payment_receipt`, `cancel_utility_payment`), `UtilityPayment`, `UtilityPaymentAllocation`, `services/receipt_pdf.py` | Tách biệt khỏi `invoices`/`payments`, sinh `TH...`, PDF `BẢN SAO`, hủy chặn `409 ALREADY_RECONCILED` |
| `US-39` / `AC-39.2` | `ServiceProvidersRouter` (`list_provider_settlements`, `create_provider_settlement`, `reconcile_provider_settlement`), `ProviderSettlement`, `services/report_export.py` | Đồng bộ từ `UtilityPayment (VALID)` theo `billing_month`, xuất XLSX/PDF và chốt `RECONCILED` |

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Module nhà cung cấp & đối soát | Chưa có router NCC và `provider_settlements` | Khởi tạo `ProviderSettlement`, `service_provider.py`, `service_providers.py`, check `is_active` | Khởi tạo phiên bản |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| `compute_pass_through_collections` | Chỉ cộng `InvoiceItem.paid_amount` khi sync/reconcile | Gọi `compute_item_credit_breakdowns` cộng đủ credit FIFO | `BUG_BE_US_19_CREDIT_FIFO_01` |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| `PATCH /api/v1/fee-types/{id}` | Bỏ qua giá trị `provider_id: null` | Kiểm tra `if "provider_id" in req.model_fields_set` trong `routers/fee_types.py` | `BUG_BE_US_39_PROVIDER_UNLINK_01` |
| `FeeTypeUpdate.provider_id` | Thiếu `nullable: true` trong `docs/openapi.yaml` | Bổ sung `nullable: true` đồng bộ hợp đồng API | `BUG_BE_US_39_PROVIDER_UNLINK_01` |

### v1.3

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Chốt thiết kế cuối Sprint 3 | Chưa xác nhận đồng bộ cuối kỳ | Chốt tài liệu khớp `SERVICE_PROVIDERS.md`, `docs/openapi.yaml`, `database/01_schema.sql`, `test_us39_service_providers.py` | Nghiệm thu cuối Sprint 3 |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Tách mô hình `UtilityPayment` | Gộp thu hộ qua `compute_pass_through_collections` từ `InvoiceItem` | Bổ sung `UtilityPayment`, `UtilityPaymentAllocation` (`TH...`), tách khỏi `invoices`/`billing_periods` | Đồng bộ SSOT |
| `provider_settlements` & xuất tệp | Đối soát gắn `billing_period_id`, thiếu xuất XLSX/PDF | Đổi sang `billing_month`, thêm `POST /provider-settlements` và `format=xlsx\|pdf` | `AC-39.2` |
| `409 ALREADY_RECONCILED` | Chưa kiểm soát hủy thu hộ khi tháng đã đối soát | Chặn hủy khi `provider_settlements` đã `RECONCILED` | Đồng bộ SSOT |
| RBAC 5 vai trò | Phân quyền `ADMIN`/`ACCOUNTANT` | Chặn `ADMIN`, chuẩn hóa quyền `BQT`/`ACCOUNTANT`/`TREASURER` | Đồng bộ SSOT |
| `API_CONTRACT.md` & hash Git | Còn dead link `API_CONTRACT.md` và hash commit Git | Đã gỡ dead link `API_CONTRACT.md` và hash commit Git | Đồng bộ SSOT |

### v2.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Tách module `utilities.py` | `v2.0` ghi `utility_payment.py` gộp trong `ServiceProvidersRouter` | Đồng bộ `models/utility.py`, `schemas/utility.py`, `routers/utilities.py` | `51d0fe7` |
| Tái sử dụng service PDF & export | Ghi `utility_receipt_pdf.py` và `settlement_export.py` riêng | Tái sử dụng `services/utility_service.py`, `services/receipt_pdf.py`, `services/report_export.py` | `51d0fe7` |
