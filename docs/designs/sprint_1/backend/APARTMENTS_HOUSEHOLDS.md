# Thiết kế Backend cụm Căn hộ Hộ gia đình

## Phiên bản hiện tại
v1.3

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [APARTMENTS_HOUSEHOLDS.md](../../../specs/sprint_1/APARTMENTS_HOUSEHOLDS.md) (`v1.4`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml) và [API_CONTRACT.md](../../../API_CONTRACT.md)
- Lược đồ cơ sở dữ liệu chuẩn: [01_schema.sql](../../../../database/01_schema.sql)

### Kiến trúc gói
Cụm Căn hộ Hộ gia đình được tổ chức trong `models/property.py`, `schemas/{apartment.py, household.py}` và `routers/{apartments.py, households.py}`:

```text
backend/app/
├── models/
│   ├── property.py             # Apartment, Household, ApartmentOccupancy, Resident
│   ├── billing.py              # Invoice (được households.py kiểm tra công nợ chưa tất toán)
│   └── vehicle.py              # Vehicle (được households.py cập nhật INACTIVE khi deactivate hộ)
├── schemas/
│   ├── apartment.py            # ApartmentBase, ApartmentCreate, ApartmentUpdate, Apartment, ApartmentPage
│   └── household.py            # ResidentAccount, ResidentCreate, HouseholdCreate, HouseholdUpdate,
│                               # HouseholdDeactivate, HouseholdChangeHead, HouseholdTransferRequest,
│                               # Household, HouseholdCreated, HouseholdPage
└── routers/
    ├── apartments.py           # GET/POST /api/v1/apartments, GET/PATCH /{id:int}
    └── households.py           # GET/POST /api/v1/households, GET/PATCH /{id:int},
                                # /deactivate, /transfer, PUT /head
```

### Sơ đồ lớp thiết kế

```mermaid
classDiagram
    class Apartment {
        +int id
        +str code
        +int floor
        +float area_m2
        +str status
        +str note
        +List~ApartmentOccupancy~ occupancies
    }
    class Household {
        +int id
        +str household_code
        +str status
        +str contact_phone
        +str contact_email
        +str note
        +List~ApartmentOccupancy~ occupancies
        +List~Resident~ residents
    }
    class ApartmentOccupancy {
        +int id
        +int apartment_id
        +int household_id
        +date start_date
        +date end_date
        +str end_reason
        +datetime created_at
    }
    class Resident {
        +int id
        +int household_id
        +str full_name
        +date date_of_birth
        +str gender
        +str cccd
        +str phone
        +str email
        +str relationship_to_head
        +bool is_head
        +str residence_status
        +bool is_deleted
    }
    class ApartmentsRouter {
        +list_apartments(page, page_size, floor, status, db) ApartmentPage
        +create_apartment(req, db) Apartment
        +get_apartment(id, db) Apartment
        +update_apartment(id, req, db) Apartment
    }
    class HouseholdsRouter {
        +build_household_schema(db, household) Household
        +check_household_has_debt(db, household_id) bool
        +list_households(page, page_size, q, status, db) HouseholdPage
        +create_household(req, db, _current_user) HouseholdCreated
        +get_household(id, db) Household
        +update_household(id, req, db, _current_user) Household
        +deactivate_household(id, req, request, db, current_user) Household
        +transfer_household(id, req, request, db, current_user) Household
        +change_household_head(id, req, request, db, current_user) Household
    }
    Apartment "1" --o "*" ApartmentOccupancy : apartment_id
    Household "1" --o "*" ApartmentOccupancy : household_id
    Household "1" --o "*" Resident : household_id
    ApartmentsRouter --> Apartment
    HouseholdsRouter --> Household
    HouseholdsRouter --> ApartmentOccupancy
    HouseholdsRouter --> Resident
```

#### Apartment

##### Thuộc tính
- `id`, `code` (`String(50)`, unique, index), `floor` (`SmallInteger >= 0`), `area_m2` (`Numeric(8,2) > 0`), `status` (`ACTIVE` hoặc `INACTIVE`), `note`, `created_at`, `updated_at`.

##### Phương thức
- Quan hệ `occupancies` (`cascade="all, delete-orphan"`) ánh xạ lịch sử các hộ từng cư trú trong căn hộ.

#### Household

##### Thuộc tính
- `id`, `household_code` (`String(50)`, unique, index), `status` (`ACTIVE` hoặc `INACTIVE`), `contact_phone`, `contact_email`, `note`, `created_at`, `updated_at`.

##### Phương thức
- Quan hệ `occupancies` tới `ApartmentOccupancy` và `residents` tới `Resident`.

#### ApartmentOccupancy

##### Thuộc tính
- `id`, `apartment_id` (FK `apartments.id`), `household_id` (FK `households.id`), `start_date` (`Date`), `end_date` (`Date`, nullable — `NULL` nghĩa là đang ở hiện tại), `end_reason`, `created_at`.

##### Phương thức
- Quan hệ `apartment` và `household` giúp tổng hợp `Household` trả về cả thông tin căn hộ hiện tại (`apartment_id`, `apartment_code`, `floor`, `area_m2`).

#### ApartmentsRouter

##### Thuộc tính
- Router gắn tiền tố `/api/v1/apartments` (`GET` cho `ADMIN`, `ACCOUNTANT`; `POST`/`PATCH` cho `ADMIN`).

##### Phương thức
- `list_apartments`: lọc `floor` (`>= 0`), `status` (`ACTIVE`/`INACTIVE`), phân trang `ApartmentPage`.
- `create_apartment`: kiểm tra trùng `code` và bắt `IntegrityError` $\rightarrow$ `409 DUPLICATE_APARTMENT_CODE`.
- `get_apartment`, `update_apartment`: truy xuất và cập nhật theo `{id:int}`.

#### HouseholdsRouter

##### Thuộc tính
- Router gắn tiền tố `/api/v1/households` (`GET` cho `ADMIN`, `ACCOUNTANT`; các thao tác biến động cho `ADMIN`).

##### Phương thức
- `build_household_schema(db, household)`: tổng hợp thông tin căn hộ đang ở (`end_date IS NULL`), chủ hộ hiện tại (`head_resident_id`, `head_name`, `head_phone`) và `member_count`.
- `check_household_has_debt(db, household_id)`: kiểm tra sự tồn tại của hóa đơn chưa tất toán (`status IN ('UNPAID', 'PARTIAL')` hoặc `total_due > paid_amount` theo bảng `invoices` của `01_schema.sql`).
- `create_household`: (`create_household(req, db, _current_user)`, không ghi `AuditLog`) tạo `Household`, kiểm tra `apartment` tồn tại và chưa có occupancy hiện tại (không kiểm tra `apartment.status == "ACTIVE"`), mở `ApartmentOccupancy`, tạo `Resident` chủ hộ (`relationship_to_head = "CHỦ HỘ"`), tra cứu hoặc tạo `Role` `"RESIDENT"` (không gán cứng `id=4`), sinh tài khoản cư dân, bắt `IntegrityError` trả `409 DUPLICATE_CCCD` / `409 APARTMENT_OCCUPIED` / `409 DUPLICATE_HOUSEHOLD_CODE`.
- `deactivate_household`: kiểm tra `check_household_has_debt`, đặt `status = "INACTIVE"`, đóng `end_date = max(today, start_date)`, khóa tài khoản `User` liên kết và ngừng hoạt động `Vehicle` thuộc hộ, ghi `AuditLog (DEACTIVATE_HOUSEHOLD)`.
- `transfer_household`: xác minh hộ nguồn có occupancy mở, không nợ phí (`409 DEBT_NOT_SETTLED`), hộ nhận hợp lệ/chưa có căn hộ và `effective_date >= start_date`; đóng occupancy cũ (`end_date = effective_date`) và mở occupancy mới (`start_date = effective_date`), ghi `AuditLog (TRANSFER_APARTMENT)` và trả về `Household` của **hộ nhận chuyển nhượng (`new_household`)**.
- `change_household_head`: kiểm tra không nợ phí (`409 DEBT_NOT_SETTLED`), hạ cờ chủ hộ cũ (chuyển `"CHỦ HỘ"` sang `"THÀNH VIÊN"`), đặt `is_head = True` và `relationship_to_head = "CHỦ HỘ"` cho `new_head_resident_id`, đồng bộ thông tin sang tài khoản `User` gắn hộ và ghi `AuditLog (CHANGE_HEAD)`.

### Sơ đồ trình tự

```mermaid
sequenceDiagram
    participant C as Admin Client
    participant H as HouseholdsRouter
    participant DB as PostgreSQL

    C->>H: POST /api/v1/households/{id}/transfer (new_household_id, effective_date)
    H->>DB: Kiem tra occupancy hien tai (end_date IS NULL)
    H->>H: check_household_has_debt(db, id)
    H->>DB: SELECT Invoice WHERE status IN (UNPAID, PARTIAL) hoac total_due > paid_amount
    alt Con cong no
        H-->>C: 409 DEBT_NOT_SETTLED
    else Khong no va ho dich hop le
        H->>DB: UPDATE apartment_occupancies SET end_date = effective_date (ho cu)
        H->>DB: INSERT apartment_occupancies (ho moi, start_date = effective_date)
        H->>DB: INSERT audit_logs (action=TRANSFER_APARTMENT)
        H->>DB: COMMIT (kiem soat GIST daterange '[)')
        H-->>C: 200 OK Household (new_household)
    end
```

### Thiết kế cơ sở dữ liệu

#### Sơ đồ thực thể

```mermaid
erDiagram
    apartments ||--o{ apartment_occupancies : "lich su o"
    households ||--o{ apartment_occupancies : "cu tru tai"
    households ||--o{ residents : "thanh vien"
    apartments {
        bigint id PK
        varchar code UK
        smallint floor
        numeric area_m2
        varchar status
        text note
    }
    households {
        bigint id PK
        varchar household_code UK
        varchar status
        varchar contact_phone
        varchar contact_email
        text note
    }
    apartment_occupancies {
        bigint id PK
        bigint apartment_id FK
        bigint household_id FK
        date start_date
        date end_date
        text end_reason
    }
    residents {
        bigint id PK
        bigint household_id FK
        varchar full_name
        date date_of_birth
        varchar gender
        varchar cccd
        boolean is_head
        varchar residence_status
        boolean is_deleted
    }
```

#### Danh sách bảng
- **`apartments`**: thực thể căn hộ vật lý (`code` unique, `floor >= 0`, `area_m2 > 0`, `status` trong `'ACTIVE'`, `'INACTIVE'`).
- **`households`**: thực thể hộ gia đình độc lập (`household_code` unique, `status` trong `'ACTIVE'`, `'INACTIVE'`).
- **`apartment_occupancies`**: lưu lịch sử gán hộ với căn hộ; sử dụng ràng buộc `EXCLUDE USING gist (apartment_id WITH =, daterange(start_date, end_date, '[)') WITH &&)` và unique partial index `ux_occupancy_household_current` (`household_id WHERE end_date IS NULL`) để cho phép chuyển nhượng cùng ngày mà không chồng lấn.
- **`residents`**: lưu chủ hộ và nhân khẩu cư trú (`is_head`, `residence_status`, `is_deleted` cho xóa mềm).

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
- Chưa có thiết kế chi tiết cho phân hệ Căn hộ, Hộ gia đình và Lịch sử cư trú (`US-01`, `US-02`, `US-03`).

#### Nội dung mới
- Thiết kế các lớp ORM `Apartment`, `Household`, `ApartmentOccupancy`, `Resident` (`models/property.py`), các Pydantic schema (`schemas/apartment.py`, `schemas/household.py`) và cặp router `apartments.py`, `households.py` đáp ứng `US-01`, `US-02`, `US-03`.
- Thiết lập luồng giao dịch ACID cho tạo hộ gia đình kèm chủ hộ và tài khoản `RESIDENT`, đổi chủ hộ (`PUT /head`), ngừng quản lý hộ (`POST /deactivate`) với kiểm tra công nợ (`check_household_has_debt`), và chuyển nhượng căn hộ (`POST /transfer`) có ghi nhận `AuditLog`.

### v1.1

#### Nội dung cũ
- Ràng buộc exclusion constraint trong `database/01_schema.sql` sử dụng khoảng đóng `'[]'` (`daterange(start_date, end_date, '[]')`) chặn việc chuyển nhượng căn hộ trong cùng một ngày (`effective_date == start_date`).

#### Nội dung mới
- Xử lý `BUG_DB_US_03_SAME_DAY_TRANSFER_05`: cập nhật `database/01_schema.sql` sang khoảng nửa mở `daterange(start_date, end_date, '[)')` để cho phép chuyển nhượng căn hộ trong cùng ngày (`effective_date == start_date`), đồng bộ với kiểm tra `effective_date < old_occupancy.start_date` trong `transfer_household` (`routers/households.py`).

### v1.2

#### Nội dung cũ
- Hàm `check_household_has_debt` kiểm tra sai trạng thái `'PARTIALLY_PAID'`, `'OVERDUE'` thay vì `'PARTIAL'` theo `database/01_schema.sql`.
- Thao tác tạo hộ mới gán cứng `Role(id=4)` gây lỗi `GENERATED ALWAYS AS IDENTITY` trên PostgreSQL; `apartments.py` và `households.py` thiếu bắt `IntegrityError` khi ghi đồng thời và thiếu `sanitize_ip_address`.

#### Nội dung mới
- Xử lý `BUG_BE_US_01_APARTMENT_DEBT_CHECK_04`: chuẩn hóa `check_household_has_debt` kiểm tra hóa đơn có `status IN ('UNPAID', 'PARTIAL')` hoặc `total_due > paid_amount` theo đúng bảng `invoices` trong `01_schema.sql`.
- Bỏ gán cứng `Role(id=4)` bằng truy vấn hoặc khởi tạo `Role(code="RESIDENT")`, bổ sung bắt `IntegrityError` trả `409` trong `apartments.py` và `households.py`, và chuẩn hóa địa chỉ IP qua `sanitize_ip_address` trước khi ghi `AuditLog`.

### v1.3

#### Nội dung cũ
- Tài liệu thiết kế cần đồng bộ chính xác chữ ký các hàm trong `routers/households.py`, giá trị `relationship_to_head` và kết quả trả về `new_household` của `transfer_household` với đặc tả nguồn `APARTMENTS_HOUSEHOLDS.md` (`v1.4`).

#### Nội dung mới
- Rà soát thiết kế chuẩn xác trước nghiệm thu Sprint 1: đồng bộ toàn bộ lớp ORM, phương thức router `apartments.py`, `households.py` (gồm chữ ký hàm, `relationship_to_head`, phản hồi `new_household` của `transfer_household`) và thiết kế CSDL khớp với đặc tả `APARTMENTS_HOUSEHOLDS.md` (`v1.4`), `docs/openapi.yaml`, lược đồ CSDL và kết quả kiểm thử liên thông.
