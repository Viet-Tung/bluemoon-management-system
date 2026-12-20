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

## Truy vết Tiêu chí nghiệm thu (AC Traceability)

| US / AC | Thành phần thiết kế | Ghi chú |
| :--- | :--- | :--- |
| `AC-14.1` | `FeeRatesEndpoints.create_fee_rate`, `get_current_unit_price`, `FeeRate` | Áp dụng `unit_price` theo ngày hiệu lực (`PER_M2`, `PER_HOUSEHOLD`, `PER_PERSON`, `PER_VEHICLE`, `METERED`); hỗ trợ `tier_rates` bậc thang (`AC-38.3`, `D-15`) |
| `AC-14.2` | `FeeRatesEndpoints.create_fee_rate`, `FeeRate` (`effective_from`, `effective_to`) | Giữ nguyên đơn giá cũ cho kỳ trước `effective_from`, khép `effective_to = effective_from - 1 day` |
| `AC-14.3` | `FeeRatesEndpoints.create_fee_rate`, `FeeRate` (`EXCLUDE USING gist`) | Từ chối `409 RATE_OVERLAP` khi khoảng hiệu lực chồng lấn |
| `AC-14.4` | `FeeRatesEndpoints.create_fee_rate`, `AuditLog` (`CREATE_FEE_RATE`) | Ghi `AuditLog (CREATE_FEE_RATE)` khi phát hành đơn giá mới |
| `AC-14.5` | `FeeRatesEndpoints.get_current_unit_price`, `FeeRate` | Cung cấp đơn giá hiệu lực cho khoản thu `PER_HOUSEHOLD` (tính `1` lần trong động cơ kỳ thu) |
| `AC-14.6` | `FeeRatesEndpoints.get_current_unit_price`, `FeeRate` | Cung cấp đơn giá hiệu lực cho khoản thu `PER_PERSON` (đếm nhân khẩu thực hiện ở động cơ kỳ thu) |
| `AC-15.1` | `FeeType`, `BillingPeriod` (phối hợp với cụm Động cơ Tính phí) | Cấu hình chu kỳ thu (`MONTHLY`, `QUARTERLY`, `YEARLY`) và hạn nộp (`due_day` / `due_date`) |
| `AC-15.2` | `routers/reports.py` (`GET /reports/debt`) | Trả trạng thái `OVERDUE` kèm `days_overdue > 0` khi qua `due_date` còn nợ |
| `AC-16.1` | `FeeExemptionsRouter.list_exemptions`, `FeeExemption` (`status='ACTIVE'`) | Cung cấp chính sách `ACTIVE` và `reason` để động cơ tính phí giảm trừ |
| `AC-16.2` | `FeeExemptionsRouter.create_exemption`, `ExemptionCreate`, `AuditLog` | `ACCOUNTANT` tạo đề xuất `PENDING` (bắt buộc `decision_no`, `reason`), kiểm tra `ACTIVE` và trần `AMOUNT`, ghi `CREATE_EXEMPTION` |
| `AC-16.3` | `FeeExemptionsRouter.approve_exemption`, `FeeExemption`, `AuditLog` | `BQT` duyệt `PENDING` → `ACTIVE`, khóa `.with_for_update`, ghi `approved_by`, `approved_at`, `APPROVE_EXEMPTION` |
| `AC-16.4` | `FeeExemptionsRouter.revoke_exemption`, `ExemptionRevoke`, `AuditLog` | `BQT` thu hồi `ACTIVE` → `REVOKED` (bắt buộc `reason`), chặn `ALREADY_REVOKED`/`INVALID_EXEMPTION_STATUS`, ghi `REVOKE_EXEMPTION` |
| `AC-16.5` | `FeeExemptionsRouter.create_exemption`, `approve_exemption` | Từ chối `409 EXEMPTION_OVERLAP` khi trùng `[valid_from, valid_to]` với bản ghi `PENDING`/`ACTIVE` |

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Model & schema `FeeRate`, `FeeExemption` | Chưa có | Thiết lập `FeeRate`, `FeeExemption` trong `models/fee.py` và schemas trong `schemas/fee.py` | Khởi tạo phiên bản |
| `FeeRatesEndpoints` | Chưa có | Triển khai `GET/POST /api/v1/fee-types/{id:int}/rates` trong `routers/fee_types.py` | `US-14` |
| `FeeExemptionsRouter` | Chưa có | Triển khai `routers/fee_exemptions.py` cho tạo, tra cứu và thu hồi miễn giảm | `US-15`, `US-16` |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| `ServiceProvider` & `FeeType.provider_id` | Thiếu ràng buộc FK nhà cung cấp | Bổ sung `ServiceProvider` ORM, FK `FeeType.provider_id` và kiểm tra tồn tại | `BUG_BE_US_12_PROVIDER_FK_01` |
| Ghi nhận IP `AuditLog` | Truyền `request.client.host` thô | Bọc `sanitize_ip_address` trong `fee_types.py` và `fee_exemptions.py` | `BUG_BE_US_12_PROVIDER_FK_01` |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Kiểm tra `provider_id` | Chỉ kiểm tra tồn tại, chưa chặn ngừng hoạt động | Kiểm tra `provider.is_active` và dùng `model_fields_set` cho phép `provider_id = None` | `docs/openapi.yaml` |

### v1.3

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Đối chiếu cuối Sprint | Chưa rà soát tổng thể sơ đồ và ràng buộc CSDL | Đối chiếu sơ đồ lớp, `EXCLUDE USING gist`, `docs/openapi.yaml` và `FEE_RATES_EXEMPTIONS.md` (`v1.3`) | Đồng bộ theo phiên bản |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| RBAC SoD | Gán quyền ghi cho `ADMIN` | `ACCOUNTANT` ghi giá & tạo miễn giảm; `BQT` xem giá, duyệt & thu hồi; chặn `ADMIN` (`403`) | `CR-BE-01` |
| `FeeRate.tier_rates` | Thiếu trường biểu giá bậc thang | Bổ sung `FeeTierRate` và `tier_rates` (`JSONB`) | `CR-DB-01`, `CR-BE-01` |
| `FeeExemptionsRouter.approve_exemption` | Thiếu endpoint `/approve`, tạo thẳng `ACTIVE` | Tạo ở `PENDING`, thêm `POST /approve` sang `ACTIVE` | `CR-DB-01`, `CR-BE-01` |
| `ExemptionRevoke.reason` | Thu hồi không bắt buộc `reason` | Bắt buộc `reason`, chặn `INVALID_EXEMPTION_STATUS` | `CR-BE-01` |
| Trường kiểm toán `FeeExemption` | Thiếu `created_by`, `approved_at`, `revoked_by`, `revoked_at`, `revoke_reason` | Bổ sung đầy đủ các trường truy vết | `CR-DB-01`, `CR-BE-01` |
| `billing_period_id` & `EXEMPTION_OVERLAP` | Thiếu lọc kỳ thu; chưa kiểm trùng trên `PENDING` | Bổ sung query `billing_period_id` và kiểm trùng `PENDING`/`ACTIVE` | `CR-BE-01` |
| `docs/API_CONTRACT.md` | Còn tham chiếu trong tài liệu | Đã gỡ tham chiếu | `CR-BE-01` |
