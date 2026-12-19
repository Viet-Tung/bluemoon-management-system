# Đặc tả cụm Phương tiện Chỉ số Tiện ích

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Người viết
Backend Developer, Frontend Developer

### Phạm vi tính năng
Cụm tính năng Phương tiện và Tiện ích Thu hộ (`US-36`, `US-37`, `US-38`) thuộc Sprint 2 (`02/11/2026 - 13/11/2026`), bao phủ đăng ký/hủy đăng ký phương tiện (`BQT` quản lý, `ACCOUNTANT` chỉ xem), tính phí gửi xe gộp vào kỳ thu bắt buộc (`US-37`), và cấu hình/nhập chỉ số điện nước (đồng giá hoặc bậc thang), gói cước cố định Internet cùng tổng hợp hóa đơn thu hộ **tách biệt hoàn toàn ngoài kỳ thu phí quản lý** theo *Phương án A* (`US-38`, `D-14`, `D-15`). *(Phần ghi nhận thu tiền thu hộ và đối soát nhà cung cấp thuộc Sprint 3 `US-39`).*

- `US-36`: Quản lý phương tiện (`MOTORBIKE`, `CAR`, `BICYCLE` — xe đạp không bắt buộc biển số theo `AC-36.3`), chống trùng biển số đang hoạt động theo dạng chuẩn hóa (`409 DUPLICATE_PLATE`) và ngừng đăng ký (`status = 'INACTIVE'`) không xóa cứng (`BQT`).
- `US-37`: Tổng hợp số lượng phương tiện `ACTIVE` theo từng loại xe của Hộ để tính phí gửi xe hằng tháng gộp vào bảng kê chi tiết kỳ thu bắt buộc (`AC-37.1`, `AC-37.2`).
- `US-38`: Quản lý đầu vào thu hộ theo tháng (`billing_month = YYYY-MM-01`) tách khỏi kỳ thu: (1) nhập/cập nhật chỉ số công tơ điện, nước (`utility_readings` — tự tính sản lượng và áp dụng biểu giá đồng giá hoặc bậc thang `tier_breakdown`), (2) đăng ký/ngừng gói cước cố định Internet/dịch vụ (`utility_subscriptions`), và (3) tổng hợp hóa đơn thu hộ riêng (`utility_bills`).

### Kiến trúc áp dụng
- **Canonical Plate Uniqueness & Optional Bicycle Plate (`AC-36.3`, `AC-36.4`)**: Bảng `vehicles` áp dụng partial unique index (`ux_vehicles_plate_active` khi `status = 'ACTIVE' AND plate_number IS NOT NULL`) kết hợp chuẩn hóa bỏ khoảng trắng, `'-'`, `'.'` và viết hoa; ràng buộc `CHECK` chỉ yêu cầu `plate_number` đối với `MOTORBIKE` và `CAR`, cho phép để trống đối với `BICYCLE`.
- **Utility Isolation / Phương án A (`D-14`, `AC-39.1`)**: Mọi bảng thu hộ (`utility_readings`, `utility_subscriptions`, `utility_bills`) gắn với **`billing_month`** (`YYYY-MM-01`) và **`provider_id`**, **không gắn `billing_period_id`** và tuyệt đối không cộng vào công nợ/hóa đơn phí quản lý kỳ thu bắt buộc (`invoices`).
- **Tiered & Flat Tariff Computation (`AC-38.1`, `AC-38.3`, `D-15`)**: Khi lưu hoặc sửa `utility_readings`, Backend tra biểu giá hiệu lực tại `billing_month` (từ `fee_rates` theo `unit_price` đồng giá hoặc `tier_rates` bậc thang), lưu snapshot `tier_breakdown` (`JSONB`) và `amount`; chặn sửa chỉ số nếu hóa đơn thu hộ tháng đó đã phát sinh thanh toán (`409 UTILITY_BILL_ALREADY_PAID`).
- **Phân quyền SoD (`Ma trận R10/R11/R12`)**: **`BQT`** quản lý `/vehicles*` (`POST`/`PATCH`/`unregister`; `ACCOUNTANT` chỉ xem `GET`; `RESIDENT` xem của hộ mình tại `/portal/household`); **`ACCOUNTANT`** quản lý `/utility-readings*`, `/utility-subscriptions*`, `POST /utility-bills/generate` (`BQT` chỉ xem `GET`; `TREASURER` xem `GET /utility-bills*` phục vụ thu hộ); **`ADMIN` bị chặn `403 FORBIDDEN`** toàn cụm.

### Công nghệ áp dụng
- **Backend**: Python, FastAPI, SQLAlchemy ORM (`Vehicle`, `UtilityReading`, `UtilitySubscription`, `UtilityBill`, `FeeType`, `FeeRate`, `ServiceProvider`, `AuditLog`), Pydantic (`VehicleCreate`, `VehicleUpdate`, `VehicleUnregister`, `UtilityReadingCreate`, `UtilityReadingUpdate`, `UtilitySubscriptionCreate`, `UtilityBillGenerate`), `Decimal`.
- **Database**: PostgreSQL 15+ (`vehicles`, `utility_readings` có `consumption GENERATED ALWAYS`, `utility_subscriptions`, `utility_bills`, `fee_types`, `fee_rates`, `audit_logs`).
- **Frontend**: React, TypeScript, màn hình Phương tiện (`/vehicles`) và phân hệ Thu hộ tiện ích tách biệt kỳ thu.

### Danh sách User Story

#### US-36

##### Mô tả nhu cầu
Ban quản trị (`BQT`) cần đăng ký, cập nhật và ngừng đăng ký phương tiện xe máy, ô tô và xe đạp theo từng Hộ đang hoạt động để quản lý bãi gửi xe, trong khi `ACCOUNTANT` xem danh sách phục vụ đối chiếu tính phí.

##### Tiêu chí nghiệm thu
- `AC-36.1`: Đăng ký xe máy hoặc ô tô (`MOTORBIKE`, `CAR`) kèm `household_id` đang `ACTIVE`, `plate_number` chưa trùng xe đang hoạt động khác (`409 DUPLICATE_PLATE`); lưu và hiển thị trong danh sách phương tiện của Hộ.
- `AC-36.2`: Ngừng đăng ký (`POST /api/v1/vehicles/{id}/unregister`) chuyển `status = 'INACTIVE'` kèm `unregistered_date >= registered_date` (trả `409 ALREADY_INACTIVE` nếu đã ngừng trước đó, không xóa cứng), bảo toàn lịch sử đăng ký và không tính phí gửi xe từ kỳ thu tiếp theo; ghi `AuditLog (UNREGISTER_VEHICLE)`.
- `AC-36.3`: Đăng ký phương tiện loại xe đạp (`BICYCLE`) cho Hộ đang hoạt động **không cần nhập biển số xe** (`plate_number` tùy chọn/`nullable`).
- `AC-36.4`: Nếu biển số xe máy/ô tô (chuẩn hóa) trùng với phương tiện đang ở trạng thái `ACTIVE`, từ chối bằng `409 DUPLICATE_PLATE` kèm thông báo biển số đã tồn tại.

#### US-37

##### Mô tả nhu cầu
Kế toán (`ACCOUNTANT`) cần hệ thống tự động tính phí gửi xe hàng tháng theo loại xe đang đăng ký của từng Hộ và gộp vào kỳ thu phí quản lý định kỳ.

##### Tiêu chí nghiệm thu
- `AC-37.1`: Khi chạy `POST /api/v1/billing-periods/{id}/generate`, toàn bộ phương tiện `status = 'ACTIVE'` của Hộ được đếm theo `vehicle_type`; mỗi khoản thu `PER_VEHICLE` đang `ACTIVE`, bắt buộc (`is_mandatory = true`) và khớp chu kỳ có `FeeRate` hiệu lực tại `period_month` phát sinh `InvoiceItem` với `gross_amount = quantity * unit_price`.
- `AC-37.2`: Ví dụ Hộ đang đăng ký `1` xe máy đơn giá `100.000` đồng và `1` ô tô đơn giá `500.000` đồng $\rightarrow$ tổng phí gửi xe của Hộ trong kỳ thu là `600.000` đồng.

#### US-38

##### Mô tả nhu cầu
Kế toán (`ACCOUNTANT`) cần cấu hình biểu giá đồng giá hoặc bậc thang cho điện/nước, thiết lập gói cước cố định Internet theo nhà cung cấp và nhập chỉ số tiêu thụ hàng tháng để tính tiền thu hộ tách biệt hoàn toàn ngoài kỳ thu bắt buộc.

##### Tiêu chí nghiệm thu
- `AC-38.1`: Chọn `billing_month` (`YYYY-MM-01`), `household_id`, `fee_type_id` (`calc_method = METERED`, `409 INVALID_FEE_TYPE_METHOD` nếu sai loại), nhập `previous_index` và `current_index >= previous_index` (`POST /api/v1/utility-readings`), hệ thống tự tính `consumption = current_index - previous_index` và áp dụng đơn giá đồng giá hoặc biểu giá bậc thang hiệu lực để tính `amount` (`409 TARIFF_NOT_CONFIGURED` nếu chưa có biểu giá; `409 DUPLICATE_READING` nếu trùng tháng). Khi sửa (`PATCH`), chặn `409 UTILITY_BILL_ALREADY_PAID` nếu hóa đơn thu hộ đã thu tiền.
- `AC-38.2`: Nhập chỉ số cuối kỳ nhỏ hơn chỉ số đầu kỳ (`current_index < previous_index`) bị từ chối với `400 VALIDATION_ERROR` kèm thông báo chỉ số không hợp lệ và không lưu dữ liệu.
- `AC-38.3`: Hỗ trợ cấu hình và áp dụng biểu giá đồng giá (`unit_price`) hoặc biểu giá bậc thang (`tier_rates` $\rightarrow$ snapshot `tier_breakdown`) cho từng nhà cung cấp điện/nước (`D-15`).
- `AC-38.4`: Hỗ trợ thiết lập gói cước cố định hàng tháng cho nhà cung cấp Internet (`POST /api/v1/utility-subscriptions` và `/deactivate`), và tổng hợp thành hóa đơn thu hộ riêng (`POST /api/v1/utility-bills/generate`, `GET /api/v1/utility-bills*`) tách hoàn toàn khỏi `billing_periods`/`invoices` (`AC-39.1`, `D-14`).

### Đặc tả Use Case

#### UC-36

##### Tác nhân
Ban quản trị (`BQT` — đọc/ghi), Kế toán (`ACCOUNTANT` — chỉ xem).

##### Luồng xử lý chính
1. `BQT` truy cập `/vehicles` (`VehiclesPage`), chọn Hộ đang `ACTIVE` để đăng ký xe mới (`MOTORBIKE`, `CAR`, `BICYCLE`).
2. Với `BICYCLE`, hệ thống cho phép bỏ trống `plate_number`; với `MOTORBIKE`/`CAR`, bắt buộc `plate_number` không trùng xe `ACTIVE` nào khác sau chuẩn hóa.
3. Backend lưu `Vehicle`, ghi `AuditLog (CREATE_VEHICLE)` và trả `201 Created`; tương tự khi cập nhật (`PATCH`) hoặc ngừng đăng ký (`/unregister`) đều ghi `AuditLog`.

##### Ngoại lệ
- Hộ đã ngừng quản lý $\rightarrow$ `400 VALIDATION_ERROR` (hoặc `409 HOUSEHOLD_INACTIVE`).
- Xe máy/ô tô thiếu biển số hoặc `unregistered_date < registered_date` $\rightarrow$ `400 VALIDATION_ERROR`.
- Trùng biển số xe `ACTIVE` $\rightarrow$ `409 DUPLICATE_PLATE`; hủy xe đã `INACTIVE` $\rightarrow$ `409 ALREADY_INACTIVE`.
- Vai trò `ACCOUNTANT` gọi thao tác ghi, hoặc `ADMIN`/`TREASURER`/`RESIDENT` truy cập $\rightarrow$ `403 FORBIDDEN`.

#### UC-37

##### Tác nhân
Kế toán (`ACCOUNTANT`), Ban quản trị (`BQT` — chỉ xem).

##### Luồng xử lý chính
1. Kế toán chạy `POST /api/v1/billing-periods/{id}/generate` cho kỳ thu phí quản lý định kỳ.
2. Động cơ tính phí đếm toàn bộ xe `status = 'ACTIVE'` theo `household_id` và `vehicle_type`.
3. Với mỗi loại xe có số lượng `> 0` và khoản thu `PER_VEHICLE` đang `ACTIVE` có `FeeRate` hiệu lực tại `period_month`, tính `quantity * unit_price`, áp dụng miễn giảm (nếu có) và đưa vào `InvoiceItem`.

##### Ngoại lệ
- Khoản thu gửi xe chưa có `FeeRate` hiệu lực tại `period_month` hoặc đang `INACTIVE` $\rightarrow$ bỏ qua không tạo dòng phí.

#### UC-38

##### Tác nhân
Kế toán (`ACCOUNTANT` — thao tác & tổng hợp), Ban quản trị (`BQT` — chỉ xem), Thủ quỹ (`TREASURER` — chỉ xem hóa đơn thu hộ để thu).

##### Luồng xử lý chính
1. **Nhập chỉ số điện/nước (`POST /api/v1/utility-readings`):** `ACCOUNTANT` chọn `billing_month` (`YYYY-MM-01`), Hộ, khoản thu `METERED` (gắn nhà cung cấp), nhập `previous_index`, `current_index >= previous_index`. Backend tính `consumption`, tra biểu giá đồng giá hoặc bậc thang hiệu lực của nhà cung cấp/khoản thu (lưu `unit_price` hoặc `tier_breakdown`), tính `amount`, ghi `AuditLog (CREATE_UTILITY_READING)`.
2. **Gói cước cố định Internet (`POST /api/v1/utility-subscriptions`):** `ACCOUNTANT` đăng ký `household_id`, `provider_id`, `fee_type_id`, `package_name`, `monthly_fee`, `effective_from` cho hộ `ACTIVE` (và có thể ngừng qua `/deactivate`).
3. **Lập hóa đơn thu hộ (`POST /api/v1/utility-bills/generate`):** `ACCOUNTANT` chọn `billing_month` (tùy chọn `provider_id`) và `due_date`; Backend tổng hợp từ `utility_readings` và các `utility_subscriptions` đang `ACTIVE` để sinh các bản ghi `UtilityBill` tách biệt hoàn toàn khỏi kỳ thu bắt buộc.

##### Ngoại lệ
- `current_index < previous_index`, thiếu biển/gói không hợp lệ $\rightarrow$ `400 VALIDATION_ERROR`.
- Khoản thu không phải `METERED` $\rightarrow$ `409 INVALID_FEE_TYPE_METHOD`; chưa cấu hình biểu giá $\rightarrow$ `409 TARIFF_NOT_CONFIGURED`.
- Trùng chỉ số tháng $\rightarrow$ `409 DUPLICATE_READING`; sửa chỉ số sau khi `UtilityBill` đã nộp tiền $\rightarrow$ `409 UTILITY_BILL_ALREADY_PAID`.
- Hộ ngừng quản lý khi tạo gói cước $\rightarrow$ `409 HOUSEHOLD_INACTIVE`; gói cước trùng $\rightarrow$ `409 SUBSCRIPTION_ALREADY_EXISTS`; sinh trùng hóa đơn thu hộ tháng $\rightarrow$ `409 DUPLICATE_UTILITY_BILL`.
- `BQT` gọi ghi/tổng hợp, hoặc `ADMIN`/`RESIDENT` gọi endpoint nội bộ $\rightarrow$ `403 FORBIDDEN`.

### Sơ đồ hoạt động

```mermaid
flowchart TD
    A[ACCOUNTANT nhap chi so / goi cuoc theo billing_month] --> B{Chi so hop le & da co bieu gia / goi ACTIVE}
    B -- Khong --> C[400 VALIDATION_ERROR / 409 TARIFF_NOT_CONFIGURED / INVALID_FEE_TYPE_METHOD]
    B -- Co --> D[Luu UtilityReading tier_breakdown / UtilitySubscription + AuditLog]
    D --> E[ACCOUNTANT goi POST utility-bills generate]
    E --> F[Sinh UtilityBill tach biet ngoai ky thu bat buoc]
```

### Dữ liệu xử lý
- **`vehicles`**: `id`, `household_id` (`FK -> households.id`), `plate_number` (nullable với `BICYCLE`), `vehicle_type` (`MOTORBIKE`, `CAR`, `BICYCLE`), `brand`, `color`, `status` (`ACTIVE`, `INACTIVE`), `registered_date`, `unregistered_date`, `created_at`, `updated_at`.
- **`utility_readings`**: `id`, `household_id`, `provider_id`, `fee_type_id`, `billing_month` (`DATE YYYY-MM-01`), `previous_index`, `current_index`, `consumption` (`GENERATED ALWAYS AS (current_index - previous_index) STORED`), `unit_price` (nullable khi dùng bậc thang), `tier_breakdown` (`JSONB`, nullable), `amount`, `recorded_by`, `created_at`, `updated_at`.
- **`utility_subscriptions`**: `id`, `household_id`, `provider_id`, `fee_type_id`, `package_name`, `monthly_fee`, `effective_from`, `status` (`ACTIVE`, `INACTIVE`), `created_at`.
- **`utility_bills`**: `id`, `household_id`, `provider_id`, `fee_type_id`, `service_type` (`ELECTRIC`, `WATER`, `INTERNET`, `OTHER`), `billing_month`, `reading_id` (`nullable`), `subscription_id` (`nullable`), `amount`, `paid_amount`, `status` (`UNPAID`, `PARTIAL`, `PAID`), `due_date`, `created_at`.

### Hợp đồng API
Tuân thủ đầy đủ đặc tả tại [openapi.yaml](../../openapi.yaml):
- **Phương tiện (`US-36`)**:
  - `GET /api/v1/vehicles` (`BQT`, `ACCOUNTANT`): Query `page`, `page_size`, `household_id`, `plate_number`, `vehicle_type`, `status` $\rightarrow$ `200 OK` (`VehiclePage`).
  - `POST /api/v1/vehicles` (`BQT`), `PATCH /api/v1/vehicles/{id}` (`BQT`), `POST /api/v1/vehicles/{id}/unregister` (`BQT`).
- **Chỉ số, Gói cước & Hóa đơn thu hộ (`US-38`)**:
  - `GET /api/v1/utility-readings` (`BQT`, `ACCOUNTANT`): Query `page`, `page_size`, `billing_month`, `provider_id`, `fee_type_id`, `household_id`.
  - `POST /api/v1/utility-readings` (`ACCOUNTANT`), `PATCH /api/v1/utility-readings/{id}` (`ACCOUNTANT`).
  - `GET /api/v1/utility-subscriptions` (`BQT`, `ACCOUNTANT`), `POST /api/v1/utility-subscriptions` (`ACCOUNTANT`), `POST /api/v1/utility-subscriptions/{id}/deactivate` (`ACCOUNTANT`).
  - `GET /api/v1/utility-bills` (`BQT`, `ACCOUNTANT`, `TREASURER`), `POST /api/v1/utility-bills/generate` (`ACCOUNTANT`), `GET /api/v1/utility-bills/{id}` (`BQT`, `ACCOUNTANT`, `TREASURER`).

### Thiết kế giao diện
- **Màn hình Phương tiện gửi xe (`/vehicles` — `VehiclesPage`)**: `RoleRoute(['BQT', 'ACCOUNTANT'])`; lọc theo biển số, Hộ, loại xe (`MOTORBIKE`, `CAR`, `BICYCLE`), trạng thái; bảng `PAGE_SIZE = 20`; chỉ `BQT` thấy nút đăng ký/sửa/hủy đăng ký; khi chọn `BICYCLE` trường biển số không bắt buộc.
- **Quản lý Chỉ số, Gói cước & Hóa đơn thu hộ (tách ngoài Kỳ thu bắt buộc)**: Bộ lọc chọn `billing_month` (`YYYY-MM`) và nhà cung cấp (không gắn `billing_period_id`); hỗ trợ nhập chỉ số cũ/mới và xem chi tiết tính bậc thang `tier_breakdown`, quản lý gói cước cố định Internet và kích hoạt tổng hợp hóa đơn thu hộ riêng (`POST /utility-bills/generate`) theo quyền `ACCOUNTANT` (`BQT` chỉ xem).

### Tiêu chuẩn hoàn thành
- Đạt 100% `AC-36.1..36.4`, `AC-37.1..37.2`, `AC-38.1..38.4` qua unit tests và integration tests PostgreSQL 15+ (`ux_vehicles_plate_active`, `consumption GENERATED ALWAYS`, bậc thang `tier_breakdown`, `utility_bills` tách khỏi `invoices`).
- Đảm bảo kiểm soát SoD 5 vai trò (`BQT` quản lý xe, `ACCOUNTANT` quản lý chỉ số/gói cước/hóa đơn thu hộ, `ADMIN` bị chặn `403`).

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Thay đổi #1 | Chưa có phân hệ quản lý phương tiện (`US-36`), tính phí gửi xe (`US-37`) và nhập chỉ số điện nước (`US-38`). | Thiết lập mô hình và router `Vehicle` (`/api/v1/vehicles*`) hỗ trợ đăng ký, cập nhật và hủy đăng ký phương tiện không xóa cứng. | `US-36`, `US-37`, `US-38` |
| Thay đổi #2 | — | Khởi tạo phần tổng hợp phí gửi xe theo loại phương tiện trong động cơ tính phí và thiết lập mô hình/router `UtilityReading` (`/api/v1/utility-readings*`) cho phép nhập và sửa chỉ số công tơ điện nước kèm cột `consumption`. | Khởi tạo phiên bản |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phạm vi kiểm thử | Qua kiểm thử tích hợp phát hiện các lỗi: chuẩn hóa biển số mới bỏ dấu cách chưa bỏ `'-'` và `'.'` gây trùng biến thể biển số (`BUG_BE_US_36_PLATE_NORM_02`), thuộc tính `UtilityReading.apartment_code` tham chiếu nhầm `self.apartment` không tồn tại, thiếu kiểm tra `calc_method` thuộc `METERED`/`PER_INDEX` khi tạo reading, chưa chặn sửa chỉ số khi hóa đơn đã có thanh toán (`BUG_BE_US_38_UTILITY_GUARD_03`), và IP `AuditLog` chưa qua `sanitize_ip_address`. | Bổ sung `_canonical_plate` và `_sql_canonical_plate` chuẩn hóa biển số bỏ `' '`, `'-'`, `'.'` trong kiểm tra trùng và tìm kiếm, đồng thời áp dụng `sanitize_ip_address` khi ghi `AuditLog`. | `BUG_BE_US_36_PLATE_NORM_02`, `BUG_BE_US_38_UTILITY_GUARD_03` |
| Xuất báo cáo | — | Sửa `UtilityReading.apartment_code` truy xuất qua `household.occupancies`, bổ sung kiểm tra `calc_method in ("METERED", "PER_INDEX")` khi tạo và chặn `409 PERIOD_HAS_PAYMENTS` khi cập nhật chỉ số. | Đồng bộ theo phiên bản |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Hợp đồng OpenAPI | Chưa có giao diện Frontend cho quản lý phương tiện và nhập chỉ số công tơ; tài liệu `docs/openapi.yaml` chưa khai báo tham số lọc `plate_number` và `vehicle_type` trên `GET /api/v1/vehicles`. | Cập nhật màn hình `VehiclesPage.tsx` (`/vehicles`) và tab `utilities` trong `BillingPage.tsx` (`/billing`) kết nối đầy đủ API Sprint 2. | Đồng bộ theo phiên bản |
| Hợp đồng OpenAPI | — | Bổ sung tham số lọc `plate_number` và `vehicle_type` vào `docs/openapi.yaml`. | Đồng bộ theo phiên bản |

### v1.3

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Nghiệp vụ hộ / cư dân | Khi hủy đăng ký hộ gia đình, các phương tiện đang gắn với hộ có thể làm kẹt biển số `ACTIVE` nếu không đóng phương tiện liên đới. | Đồng bộ quy trình ngừng quản lý hộ (`deactivate_household`) tự động chuyển các `Vehicle` đang `ACTIVE` của hộ sang `INACTIVE` để giải phóng ràng buộc biển số. | Đồng bộ theo phiên bản |
| Hợp đồng OpenAPI | — | Cập nhật rà soát đặc tả cuối Sprint, đối chiếu đồng bộ với `docs/openapi.yaml`, lược đồ CSDL (`vehicles`, `utility_readings`) và toàn bộ `113` ca kiểm thử tích hợp. | Đồng bộ theo phiên bản |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phân quyền (RBAC) | Đặc tả `v1.3` gán quyền phương tiện/tiện ích cho `ADMIN`, bắt buộc biển số cả xe đạp, gắn `utility_readings` vào `billing_period_id` và tính gộp tiền điện/nước vào kỳ thu bắt buộc (`invoices`), thiếu biểu giá bậc thang (`tier_breakdown`), thiếu cụm gói cước Internet (`utility_subscriptions`) và hóa đơn thu hộ riêng (`utility_bills`), còn `API_CONTRACT.md`, từ cấm `hộ gia đình` và số ca test/commit hash. | Đồng bộ chuẩn 4 SSOT & *Phương án A* (`CR-DB-01`, `CR-BE-01`, `CR-FE-01`): phân quyền **`BQT`** quản lý xe (`ACCOUNTANT` chỉ xem) và **`ACCOUNTANT`** quản lý tiện ích (`BQT` chỉ xem, chặn `ADMIN`), cho phép đăng ký `BICYCLE` không biển số (`AC-36.3`), chuyển `utility_readings` sang `billing_month` hỗ trợ bậc thang `tier_breakdown` (`AC-38.3`, chặn sửa bằng `UTILITY_BILL_ALREADY_PAID`), bổ sung `/utility-subscriptions` (`AC-38.4`) và `/utility-bills*` tách biệt ngoài kỳ thu phí quản lý (`D-14`), chuẩn hóa thuật ngữ `Hộ` và văn phong Spec-First. | `CR-DB-01`, `CR-BE-01`, `CR-FE-01`, `AC-36.3`, `AC-38.3` |
