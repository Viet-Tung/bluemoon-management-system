# Đặc tả cụm Căn hộ Hộ gia đình

## Phiên bản hiện tại
v1.4

## Nội dung

### Người viết
Backend Developer, Frontend Developer, Database Specialist

### Phạm vi tính năng
Cụm tính năng Căn hộ Hộ gia đình (`US-01`, `US-02`, `US-03`) thuộc Sprint 1 (`13/10/2026 - 30/10/2026` theo `Plan.pdf`; triển khai trên Git từ `04/11/2026` đến `27/11/2026` và hệ thống hóa tài liệu hồi cứu khớp mã nguồn hiện tại), hiện thực hóa nguyên tắc miền cốt lõi tách biệt thực thể bất động sản vật lý với thực thể cư trú và xử lý toàn bộ vòng đời ở, đổi chủ hộ và chuyển nhượng căn hộ.

- `US-01`: Khai báo, tìm kiếm và cập nhật hồ sơ căn hộ (`apartments`); khai báo hộ gia đình mới (`households`), tự động gán cư trú (`apartment_occupancies`), tạo chủ hộ (`residents`) và sinh tài khoản cư dân (`users` vai trò `RESIDENT`) trong một giao dịch ACID.
- `US-02`: Quản lý vòng đời hộ gia đình gồm cập nhật thông tin liên hệ, đổi chủ hộ đại diện (`PUT /api/v1/households/{id:int}/head`), và ngừng quản lý hộ gia đình (`POST /api/v1/households/{id:int}/deactivate`) kèm kiểm tra ràng buộc công nợ và khóa tài khoản/phương tiện liên đới.
- `US-03`: Chuyển nhượng căn hộ từ hộ hiện tại sang hộ mới (`POST /api/v1/households/{id:int}/transfer`), kiểm tra nợ hộ cũ, đóng lịch sử cư trú cũ và mở lịch sử cư trú mới từ `effective_date` (hỗ trợ chuyển nhượng trong cùng ngày nhờ kiểu khoảng nửa mở `[)`).

### Kiến trúc áp dụng
- **Phân tách Căn hộ và Hộ gia đình (`T-01`, `T-02`)**: Bảng `apartments` chỉ lưu thuộc tính vật lý cố định (`code`, `floor`, `area_m2`, `status`); bảng `households` lưu hồ sơ hộ gia đình độc lập; mối quan hệ tại từng giai đoạn thời gian được lưu trong `apartment_occupancies` (`start_date`, `end_date`).
- **Toàn vẹn ACID và Chống Race Condition**: Các thao tác `create_household`, `change_head`, `deactivate_household`, `transfer_apartment` gói trọn biến động dữ liệu nhiều bảng (`households`, `apartment_occupancies`, `residents`, `users`, `vehicles`, `audit_logs`) trong một giao dịch; bắt `IntegrityError` để xử lý xung đột mã hoặc chiếm chỗ đồng thời thành lỗi nghiệp vụ `409`.
- **No Hard Delete + Ràng buộc công nợ**: Không xóa vật lý căn hộ hay hộ gia đình; mọi thao tác ngừng quản lý hộ hoặc chuyển nhượng phải gọi `check_household_has_debt` kiểm tra các hóa đơn có `status IN ('UNPAID', 'PARTIAL')` hoặc `total_due > paid_amount` theo đúng cột `total_due` trong bảng `invoices` của `01_schema.sql`.

### Công nghệ áp dụng
- **Backend**: FastAPI (`routers/apartments.py`, `routers/households.py`), Pydantic (`schemas/apartment.py`, `schemas/household.py`), SQLAlchemy ORM (`Apartment`, `Household`, `ApartmentOccupancy`, `Resident`, `User`, `Role`, `AuditLog`).
- **Database**: PostgreSQL 16 với bảng `apartments`, `households`, `apartment_occupancies` dùng exclusion constraint `EXCLUDE USING gist (apartment_id WITH =, daterange(start_date, end_date, '[)') WITH &&)` và unique index `ux_occupancy_household_current` (`end_date IS NULL`).
- **Frontend**: `ApartmentsPage.tsx` tại route `/apartments`, `ApiClient`, `AuthContext` (`isAdmin`), tích hợp điều hướng URL từ thanh tìm kiếm Omnibox trên `Header`.

### Danh sách User Story

#### US-01

##### Mô tả nhu cầu
Ban quản trị và Kế toán cần quản lý chính xác danh mục căn hộ theo tầng/diện tích, đồng thời Ban quản trị cần tiếp nhận hộ gia đình mới kèm chủ hộ và cấp tài khoản Cổng cư dân ban đầu để phục vụ quản lý cư dân và tính phí.

##### Tiêu chí nghiệm thu
- `GET /api/v1/apartments` cho phép `ADMIN`, `ACCOUNTANT` phân trang và lọc theo `floor`, `status`; `POST` và `PATCH` chỉ cho phép `ADMIN`.
- Mã căn hộ `code` duy nhất (trùng trả `409 DUPLICATE_APARTMENT_CODE`), `floor >= 0`, `area_m2 > 0`.
- `POST /api/v1/households` (`ADMIN`) kiểm tra `household_code` duy nhất (`409 DUPLICATE_HOUSEHOLD_CODE`); nếu có `apartment_id` phải đảm bảo căn hộ tồn tại và chưa có hộ đang cư trú hiện tại (`end_date IS NULL`, nếu trùng trả `409 APARTMENT_OCCUPIED`; lưu ý `households.py` hiện chưa kiểm tra thêm `apartment.status == "ACTIVE"`); kiểm tra không trùng `cccd` chủ hộ (`409 DUPLICATE_CCCD`).
- Nếu payload `head` được cung cấp khi tạo hộ, Backend tạo `Resident` (`is_head = True`, `relationship_to_head = "CHỦ HỘ"`, `residence_status = "THUONG_TRU"`), gán tài khoản `RESIDENT` (`must_change_password = True`, mật khẩu tạm thời) và trả kèm `resident_account` trong `HouseholdCreated` (`201 Created`).
- Giao diện `/apartments` hiển thị 2 tab Căn hộ và Hộ gia đình (`PAGE_SIZE = 20`), cho phép nhập `area_m2` dạng số thập phân, đồng bộ tham số Omnibox `?tab=&q=` và cho phép cả `ACCOUNTANT` tải đủ danh sách tầng để lọc căn hộ.

#### US-02

##### Mô tả nhu cầu
Ban quản trị cần cập nhật thông tin liên hệ hộ gia đình, thay đổi chủ hộ đại diện hợp lệ và đóng hồ sơ hộ khi cư dân chuyển đi hoàn toàn mà vẫn bảo toàn dữ liệu tài chính và lịch sử cư trú.

##### Tiêu chí nghiệm thu
- `PATCH /api/v1/households/{id:int}` (`ADMIN`) cập nhật `contact_phone`, `contact_email`, `note`.
- `PUT /api/v1/households/{id:int}/head` (`ADMIN`) kiểm tra hộ không nợ phí (`409 DEBT_NOT_SETTLED`), nhân khẩu mới thuộc cùng hộ và không bị xóa/chuyển đi/qua đời, hạ cờ `is_head` của chủ hộ cũ (chuyển `relationship_to_head` từ `"CHỦ HỘ"` sang `"THÀNH VIÊN"`), đặt `is_head = True` và `relationship_to_head = "CHỦ HỘ"` cho chủ hộ mới, cập nhật `full_name`/`phone`/`email` sang tài khoản `User` gắn hộ và ghi `AuditLog (CHANGE_HEAD)`.
- `POST /api/v1/households/{id:int}/deactivate` (`ADMIN`) bắt buộc có `reason`; kiểm tra hộ chưa tất toán công nợ thì chặn `409 DEBT_NOT_SETTLED`; ngược lại chuyển `household.status = "INACTIVE"`, đóng `apartment_occupancies.end_date = max(today, start_date)`, khóa tài khoản `User` liên kết (`is_active = False`), chuyển các phương tiện đang hoạt động sang `INACTIVE`, và ghi `AuditLog (DEACTIVATE_HOUSEHOLD)`.

#### US-03

##### Mô tả nhu cầu
Ban quản trị cần thực hiện thủ tục chuyển nhượng căn hộ từ hộ gia đình đang ở sang hộ gia đình nhận chuyển nhượng theo ngày hiệu lực chính xác mà không làm mất lịch sử của hộ cũ hay căn hộ.

##### Tiêu chí nghiệm thu
- `POST /api/v1/households/{id:int}/transfer` (`ADMIN`) kiểm tra hộ nguồn đang gắn occupancy mở (`409 HOUSEHOLD_HAS_NO_APARTMENT`), kiểm tra công nợ hộ nguồn chưa thanh toán (`409 DEBT_NOT_SETTLED`), kiểm tra hộ nhận chuyển nhượng tồn tại, khác hộ nguồn, đang `ACTIVE` và chưa có occupancy hiện tại (`409 APARTMENT_OCCUPIED`).
- Kiểm tra `effective_date >= current_occupancy.start_date` (`400 VALIDATION_ERROR`).
- Thực hiện trong 1 transaction ACID: đóng bản ghi `ApartmentOccupancy` của hộ nguồn (`end_date = effective_date`, `end_reason`), tạo bản ghi `ApartmentOccupancy` mới cho `new_household_id` (`start_date = effective_date`), hỗ trợ chuyển nhượng trong cùng một ngày (`start_date == effective_date`) không bị lỗi exclusion constraint trong PostgreSQL, ghi `AuditLog (TRANSFER_APARTMENT)` và trả về đối tượng `Household` của hộ nhận chuyển nhượng (`new_household`).

### Đặc tả Use Case

#### UC-01

##### Tác nhân
Quản trị viên (`ADMIN`), Kế toán (`ACCOUNTANT` — chỉ xem).

##### Luồng xử lý chính
1. Quản trị viên mở `/apartments`, chuyển đổi giữa tab `Danh sách Căn hộ ({aptTotal})` và tab `Danh sách Hộ gia đình ({hhTotal})`.
2. Để tạo căn hộ mới: bấm `Thêm căn hộ mới`, nhập `code`, `floor`, `area_m2` (hỗ trợ thập phân qua state chuỗi), `note`, gọi `POST /api/v1/apartments`.
3. Để tiếp nhận hộ mới: bấm `Khai báo hộ gia đình`, nhập `household_code`, chọn `apartment_id` đang trống (tùy chọn), thông tin liên hệ và thông tin chủ hộ (`full_name`, `date_of_birth`, `gender`, `cccd`, `phone`, `email`).
4. Backend kiểm tra trùng mã hộ, tình trạng trống của căn hộ, trùng CCCD; lưu `Household`, `ApartmentOccupancy` (nếu có `apartment_id`), `Resident` chủ hộ và tìm hoặc tạo `Role` `"RESIDENT"` (không gán cứng `id=4` để tương thích PostgreSQL `IDENTITY`) rồi sinh `User` cư dân.
5. Backend trả `201 Created` `HouseholdCreated` kèm `resident_account`; Frontend hiển thị thông tin tài khoản cấp mới và reset toàn bộ form (gồm cả `headDob` và `headGender`).

##### Ngoại lệ
- Trùng mã căn hộ $\rightarrow$ `409 DUPLICATE_APARTMENT_CODE`; diện tích `<= 0` hoặc tầng `< 0` $\rightarrow$ `400 VALIDATION_ERROR`.
- Trùng mã hộ $\rightarrow$ `409 DUPLICATE_HOUSEHOLD_CODE`; căn hộ đã có hộ ở $\rightarrow$ `409 APARTMENT_OCCUPIED`; trùng CCCD $\rightarrow$ `409 DUPLICATE_CCCD`.

#### UC-02

##### Tác nhân
Quản trị viên (`ADMIN`).

##### Luồng xử lý chính
1. Tại tab `Danh sách Hộ gia đình` trên `ApartmentsPage`, quản trị viên chọn `Sửa thông tin hộ` (`PATCH /api/v1/households/{id:int}`), `Đổi chủ hộ` hoặc `Ngừng quản lý hộ`.
2. Khi `Đổi chủ hộ`: Frontend tải danh sách nhân khẩu hợp lệ (`!is_deleted` và `THUONG_TRU`/`TAM_VANG`), gửi `PUT /api/v1/households/{id:int}/head` gồm `new_head_resident_id`, `effective_date`, `reason`.
3. Backend kiểm tra không còn công nợ chưa tất toán, chuyển cờ `is_head` sang nhân khẩu mới, đồng bộ tên/SĐT/email sang tài khoản `User` của hộ và ghi `AuditLog (CHANGE_HEAD)`.
4. Khi `Ngừng quản lý hộ`: quản trị viên nhập `reason`, gửi `POST /api/v1/households/{id:int}/deactivate`; Backend kiểm tra công nợ, khóa hộ (`INACTIVE`), đóng occupancy, khóa tài khoản `User` và phương tiện thuộc hộ, ghi `AuditLog (DEACTIVATE_HOUSEHOLD)`.

##### Ngoại lệ
- Hộ còn hóa đơn ở trạng thái `UNPAID`/`PARTIAL` hoặc `total_due > paid_amount` $\rightarrow$ trả `409 DEBT_NOT_SETTLED`.
- Lý do ngừng quản lý trống $\rightarrow$ `400 VALIDATION_ERROR`.

#### UC-03

##### Tác nhân
Quản trị viên (`ADMIN`).

##### Luồng xử lý chính
1. Quản trị viên chọn `Chuyển nhượng` trên dòng hộ gia đình đang cư trú tại một căn hộ.
2. Trong modal chuyển nhượng, chọn hộ nhận chuyển nhượng đang `ACTIVE` (`transferTargetHhId`), ngày hiệu lực (`transferDate`) và lý do chuyển nhượng.
3. Frontend gửi `POST /api/v1/households/{id:int}/transfer`.
4. Backend kiểm tra hộ nguồn có căn hộ hiện tại, kiểm tra công nợ chưa thanh toán của hộ nguồn, kiểm tra hộ nhận không bị trùng căn hộ, đóng occupancy cũ (`end_date = effective_date`), mở occupancy mới (`start_date = effective_date`), ghi `AuditLog (TRANSFER_APARTMENT)` và commit.

##### Ngoại lệ
- Hộ nguồn chưa gắn căn hộ nào $\rightarrow$ `409 HOUSEHOLD_HAS_NO_APARTMENT`.
- Hộ nguồn còn nợ chưa tất toán $\rightarrow$ `409 DEBT_NOT_SETTLED`.
- Hộ nhận không tồn tại $\rightarrow$ `404 NOT_FOUND`; hộ nhận đã gắn căn hộ khác hoặc trùng hộ nguồn hoặc `INACTIVE` $\rightarrow$ `409 APARTMENT_OCCUPIED` / `400 VALIDATION_ERROR`.
- `effective_date < current_occupancy.start_date` $\rightarrow$ `400 VALIDATION_ERROR`.

### Sơ đồ hoạt động

```mermaid
flowchart TD
    A[ADMIN chon Chuyen nhuong can ho] --> B[POST api v1 households id transfer]
    B --> C{Ho nguon co occupancy hien tai}
    C -- Khong --> D[Tra 409 HOUSEHOLD_HAS_NO_APARTMENT]
    C -- Co --> E{Ho nguon con cong no chua tat toan}
    E -- Co --> F[Tra 409 DEBT_NOT_SETTLED]
    E -- Khong --> G{Ho nhan ACTIVE va chua co can ho}
    G -- Khong --> H[Tra 400 hoac 409 APARTMENT_OCCUPIED]
    G -- Co --> I{effective_date hop le}
    I -- Nho hon start_date --> J[Tra 400 VALIDATION_ERROR]
    I -- Hop le --> K[Dong occupancy cu end_date = effective_date]
    K --> L[Mo occupancy moi start_date = effective_date]
    L --> M[Ghi AuditLog TRANSFER_APARTMENT va tra Household ho nhan]
```

### Dữ liệu xử lý
- **`apartments`**: `id`, `code` (unique), `floor` (`SmallInteger >= 0`), `area_m2` (`Numeric(8,2) > 0`), `status` (`ACTIVE`, `INACTIVE`), `note`, `created_at`, `updated_at`.
- **`households`**: `id`, `household_code` (unique), `status` (`ACTIVE`, `INACTIVE`), `contact_phone`, `contact_email`, `note`, `created_at`, `updated_at`.
- **`apartment_occupancies`**: `id`, `apartment_id` (FK `apartments.id`), `household_id` (FK `households.id`), `start_date`, `end_date` (`NULL` nếu đang cư trú), `end_reason`, `created_at`; ràng buộc `EXCLUDE USING gist (apartment_id WITH =, daterange(start_date, end_date, '[)') WITH &&)`.
- **`residents`** (liên quan tạo chủ hộ và đổi chủ hộ): `id`, `household_id`, `full_name`, `date_of_birth`, `gender`, `cccd`, `phone`, `email`, `relationship_to_head`, `is_head`, `residence_status`, `is_deleted`.

### Hợp đồng API
Tuân thủ đặc tả tại [docs/openapi.yaml](../../openapi.yaml) và [docs/API_CONTRACT.md](../../API_CONTRACT.md):
- `GET /api/v1/apartments` (`ADMIN`, `ACCOUNTANT`): Query `page`, `page_size`, `floor`, `status` $\rightarrow$ `200 OK` `ApartmentPage`.
- `POST /api/v1/apartments` (`ADMIN`): Body `ApartmentCreate` $\rightarrow$ `201 Created` `Apartment`; lỗi `409 DUPLICATE_APARTMENT_CODE`.
- `GET /api/v1/apartments/{id:int}` (`ADMIN`, `ACCOUNTANT`): Trả `200 OK` `Apartment`; `404 NOT_FOUND`.
- `PATCH /api/v1/apartments/{id:int}` (`ADMIN`): Body `ApartmentUpdate` $\rightarrow$ `200 OK` `Apartment`.
- `GET /api/v1/households` (`ADMIN`, `ACCOUNTANT`): Query `page`, `page_size`, `q`, `status` $\rightarrow$ `200 OK` `HouseholdPage`.
- `POST /api/v1/households` (`ADMIN`): Body `HouseholdCreate` $\rightarrow$ `201 Created` `HouseholdCreated`.
- `GET /api/v1/households/{id:int}` (`ADMIN`, `ACCOUNTANT`): Trả `200 OK` `Household`.
- `PATCH /api/v1/households/{id:int}` (`ADMIN`): Body `HouseholdUpdate` $\rightarrow$ `200 OK` `Household`.
- `POST /api/v1/households/{id:int}/deactivate` (`ADMIN`): Body `HouseholdDeactivate` $\rightarrow$ `200 OK` `Household`; `409 DEBT_NOT_SETTLED`.
- `POST /api/v1/households/{id:int}/transfer` (`ADMIN`): Body `HouseholdTransferRequest` $\rightarrow$ `200 OK` `Household` (trả về hồ sơ của hộ nhận chuyển nhượng `new_household`); `409 HOUSEHOLD_HAS_NO_APARTMENT`, `409 DEBT_NOT_SETTLED`, `409 APARTMENT_OCCUPIED`.
- `PUT /api/v1/households/{id:int}/head` (`ADMIN`): Body `HouseholdChangeHead` $\rightarrow$ `200 OK` `Household`; `409 DEBT_NOT_SETTLED`.

**Ghi chú độ lệch Hợp đồng API (`docs/openapi.yaml` / `docs/API_CONTRACT.md`)**:
- `PUT /api/v1/households/{id}/head` (`changeHouseholdHead`): Tài liệu `docs/openapi.yaml` và `docs/API_CONTRACT.md` gán endpoint này vào `US-05` và chưa khai báo `409 DEBT_NOT_SETTLED`, trong khi `Plan.pdf`, `PRODUCT_BACKLOG.md`, `SPRINT_1.md` và mã nguồn `routers/households.py` xếp vào `US-02` kèm kiểm tra trả `409 DEBT_NOT_SETTLED`.

### Thiết kế giao diện
- **Trang Căn hộ Hộ gia đình (`/apartments` — `ApartmentsPage.tsx`)**: Quyền truy cập `['ADMIN', 'ACCOUNTANT']`, thao tác ghi hiển thị theo `isAdmin`.
- **Tab `Danh sách Căn hộ ({aptTotal})`**: Tìm kiếm mã căn (tìm trên toàn bộ danh sách `allApartments` khi đã tải), lọc tầng (tải đủ cho cả `ADMIN` và `ACCOUNTANT`) và lọc trạng thái, phân trang `PAGE_SIZE = 20`, modal `Thêm căn hộ mới` / sửa căn hộ nhập diện tích dạng chuỗi số thực.
- **Tab `Danh sách Hộ gia đình ({hhTotal})`**: Ô tìm kiếm debounce `300ms`, đồng bộ tham số `?tab=&q=` từ thanh tìm kiếm nhanh Omnibox (đã tách tiền tố hiển thị), modal `Khai báo hộ gia đình` kèm chủ hộ (`createdHhResult` hiển thị tài khoản cư dân cấp tự động và reset đầy đủ `headDob`/`headGender`), modal sửa thông tin hộ, modal đổi chủ hộ tải danh sách nhân khẩu ứng viên, modal chuyển nhượng căn hộ và modal ngừng quản lý hộ.

### Tiêu chuẩn hoàn thành
- 100% tiêu chí `AC-01.x`, `AC-02.x`, `AC-03.x` vượt qua kiểm thử tự động trong `test_us01_apartments_households.py`, `test_us02_household_management.py`, `test_us03_apartment_transfer.py` và `test_advanced_testing_sprint1.py`.
- Đảm bảo không xóa cứng căn hộ/hộ gia đình, không cho phép chuyển nhượng hoặc ngừng hộ khi còn nợ và đảm bảo chuyển nhượng cùng ngày hoạt động ổn định trên PostgreSQL 16.
- Frontend không còn lỗi TypeScript (`npx tsc --noEmit`).

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
- Chưa có đặc tả và thiết kế triển khai cho phân hệ quản lý Căn hộ, Hộ gia đình và Chuyển nhượng (`US-01`, `US-02`, `US-03`).

#### Nội dung mới
- Thiết lập đặc tả nghiệp vụ và kiến trúc Backend ban đầu cho cụm Căn hộ Hộ gia đình (`US-01`, `US-02`, `US-03`) gồm `models/property.py`, `schemas/apartment.py`, `schemas/household.py`, `routers/apartments.py` và `routers/households.py`.
- Xác định mô hình phân tách căn hộ vật lý (`apartments`) với hộ gia đình (`households`) thông qua lịch sử cư trú `apartment_occupancies`, cùng các luồng giao dịch ACID cho khai báo hộ mới, đổi chủ hộ (`PUT /api/v1/households/{id}/head`), ngừng quản lý hộ (`POST /api/v1/households/{id}/deactivate`) có kiểm tra công nợ và chuyển nhượng căn hộ (`POST /api/v1/households/{id}/transfer`).

### v1.1

#### Nội dung cũ
- Giao diện quản lý căn hộ mới dừng ở bản phác thảo giao diện cục bộ dùng dữ liệu mẫu ban đầu, chưa kết nối API Backend `/api/v1/apartments` và `/api/v1/households`.

#### Nội dung mới
- Xây dựng hoàn chỉnh trang `ApartmentsPage` (`/apartments`), tích hợp `ApiClient` kết nối thực tế tới các endpoint `/api/v1/apartments` và `/api/v1/households`, đồng bộ hiển thị dữ liệu trực tiếp từ máy chủ.

### v1.2

#### Nội dung cũ
- Giao diện `/apartments` dùng state kiểu số nguyên làm mất ký tự thập phân khi nhập `area_m2`, thiếu thao tác sửa thông tin hộ và đổi chủ hộ trên UI, đồng thời route `/apartments` thiếu lớp bảo vệ `RoleRoute`.
- Ràng buộc `EXCLUDE USING gist` trên bảng `apartment_occupancies` trong `database/01_schema.sql` sử dụng khoảng đóng `'[]'`, làm chặn thao tác chuyển nhượng trong cùng một ngày (`effective_date == start_date`).

#### Nội dung mới
- Xử lý `BUG_FE_US_01_RBAC_DECIMAL_04`: chuyển state nhập liệu `area_m2` sang chuỗi trên form để giữ giá trị thập phân, bổ sung modal sửa hộ và đổi chủ hộ trên `ApartmentsPage`, đồng thời gắn `RoleRoute(['ADMIN', 'ACCOUNTANT'])` bảo vệ tuyến đường.
- Xử lý `BUG_DB_US_03_SAME_DAY_TRANSFER_05`: cập nhật `database/01_schema.sql` từ `'[]'` sang khoảng nửa mở `daterange(start_date, end_date, '[)')` để hỗ trợ chuyển nhượng cùng ngày (`effective_date == start_date`), thống nhất với điều kiện kiểm tra `req.effective_date < old_occupancy.start_date` trong `routers/households.py`.

### v1.3

#### Nội dung cũ
- Hàm `check_household_has_debt` kiểm tra sai nhãn trạng thái `'PARTIALLY_PAID'`, `'OVERDUE'` thay vì `'PARTIAL'` theo `database/01_schema.sql`.
- Thao tác tạo hộ mới gán cứng `Role(id=4)` gây xung đột `GENERATED ALWAYS AS IDENTITY` trên PostgreSQL; `apartments.py` và `households.py` thiếu bắt `IntegrityError` khi ghi đồng thời và thiếu `sanitize_ip_address`.

#### Nội dung mới
- Xử lý `BUG_BE_US_01_APARTMENT_DEBT_CHECK_04`: chuẩn hóa `check_household_has_debt` kiểm tra hóa đơn có `status IN ('UNPAID', 'PARTIAL')` hoặc `total_due > paid_amount` theo đúng cột bảng `invoices` trong `01_schema.sql`.
- Thay thế gán cứng `Role(id=4)` bằng truy vấn hoặc khởi tạo `Role(code="RESIDENT")`, bổ sung bắt `IntegrityError` trả `409` cho thao tác tạo căn hộ/hộ trùng mã hoặc căn hộ đã có cư trú, và chuẩn hóa IP qua `sanitize_ip_address`.

### v1.4

#### Nội dung cũ
- Tài khoản `ACCOUNTANT` không tải được bộ lọc tầng đầy đủ trên trang Căn hộ.
- Điều hướng từ thanh tìm kiếm Omnibox giữ nguyên tiền tố chuỗi trong `?q=` làm rỗng kết quả; modal tạo hộ không reset ngày sinh và giới tính chủ hộ (`headDob`, `headGender`) sau khi lưu.

#### Nội dung mới
- Xử lý `BUG_FE_US_01_APARTMENT_FLOOR_SEARCH_02`: mở rộng quyền tải danh sách tầng căn hộ cho vai trò `ACCOUNTANT`, bóc tách tiền tố tìm kiếm Omnibox trong tham số `?tab=&q=`, reset đầy đủ `headDob`/`headGender` khi hoàn tất tạo hộ và hoàn thiện xem chi tiết hộ.
- Rà soát chuẩn xác đặc tả trước nghiệm thu Sprint 1, bảo đảm đồng bộ với `docs/openapi.yaml`, lược đồ CSDL `01_schema.sql` và kết quả kiểm thử liên thông.
