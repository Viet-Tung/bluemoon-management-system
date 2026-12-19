# Thiết kế Backend cụm Danh mục Khoản thu

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [FEE_CATALOG.md](../../../specs/sprint_1/FEE_CATALOG.md) (`v2.0`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)
- Lược đồ cơ sở dữ liệu chuẩn: [01_schema.sql](../../../../database/01_schema.sql)

### Kiến trúc gói
Cụm Danh mục Khoản thu đặt tại `models/fee.py`, `schemas/fee.py` và `routers/fee_types.py`:

```text
backend/app/
├── models/
│   └── fee.py                  # ServiceProvider, FeeType (có is_mandatory), FeeRate
├── schemas/
│   └── fee.py                  # FeeGroup, CalcMethod, VehicleType, FeeCycle, FeeStatus,
│                               # FeeTypeCreate, FeeTypeUpdate, FeeType, FeeTypePage
└── routers/
    └── fee_types.py            # GET/POST /api/v1/fee-types, GET/PATCH /{id:int}, /{id:int}/deactivate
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
        +bool is_mandatory
        +bool is_pass_through
        +int provider_id
        +str cycle
        +int due_day
        +str status
        +str description
        +int created_by
        +current_unit_price() Optional~int~
    }
    class FeeTypesRouter {
        +get_current_unit_price(db, fee_type_id) Optional~int~
        +list_fee_types(page, page_size, status, fee_group, db, current_user) FeeTypePage
        +create_fee_type(req, request, db, current_user) FeeType
        +get_fee_type(id, db, current_user) FeeType
        +update_fee_type(id, req, request, db, current_user) FeeType
        +deactivate_fee_type(id, request, db, current_user) FeeType
    }
    FeeType "*" --> "0..1" ServiceProvider : provider_id
    FeeTypesRouter --> FeeType
    FeeTypesRouter --> ServiceProvider
```

#### FeeType & ServiceProvider
##### Thuộc tính
- `FeeType`: `id`, `code` (`String(50)`, `UNIQUE` tầng CSDL), `name` (kiểm tra duy nhất không phân biệt hoa thường ở tầng ứng dụng theo `AC-12.2`), `fee_group`, `calc_method`, `unit_label`, `vehicle_type` (nullable), `is_mandatory` (`Boolean`, default `True`), `is_pass_through` (`Boolean`, default `False`), `provider_id` (FK `service_providers.id`, nullable), `cycle` (`MONTHLY`/`QUARTERLY`/`YEARLY`, default `MONTHLY`), `due_day` (nullable), `status` (`ACTIVE`/`INACTIVE`), `description` (nullable), `created_by` (nullable).
- `ServiceProvider`: `id`, `name`, `service_type`, `contact`, `is_active`.
##### Phương thức
- Nạp `current_unit_price` từ đơn giá đồng giá hiện hành tương ứng trong `fee_rates` (nếu có).

#### FeeTypesRouter
##### Thuộc tính
- Router gắn tiền tố `/api/v1/fee-types` (chỉ tiền tố chuẩn `/api/v1`): `GET` cho `BQT`, `ACCOUNTANT`; `POST`, `PATCH`, `POST /deactivate` chỉ cho `ACCOUNTANT`.
##### Phương thức
- `list_fee_types`, `get_fee_type`: kiểm tra enum lọc, phân trang `FeeTypePage`, gắn `current_unit_price`.
- `create_fee_type`: chuẩn hóa `code` (`strip().upper()`) và `name` (`strip()`, chuẩn hóa khoảng trắng), chặn giá trị rỗng (`400 VALIDATION_ERROR`), kiểm tra tổ hợp hợp lệ (`METERED` bắt buộc `is_pass_through = True`; `is_mandatory = False` không đi kèm `is_pass_through = True` hoặc `METERED`), kiểm tra trùng `code` (`409 DUPLICATE_FEE_CODE`) và trùng `name` không phân biệt hoa thường (`409 DUPLICATE_FEE_NAME`), kiểm tra `vehicle_type` khi `PER_VEHICLE`, kiểm tra `provider_id` tồn tại và đang `is_active = True` (`400 VALIDATION_ERROR`), bắt `IntegrityError` chuyển sang `409`, lưu `ACTIVE` và ghi `AuditLog (CREATE_FEE_TYPE)`.
- `update_fee_type`: kiểm tra tồn tại (`404 NOT_FOUND`) và đang `ACTIVE` (`409 ALREADY_INACTIVE` nếu đã ngừng áp dụng); hỗ trợ đầy đủ 8 trường của `FeeTypeUpdate` (`name`, `unit_label`, `provider_id`, `cycle`, `due_day`, `description`, `code`, `calc_method` — bổ sung đủ trên Pydantic `FeeTypeUpdate`); kiểm tra hợp lệ tổ hợp (`calc_method = "PER_VEHICLE"` mà `fee_type.vehicle_type is None`, hoặc đổi sang `"METERED"` mà `not fee_type.is_pass_through` $\rightarrow$ `400 VALIDATION_ERROR`); nếu giá trị mới của `code` hoặc `calc_method` **thực sự khác** giá trị đang lưu và khoản thu đã xuất hiện trên `invoice_items` hoặc `utility_bills` thì trả `409 FEE_TYPE_IN_USE`; chuẩn hóa và kiểm tra trùng `code`/`name` (loại trừ chính bản ghi hiện tại `id != fee_type.id`); xử lý `"provider_id" in req.model_fields_set` (cho phép gỡ `provider_id = None` hoặc gán `ServiceProvider` đang `is_active = True`); bắt `IntegrityError` $\rightarrow$ `409`, ghi `AuditLog (UPDATE_FEE_TYPE)`.
- `deactivate_fee_type`: kiểm tra tồn tại (`404 NOT_FOUND`), kiểm tra nếu `status == "INACTIVE"` thì trả `409 ALREADY_INACTIVE`; ngược lại cập nhật `status = "INACTIVE"` (không xóa vật lý), ghi `AuditLog (DEACTIVATE_FEE)`.

### Sơ đồ trình tự

```mermaid
sequenceDiagram
    participant C as Client (ACCOUNTANT)
    participant F as FeeTypesRouter
    participant DB as PostgreSQL

    C->>F: PATCH /api/v1/fee-types/{id}
    F->>DB: SELECT fee_types WHERE id = {id}
    alt Khong ton tai
        F-->>C: 404 NOT_FOUND
    else Da phat sinh chung tu ma doi code/calc_method
        F->>DB: Kiem tra ton tai tren invoice_items / utility_bills
        F-->>C: 409 FEE_TYPE_IN_USE
    else Hop le
        F->>F: Kiem tra trung code/name va model_fields_set cho provider_id
        F->>DB: UPDATE fee_types + INSERT audit_logs (UPDATE_FEE_TYPE) + COMMIT
        F-->>C: 200 OK FeeType
    end
```

### Thiết kế cơ sở dữ liệu

#### Sơ đồ thực thể

```mermaid
erDiagram
    service_providers ||--o{ fee_types : "lien ket thu ho"
    users ||--o{ fee_types : "tao boi"
    service_providers {
        bigint id PK
        text name
        text service_type
        text contact
        boolean is_active
    }
    fee_types {
        bigint id PK
        text code UK
        text name
        text fee_group
        text calc_method
        text unit_label
        text vehicle_type
        boolean is_mandatory
        boolean is_pass_through
        bigint provider_id FK
        text cycle
        smallint due_day
        text status
        text description
        bigint created_by FK
        timestamptz created_at
        timestamptz updated_at
    }
```

#### Danh sách bảng
- **`fee_types`**: danh mục khoản thu (`code` `UNIQUE` ở CSDL, `name` duy nhất theo `AC-12.2` ở tầng ứng dụng, `is_mandatory`, `is_pass_through`, `provider_id` nullable, `status` `ACTIVE`/`INACTIVE`).
- **`service_providers`**: nhà cung cấp dịch vụ thu hộ liên kết với `fee_types.provider_id`.

## Truy vết Tiêu chí nghiệm thu (AC Traceability)

| US / AC | Thành phần thiết kế | Ghi chú |
| :--- | :--- | :--- |
| `US-12` / `AC-12.1` | `FeeType` (`is_mandatory`), `FeeTypesRouter` (`list_fee_types`, `create_fee_type`, `get_fee_type`, `update_fee_type`) | Phân biệt khoản bắt buộc và tự nguyện qua `is_mandatory`; phân quyền `ACCOUNTANT` ghi, `BQT` chỉ xem |
| `US-12` / `AC-12.2` | `FeeTypesRouter.create_fee_type`, `FeeType`, `ServiceProvider`, `FeeTypeCreate` | Kiểm tra trùng `code` (`409 DUPLICATE_FEE_CODE`), trùng `name` (`409 DUPLICATE_FEE_NAME`), `vehicle_type` khi `PER_VEHICLE`, `provider_id` đang `is_active = True` và ghi `AuditLog (CREATE_FEE_TYPE)` |
| `US-12` / `AC-12.3` | `FeeType` (`is_mandatory`, `is_pass_through`), `FeeTypesRouter.create_fee_type` | Chặn tổ hợp vô lý (`is_mandatory = False` đi kèm `is_pass_through = True`/`METERED`) để tách khỏi kỳ thu bắt buộc |
| `US-13` / `AC-13.1` | `FeeTypesRouter.update_fee_type`, `FeeTypeUpdate` | Cho phép cập nhật 8 trường của khoản thu `ACTIVE` (chặn `INACTIVE` trả `409 ALREADY_INACTIVE`) và ghi `AuditLog (UPDATE_FEE_TYPE)` |
| `US-13` / `AC-13.2` | `FeeTypesRouter.update_fee_type`, `FeeTypesRouter` | Chặn đổi `code`/`calc_method` khi đã phát sinh trên `invoice_items` hoặc `utility_bills` (`409 FEE_TYPE_IN_USE`); không tồn tại endpoint xóa cứng |
| `US-13` / `AC-13.3` | `FeeTypesRouter.deactivate_fee_type` | `POST /api/v1/fee-types/{id}/deactivate` chuyển `status = "INACTIVE"`, trả `409 ALREADY_INACTIVE` nếu đã ngừng và ghi `AuditLog (DEACTIVATE_FEE)` |
| `US-13` / `AC-13.4` | `FeeTypesRouter.deactivate_fee_type`, `FeeType` | Ngừng áp dụng không dùng `DELETE FROM`, giữ bản ghi trạng thái `INACTIVE` để loại khỏi kỳ thu mới |
| `US-13` / `AC-13.5` | `FeeType`, `FeeTypesRouter.get_current_unit_price`, `FeeRate` | Bảo toàn dữ liệu chứng từ đã lập và chỉ hiển thị `current_unit_price` từ `fee_rates` |

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0..v1.3

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| RBAC mặc định | Cho phép cả `ADMIN` và `ACCOUNTANT` ghi | Khởi tạo quyền ghi cho `ADMIN` và `ACCOUNTANT` | `CR-BE-01` |
| Path param `{id:int}` | Chưa ép kiểu nguyên cho path param | Cập nhật `{id:int}` trên router `fee_types.py` | `CR-BE-01` |
| `provider_id` | Chưa hỗ trợ kiểm tra active và gỡ liên kết | Kiểm tra `provider.is_active == True` và gỡ `provider_id: null` qua `model_fields_set` | `US-12` |
| `current_unit_price` | Chưa có thuộc tính đọc đơn giá hiện hành | Bổ sung property `current_unit_price` | `CR-BE-01` |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| RBAC | Chưa tách quyền `BQT` khỏi `ACCOUNTANT` | `ACCOUNTANT` ghi; `BQT` chỉ xem đúng SoD | `CR-BE-01` |
| `fee_types.is_mandatory` | Thiếu cột `is_mandatory` trên `FeeType` | Bổ sung `is_mandatory` (`Boolean`, default `True`) | `CR-DB-01`, `CR-BE-01` |
| `current_unit_price` | Kiểu trả về trên sơ đồ chưa đúng | Sửa kiểu trả về `Optional~int~` cho `current_unit_price` | `CR-BE-01` |
| `DUPLICATE_FEE_NAME` | Thiếu kiểm tra trùng `name` | Kiểm tra duy nhất `name` chuẩn hóa ở ứng dụng, loại trừ chính `id` khi `PATCH` | `CR-BE-01`, `AC-12.2` |
| `FeeTypeUpdate` | Thiếu một số trường trên Pydantic schema | Đồng bộ đủ 8 trường trên `FeeTypeUpdate` | `CR-BE-01` |
| `FEE_TYPE_IN_USE` | Thiếu chặn đổi `code`/`calc_method` khi đã dùng | Chặn `409 FEE_TYPE_IN_USE` khi `code`/`calc_method` đổi khác trên khoản đã có chứng từ | `CR-BE-01`, `AC-13.2` |
| `deactivate_fee_type` | Gọi lặp không báo lỗi; thiếu ghi chú `404` | Bổ sung `404 NOT_FOUND` và `409 ALREADY_INACTIVE` khi đã `INACTIVE` | `CR-BE-01`, `AC-13.3` |
| Alias router | `main.py` còn alias ngoài `/api/v1` | Đã gỡ alias ẩn; chỉ mount `/api/v1/fee-types` | `CR-BE-01` |
| `API_CONTRACT.md` | Tham chiếu `docs/API_CONTRACT.md` | Đã gỡ; dùng `docs/openapi.yaml` | `CR-BE-01` |
