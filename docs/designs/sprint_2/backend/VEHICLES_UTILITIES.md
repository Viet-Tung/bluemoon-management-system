# Thiết kế Backend cụm Phương tiện Chỉ số Tiện ích

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [VEHICLES_UTILITIES.md](../../../specs/sprint_2/VEHICLES_UTILITIES.md) (`v2.0`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)
- Lược đồ cơ sở dữ liệu chuẩn: [01_schema.sql](../../../../database/01_schema.sql)

### Kiến trúc gói
Cụm Phương tiện và Tiện ích Thu hộ đặt tại `models/vehicle.py`, `models/fee.py`, `schemas/{vehicle.py, utility.py}`, `routers/vehicles.py`, và phân hệ thu hộ tách biệt trong `routers/utilities.py` (tách khỏi động cơ kỳ thu `billing.py`):

```text
backend/app/
├── models/
│   ├── vehicle.py               # Vehicle (plate_number nullable cho BICYCLE, ux_vehicles_plate_active)
│   ├── billing.py               # UtilityReading (billing_month, provider_id, tier_breakdown, Computed consumption)
│   └── fee.py                   # FeeType, FeeRate (tier_rates), ServiceProvider, UtilitySubscription, UtilityBill
├── schemas/
│   ├── vehicle.py               # VehicleCreate, VehicleUpdate, VehicleUnregister, Vehicle, VehiclePage
│   └── utility.py               # UtilityReading*, UtilitySubscription*, UtilityBillGenerate, UtilityBill*
└── routers/
    ├── vehicles.py              # GET (BQT, ACCOUNTANT); POST/PATCH/unregister (chỉ BQT)
    └── utilities.py             # /utility-readings*, /utility-subscriptions*, /utility-bills* (tách billing_periods)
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
        +int provider_id
        +int fee_type_id
        +date billing_month
        +Decimal previous_index
        +Decimal current_index
        +Decimal consumption
        +int unit_price
        +List tier_breakdown
        +int amount
        +int recorded_by
    }
    class UtilitySubscription {
        +int id
        +int household_id
        +int provider_id
        +int fee_type_id
        +str package_name
        +int monthly_fee
        +date effective_from
        +str status
        +int created_by
        +datetime updated_at
    }
    class UtilityBill {
        +int id
        +int household_id
        +int provider_id
        +int fee_type_id
        +str service_type
        +date billing_month
        +int reading_id
        +int subscription_id
        +str package_name
        +Decimal consumption
        +List tier_breakdown
        +datetime updated_at
        +int amount
        +int paid_amount
        +str status
        +date due_date
    }
    class VehiclesRouter {
        +list_vehicles(...) VehiclePage
        +create_vehicle(...) Vehicle
        +update_vehicle(...) Vehicle
        +unregister_vehicle(...) Vehicle
    }
    class UtilitiesRouter {
        +list_utility_readings(...) UtilityReadingPage
        +create_utility_reading(...) UtilityReading
        +update_utility_reading(...) UtilityReading
        +list_subscriptions(...) UtilitySubscriptionPage
        +create_subscription(...) UtilitySubscription
        +deactivate_subscription(...) UtilitySubscription
        +generate_utility_bills(...) UtilityBillGenerateResult
        +list_utility_bills(...) UtilityBillPage
        +get_utility_bill(...) UtilityBill
    }
    VehiclesRouter --> Vehicle : "manages"
    UtilitiesRouter --> UtilityReading : "calculates flat/tiered"
    UtilitiesRouter --> UtilitySubscription : "manages fixed plans"
    UtilitiesRouter --> UtilityBill : "generates separately"
```

#### Vehicle

##### Thuộc tính
- `id`, `household_id` (`FK -> households.id`), `plate_number` (nullable khi `vehicle_type == 'BICYCLE'`), `vehicle_type` (`MOTORBIKE`, `CAR`, `BICYCLE`), `brand` (nullable), `color` (nullable), `status` (`ACTIVE` | `INACTIVE`), `registered_date`, `unregistered_date`.

##### Phương thức
- Partial unique index `ux_vehicles_plate_active` (`upper(replace(plate_number, ' ', '')) WHERE status = 'ACTIVE' AND plate_number IS NOT NULL`) và ràng buộc `CHECK (vehicle_type = 'BICYCLE' OR NULLIF(btrim(plate_number), '') IS NOT NULL)`.

#### UtilityReading, UtilitySubscription & UtilityBill

##### Thuộc tính
- `UtilityReading`: gắn `billing_month` (`YYYY-MM-01`, không gắn `billing_period_id`), `provider_id`, `consumption GENERATED ALWAYS AS (current_index - previous_index) STORED`, hỗ trợ chọn 1 trong 2 `unit_price` (đồng giá) hoặc `tier_breakdown` (`JSONB` chi tiết từng bậc thang), khóa duy nhất `(household_id, fee_type_id, billing_month)`.
- `UtilitySubscription`: gói cước cố định (`package_name`, `monthly_fee`, `effective_from`, `status = ACTIVE/INACTIVE`), duy nhất `(household_id, provider_id, fee_type_id, effective_from)`.
- `UtilityBill`: hóa đơn thu hộ riêng biệt với `amount`, `paid_amount`, `outstanding = amount - paid_amount`, `status` (`UNPAID`/`PARTIAL`/`PAID`), ràng buộc liên kết tối đa 1 nguồn (`num_nonnulls(reading_id, subscription_id) <= 1`).

##### Phương thức
- Tính thành tiền bậc thang `tier_breakdown` từ `FeeRate.tier_rates` hoặc đồng giá `FeeRate.unit_price` hiệu lực tại `billing_month`, làm tròn `ROUND_HALF_UP` sang `int` VNĐ.

#### VehiclesRouter

##### Thuộc tính
- `router`: `APIRouter(tags=["Vehicles"])` gắn tại `/api/v1/vehicles`: `GET` cho `BQT`, `ACCOUNTANT`; `POST`/`PATCH`/`POST /unregister` chỉ cho `BQT` (`ADMIN` bị chặn `403`).

##### Phương thức
- `list_vehicles` lọc `household_id`, `status`, `vehicle_type`, `plate_number` (chuẩn hóa bỏ `' '`, `'-'`, `'.'`).
- `create_vehicle`, `update_vehicle`, `unregister_vehicle`: kiểm tra hộ `ACTIVE`, cho phép `BICYCLE` bỏ trống `plate_number`, bắt buộc & chống trùng biển số chuẩn hóa với `MOTORBIKE`/`CAR` (`409 DUPLICATE_PLATE`), chặn hủy lặp (`409 ALREADY_INACTIVE`) hoặc `unregistered_date < registered_date` (`400`), ghi `AuditLog`.

#### UtilitiesRouter

##### Thuộc tính
- Router thu hộ tách biệt kỳ thu tại `/api/v1`: `GET /utility-readings`, `/utility-subscriptions` (`BQT`, `ACCOUNTANT`), `GET /utility-bills*` (`BQT`, `ACCOUNTANT`, `TREASURER`), các thao tác `POST`/`PATCH`/`deactivate`/`generate` chỉ cho `ACCOUNTANT`.

##### Phương thức
- `list_utility_readings` / `create_utility_reading` / `update_utility_reading`: kiểm tra `Household`, `FeeType` (`calc_method == 'METERED'`, sai trả `409 INVALID_FEE_TYPE_METHOD`), kiểm tra biểu giá đồng giá/bậc thang hiệu lực tại `billing_month` (`409 TARIFF_NOT_CONFIGURED`), chống trùng `(household_id, fee_type_id, billing_month)` (`409 DUPLICATE_READING`); khi sửa kiểm tra thêm hóa đơn thu hộ liên quan chưa phát sinh nộp tiền (`paid_amount == 0`, nếu đã nộp trả `409 UTILITY_BILL_ALREADY_PAID`), tính lại `amount`/`tier_breakdown` và ghi `AuditLog`.
- `list_subscriptions` / `create_subscription` / `deactivate_subscription`: kiểm tra hộ `ACTIVE` (`409 HOUSEHOLD_INACTIVE`), chống trùng gói (`409 SUBSCRIPTION_ALREADY_EXISTS`), ngừng gói (`POST /deactivate`, chặn `409 ALREADY_INACTIVE`) và ghi `AuditLog`.
- `generate_utility_bills`: khóa & quét `UtilityReading` và `UtilitySubscription` đang `ACTIVE` trong `billing_month` (lọc theo `provider_id` nếu truyền), kiểm tra biểu giá (`409 TARIFF_NOT_CONFIGURED`), chống sinh trùng (`409 DUPLICATE_UTILITY_BILL`), ghi các bản ghi `UtilityBill` độc lập và `AuditLog`.

### Sơ đồ trình tự

```mermaid
sequenceDiagram
    participant A as ACCOUNTANT Client
    participant U as UtilitiesRouter
    participant DB as PostgreSQL

    A->>U: POST /api/v1/utility-readings (billing_month, household_id, fee_type_id, previous, current)
    U->>DB: Kiem tra FeeType.calc_method == METERED va trung chi so thang
    U->>DB: SELECT FeeRate (unit_price / tier_rates) hieu luc tai billing_month
    alt Chua co bieu gia hoac sai phuong thuc
        U-->>A: 409 TARIFF_NOT_CONFIGURED / INVALID_FEE_TYPE_METHOD
    else Hop le
        U->>U: Tinh consumption va amount / tier_breakdown
        U->>DB: INSERT UtilityReading + AuditLog & COMMIT
        U-->>A: 201 Created UtilityReading
    end

    A->>U: POST /api/v1/utility-bills/generate (billing_month, due_date)
    U->>DB: Tong hop UtilityReading + UtilitySubscription ACTIVE -> INSERT UtilityBill + AuditLog
    U-->>A: 200 OK
```

### Thiết kế cơ sở dữ liệu

#### Sơ đồ thực thể

```mermaid
erDiagram
    households ||--o{ vehicles : "so huu"
    households ||--o{ utility_readings : "ghi chi so"
    fee_types ||--o{ utility_readings : "ap dung"
    service_providers ||--o{ utility_readings : "ncc"
    households ||--o{ utility_subscriptions : "dang ky goi"
    service_providers ||--o{ utility_subscriptions : "cung cap"
    utility_readings ||--o| utility_bills : "sinh hoa don"
    utility_subscriptions ||--o{ utility_bills : "sinh hoa don"
    vehicles {
        bigint id PK
        bigint household_id FK
        text plate_number
        text vehicle_type
        text brand
        text color
        text status
        date registered_date
        date unregistered_date
    }
    utility_readings {
        bigint id PK
        bigint household_id FK
        bigint provider_id FK
        bigint fee_type_id FK
        date billing_month
        numeric previous_index
        numeric current_index
        numeric consumption
        numeric unit_price
        jsonb tier_breakdown
        numeric amount
    }
    utility_subscriptions {
        bigint id PK
        bigint household_id FK
        bigint provider_id FK
        bigint fee_type_id FK
        text package_name
        numeric monthly_fee
        date effective_from
        text status
        bigint created_by FK
        timestamptz updated_at
    }
    utility_bills {
        bigint id PK
        bigint household_id FK
        bigint provider_id FK
        bigint fee_type_id FK
        text service_type
        date billing_month
        bigint reading_id FK
        bigint subscription_id FK
        text package_name
        numeric consumption
        jsonb tier_breakdown
        timestamptz updated_at
        numeric amount
        numeric paid_amount
        text status
        date due_date
    }
```

#### Danh sách bảng
- **`vehicles`**: Chỉ mục partial `ux_vehicles_plate_active`, cho phép `plate_number` null với `BICYCLE`.
- **`utility_readings`**: Gắn `billing_month`, cột sinh `consumption`, hỗ trợ `unit_price` hoặc `tier_breakdown`, khóa duy nhất `(household_id, fee_type_id, billing_month)`.
- **`utility_subscriptions` & `utility_bills`**: Lưu gói cước Internet cố định và hóa đơn thu hộ độc lập với kỳ thu bắt buộc (`invoices`). Truyền `created_by` khi tạo gói nếu có tài khoản thao tác. PostgreSQL tự cập nhật `updated_at` trên cả hai bảng. Khi lập hóa đơn, trigger chụp `package_name` từ gói hoặc `consumption` và `tier_breakdown` từ chỉ số. Khi trả `UtilityBill`, đọc ba trường này trực tiếp từ hóa đơn để giữ thông tin tại thời điểm lập.

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Thay đổi #1 | Chưa có thiết kế Backend cho quản lý xe và chỉ số tiện ích. | Thiết kế mô hình `Vehicle`, schema `vehicles` và `VehiclesRouter` (`routers/vehicles.py`) cho nghiệp vụ đăng ký, cập nhật và hủy đăng ký phương tiện. | Khởi tạo phiên bản |
| Bề mặt API | — | Thiết kế phần tổng hợp tính phí gửi xe và mô hình/endpoint `UtilityReading` (`UtilityReadingsEndpoints` trong `routers/billing.py`) phục vụ ghi nhận và chỉnh sửa chỉ số công tơ điện nước. | Khởi tạo phiên bản |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phạm vi kiểm thử | Qua kiểm thử tích hợp phát hiện lỗi chuẩn hóa biển số mới bỏ khoảng trắng dẫn tới trùng biến thể biển số khác dấu `'-'`/`. '` (`BUG_BE_US_36_PLATE_NORM_02`), sai thuộc tính `UtilityReading.apartment_code` trỏ tới `self.apartment`, thiếu kiểm tra `METERED`/`PER_INDEX` khi tạo reading và chưa chặn sửa chỉ số khi hóa đơn đã có thanh toán (`BUG_BE_US_38_UTILITY_GUARD_03`), kèm thiếu `sanitize_ip_address`. | Bổ sung `_canonical_plate` và `_sql_canonical_plate` chuẩn hóa bỏ `' '`, `'-'`, `'.'`, đồng thời chuẩn hóa `sanitize_ip_address` khi ghi `AuditLog`. | `BUG_BE_US_36_PLATE_NORM_02`, `BUG_BE_US_38_UTILITY_GUARD_03` |
| Xuất báo cáo | — | Sửa thuộc tính `UtilityReading.apartment_code` truy xuất qua `household.occupancies`, cập nhật `billing_period_id` nullable trên ORM, bổ sung kiểm tra `METERED`/`PER_INDEX` khi tạo và chặn `409 PERIOD_HAS_PAYMENTS` khi cập nhật chỉ số. | Đồng bộ theo phiên bản |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Hợp đồng OpenAPI | Hợp đồng OpenAPI `GET /vehicles` chưa khai báo bộ lọc `plate_number` và `vehicle_type`. | Bổ sung các tham số lọc `plate_number` và `vehicle_type` vào `docs/openapi.yaml` khớp với thiết kế `VehiclesRouter`. | Đồng bộ theo phiên bản |
| Phạm vi kiểm thử | — | Rà soát cập nhật tài liệu thiết kế Backend cuối Sprint, đồng bộ với đặc tả `VEHICLES_UTILITIES.md` (`v1.3`), lược đồ CSDL (`vehicles`, `utility_readings`) và kiểm thử tích hợp. | Đồng bộ theo phiên bản |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phân quyền (RBAC) | Thiết kế Backend `v1.2` gán quyền phương tiện/chỉ số cho `ADMIN`, bắt buộc biển số cho mọi loại xe, gắn `utility_readings` với `billing_period_id` trong `routers/billing.py`, chặn sửa chỉ số bằng `PERIOD_CLOSED`/`PERIOD_HAS_PAYMENTS`, thiếu `tier_breakdown`, thiếu toàn bộ `utility_subscriptions` và `utility_bills`, còn tham chiếu `docs/API_CONTRACT.md` và hàm helper nội bộ. | Đồng bộ chuẩn 4 SSOT & *Phương án A* (`CR-DB-01`, `CR-BE-01`): phân quyền **`BQT`** quản lý xe (`ACCOUNTANT` chỉ xem) và **`ACCOUNTANT`** quản lý tiện ích (`BQT` chỉ xem, `TREASURER` xem `utility_bills`), cho phép `BICYCLE` không biển số, tách cụm thu hộ ra `routers/utilities.py` theo `billing_month` hỗ trợ bậc thang `tier_breakdown`, bổ sung `UtilitySubscription` và `UtilityBill` (`409 UTILITY_BILL_ALREADY_PAID`, `TARIFF_NOT_CONFIGURED`, `INVALID_FEE_TYPE_METHOD`, `SUBSCRIPTION_ALREADY_EXISTS`, `DUPLICATE_UTILITY_BILL`), và gỡ `API_CONTRACT.md`. | `CR-DB-01`, `CR-BE-01` |
