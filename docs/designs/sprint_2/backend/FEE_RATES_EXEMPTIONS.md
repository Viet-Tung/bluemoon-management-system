# Thiết kế Backend cụm Đơn giá Miễn giảm Phí

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [FEE_RATES_EXEMPTIONS.md](../../../specs/sprint_2/FEE_RATES_EXEMPTIONS.md) (`v2.0`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)
- Lược đồ cơ sở dữ liệu chuẩn: [01_schema.sql](../../../../database/01_schema.sql)

### Kiến trúc gói
Cụm Đơn giá, Chu kỳ và Miễn giảm Phí đặt tại `models/fee.py`, `schemas/fee.py`, mở rộng router `routers/fee_types.py` (đơn giá đồng giá/bậc thang & chu kỳ), `routers/fee_exemptions.py` (đề xuất/phê duyệt/thu hồi 2 bước SoD) và phối hợp `routers/reports.py` (`GET /reports/debt` tính `OVERDUE`):

```text
backend/app/
├── main.py                      # Gắn fee_exemptions_router tại /api/v1/fee-exemptions
├── models/
│   └── fee.py                   # FeeType, FeeRate (có tier_rates JSONB), FeeExemption (PENDING/ACTIVE/EXPIRED/REVOKED), ServiceProvider
├── schemas/
│   └── fee.py                   # FeeTierRate, FeeRateCreate, FeeRate, ExemptionCreate, ExemptionRevoke, FeeExemption, FeeExemptionPage
└── routers/
    ├── fee_types.py             # GET/POST /api/v1/fee-types/{id:int}/rates (GET: BQT/ACCOUNTANT; POST: ACCOUNTANT)
    └── fee_exemptions.py        # GET (BQT/ACCOUNTANT), POST (ACCOUNTANT), POST /approve & /revoke (BQT)
```

### Sơ đồ lớp thiết kế

```mermaid
classDiagram
    class FeeRate {
        +int id
        +int fee_type_id
        +int unit_price
        +List~FeeTierRate~ tier_rates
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
        +int created_by
        +int approved_by
        +datetime approved_at
        +int revoked_by
        +datetime revoked_at
        +str revoke_reason
        +date valid_from
        +date valid_to
        +str status
    }
    class FeeRatesEndpoints {
        +get_current_unit_price(db, fee_type_id) Optional~int~
        +list_fee_rates(id, db, current_user) List~FeeRate~
        +create_fee_rate(id, req, request, db, current_user) FeeRate
    }
    class FeeExemptionsRouter {
        +list_exemptions(page, page_size, household_id, fee_type_id, status_filter, billing_period_id, db, current_user) FeeExemptionPage
        +create_exemption(req, request, db, current_user) FeeExemption
        +approve_exemption(id, request, db, current_user) FeeExemption
        +revoke_exemption(id, req, request, db, current_user) FeeExemption
    }
    FeeRatesEndpoints --> FeeRate : "closes & inserts"
    FeeExemptionsRouter --> FeeExemption : "proposes, approves & revokes"
```

#### FeeRate

##### Thuộc tính
- `id`, `fee_type_id` (`FK -> fee_types.id`), `unit_price` (`Numeric(14,2)`, nullable khi dùng bậc thang), `tier_rates` (`JSONB` mảng `{tier_order, from_qty, to_qty, unit_price}`, nullable), `effective_from`, `effective_to` (nullable), `created_by` (`FK -> users.id`), `created_at`.

##### Phương thức
- Ràng buộc `CHECK` trong [01_schema.sql](../../../../database/01_schema.sql): bắt buộc dùng hoặc `unit_price` (đồng giá) hoặc `tier_rates` (bậc thang), loại trừ lẫn nhau; xác thực qua `FeeRateCreate` và `FeeTierRate` (ngưỡng liền mạch, không âm, không nhận `bool`/số lẻ).

#### FeeExemption

##### Thuộc tính
- `id`, `household_id` (`FK -> households.id`), `fee_type_id` (`FK -> fee_types.id`), `discount_type` (`PERCENT` | `AMOUNT`), `discount_value`, `reason`, `decision_no` (bắt buộc ở `ExemptionCreate`), `created_by`, `approved_by`, `approved_at`, `revoked_by`, `revoked_at`, `revoke_reason`, `valid_from`, `valid_to`, `status` (`PENDING` | `ACTIVE` | `EXPIRED` | `REVOKED`), `created_at`, `updated_at`.

##### Phương thức
- Kiểm chứng đầu vào qua `ExemptionCreate` (bắt buộc `decision_no`, `reason`, `valid_from <= valid_to`, `0 < discount_value <= 100` nếu `PERCENT`) và `ExemptionRevoke` (bắt buộc `reason` không rỗng).

#### FeeRatesEndpoints

##### Thuộc tính
- Mở rộng trong `routers/fee_types.py` (`/api/v1/fee-types/{id:int}/rates`: `GET` cho `BQT`, `ACCOUNTANT`; `POST` chỉ cho `ACCOUNTANT`; `ADMIN` nhận `403 FORBIDDEN`).

##### Phương thức
- `get_current_unit_price(db, fee_type_id)`: truy vấn `FeeRate` đồng giá hiệu lực (`unit_price IS NOT NULL`), trả `None` nếu chưa có giá hoặc đang dùng `tier_rates`.
- `list_fee_rates(id, db, current_user)`: trả lịch sử đơn giá sắp `effective_from DESC, id DESC` (`404 NOT_FOUND` nếu `FeeType` không tồn tại).
- `create_fee_rate(id, req, request, db, current_user)`: xác minh hợp lệ `unit_price` vs `tier_rates`, kiểm tra chồng lấn (`409 RATE_OVERLAP`), khép `active_rate.effective_to = req.effective_from - 1 day` + `flush()`, chèn `FeeRate` mới, bắt `IntegrityError` (`409 RATE_OVERLAP`) và ghi `AuditLog (CREATE_FEE_RATE)`.

#### FeeExemptionsRouter

##### Thuộc tính
- `router`: `APIRouter(tags=["Fee catalog"])` gắn tại `/api/v1/fee-exemptions`, phân tách SoD: `GET` cho `BQT` & `ACCOUNTANT`, `POST` tạo mới cho riêng `ACCOUNTANT`, `POST /approve` & `POST /revoke` cho riêng `BQT`.

##### Phương thức
- `list_exemptions(...)`: lọc `household_id`, `fee_type_id`, `status`, `billing_period_id` (lọc khoảng hiệu lực giao với tháng kỳ thu), nạp kèm `household_code` & `fee_name`, phân trang `FeeExemptionPage` sắp `id DESC`.
- `create_exemption(req, request, db, current_user)`: kiểm tra tồn tại `Household` (`ACTIVE`) & `FeeType` (`ACTIVE`), kiểm tra trần `AMOUNT` với đơn giá `PER_HOUSEHOLD` tại `valid_from`, kiểm tra trùng khoảng `[valid_from, valid_to]` với các bản ghi `status IN ('PENDING', 'ACTIVE')` (`409 EXEMPTION_OVERLAP`), lưu trạng thái **`PENDING`** với `created_by = current_user.id` (`approved_by = None`) và ghi `AuditLog (CREATE_EXEMPTION)`.
- `approve_exemption(id, request, db, current_user)`: chỉ `BQT`; khóa dòng qua `.with_for_update(of=FeeExemption)`, kiểm tra tồn tại (`404`), kiểm tra `status == 'PENDING'` (nếu không trả `409 INVALID_EXEMPTION_STATUS`), kiểm tra chồng lấn lần nữa trước kích hoạt (`409 EXEMPTION_OVERLAP`), đặt `status = 'ACTIVE'`, `approved_by = current_user.id`, `approved_at = now()`, ghi `AuditLog (APPROVE_EXEMPTION)`.
- `revoke_exemption(id, req, request, db, current_user)`: chỉ `BQT`, nhận `ExemptionRevoke` (bắt buộc `reason`); khóa dòng qua `.with_for_update(of=FeeExemption)`, kiểm tra tồn tại (`404`), nếu đã `REVOKED` trả `409 ALREADY_REVOKED`, nếu không ở `ACTIVE` (`PENDING`/`EXPIRED`) trả `409 INVALID_EXEMPTION_STATUS`; cập nhật `status = 'REVOKED'`, `revoked_by = current_user.id`, `revoked_at = now()`, `revoke_reason = req.reason`, ghi `AuditLog (REVOKE_EXEMPTION)`.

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
    users ||--o{ fee_exemptions : "tao / duyet / thu hoi"
    fee_rates {
        bigint id PK
        bigint fee_type_id FK
        numeric unit_price
        jsonb tier_rates
        date effective_from
        date effective_to
        bigint created_by FK
    }
    fee_exemptions {
        bigint id PK
        bigint household_id FK
        bigint fee_type_id FK
        text discount_type
        numeric discount_value
        text reason
        text decision_no
        bigint created_by FK
        bigint approved_by FK
        timestamptz approved_at
        bigint revoked_by FK
        timestamptz revoked_at
        text revoke_reason
        date valid_from
        date valid_to
        text status
    }
```

#### Danh sách bảng
- **`fee_rates`**: Lưu lịch sử đơn giá (`unit_price` đồng giá hoặc `tier_rates` bậc thang), bảo vệ không chồng lấn ngày hiệu lực trên PostgreSQL bằng `EXCLUDE USING gist`.
- **`fee_exemptions`**: Lưu chính sách miễn giảm theo quy trình `PENDING` $\rightarrow$ `ACTIVE` $\rightarrow$ `REVOKED`/`EXPIRED` (`no hard delete`), tách biệt người lập `created_by` (`ACCOUNTANT`) và người duyệt/thu hồi `approved_by`/`revoked_by` (`BQT`).

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Miễn giảm | Chưa có mô hình `FeeRate`, `FeeExemption` và các router quản lý đơn giá/miễn giảm. | Thiết lập mô hình `FeeRate`, `FeeExemption` trong `models/fee.py` cùng các schema `FeeRateCreate`, `FeeRate`, `ExemptionCreate`, `FeeExemption`, `FeeExemptionPage` trong `schemas/fee.py`. | Khởi tạo phiên bản |
| Bề mặt API | — | Triển khai `FeeRatesEndpoints` (`GET/POST /api/v1/fee-types/{id:int}/rates`) trong `routers/fee_types.py` cho `US-14` và `FeeExemptionsRouter` (`routers/fee_exemptions.py`) cho `US-15`, `US-16`. | `US-14`, `US-15`, `US-16` |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Thay đổi #1 | Qua rà soát tích hợp phát hiện `FeeType` thiếu ràng buộc khóa ngoại `ServiceProvider` (`service_providers.id`) và các router `fee_types.py`, `fee_exemptions.py` còn truyền trực tiếp `request.client.host` chưa qua `sanitize_ip_address` (`BUG_BE_US_12_PROVIDER_FK_01`). | Bổ sung `ServiceProvider` ORM, khai báo khóa ngoại `FeeType.provider_id`, thêm kiểm tra tồn tại nhà cung cấp khi tạo/sửa `FeeType` và bọc `sanitize_ip_address` khi ghi `AuditLog`. | `BUG_BE_US_12_PROVIDER_FK_01` |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Hợp đồng OpenAPI | Kiểm tra `provider_id` trên `FeeType` mới kiểm tra tồn tại bản ghi, chưa chặn nhà cung cấp ngừng hoạt động hoặc hỗ trợ gỡ `provider_id: null`. | Trong giai đoạn Sprint 3, cập nhật `create_fee_type` và `update_fee_type` kiểm tra thêm `provider.is_active` và sử dụng `req.model_fields_set` cho phép gán `provider_id = None` đồng bộ với `docs/openapi.yaml`. | Đồng bộ theo phiên bản |

### v1.3

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Sơ đồ / Kiến trúc | Chưa rà soát cập nhật tổng thể sơ đồ lớp, ràng buộc cơ sở dữ liệu và trình tự xử lý cuối Sprint. | Cập nhật tài liệu thiết kế Backend cuối Sprint, đồng bộ toàn bộ lớp, ràng buộc CSDL (`EXCLUDE USING gist`, khóa ngoại), trình tự xử lý, `docs/openapi.yaml` và kiểm thử tích hợp khớp với đặc tả `FEE_RATES_EXEMPTIONS.md` (`v1.3`). | Đồng bộ theo phiên bản |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Tham chiếu tài liệu | Thiết kế Backend `v1.3` gán quyền ghi cho `ADMIN`, `FeeRate` thiếu `tier_rates`, `FeeExemptionsRouter` chỉ có tạo trực tiếp `ACTIVE` và thu hồi không bắt `reason`, thiếu endpoint `/approve`, thiếu trường `created_by`/`approved_at`/`revoked_by`/`revoked_at`/`revoke_reason`, thiếu lọc `billing_period_id` và còn tham chiếu `docs/API_CONTRACT.md`. | Đồng bộ chuẩn 4 SSOT (`CR-DB-01`, `CR-BE-01`): phân tách chặt **SoD** (`ACCOUNTANT` cấu hình `unit_price`/`tier_rates` và tạo miễn giảm `PENDING`; `BQT` chỉ xem đơn giá, bấm `/approve` sang `ACTIVE` và `/revoke` kèm `ExemptionRevoke.reason`; chặn `ADMIN` `403`), bổ sung `FeeTierRate`/`tier_rates` + `billing_period_id` + kiểm `EXEMPTION_OVERLAP` trên `PENDING`/`ACTIVE` + `INVALID_EXEMPTION_STATUS`, và gỡ `docs/API_CONTRACT.md`. | `CR-DB-01`, `CR-BE-01` |
