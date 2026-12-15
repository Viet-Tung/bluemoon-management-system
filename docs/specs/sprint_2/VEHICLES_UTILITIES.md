# Đặc tả cụm Phương tiện Chỉ số Tiện ích

## Phiên bản hiện tại
v1.3

## Nội dung

### Người viết
Backend Developer, Frontend Developer

### Phạm vi tính năng
Cụm tính năng Phương tiện và Chỉ số Tiện ích (`US-36`, `US-37`, `US-38`) thuộc Sprint 2 (`02/11/2026 - 13/11/2026` theo kế hoạch `Plan.pdf`; triển khai trên Git từ `23/11/2026` đến `28/11/2026`), bao phủ đăng ký và hủy đăng ký phương tiện của hộ gia đình (`vehicles`), tính phí gửi xe tự động theo loại xe trong kỳ thu, và nhập/sửa chỉ số công tơ điện nước (`utility_readings`) làm đầu vào cho động cơ lập giấy báo nộp phí.

- `US-36`: Quản lý phương tiện (`MOTORBIKE`, `CAR`, `BICYCLE`) của từng hộ gia đình, chống trùng biển số đang hoạt động theo dạng chuẩn hóa và hủy đăng ký (`status = 'INACTIVE'`) không xóa cứng.
- `US-37`: Tổng hợp số lượng phương tiện `ACTIVE` theo từng loại xe của hộ để tính phí gửi xe gộp vào bảng kê chi tiết kỳ thu.
- `US-38`: Nhập và cập nhật chỉ số đầu/cuối kỳ cho khoản thu tính theo công tơ (`METERED`/`PER_INDEX`), tự động tính sản lượng tiêu thụ (`consumption = current_index - previous_index`) và thành tiền theo đơn giá kỳ hoặc đơn giá chỉ định.

### Kiến trúc áp dụng
- **Canonical Plate Uniqueness & Partial Index**: Bảng `vehicles` áp dụng partial unique index trên PostgreSQL (`ux_vehicles_plate_active` chuẩn hóa `upper(replace(plate_number, ' ', ''))` khi `status = 'ACTIVE'`, ORM `models/vehicle.py` khai báo `uq_vehicles_active_plate` trên `plate_number`); router `vehicles.py` áp dụng bộ chuẩn hóa `_canonical_plate` / `_sql_canonical_plate` bỏ khoảng trắng, `'-'` và `'.'` trên cả kiểm tra trùng và tìm kiếm.
- **Database-Computed Consumption & Payment Guard**: Mô hình `UtilityReading` ánh xạ cột `consumption` bằng SQLAlchemy `Computed("current_index - previous_index")`; mọi thao tác tạo/sửa đều chặn kỳ thu `CLOSED` (`409 PERIOD_CLOSED`), kiểm tra `calc_method in ("METERED", "PER_INDEX")`, và thao tác sửa còn chặn hóa đơn đã có thanh toán (`409 PERIOD_HAS_PAYMENTS`).
- **Batch Aggregation in Billing Engine**: Động cơ tính phí (`POST /api/v1/billing-periods/{id}/generate`) gom trước phương tiện `ACTIVE` theo `household_id` và `vehicle_type`, tra cứu `FeeType` (`PER_VEHICLE`) cùng `FeeRate` hiệu lực tại `period_month`, và nạp danh sách `UtilityReading` của kỳ để tránh truy vấn lặp `N+1`.

### Công nghệ áp dụng
- **Backend**: Python 3.14.2, FastAPI 0.162.0, SQLAlchemy 2.1.6 (`Computed`, `Index`, `func.replace`, `IntegrityError`), Pydantic 2.14.2 (`VehicleCreate`, `VehicleUpdate`, `VehicleUnregister`, `UtilityReadingCreate`, `UtilityReadingUpdate`), `Decimal` (`ROUND_HALF_UP`).
- **Database**: PostgreSQL 16 (bảng `vehicles`, `utility_readings`, `fee_types`, `fee_rates`, `billing_periods`, `audit_logs`); SQLite `:memory:` cho bộ `pytest`.
- **Frontend**: React 19.3.1, TypeScript ~7.0.2, `VehiclesPage.tsx`, `BillingPage.tsx` (tab `utilities`).

### Danh sách User Story

#### US-36

##### Mô tả nhu cầu
Ban Quản Trị (`ADMIN`) cần đăng ký, cập nhật và hủy đăng ký phương tiện xe máy, ô tô, xe đạp/xe điện theo từng hộ gia đình để kiểm soát bãi xe chung cư.

##### Tiêu chí nghiệm thu
- `AC-36.1`: Nhập `household_id`, `plate_number`, `vehicle_type` (`MOTORBIKE`, `CAR`, `BICYCLE`), `brand`, `color`, `registered_date`; hộ phải `ACTIVE`; biển số chuẩn hóa không trùng với xe `ACTIVE` khác (`409 DUPLICATE_PLATE`); hủy đăng ký chuyển `status = 'INACTIVE'` kèm `unregistered_date >= registered_date` (không xóa cứng), trả `409 ALREADY_INACTIVE` nếu đã hủy trước đó và ghi `AuditLog`.

#### US-37

##### Mô tả nhu cầu
Kế toán (`ACCOUNTANT`) cần hệ thống tự động nhân số lượng xe đang đăng ký theo từng loại xe của hộ với đơn giá tương ứng để đưa phí gửi xe vào hóa đơn hàng tháng.

##### Tiêu chí nghiệm thu
- `AC-37.1`: Khi chạy `POST /api/v1/billing-periods/{id}/generate`, mọi phương tiện `status = 'ACTIVE'` của hộ được đếm theo `vehicle_type`; mỗi khoản thu `PER_VEHICLE` đang `ACTIVE` khớp chu kỳ kỳ thu và có `FeeRate` hợp lệ tại `period_month` sẽ phát sinh một dòng `InvoiceItem` với `gross_amount = quantity * unit_price`, áp dụng miễn giảm (nếu có) và ghi vào `invoices`.

#### US-38

##### Mô tả nhu cầu
Kế toán cần nhập hoặc điều chỉnh chỉ số điện/nước hàng tháng cho từng hộ để tính lượng tiêu thụ và tiền thu hộ theo biểu giá.

##### Tiêu chí nghiệm thu
- `AC-38.1`: Chọn `household_id`, `fee_type_id` (bắt buộc `calc_method` thuộc `METERED` hoặc `PER_INDEX`), `billing_period_id`, nhập `previous_index` và `current_index >= previous_index`, tùy chọn `unit_price` (nếu bỏ trống hệ thống tự tra `FeeRate` hiệu lực tại `period.period_month`). CSDL tự tính `consumption = current_index - previous_index`, `amount = round(consumption * unit_price)`.
- Chặn trùng `(household_id, fee_type_id, billing_period_id)` (`409 DUPLICATE_READING`), chặn kỳ thu `CLOSED` (`409 PERIOD_CLOSED`) và chặn cập nhật khi hóa đơn của hộ trong kỳ đã có thanh toán (`409 PERIOD_HAS_PAYMENTS`).

### Đặc tả Use Case

#### UC-36

##### Tác nhân
Ban Quản Trị (`ADMIN`), Kế toán (`ACCOUNTANT`, chỉ xem).

##### Luồng xử lý chính
1. `ADMIN` truy cập `/vehicles` (`VehiclesPage.tsx`), chọn đăng ký xe mới cho hộ `ACTIVE`.
2. Backend kiểm tra tồn tại hộ (`404`) và trạng thái `ACTIVE` (`400 VALIDATION_ERROR`), kiểm tra trùng biển số đã chuẩn hóa ở trạng thái `ACTIVE`, lưu `Vehicle`, ghi `AuditLog (CREATE_VEHICLE)` và trả `201 Created`.
3. Khi sửa thông tin hoặc hủy đăng ký (`/unregister`), Backend kiểm tra xung đột biển số hoặc `ALREADY_INACTIVE`, cập nhật bản ghi và ghi `AuditLog (UPDATE_VEHICLE | UNREGISTER_VEHICLE)`.

##### Ngoại lệ
- Trùng biển số xe `ACTIVE` $\rightarrow$ `409 DUPLICATE_PLATE`.
- Hủy xe đã `INACTIVE` $\rightarrow$ `409 ALREADY_INACTIVE`; `unregistered_date < registered_date` $\rightarrow$ `400 VALIDATION_ERROR`.

#### UC-37

##### Tác nhân
Ban Quản Trị (`ADMIN`), Kế toán (`ACCOUNTANT`).

##### Luồng xử lý chính
1. Hệ thống định kỳ hoặc kế toán kích hoạt tính phí tại `POST /api/v1/billing-periods/{id}/generate`.
2. Động cơ tính phí đếm toàn bộ xe `status = 'ACTIVE'` theo `household_id` và `vehicle_type`.
3. Với mỗi loại xe có số lượng `> 0`, động cơ duyệt danh sách `FeeType` (`calc_method = 'PER_VEHICLE'`), tính thành tiền, trừ miễn giảm và đưa vào `InvoiceItem` của hộ.

##### Ngoại lệ
- Khoản thu gửi xe chưa cấu hình `FeeRate` hiệu lực tại `period_month` hoặc đang `INACTIVE` $\rightarrow$ được bỏ qua không tạo dòng phí.

#### UC-38

##### Tác nhân
Ban Quản Trị (`ADMIN`), Kế toán (`ACCOUNTANT`).

##### Luồng xử lý chính
1. Tại tab `Chỉ số điện nước` trên `/billing` (`BillingPage.tsx`), Kế toán bấm nhập chỉ số công tơ, chọn kỳ thu, hộ gia đình, khoản thu và nhập chỉ số cũ/mới.
2. `POST /api/v1/utility-readings` kiểm tra tồn tại `Household`, `BillingPeriod` chưa `CLOSED`, `FeeType` có `calc_method` hợp lệ (`METERED`/`PER_INDEX`), không trùng cặp `(household, fee_type, period)`.
3. Xác định `unit_price` từ request hoặc `FeeRate` hiệu lực, tính `amount`, commit để DB sinh cột `consumption`, rồi ghi `AuditLog (CREATE_UTILITY_READING)` và trả `201 Created`.
4. Khi chỉnh sửa qua `PATCH /api/v1/utility-readings/{id}`, kiểm tra thêm chưa có `paid_amount > 0` trên hóa đơn của hộ trong kỳ trước khi tính lại `amount` và ghi `AuditLog (UPDATE_UTILITY_READING)`.

##### Ngoại lệ
- `current_index < previous_index` hoặc chọn khoản thu không phải `METERED`/`PER_INDEX` hoặc thiếu biểu giá khi không truyền `unit_price` $\rightarrow$ `400 VALIDATION_ERROR`.
- Kỳ đã chốt $\rightarrow$ `409 PERIOD_CLOSED`; hóa đơn hộ đã nộp tiền $\rightarrow$ `409 PERIOD_HAS_PAYMENTS`; trùng chỉ số kỳ $\rightarrow$ `409 DUPLICATE_READING`.

### Sơ đồ hoạt động

```mermaid
flowchart TD
    A[Ke toan gui POST utility-readings] --> B{Household va Period mo va FeeType METERED}
    B -- Khong --> C[Tra 404 hoac 400 VALIDATION_ERROR hoac 409 PERIOD_CLOSED]
    B -- Co --> D{Da co chi so trong ky chua}
    D -- Co --> E[Tra 409 DUPLICATE_READING]
    D -- Khong --> F[Lay unit_price hoac FeeRate hieu luc tinh amount]
    F --> G[Commit INSERT UtilityReading DB tinh consumption]
    G --> H[Ghi AuditLog CREATE_UTILITY_READING va tra 201 Created]
```

### Dữ liệu xử lý
- **`vehicles`**: `id`, `household_id` (`FK -> households.id`), `plate_number`, `vehicle_type` (`MOTORBIKE`, `CAR`, `BICYCLE`), `brand`, `color`, `status` (`ACTIVE`, `INACTIVE`), `registered_date`, `unregistered_date`, `created_at`, `updated_at`.
- **`utility_readings`**: `id`, `household_id`, `fee_type_id`, `billing_period_id` (`NOT NULL` trên `01_schema.sql`, `nullable=True` trên ORM `models/billing.py`), `previous_index`, `current_index`, `consumption` (`Computed`), `unit_price`, `amount`, `recorded_by`, `created_at`, `updated_at`.

### Hợp đồng API
Đường dẫn và phương thức tuân thủ [openapi.yaml](../../openapi.yaml) và [API_CONTRACT.md](../../API_CONTRACT.md); lưu ý riêng phản hồi `404 NOT_FOUND` (`POST /vehicles`, `POST /utility-readings`), `409 DUPLICATE_PLATE` (`PATCH /vehicles/{id}`) và `409 PERIOD_HAS_PAYMENTS` (`PATCH /utility-readings/{id}`) do router cài đặt chi tiết hơn khai báo trên `openapi.yaml`:
- `GET /api/v1/vehicles`: Quyền `ADMIN`, `ACCOUNTANT`; query `page`, `page_size`, `household_id`, `status`, `vehicle_type`, `plate_number`.
- `POST /api/v1/vehicles`, `PATCH /api/v1/vehicles/{id}`, `POST /api/v1/vehicles/{id}/unregister`: Quyền `ADMIN`.
- `GET /api/v1/utility-readings`, `POST /api/v1/utility-readings`, `PATCH /api/v1/utility-readings/{id}`: Quyền `ADMIN`, `ACCOUNTANT`.

### Thiết kế giao diện
- **Màn hình Phương tiện gửi xe (`/vehicles` — `VehiclesPage.tsx`)**: Lọc theo biển số (debounce), hộ gia đình, loại xe, trạng thái; bảng `PAGE_SIZE = 20`; 3 modal đăng ký, chỉnh sửa và hủy đăng ký (chỉ hiển thị nút tác vụ cho `ADMIN`).
- **Tab Chỉ số điện nước trên `/billing` (`BillingPage.tsx`)**: Bộ lọc theo kỳ thu, khoản thu, hộ gia đình; modal nhập mới và modal cập nhật chỉ số công tơ (`PAGE_SIZE = 20`).

### Tiêu chuẩn hoàn thành
- Toàn bộ `52` ca trong `test_us36_vehicles.py`, `31` ca trong `test_us37_parking_fee.py` và `30` ca trong `test_us38_utility_readings.py` (tổng `113` ca) đều `passed`.
- Xác nhận đồng bộ bộ lọc `plate_number` và `vehicle_type` trên `docs/openapi.yaml` (`df5a494`).

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
Chưa có phân hệ quản lý phương tiện, tính phí gửi xe và nhập chỉ số điện nước.

#### Nội dung mới
Triển khai `Vehicle` (`a9a69e4`, `23/11/2026`), khởi tạo động cơ tính phí gửi xe (`48e4091`, `24/11/2026`) và `UtilityReading` (`1a1ef22`, `24/11/2026`). Phiên bản `v1.0` này tồn tại các lỗi tích hợp: chuẩn hóa biển số chỉ bỏ dấu cách chưa bỏ `'-'` và `'.'`, thuộc tính `UtilityReading.apartment_code` tham chiếu nhầm `self.apartment` không tồn tại, thiếu kiểm tra `calc_method` công tơ và chưa chặn sửa chỉ số khi hóa đơn đã có thanh toán, kèm IP `AuditLog` chưa qua `sanitize_ip_address`.

### v1.1

#### Nội dung cũ
Lỗi trùng biến thể biển số khác dấu định dạng, sai thuộc tính `UtilityReading.apartment_code`, thiếu kiểm tra `METERED` và `PERIOD_HAS_PAYMENTS` (`BUG_BE_US_36_PLATE_NORM_02`, `BUG_BE_US_38_UTILITY_GUARD_03`).

#### Nội dung mới
Commit `e9be116` (`24/11/2026`) bổ sung `_canonical_plate`/`_sql_canonical_plate` cùng `sanitize_ip_address`; commit `b6aa5a4` (`24/11/2026`) sửa `UtilityReading.apartment_code` qua `household.occupancies`, bổ sung kiểm tra `calc_method in ("METERED", "PER_INDEX")` khi tạo và chặn `409 PERIOD_HAS_PAYMENTS` khi cập nhật.

### v1.2

#### Nội dung cũ
Chưa có giao diện Frontend cho quản lý phương tiện và nhập chỉ số công tơ.

#### Nội dung mới
Commit `4aafbcf` và `67dd10f` (`26/11/2026`) hoàn thiện `VehiclesPage.tsx` và tab `utilities` trong `BillingPage.tsx`; commit `df5a494` (`28/11/2026`) bổ sung tham số lọc `plate_number` và `vehicle_type` vào `docs/openapi.yaml`.

### v1.3

#### Nội dung cũ
Hóa đơn phát sinh khi hủy đăng ký hộ gia đình có thể làm kẹt biển số `ACTIVE` nếu không đóng phương tiện liên đới.

#### Nội dung mới
Đồng bộ quy trình ngừng quản lý hộ (`deactivate_household` ở `908061d`) tự động chuyển các `Vehicle` đang `ACTIVE` của hộ sang `INACTIVE` để giải phóng ràng buộc biển số.
