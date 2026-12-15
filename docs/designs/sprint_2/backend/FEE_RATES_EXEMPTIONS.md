# Thiết kế Backend cụm Đơn giá Miễn giảm Phí

## Phiên bản hiện tại
v1.3

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [FEE_RATES_EXEMPTIONS.md](../../../specs/sprint_2/FEE_RATES_EXEMPTIONS.md) (`v1.3`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml) và [API_CONTRACT.md](../../../API_CONTRACT.md)
- Lược đồ cơ sở dữ liệu chuẩn: [01_schema.sql](../../../../database/01_schema.sql)

### Kiến trúc gói
Cụm Đơn giá và Miễn giảm Phí nằm trong `models/fee.py`, `schemas/fee.py`, mở rộng router `routers/fee_types.py` và thêm router `routers/fee_exemptions.py`:

```text
backend/app/
├── main.py                      # Gắn fee_exemptions_router tại /api/v1/fee-exemptions
├── core/
│   └── rbac_middleware.py       # require_roles("ADMIN", "ACCOUNTANT"), sanitize_ip_address
├── models/
│   └── fee.py                   # FeeType, FeeRate, FeeExemption, ServiceProvider
├── schemas/
│   └── fee.py                   # FeeRateCreate, FeeRate, ExemptionCreate, FeeExemption, FeeExemptionPage
└── routers/
    ├── fee_types.py             # GET/POST /api/v1/fee-types/{id:int}/rates, get_current_unit_price
    └── fee_exemptions.py        # GET/POST /api/v1/fee-exemptions, POST /{id:int}/revoke
```

### Sơ đồ lớp thiết kế

```mermaid
classDiagram
    class FeeRate {
        +int id
        +int fee_type_id
        +float unit_price
        +date effective_from
        +date effective_to
        +int created_by
        +datetime created_at
    }
    class FeeExemption {
        +int id
        +int household_id
        +int fee_type_id
        +str discount_type
        +float discount_value
        +str reason
        +str decision_no
        +int approved_by
        +date valid_from
        +date valid_to
        +str status
    }
    class FeeRatesEndpoints {
        +get_current_unit_price(db, fee_type_id) Optional~int~
        +list_fee_rates(id, db) List
        +create_fee_rate(id, req, request, db, current_user) FeeRate
    }
    class FeeExemptionsRouter {
        +list_exemptions(page, page_size, household_id, fee_type_id, status_filter, db) FeeExemptionPage
        +create_exemption(req, request, db, current_user) FeeExemption
        +revoke_exemption(id, request, db, current_user) FeeExemption
    }
    FeeRatesEndpoints --> FeeRate : "closes & inserts"
    FeeExemptionsRouter --> FeeExemption : "creates & revokes"
```

#### FeeRate

##### Thuộc tính
- `id`, `fee_type_id` (`FK -> fee_types.id`), `unit_price`, `effective_from`, `effective_to` (nullable), `created_by` (`FK -> users.id`), `created_at`.

##### Phương thức
- Quan hệ `fee_type` liên kết ngược `FeeType.rates`; ánh xạ kiểm tra qua schema `FeeRateCreate` (`convert_unit_price` chặn `bool` và số lẻ) và `FeeRate`.

#### FeeExemption

##### Thuộc tính
- `id`, `household_id` (`FK -> households.id`), `fee_type_id` (`FK -> fee_types.id`), `discount_type` (`PERCENT` | `AMOUNT`), `discount_value`, `reason`, `decision_no`, `approved_by` (`FK -> users.id`), `valid_from`, `valid_to`, `status` (`ACTIVE` | `REVOKED`), `created_at`, `updated_at`.

##### Phương thức
- Kiểm chứng đầu vào qua `ExemptionCreate`: `validate_reason`, `validate_decision_no` (`<= 100` ký tự), `check_discount_value_types` (dùng `math.isfinite`), `validate_discount_and_dates`.

#### FeeRatesEndpoints

##### Thuộc tính
- Mở rộng trong `routers/fee_types.py` (`/api/v1/fee-types/{id:int}/rates`, quyền `ADMIN`, `ACCOUNTANT`).

##### Phương thức
- `get_current_unit_price(db, fee_type_id)`: truy vấn `FeeRate` thỏa `effective_from <= today` và `effective_to IS NULL OR >= today` (giảm dần theo `effective_from`, `id`).
- `list_fee_rates(id, db)`: trả lịch sử đơn giá sắp xếp `effective_from DESC, id DESC`.
- `create_fee_rate(id, req, request, db, current_user)`: kiểm tra chồng lấn trước khi ghi (`RATE_OVERLAP`), gán `active_rate.effective_to = req.effective_from - timedelta(days=1)` và `db.flush()` trước khi chèn `FeeRate` mới, bắt `IntegrityError` (`409 RATE_OVERLAP`) và ghi `AuditLog (CREATE_FEE_RATE)`.

#### FeeExemptionsRouter

##### Thuộc tính
- `router`: `APIRouter(tags=["Fee catalog"])` gắn tại `/api/v1/fee-exemptions`.

##### Phương thức
- `list_exemptions(...)`: lọc `household_id`, `fee_type_id`, `status` và phân trang `FeeExemptionPage` sắp xếp `id DESC`.
- `create_exemption(req, request, db, current_user)`: kiểm tra tồn tại `Household` & `FeeType` (`status == 'ACTIVE'`), kiểm tra `PER_HOUSEHOLD` + `AMOUNT` không vượt đơn giá tại `valid_from`, kiểm tra trùng khoảng thời gian `ACTIVE` (`409 EXEMPTION_OVERLAP`), gán `approved_by = current_user.id`, ghi `AuditLog (CREATE_EXEMPTION)`.
- `revoke_exemption(id, request, db, current_user)`: kiểm tra chưa `REVOKED` (`409 ALREADY_REVOKED`), cập nhật `status = "REVOKED"` và ghi `AuditLog (REVOKE_EXEMPTION)`.

### Sơ đồ trình tự

```mermaid
sequenceDiagram
    participant C as Accountant
    participant R as FeeTypesRouter
    participant DB as PostgreSQL

    C->>R: POST /api/v1/fee-types/{id}/rates (unit_price, effective_from)
    R->>DB: SELECT FeeRate WHERE fee_type_id = id ORDER BY effective_from
    alt Chồng lấn ngày hiệu lực
        R-->>C: 409 RATE_OVERLAP
    else Hợp lệ
        R->>DB: UPDATE fee_rates SET effective_to = effective_from - 1 day
        R->>DB: FLUSH (tránh vi phạm EXCLUDE USING gist)
        R->>DB: INSERT INTO fee_rates (...)
        R->>DB: INSERT INTO audit_logs (action="CREATE_FEE_RATE", ip=sanitize_ip)
        R->>DB: COMMIT
        R-->>C: 201 Created (FeeRate)
    end
```

### Thiết kế cơ sở dữ liệu

#### Sơ đồ thực thể

```mermaid
erDiagram
    service_providers ||--o{ fee_types : "cung cap"
    fee_types ||--o{ fee_rates : "co don gia"
    fee_types ||--o{ fee_exemptions : "duoc mien giam"
    households ||--o{ fee_exemptions : "duoc huong"
    users ||--o{ fee_rates : "tao"
    users ||--o{ fee_exemptions : "phe duyet"
    fee_rates {
        bigint id PK
        bigint fee_type_id FK
        numeric unit_price
        date effective_from
        date effective_to
        bigint created_by FK
    }
    fee_exemptions {
        bigint id PK
        bigint household_id FK
        bigint fee_type_id FK
        varchar discount_type
        numeric discount_value
        text reason
        varchar decision_no
        bigint approved_by FK
        date valid_from
        date valid_to
        varchar status
    }
```

#### Danh sách bảng
- **`fee_rates`**: Lưu lịch sử đơn giá, bảo vệ không chồng lấn khoảng ngày hiệu lực trên PostgreSQL bằng ràng buộc `EXCLUDE USING gist`.
- **`fee_exemptions`**: Lưu chính sách miễn giảm (`PERCENT`/`AMOUNT`), `approved_by` trỏ `users.id`, trạng thái `ACTIVE`/`REVOKED` (không xóa cứng).

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
- Chưa có mô hình `FeeRate`, `FeeExemption` và các router quản lý đơn giá/miễn giảm.

#### Nội dung mới
- Thiết lập mô hình `FeeRate`, `FeeExemption` trong `models/fee.py` cùng các schema `FeeRateCreate`, `FeeRate`, `ExemptionCreate`, `FeeExemption`, `FeeExemptionPage` trong `schemas/fee.py`.
- Triển khai `FeeRatesEndpoints` (`GET/POST /api/v1/fee-types/{id:int}/rates`) trong `routers/fee_types.py` cho `US-14` và `FeeExemptionsRouter` (`routers/fee_exemptions.py`) cho `US-15`, `US-16`.

### v1.1

#### Nội dung cũ
- Qua rà soát tích hợp phát hiện `FeeType` thiếu ràng buộc khóa ngoại `ServiceProvider` (`service_providers.id`) và các router `fee_types.py`, `fee_exemptions.py` còn truyền trực tiếp `request.client.host` chưa qua `sanitize_ip_address` (`BUG_BE_US_12_PROVIDER_FK_01`).

#### Nội dung mới
- Bổ sung `ServiceProvider` ORM, khai báo khóa ngoại `FeeType.provider_id`, thêm kiểm tra tồn tại nhà cung cấp khi tạo/sửa `FeeType` và bọc `sanitize_ip_address` khi ghi `AuditLog`.

### v1.2

#### Nội dung cũ
- Kiểm tra `provider_id` trên `FeeType` mới kiểm tra tồn tại bản ghi, chưa chặn nhà cung cấp ngừng hoạt động hoặc hỗ trợ gỡ `provider_id: null`.

#### Nội dung mới
- Trong giai đoạn Sprint 3, cập nhật `create_fee_type` và `update_fee_type` kiểm tra thêm `provider.is_active` và sử dụng `req.model_fields_set` cho phép gán `provider_id = None` đồng bộ với `docs/openapi.yaml`.

### v1.3

#### Nội dung cũ
- Chưa rà soát hoàn thiện tổng thể sơ đồ lớp, ràng buộc cơ sở dữ liệu và trình tự xử lý cuối Sprint.

#### Nội dung mới
- Hoàn thiện tài liệu thiết kế Backend cuối Sprint, đồng bộ toàn bộ lớp, ràng buộc CSDL (`EXCLUDE USING gist`, khóa ngoại), trình tự xử lý, `docs/openapi.yaml` và kiểm thử tích hợp khớp với đặc tả `FEE_RATES_EXEMPTIONS.md` (`v1.3`).
