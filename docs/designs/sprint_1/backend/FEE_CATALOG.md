# Thiết kế Backend cụm Danh mục Khoản thu

## Phiên bản hiện tại
v1.3

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [FEE_CATALOG.md](../../../specs/sprint_1/FEE_CATALOG.md) (`v1.4`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml) và [API_CONTRACT.md](../../../API_CONTRACT.md)
- Lược đồ cơ sở dữ liệu chuẩn: [01_schema.sql](../../../../database/01_schema.sql)

### Kiến trúc gói
Cụm Danh mục Khoản thu nằm tại `models/fee.py`, `schemas/fee.py` và `routers/fee_types.py`:

```text
backend/app/
├── models/
│   └── fee.py                  # ServiceProvider, FeeType, FeeRate (mở rộng US-14)
├── schemas/
│   └── fee.py                  # FeeGroup, CalcMethod, VehicleType, FeeCycle, FeeStatus,
│                               # FeeTypeBase, FeeTypeCreate, FeeTypeUpdate, FeeType, FeeTypePage
└── routers/
    └── fee_types.py            # GET/POST /api/v1/fee-types, GET/PATCH /{id:int}, /{id:int}/deactivate
                                # (và /{id:int}/rates mở rộng ở Sprint 2 US-14)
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
    class FeeType {
        +int id
        +str code
        +str name
        +str fee_group
        +str calc_method
        +str unit_label
        +str vehicle_type
        +bool is_pass_through
        +int provider_id
        +str cycle
        +int due_day
        +str status
        +str description
        +int created_by
        +List~FeeRate~ rates
        +current_unit_price() int
    }
    class FeeTypesRouter {
        +get_current_unit_price(db, fee_type_id) int
        +list_fee_types(page, page_size, status, fee_group, db) FeeTypePage
        +create_fee_type(req, request, db, current_user) FeeType
        +get_fee_type(id, db) FeeType
        +update_fee_type(id, req, request, db, current_user) FeeType
        +deactivate_fee_type(id, request, db, current_user) FeeType
    }
    FeeType "*" --> "0..1" ServiceProvider : provider_id
    FeeTypesRouter --> FeeType
    FeeTypesRouter --> ServiceProvider
```

#### FeeType

##### Thuộc tính
- `id`, `code` (`String(50)`, unique, index), `name` (`String(255)`), `fee_group` (`MANAGEMENT`, `PARKING`, `UTILITY`, `OTHER`), `calc_method` (`PER_M2`, `PER_HOUSEHOLD`, `PER_PERSON`, `PER_VEHICLE`, `METERED`).
- `unit_label`, `vehicle_type` (`MOTORBIKE`, `CAR`, `BICYCLE`, nullable), `is_pass_through`, `provider_id` (FK `service_providers.id`, nullable), `cycle` (`MONTHLY`, `QUARTERLY`, `YEARLY`), `due_day` (`1..31`), `status` (`ACTIVE`, `INACTIVE`), `description`, `created_by` (FK `users.id`).

##### Phương thức
- Quan hệ `rates` tới `FeeRate` (`order_by="desc(FeeRate.effective_from)"`) và property `current_unit_price` phục vụ gắn đơn giá hiện hành trả về cho API.

#### ServiceProvider

##### Thuộc tính
- `id`, `name` (`String(255)`), `service_type` (`ELECTRIC`, `WATER`, `INTERNET`, `OTHER`), `contact` (`Text`), `is_active` (`Boolean`, default `True`).

##### Phương thức
- Ràng buộc `chk_service_providers_type` xác thực nhóm dịch vụ hợp lệ; là bảng đích cho khóa ngoại `fee_types.provider_id`.

#### FeeTypesRouter

##### Thuộc tính
- FastAPI `APIRouter` gắn tiền tố `/api/v1/fee-types` (và alias `/fee-types` ẩn khỏi schema), phân quyền `require_roles("ADMIN", "ACCOUNTANT")`.

##### Phương thức
- `list_fee_types`: kiểm tra bộ lọc `status` (`FeeStatus`) và `fee_group` (`FeeGroup`), phân trang `FeeTypePage`, gắn `current_unit_price` cho từng phần tử.
- `create_fee_type`: kiểm tra trùng `code`, kiểm tra `provider_id` tồn tại và đang hoạt động (`provider.is_active == True`) trong `service_providers`, bắt `IntegrityError` trả `409 DUPLICATE_FEE_CODE`, ghi `AuditLog (CREATE_FEE_TYPE)`.
- `get_fee_type`: truy xuất chi tiết theo `{id:int}` (`404 NOT_FOUND` nếu không thấy).
- `update_fee_type`: cập nhật `name`, `unit_label`, `cycle`, `due_day`, `description`; kiểm tra `"provider_id" in req.model_fields_set` để hỗ trợ đặt `provider_id = None` (gỡ liên kết) hoặc kiểm tra `ServiceProvider` tồn tại và `is_active == True` khi gán ID khác `None`, ghi `AuditLog (UPDATE_FEE_TYPE)`.
- `deactivate_fee_type`: chuyển `status = "INACTIVE"` (không xóa cứng, idempotent) và luôn ghi `AuditLog (DEACTIVATE_FEE)` ở mọi lần gọi kể cả khi trạng thái trước đó đã là `INACTIVE`.

### Sơ đồ trình tự

```mermaid
sequenceDiagram
    participant C as Client (ADMIN hoac ACCOUNTANT)
    participant F as FeeTypesRouter
    participant DB as PostgreSQL

    C->>F: PATCH /api/v1/fee-types/{id} {"provider_id": null}
    F->>DB: SELECT fee_types WHERE id = {id}
    alt Khong ton tai
        F-->>C: 404 NOT_FOUND
    else Ton tai
        F->>F: Kiem tra "provider_id" in req.model_fields_set
        alt req.provider_id is None
            F->>F: Dat fee_type.provider_id = None
        else req.provider_id co gia tri
            F->>DB: SELECT service_providers WHERE id = req.provider_id AND is_active = true
            alt Khong tim thay hoac ngung hoat dong
                F-->>C: 400 VALIDATION_ERROR
            else Hop le
                F->>F: Cap nhat fee_type.provider_id
            end
        end
        F->>DB: INSERT audit_logs (action=UPDATE_FEE_TYPE) va COMMIT
        F-->>C: 200 OK FeeType
    end
```

### Thiết kế cơ sở dữ liệu

#### Sơ đồ thực thể

```mermaid
erDiagram
    service_providers ||--o{ fee_types : "lien ket thu ho"
    users ||--o{ fee_types : "tao boi"
    fee_types ||--o{ fee_rates : "lich su don gia"
    service_providers {
        bigint id PK
        varchar name
        varchar service_type
        text contact
        boolean is_active
    }
    fee_types {
        bigint id PK
        varchar code UK
        varchar name
        varchar fee_group
        varchar calc_method
        varchar unit_label
        varchar vehicle_type
        boolean is_pass_through
        bigint provider_id FK
        varchar cycle
        smallint due_day
        varchar status
        text description
        bigint created_by FK
        timestamptz created_at
        timestamptz updated_at
    }
    fee_rates {
        bigint id PK
        bigint fee_type_id FK
        bigint unit_price
        date effective_from
        date effective_to
    }
```

#### Danh sách bảng
- **`fee_types`**: lưu cấu hình từng khoản thu bắt buộc; `code` duy nhất, `status` mặc định `'ACTIVE'`, hỗ trợ chuyển `'INACTIVE'` không xóa cứng; khóa ngoại `provider_id` $\rightarrow$ `service_providers.id` cho phép giá trị `NULL`.
- **`service_providers`**: danh mục nhà cung cấp dịch vụ thu hộ liên kết với `fee_types.provider_id`.
- **`fee_rates`** (bổ sung ở Sprint 2 `US-14`): lịch sử đơn giá gắn `fee_type_id`, tham chiếu đọc `current_unit_price` trong response của `fee_types`.

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
- Chưa có thiết kế lớp ORM, Pydantic schema và router cho Danh mục Khoản thu (`US-12`, `US-13`).

#### Nội dung mới
- Thiết kế mô hình ORM `FeeType` (`models/fee.py`), các Pydantic schema (`FeeTypeCreate`, `FeeTypeUpdate`, `FeeType`, `FeeTypePage` trong `schemas/fee.py`) và router `FeeTypesRouter` (`routers/fee_types.py`) cho `US-12` và `US-13`, tuân thủ quy tắc không xóa cứng (`deactivate`) và ghi nhận `AuditLog`.

### v1.1

#### Nội dung cũ
- Tham số đường dẫn `{id}` trong `routers/fee_types.py` chưa có path converter `:int`.

#### Nội dung mới
- Xử lý `BUG_BE_US_30_INT_PATH_02`: bổ sung `{id:int}` cho toàn bộ endpoint `/api/v1/fee-types/{id:int}` trong `routers/fee_types.py` để chuẩn hóa ép kiểu tham số đường dẫn.

### v1.2

#### Nội dung cũ
- `routers/fee_types.py` chưa kiểm tra sự tồn tại của `provider_id` trong `service_providers` và thiếu bắt `IntegrityError` khi trùng mã.
- Chưa có trường `current_unit_price` tính từ biểu giá hiện hành.

#### Nội dung mới
- Xử lý `BUG_BE_US_12_PROVIDER_VALIDATION_05`: bổ sung model `ServiceProvider` cùng khóa ngoại `ForeignKey("service_providers.id")` cho `FeeType.provider_id`, kiểm tra sự tồn tại của `provider_id` trong `service_providers`, chuẩn hóa `sanitize_ip_address` và bắt `IntegrityError` trả `409 DUPLICATE_FEE_CODE`.
- Bổ sung hàm `get_current_unit_price` và property `current_unit_price` trên `FeeType` phục vụ mở rộng đơn giá hiện hành (`US-14`).

### v1.3

#### Nội dung cũ
- Hàm `update_fee_type` dùng `if req.provider_id is not None:` nên không thể đặt `provider_id = NULL` để gỡ liên kết nhà cung cấp; `docs/openapi.yaml` thiếu `nullable: true` tại `FeeTypeUpdate.provider_id`.
- Tầng Backend mới dừng ở mức kiểm tra tồn tại `provider_id`, chưa siết điều kiện `provider.is_active == True` khi liên kết nhà cung cấp.

#### Nội dung mới
- Xử lý `BUG_BE_US_12_UNLINK_PROVIDER_02`: sử dụng `"provider_id" in req.model_fields_set` trong `routers/fee_types.py` để hỗ trợ truyền `provider_id: null` gỡ liên kết về `NULL`, đồng thời bổ sung `nullable: true` tại `FeeTypeUpdate.provider_id` trong `docs/openapi.yaml`.
- Siết kiểm tra `provider.is_active == True` (`if not provider or not provider.is_active:`) khi tạo và cập nhật khoản thu hộ, kèm rà soát đồng bộ thiết kế Backend với đặc tả `FEE_CATALOG.md` (`v1.4`), `docs/openapi.yaml`, lược đồ CSDL và kết quả kiểm thử liên thông trước nghiệm thu Sprint 1.
