# Thiết kế Backend cụm Phương tiện Chỉ số Tiện ích

## Phiên bản hiện tại
v1.2

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [VEHICLES_UTILITIES.md](../../../specs/sprint_2/VEHICLES_UTILITIES.md) (`v1.3`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml) và [API_CONTRACT.md](../../../API_CONTRACT.md)
- Lược đồ cơ sở dữ liệu chuẩn: [01_schema.sql](../../../../database/01_schema.sql)

### Kiến trúc gói
Cụm Phương tiện và Chỉ số Tiện ích đặt tại `models/vehicle.py`, `schemas/vehicle.py`, `routers/vehicles.py`, cùng phần mô hình/router chỉ số tiện ích `UtilityReading` và tổng hợp phí gửi xe trong `models/billing.py`, `schemas/billing.py`, `routers/billing.py`:

```text
backend/app/
├── models/
│   ├── vehicle.py               # Vehicle (ORM index uq_vehicles_active_plate)
│   └── billing.py               # UtilityReading (Computed consumption, UniqueConstraint)
├── schemas/
│   ├── vehicle.py               # _normalize_plate_number, VehicleCreate, VehicleUpdate, VehicleUnregister, VehiclePage
│   └── billing.py               # UtilityReadingCreate, UtilityReadingUpdate, UtilityReading, UtilityReadingPage
└── routers/
    ├── vehicles.py              # _canonical_plate, _sql_canonical_plate, GET/POST/PATCH/unregister
    └── billing.py               # GET/POST/PATCH /utility-readings và phần tính xe trong generate_invoices
```

### Sơ đồ lớp thiết kế

```mermaid
classDiagram
    class Vehicle {
        +int id
        +int household_id
        +str plate_number
        +str vehicle_type
        +str brand
        +str color
        +str status
        +date registered_date
        +date unregistered_date
    }
    class UtilityReading {
        +int id
        +int household_id
        +int fee_type_id
        +int billing_period_id
        +Decimal previous_index
        +Decimal current_index
        +Decimal consumption
        +Decimal unit_price
        +Decimal amount
        +int recorded_by
        +household_code() str
        +apartment_code() str
        +fee_name() str
    }
    class VehiclesRouter {
        -_canonical_plate(plate) str
        -_sql_canonical_plate(col)
        +list_vehicles(...) VehiclePage
        +create_vehicle(...) Vehicle
        +update_vehicle(...) Vehicle
        +unregister_vehicle(...) Vehicle
    }
    class UtilityReadingsEndpoints {
        +list_utility_readings(...) UtilityReadingPage
        +create_utility_reading(...) UtilityReading
        +update_utility_reading(...) UtilityReading
    }
    VehiclesRouter --> Vehicle : "manages"
    UtilityReadingsEndpoints --> UtilityReading : "calculates & updates"
```

#### Vehicle

##### Thuộc tính
- `id`, `household_id` (`FK -> households.id`), `plate_number`, `vehicle_type` (`MOTORBIKE`, `CAR`, `BICYCLE`), `brand`, `color`, `status` (`ACTIVE` | `INACTIVE`), `registered_date`, `unregistered_date`.

##### Phương thức
- Partial unique index `ux_vehicles_plate_active` trên PostgreSQL (`upper(replace(plate_number, ' ', '')) WHERE status = 'ACTIVE'`, ORM `models/vehicle.py` khai báo `uq_vehicles_active_plate` trên `plate_number`) đảm bảo duy nhất biển số khi `status = 'ACTIVE'`; schema `VehicleCreate`/`VehicleUpdate` chuẩn hóa `plate_number` qua `_normalize_plate_number`.

#### UtilityReading

##### Thuộc tính
- `id`, `household_id`, `fee_type_id`, `billing_period_id` (`NOT NULL` trên `01_schema.sql`, `nullable=True` trên ORM), `previous_index`, `current_index`, `consumption` (`Computed("current_index - previous_index")`), `unit_price`, `amount`, `recorded_by`, ràng buộc `uq_utility_readings_household_fee_period` (ORM) / `UNIQUE (household_id, fee_type_id, billing_period_id)` (`01_schema.sql`).

##### Phương thức
- `household_code`, `fee_name` và `apartment_code` (tra cứu qua `household.occupancies` đang mở `end_date is None`).

#### VehiclesRouter

##### Thuộc tính
- `router`: `APIRouter(tags=["Vehicles"])` gắn tại `/api/v1/vehicles`.

##### Phương thức
- `_canonical_plate` & `_sql_canonical_plate`: chuẩn hóa biển số bỏ `' '`, `'-'`, `'.'` và viết hoa để đối chiếu trùng và tìm kiếm.
- `list_vehicles` (`ADMIN`, `ACCOUNTANT`) lọc `household_id`, `status`, `vehicle_type`, `plate_number`.
- `create_vehicle`, `update_vehicle`, `unregister_vehicle` (`ADMIN`): kiểm tra hộ `ACTIVE`, chặn trùng biển số `409 DUPLICATE_PLATE`, chặn hủy lặp `409 ALREADY_INACTIVE` hoặc `unregistered_date < registered_date`, ghi `AuditLog`.

#### UtilityReadingsEndpoints

##### Thuộc tính
- Nằm trong `routers/billing.py` (`/api/v1/utility-readings*`, quyền `ADMIN`, `ACCOUNTANT`).

##### Phương thức
- `list_utility_readings(...)`: lọc theo `billing_period_id`, `fee_type_id`, `household_id`, sắp `id DESC`.
- `create_utility_reading(...)`: kiểm tra `Household`, `BillingPeriod` (`!= CLOSED`), `FeeType.calc_method in ("METERED", "PER_INDEX")`, chống trùng kỳ (`DUPLICATE_READING`), lấy `FeeRate` nếu thiếu `unit_price`, tính `amount = round(consumption * unit_price)`, commit để DB tính `consumption` rồi ghi `AuditLog (CREATE_UTILITY_READING)`.
- `update_utility_reading(...)`: chặn thêm trường hợp hóa đơn của hộ trong kỳ đã phát sinh thanh toán (`409 PERIOD_HAS_PAYMENTS`), kiểm tra `new_curr >= new_prev`, tính lại `amount` và ghi `AuditLog (UPDATE_UTILITY_READING)`.

### Sơ đồ trình tự

```mermaid
sequenceDiagram
    participant C as Admin
    participant V as VehiclesRouter
    participant DB as PostgreSQL

    C->>V: POST /api/v1/vehicles (household_id, plate_number, vehicle_type)
    V->>DB: SELECT Household (ACTIVE)
    V->>V: canon_plate = _canonical_plate(plate_number)
    V->>DB: SELECT Vehicle WHERE status=ACTIVE AND _sql_canonical_plate == canon_plate
    alt Trùng biển số ACTIVE
        V-->>C: 409 DUPLICATE_PLATE
    else Hợp lệ
        V->>DB: INSERT Vehicle + AuditLog (CREATE_VEHICLE, sanitize_ip)
        V->>DB: COMMIT
        V-->>C: 201 Created
    end
```

### Thiết kế cơ sở dữ liệu

#### Sơ đồ thực thể

```mermaid
erDiagram
    households ||--o{ vehicles : "so huu"
    households ||--o{ utility_readings : "ghi chi so"
    fee_types ||--o{ utility_readings : "ap dung"
    billing_periods ||--o{ utility_readings : "thuoc ky"
    vehicles {
        bigint id PK
        bigint household_id FK
        varchar plate_number
        varchar vehicle_type
        varchar status
        date registered_date
        date unregistered_date
    }
    utility_readings {
        bigint id PK
        bigint household_id FK
        bigint fee_type_id FK
        bigint billing_period_id FK
        numeric previous_index
        numeric current_index
        numeric consumption
        numeric unit_price
        numeric amount
    }
```

#### Danh sách bảng
- **`vehicles`**: Chỉ mục partial `ux_vehicles_plate_active` (`01_schema.sql`) / `uq_vehicles_active_plate` (ORM); xe đã hủy chuyển `status = 'INACTIVE'`.
- **`utility_readings`**: Cột sinh tự động `consumption GENERATED ALWAYS AS (current_index - previous_index) STORED`; khóa duy nhất `(household_id, fee_type_id, billing_period_id)`.

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
- Chưa có thiết kế Backend cho quản lý xe và chỉ số tiện ích.

#### Nội dung mới
- Thiết kế mô hình `Vehicle`, schema `vehicles` và `VehiclesRouter` (`routers/vehicles.py`) cho nghiệp vụ đăng ký, cập nhật và hủy đăng ký phương tiện.
- Thiết kế phần tổng hợp tính phí gửi xe và mô hình/endpoint `UtilityReading` (`UtilityReadingsEndpoints` trong `routers/billing.py`) phục vụ ghi nhận và chỉnh sửa chỉ số công tơ điện nước.

### v1.1

#### Nội dung cũ
- Qua kiểm thử tích hợp phát hiện lỗi chuẩn hóa biển số mới bỏ khoảng trắng dẫn tới trùng biến thể biển số khác dấu `'-'`/`. '` (`BUG_BE_US_36_PLATE_NORM_02`), sai thuộc tính `UtilityReading.apartment_code` trỏ tới `self.apartment`, thiếu kiểm tra `METERED`/`PER_INDEX` khi tạo reading và chưa chặn sửa chỉ số khi hóa đơn đã có thanh toán (`BUG_BE_US_38_UTILITY_GUARD_03`), kèm thiếu `sanitize_ip_address`.

#### Nội dung mới
- Bổ sung `_canonical_plate` và `_sql_canonical_plate` chuẩn hóa bỏ `' '`, `'-'`, `'.'`, đồng thời chuẩn hóa `sanitize_ip_address` khi ghi `AuditLog`.
- Sửa thuộc tính `UtilityReading.apartment_code` truy xuất qua `household.occupancies`, cập nhật `billing_period_id` nullable trên ORM, bổ sung kiểm tra `METERED`/`PER_INDEX` khi tạo và chặn `409 PERIOD_HAS_PAYMENTS` khi cập nhật chỉ số.

### v1.2

#### Nội dung cũ
- Hợp đồng OpenAPI `GET /vehicles` chưa khai báo bộ lọc `plate_number` và `vehicle_type`.

#### Nội dung mới
- Bổ sung các tham số lọc `plate_number` và `vehicle_type` vào `docs/openapi.yaml` khớp với thiết kế `VehiclesRouter`.
- Rà soát hoàn thiện tài liệu thiết kế Backend cuối Sprint, đồng bộ với đặc tả `VEHICLES_UTILITIES.md` (`v1.3`), lược đồ CSDL (`vehicles`, `utility_readings`) và kiểm thử tích hợp.
