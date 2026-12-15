# Thiết kế Backend cụm Nhà cung cấp Thu hộ

## Phiên bản hiện tại
v1.3

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [SERVICE_PROVIDERS.md](../../../specs/sprint_3/SERVICE_PROVIDERS.md) (`v1.3`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml) và [API_CONTRACT.md](../../../API_CONTRACT.md)
- Lược đồ cơ sở dữ liệu chuẩn: [01_schema.sql](../../../../database/01_schema.sql)

### Kiến trúc gói
Cụm Nhà cung cấp Thu hộ nằm tại `models/fee.py` (`ServiceProvider`, `ProviderSettlement`, liên kết `FeeType.provider_id`), `schemas/service_provider.py`, `routers/service_providers.py`, phối hợp với `routers/fee_types.py` và `services/credit_allocation.py`:

```text
backend/app/
├── models/
│   └── fee.py                       # ServiceProvider, FeeType(is_pass_through, provider_id), ProviderSettlement
├── schemas/
│   └── service_provider.py          # ServiceType, ProviderSettlementStatus, ServiceProvider*, ProviderSettlement*
├── services/
│   └── credit_allocation.py         # compute_item_credit_breakdowns (đo lường cả tiền mặt & credit_applied)
└── routers/
    ├── service_providers.py         # compute_pass_through_collections, sync_provider_settlements, CRUD & reconcile
    └── fee_types.py                 # Kiểm tra provider.is_active và gỡ provider_id: null qua model_fields_set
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
    class ProviderSettlement {
        +int id
        +int provider_id
        +int billing_period_id
        +Decimal total_collected
        +Decimal amount_remitted
        +date remitted_date
        +str status
        +str note
        +provider_name() str
        +billing_period_name() str
    }
    class ServiceProvidersRouter {
        +compute_pass_through_collections(db, provider_id, billing_period_id) dict
        +sync_provider_settlements(db, provider_id, billing_period_id, actor_user_id) None
        +list_service_providers(...) ServiceProviderPage
        +create_service_provider(...) ServiceProvider
        +list_provider_settlements(...) ProviderSettlementPage
        +reconcile_provider_settlement(...) ProviderSettlement
    }
    ServiceProvider "1" --o "many" ProviderSettlement : "settles per period"
    ServiceProvidersRouter --> ProviderSettlement : "syncs & reconciles"
```

#### ServiceProvider

##### Thuộc tính
- `id`, `name`, `service_type` (`ELECTRIC` | `WATER` | `INTERNET` | `OTHER`), `contact`, `is_active` (`default=True`).

##### Phương thức
- Bảo vệ ràng buộc `chk_service_providers_type` ở DB và schema `ServiceProviderCreate` kiểm chuẩn tên/contact không rỗng.

#### ProviderSettlement

##### Thuộc tính
- `id`, `provider_id`, `billing_period_id`, `total_collected`, `amount_remitted`, `remitted_date`, `status` (`PENDING` | `RECONCILED`), `note`, `created_by`.

##### Phương thức
- Ràng buộc duy nhất `uq_provider_settlements_provider_period`, tính `provider_name` / `billing_period_name`, và `coerce_numeric_to_vnd_int` trên schema; `ProviderSettlementReconcile.validate_amount_remitted_strict_int` chặn `bool` và số thực lẻ.

#### ServiceProvidersRouter

##### Thuộc tính
- `router`: `APIRouter(tags=["Service providers"])`, quyền `ADMIN` và `ACCOUNTANT`.

##### Phương thức
- `compute_pass_through_collections(...)`: lấy mọi `InvoiceItem` gắn `FeeType.is_pass_through == True` và `provider_id IS NOT NULL`, gọi `compute_item_credit_breakdowns` đối với các hộ có `Invoice.credit_applied > 0` để cộng tổng `effective_paid_amount`.
- `sync_provider_settlements(...)`: tự tạo dòng `PENDING` mới cho cặp chưa có và cập nhật `total_collected` nếu còn `PENDING` (giữ nguyên nếu `RECONCILED`).
- `reconcile_provider_settlement(...)`: khóa dòng bằng `.with_for_update()`, làm mới `total_collected` từ `compute_pass_through_collections`, kiểm tra `ALREADY_RECONCILED`, lưu `RECONCILED` và ghi `AuditLog (RECONCILE_PROVIDER_SETTLEMENT)`.

### Sơ đồ trình tự

```mermaid
sequenceDiagram
    participant C as Accountant
    participant R as ServiceProvidersRouter
    participant S as CreditAllocationService
    participant DB as PostgreSQL

    C->>R: GET /api/v1/provider-settlements
    R->>S: compute_item_credit_breakdowns(db, hh_with_credit)
    S-->>R: effective_paid_amount (paid_amount + credit_applied)
    R->>DB: UPSERT / UPDATE provider_settlements WHERE status = PENDING
    R->>DB: SELECT paged settlements
    R-->>C: 200 OK (ProviderSettlementPage)
```

### Thiết kế cơ sở dữ liệu

#### Sơ đồ thực thể

```mermaid
erDiagram
    service_providers ||--o{ fee_types : "cung cap"
    service_providers ||--o{ provider_settlements : "doi soat"
    billing_periods ||--o{ provider_settlements : "theo ky"
    service_providers {
        bigint id PK
        varchar name
        varchar service_type
        text contact
        boolean is_active
    }
    provider_settlements {
        bigint id PK
        bigint provider_id FK
        bigint billing_period_id FK
        numeric total_collected
        numeric amount_remitted
        date remitted_date
        varchar status
    }
```

#### Danh sách bảng
- **`service_providers`**: Khởi tạo mô hình từ Sprint 2 (`e9be116`), hoàn thiện ràng buộc check và API ở Sprint 3 (`1b5328e`).
- **`provider_settlements`**: Lưu tổng thu hộ và số đã chuyển trả nhà cung cấp theo cặp duy nhất `(provider_id, billing_period_id)`.

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
- Chưa có thiết kế router nhà cung cấp thu hộ và bảng đối soát theo kỳ `provider_settlements`.

#### Nội dung mới
- Thiết lập thiết kế Backend ban đầu cho cụm Nhà cung cấp Thu hộ gồm `ProviderSettlement` trong `models/fee.py`, schema `schemas/service_provider.py`, router `routers/service_providers.py` và kiểm tra ràng buộc `provider.is_active` trong `routers/fee_types.py`.

### v1.1

#### Nội dung cũ
- Qua rà soát hạch toán đối soát và kiểm thử tích hợp Backend, phát hiện hàm `sync_provider_settlements` và `reconcile_provider_settlement` chỉ cộng `InvoiceItem.paid_amount`, làm thiếu phần công nợ thu hộ đã được bù trừ bởi `Invoice.credit_applied` (`BUG_BE_US_19_CREDIT_FIFO_01`).

#### Nội dung mới
- Bổ sung `compute_pass_through_collections` gọi hàm dùng chung `compute_item_credit_breakdowns` từ `services/credit_allocation.py` để cộng chính xác cả tiền mặt thu qua biên lai lẫn phần thu hộ khấu trừ từ số dư có theo thứ tự FIFO.

### v1.2

#### Nội dung cũ
- Qua kiểm thử tích hợp cấu hình khoản thu hộ, phát hiện endpoint `PATCH /api/v1/fee-types/{id}` bỏ qua giá trị `provider_id: null` và `docs/openapi.yaml` thiếu thuộc tính `nullable: true` (`BUG_BE_US_39_PROVIDER_UNLINK_01`).

#### Nội dung mới
- Cập nhật `routers/fee_types.py` kiểm tra tường minh `if "provider_id" in req.model_fields_set` để phân biệt trường không truyền với giá trị `provider_id: null` khi gỡ liên kết nhà cung cấp.
- Bổ sung `nullable: true` cho thuộc tính `FeeTypeUpdate.provider_id` trong `docs/openapi.yaml` để đồng bộ hợp đồng API.

### v1.3

#### Nội dung cũ
- Thiết kế Backend cần được rà soát toàn diện về hạch toán thu hộ, khóa đối soát `.with_for_update()` và ngữ nghĩa gỡ liên kết trước khi nghiệm thu cuối Sprint 3.

#### Nội dung mới
- Hoàn thiện và đóng băng tài liệu Thiết kế Backend cụm Nhà cung cấp Thu hộ cho giai đoạn nghiệm thu cuối Sprint 3.
- Xác nhận đồng bộ nhất quán giữa thiết kế lớp/trình tự/CSDL với đặc tả `SERVICE_PROVIDERS.md`, hợp đồng API `docs/openapi.yaml`, lược đồ `database/01_schema.sql` và bộ kiểm thử tích hợp `test_us39_service_providers.py`.
