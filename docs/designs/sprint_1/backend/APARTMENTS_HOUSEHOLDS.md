# Thiết kế Backend cụm Căn hộ & Hộ

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [APARTMENTS_HOUSEHOLDS.md](../../../specs/sprint_1/APARTMENTS_HOUSEHOLDS.md) (`v2.0`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)
- Lược đồ cơ sở dữ liệu chuẩn: [01_schema.sql](../../../../database/01_schema.sql)

### Kiến trúc gói
Cụm Căn hộ & Hộ đặt tại `models/property.py`, `schemas/{apartment.py, household.py}` và `routers/{apartments.py, households.py}`, phối hợp với các mô hình liên đới khi đóng hộ (`User`, `AuditLog`, `Vehicle`, `UtilitySubscription`, `FeeExemption`, `ProfileChangeRequest`, `Invoice`, `HouseholdCreditLedger`):

```text
backend/app/
├── models/
│   ├── property.py             # Apartment (có address), Household, ApartmentOccupancy, Resident
│   ├── user.py                 # User (RESIDENT tự sinh & đóng khi đóng hộ), AuditLog
│   ├── billing.py              # Invoice, InvoiceItem (tính công nợ phí bắt buộc)
│   ├── fee.py                  # FeeExemption (REVOKED khi đóng hộ), UtilitySubscription (INACTIVE khi đóng hộ)
│   ├── payment.py              # HouseholdCreditLedger (tính Số dư có)
│   ├── portal.py               # ProfileChangeRequest (REJECTED khi đóng hộ)
│   └── vehicle.py              # Vehicle (ngừng hoạt động khi đóng hộ)
├── schemas/
│   ├── apartment.py            # ApartmentCreate, ApartmentUpdate, Apartment, ApartmentPage
│   └── household.py            # ResidentAccount, HouseholdCreate, HouseholdUpdate,
│                               # HouseholdDeactivate, HouseholdChangeHead, HeadMemberRelationUpdate,
│                               # HouseholdTransferRequest, HouseholdTransferNewHousehold,
│                               # Household, HouseholdCreated, HouseholdPage, HouseholdCredit, CreditEntry
└── routers/
    ├── apartments.py           # GET/POST /api/v1/apartments, GET/PATCH /api/v1/apartments/{id:int}
    └── households.py           # GET/POST /api/v1/households, GET/PATCH /{id:int},
                                # /deactivate, /transfer, PUT /head, GET /credit
```

### Sơ đồ lớp thiết kế

```mermaid
classDiagram
    class Apartment {
        +int id
        +str code
        +str address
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
    }
    class ApartmentsRouter {
        +list_apartments(page, page_size, floor, status, db, current_user) ApartmentPage
        +create_apartment(req, request, db, current_user) Apartment
        +get_apartment(id, db, current_user) Apartment
        +update_apartment(id, req, request, db, current_user) Apartment
    }
    class HouseholdsRouter {
        +list_households(page, page_size, q, status, db, current_user) HouseholdPage
        +create_household(req, request, db, current_user) HouseholdCreated
        +get_household(id, db, current_user) Household
        +update_household(id, req, request, db, current_user) Household
        +deactivate_household(id, req, request, db, current_user) Household
        +transfer_household(id, req, request, db, current_user) HouseholdCreated
        +change_household_head(id, req, request, db, current_user) Household
        +get_household_credit(id, db, current_user) HouseholdCredit
    }
    Apartment "1" --o "*" ApartmentOccupancy : apartment_id
    Household "1" --o "*" ApartmentOccupancy : household_id
    ApartmentsRouter --> Apartment
    HouseholdsRouter --> Household
    HouseholdsRouter --> ApartmentOccupancy
```

#### Apartment, Household & ApartmentOccupancy
##### Thuộc tính
- `Apartment`: `id`, `code` (unique), `address` (`Text`, `NOT NULL`), `floor` (`>= 0`), `area_m2` (`Numeric(8,2) > 0`), `status` (`ACTIVE`/`INACTIVE`), `note`.
- `Household`: `id`, `household_code` (unique), `status` (`ACTIVE`/`INACTIVE`), `contact_phone`, `contact_email`, `note`.
- `ApartmentOccupancy`: `id`, `apartment_id` (FK), `household_id` (FK), `start_date`, `end_date` (`NULL` nếu đang cư trú), `end_reason`.
##### Phương thức
- Ánh xạ quan hệ hai chiều phục vụ tra cứu căn hộ hiện tại (`end_date IS NULL`) và bảo toàn lịch sử cư trú qua ràng buộc loại trừ PostgreSQL `EXCLUDE USING gist (apartment_id WITH =, daterange(start_date, end_date, '[)') WITH &&)`.

#### ApartmentsRouter
##### Thuộc tính
- Prefix `/api/v1/apartments` (`GET` cho `BQT`, `ACCOUNTANT`; `POST`/`PATCH` cho `BQT`).
##### Phương thức
- `list_apartments`, `get_apartment`: lọc `floor`, `status`, phân trang `ApartmentPage`.
- `create_apartment`: kiểm tra trùng `code`, bắt `IntegrityError` $\rightarrow$ `409 DUPLICATE_APARTMENT_CODE`, ghi `AuditLog`.
- `update_apartment`: nếu đổi `status` sang `INACTIVE` khi căn hộ đang có occupancy mở (`end_date IS NULL`), chặn `409 APARTMENT_OCCUPIED`; ghi `AuditLog`.

#### HouseholdsRouter
##### Thuộc tính
- Prefix `/api/v1/households` (`GET` danh sách/chi tiết cho `BQT`, `ACCOUNTANT`; `POST`/`PATCH`/`PUT` cho `BQT`; `GET /{id}/credit` cho `BQT`, `ACCOUNTANT`, `TREASURER`).
##### Phương thức
- `get_household_mandatory_debt(db, household_id)` & `get_household_credit_balance(db, household_id)`: tính tổng công nợ phí bắt buộc chưa tất toán (`net_amount - credit_applied - paid_amount` của hóa đơn phí bắt buộc, không gộp thu hộ tiện ích) và Số dư có từ `household_credit_ledger`.
- `close_household_dependencies(db, household_id, end_date, reason, actor_id)`: helper dùng chung cho cả `deactivate_household` và `transfer_household` để đóng/khóa đồng bộ trong 1 transaction ACID:
  - `Resident` (`status IN ('THUONG_TRU', 'TAM_VANG')`) $\rightarrow$ `residence_status = 'DA_CHUYEN_DI'`, `is_head = False`, `status_effective_date = end_date`, `status_reason = reason` (giữ `is_deleted = False`).
  - `User` (`role.code = 'RESIDENT'`, `household_id = household_id`) $\rightarrow$ `is_active = False` kèm thu hồi phiên.
  - `Vehicle` (`status = 'ACTIVE'`) $\rightarrow$ `status = 'INACTIVE'`, `unregistered_date = end_date`.
  - `UtilitySubscription` (`status = 'ACTIVE'`) $\rightarrow$ `status = 'INACTIVE'`.
  - `TemporaryResidence` (`household_id = household_id`, `status = 'ACTIVE'`) và `TemporaryAbsence` (của các nhân khẩu thuộc hộ, `status = 'ACTIVE'`) $\rightarrow$ `status = 'ENDED'` (tránh cảnh báo giả trên view `v_expiring_stays` sau khi đóng hộ).
  - `FeeExemption` (`status IN ('PENDING', 'ACTIVE')`) $\rightarrow$ `status = 'REVOKED'` (theo ràng buộc `CHECK` trong `01_schema.sql`), gán `revoked_by = actor_id`, `revoked_at = now()`, `revoke_reason = reason`.
  - `ProfileChangeRequest` (`status = 'PENDING'`) $\rightarrow$ `status = 'REJECTED'`, gán `reject_reason = reason`, `reviewed_by = actor_id`, `reviewed_at = now()`.
- `list_households`, `get_household`: lọc theo `q` (mã hộ, tên chủ hộ, số điện thoại), `status` (`ACTIVE`/`INACTIVE`), trả về phân trang `HouseholdPage` hoặc chi tiết `Household` (`404 NOT_FOUND` nếu thiếu).
- `update_household`: cập nhật `contact_phone`, `contact_email`, `note` cho Hộ (`404 NOT_FOUND` nếu thiếu), ghi `AuditLog (UPDATE_HOUSEHOLD)`.
- `get_household_credit`: trả `HouseholdCredit` (`credit_balance` và lịch sử `CreditEntry[]`) cho `BQT`, `ACCOUNTANT`, `TREASURER` (`404 NOT_FOUND` nếu hộ không tồn tại).
- `create_household`: kiểm tra căn hộ tồn tại (`404 NOT_FOUND`), đang `ACTIVE` (`400 VALIDATION_ERROR` nếu căn hộ `INACTIVE`) và chưa có occupancy mở (`409 APARTMENT_OCCUPIED`), kiểm tra trùng `household_code` (`409 DUPLICATE_HOUSEHOLD_CODE`), kiểm tra `head` hợp lệ (`D-08`: có `cccd` hoặc `no_cccd_reason`, có `permanent_address`) và không trùng `cccd` (`409 DUPLICATE_CCCD` kèm `apartment_code` trong `details`), mặc định `occupancy_start_date = date.today()`, ép `is_head = True`, `relationship_to_head = "CHỦ HỘ"`, sinh tài khoản `RESIDENT` với mật khẩu tạm từ `core/security` (`must_change_password = True`), ghi `AuditLog (CREATE_HOUSEHOLD)` và trả `HouseholdCreated`.
- `change_household_head`: kiểm tra hộ `ACTIVE` (`409 HOUSEHOLD_INACTIVE`), hộ có $\ge 2$ nhân khẩu hoạt động (`residence_status IN ('THUONG_TRU', 'TAM_VANG')`, `not is_deleted` theo `ux_residents_one_head`) và ứng viên hợp lệ (`409 INVALID_HEAD_CANDIDATE`), kiểm tra `effective_date`, **không** kiểm tra công nợ và giữ nguyên công nợ & Số dư có (`D-06`); hạ `old_head.is_head = False` + `flush()` trước khi nâng `new_head.is_head = True` và đặt `new_head.relationship_to_head = "CHỦ HỘ"` (tuân thủ `ux_residents_one_head`), áp dụng `member_relationship_updates` nếu có, cập nhật tên/SĐT/email đại diện sang tài khoản `User` của hộ, ghi `AuditLog (CHANGE_HEAD)`.
- `deactivate_household`: khóa bản ghi hộ, chặn `409 ALREADY_INACTIVE` nếu đã `INACTIVE`; tính công nợ phí bắt buộc (`mandatory_debt`) và `credit_balance`, nếu `(mandatory_debt > 0 and not req.confirm_with_debt) or (credit_balance > 0 and not req.confirm_with_balance)` trả `409 DEBT_CONFIRMATION_REQUIRED` kèm cả 2 giá trị trong `details`; ngược lại đặt `status = "INACTIVE"`, đóng occupancy hiện hành nếu có (`if open_occupancy is not None`), gọi `close_household_dependencies(..., actor_id=current_user.id)`, ghi `AuditLog (DEACTIVATE_HOUSEHOLD)`.
- `transfer_household`: khóa hộ nguồn và căn hộ đang gắn; kiểm tra `ACTIVE` (`HOUSEHOLD_INACTIVE`), có occupancy mở (`HOUSEHOLD_HAS_NO_APARTMENT`), công nợ bắt buộc $= 0$ và `credit_balance = 0` (`409 DEBT_NOT_SETTLED`), và `effective_date >= old_occupancy.start_date`; kiểm tra `DUPLICATE_HOUSEHOLD_CODE`, `DUPLICATE_CCCD` và `D-08` cho `req.new_household`; trong một transaction ACID đóng hộ nguồn + occupancy cũ (`end_date = effective_date`) + gọi `close_household_dependencies(..., actor_id=current_user.id)`, tạo hộ mới + chủ hộ (`is_head = True`, `relationship_to_head = "CHỦ HỘ"`) + occupancy mới (`start_date = effective_date`) + tài khoản `RESIDENT` mới (`must_change_password = True`), ghi `AuditLog (TRANSFER_APARTMENT)` và trả `HouseholdCreated`.

### Sơ đồ trình tự

```mermaid
sequenceDiagram
    participant C as BQT Client
    participant H as HouseholdsRouter
    participant DB as PostgreSQL

    C->>H: POST /api/v1/households/{id}/transfer (HouseholdTransferRequest)
    H->>DB: Khoa ho nguon + kiem tra occupancy hien tai
    H->>DB: Tinh no phi bat buoc va credit_balance
    alt Con no hoac credit_balance > 0
        H-->>C: 409 DEBT_NOT_SETTLED
    else No = 0, Credit = 0 va du lieu ho moi hop le
        H->>DB: Dong occupancy cu, dat ho cu INACTIVE, dong dependencies (gồm utility_subscriptions)
        H->>DB: Tao Household moi, Resident chu ho, ApartmentOccupancy moi, User RESIDENT moi
        H->>DB: INSERT audit_logs (TRANSFER_APARTMENT) & COMMIT
        H-->>C: 200 OK HouseholdCreated (kem resident_account)
    end
```

### Thiết kế cơ sở dữ liệu

#### Sơ đồ thực thể

```mermaid
erDiagram
    apartments ||--o{ apartment_occupancies : "lich su o"
    households ||--o{ apartment_occupancies : "cu tru tai"
    households ||--o{ residents : "nhan khau"
    households ||--o{ vehicles : "phuong tien"
    households ||--o{ utility_subscriptions : "goi cuoc thu ho"
    apartments {
        bigint id PK
        text code UK
        text address
        smallint floor
        numeric area_m2
        text status
        text note
    }
    households {
        bigint id PK
        text household_code UK
        text status
        text contact_phone
        text contact_email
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
```

#### Danh sách bảng
- **`apartments`**: căn hộ vật lý (`code` unique, `address NOT NULL`, `floor >= 0`, `area_m2 > 0`).
- **`households`**: Hộ cư trú (`household_code` unique, `status` `ACTIVE`/`INACTIVE`).
- **`apartment_occupancies`**: lịch sử cư trú với `EXCLUDE USING gist (... daterange(start_date, end_date, '[)'))` và `ux_occupancy_household_current`.
- **Các bảng liên đới đóng khi kết thúc hộ**: `residents`, `users`, `vehicles`, `utility_subscriptions`, `fee_exemptions`, `profile_change_requests`.

## Truy vết Tiêu chí nghiệm thu (AC Traceability)

| US / AC | Thành phần thiết kế | Ghi chú |
| :--- | :--- | :--- |
| `US-01` / `AC-01.1` | `Apartment`, `Household`, `ApartmentOccupancy`, `Resident`, `User`, `ApartmentsRouter.create_apartment`, `HouseholdsRouter.create_household` | Tách biệt căn hộ/hộ, tạo `POST /api/v1/apartments` kèm `address` và `POST /api/v1/households` tự sinh tài khoản `RESIDENT` (`must_change_password = True`), trả `HouseholdCreated` |
| `US-01` / `AC-01.2` | `ApartmentsRouter.create_apartment`, `ApartmentsRouter.update_apartment`, `Apartment` | Bắt `IntegrityError` trả `409 DUPLICATE_APARTMENT_CODE`; chặn vô hiệu hóa căn hộ đang có occupancy mở (`409 APARTMENT_OCCUPIED`) |
| `US-01` / `AC-01.3` | `ApartmentCreate`, `HouseholdCreate`, `HouseholdsRouter.create_household` | Kiểm tra trường bắt buộc (`address`, `permanent_address`, `cccd`/`no_cccd_reason`), trạng thái `ACTIVE`, occupancy trống (`409 APARTMENT_OCCUPIED`) và trùng `cccd` (`409 DUPLICATE_CCCD`) |
| `US-02` / `AC-02.1` | `HouseholdsRouter.update_household`, `HouseholdUpdate`, `AuditLog` | `PATCH /api/v1/households/{id}` cập nhật `contact_phone`, `contact_email`, `note` và ghi `AuditLog (UPDATE_HOUSEHOLD)` |
| `US-02` / `AC-02.2` | `HouseholdsRouter.change_household_head`, `HouseholdChangeHead`, `Resident`, `User`, `AuditLog` | `PUT /api/v1/households/{id}/head` kiểm tra hộ `ACTIVE` và `>= 2` nhân khẩu hợp lệ (`409 INVALID_HEAD_CANDIDATE`), bỏ chặn nợ, áp dụng `member_relationship_updates`, cập nhật đại diện `User` và ghi `AuditLog (CHANGE_HEAD)` |
| `US-02` / `AC-02.3` | `HouseholdsRouter.transfer_household`, `close_household_dependencies`, `HouseholdTransferRequest`, `AuditLog` | `POST /api/v1/households/{id}/transfer` đóng đồng bộ hộ cũ (`residents`, `users`, `vehicles`, `utility_subscriptions`, `temporary_residences`/`temporary_absences`, `fee_exemptions` `REVOKED`, `profile_change_requests` `REJECTED`) và tạo hộ mới trong 1 transaction ACID |
| `US-02` / `AC-02.4` | `HouseholdsRouter.transfer_household`, `get_household_mandatory_debt`, `get_household_credit_balance` | Chặn chuyển nhượng `409 DEBT_NOT_SETTLED` nếu công nợ phí bắt buộc `> 0` hoặc `credit_balance > 0` |
| `US-03` / `AC-03.1` | `HouseholdsRouter.deactivate_household`, `close_household_dependencies`, `HouseholdDeactivate`, `AuditLog` | `POST /api/v1/households/{id}/deactivate` chuyển `INACTIVE`, đóng occupancy và các thực thể liên đới, chặn `409 ALREADY_INACTIVE`, ghi `AuditLog (DEACTIVATE_HOUSEHOLD)` |
| `US-03` / `AC-03.2` | `HouseholdsRouter.deactivate_household`, `get_household_mandatory_debt`, `get_household_credit_balance` | Trả `409 DEBT_CONFIRMATION_REQUIRED` kèm công nợ và `credit_balance` trong `details` khi thiếu cờ xác nhận |
| `US-03` / `AC-03.3` | `HouseholdsRouter.deactivate_household`, `HouseholdDeactivate` | Cho phép chuyển `INACTIVE` khi `confirm_with_debt = true` / `confirm_with_balance = true` và giữ nguyên lịch sử công nợ |

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0..v1.3

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| RBAC mặc định | Thiết kế ban đầu gán quyền thao tác cho `ADMIN` | Khởi tạo theo mô hình quyền `ADMIN` | `CR-DB-01` |
| Ràng buộc GIST | Chưa có ràng buộc chống chồng lấn cùng ngày | Dùng khoảng nửa mở `[)` cho chuyển nhượng cùng ngày | `US-02` |
| Truy vấn `Role` | Gán cứng ID vai trò trong logic | Chuẩn hóa truy vấn `Role` theo mã vai trò | `CR-BE-01` |
| Tính công nợ | Kiểm tra chưa sát trạng thái `invoices` | Chuẩn hóa kiểm tra công nợ theo trạng thái `invoices` | `CR-BE-01` |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| RBAC | Phân quyền thao tác ghi cho `ADMIN` | `BQT` ghi; `ACCOUNTANT` chỉ xem `/apartments*`, `/households*` | `CR-DB-01`, `CR-BE-01` |
| `GET /credit` | Chưa mở quyền xem cho `BQT` | Mở `GET /api/v1/households/{id}/credit` cho `BQT`, `ACCOUNTANT`, `TREASURER` | `CR-BE-01` |
| Thuật ngữ | Chưa đồng bộ tên gọi thực thể cư trú | Chuẩn hóa `Hộ`, `Nhân khẩu` theo SSOT | `T-03`, `T-05` |
| `apartments.address` | `Apartment` thiếu trường `address` | Bổ sung cột `address` (`Text`, `NOT NULL`) | `CR-DB-01`, `CR-BE-01` |
| `change_household_head` | Chặn `DEBT_NOT_SETTLED` khi đổi chủ hộ | Bỏ `DEBT_NOT_SETTLED`; kiểm `effective_date` và áp `member_relationship_updates` | `CR-BE-01` |
| `ux_residents_one_head` | Chưa nêu thứ tự hạ/nâng `is_head` | Hạ `old_head.is_head = False` + `flush()` trước khi nâng `new_head` | `CR-DB-01`, `CR-BE-01` |
| `close_household_dependencies` | Chưa có `actor_id`, chưa đóng `utility_subscriptions` | Thêm `actor_id`; đóng `utility_subscriptions`, `FeeExemption` (`REVOKED`), `ProfileChangeRequest` (`REJECTED`) | `CR-DB-01`, `CR-BE-01` |
| `transfer_household` | Nhận `new_household_id` có sẵn (2 bước) | Chuyển sang nguyên tử 1 bước tạo hộ mới, trả `HouseholdCreated` | `CR-BE-01` |
| `deactivate_household` | Chặn cứng bằng `DEBT_NOT_SETTLED` | Dùng `DEBT_CONFIRMATION_REQUIRED` kèm `confirm_with_debt` và `confirm_with_balance` | `CR-BE-01` |
| Tài liệu handler | Thiếu mô tả `list`/`get`/`update_household`/`get_household_credit` | Bổ sung mô tả đầy đủ các handler trên `HouseholdsRouter` | `CR-BE-01` |
