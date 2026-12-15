# Đặc tả cụm Danh mục Khoản thu

## Phiên bản hiện tại
v1.4

## Nội dung

### Người viết
Backend Developer, Frontend Developer

### Phạm vi tính năng
Cụm tính năng Danh mục Khoản thu (`US-12`, `US-13`) thuộc Sprint 1 (`13/10/2026 - 30/10/2026` theo `Plan.pdf`; triển khai trên Git từ `05/11/2026` kèm mở rộng liên kết nhà cung cấp tới `13/12/2026` và hệ thống hóa tài liệu hồi cứu khớp mã nguồn hiện tại), thiết lập từ điển các khoản phí bắt buộc làm đầu vào cho phân hệ cấu hình đơn giá và tính phí tự động ở Sprint 2–3.

- `US-12`: Quản lý danh mục khoản thu bắt buộc gồm danh sách phân trang/lọc (`GET /api/v1/fee-types`), khai báo mới (`POST /api/v1/fee-types`), xem chi tiết và cập nhật (`GET/PATCH /api/v1/fee-types/{id:int}`) cùng màn hình `/fee-catalog`.
- `US-13`: Ngừng áp dụng khoản thu (`POST /api/v1/fee-types/{id:int}/deactivate`) theo nguyên tắc không xóa cứng (`status = INACTIVE`) để bảo toàn toàn vẹn tham chiếu trên các kỳ tính phí lịch sử.

### Kiến trúc áp dụng
- **No Hard Delete + Immutability các trường lõi**: Danh mục `fee_types` chỉ chuyển trạng thái sang `INACTIVE` thông qua endpoint `deactivate`; khi cập nhật (`PATCH`), mã `code`, `fee_group`, `calc_method`, `vehicle_type`, `is_pass_through` không bị thay đổi nhằm giữ tính nhất quán cho lịch sử đơn giá và hóa đơn.
- **Explicit Null Unlinking (`model_fields_set`)**: Ở endpoint `PATCH /api/v1/fee-types/{id:int}`, trường `provider_id` sử dụng kiểm tra `"provider_id" in req.model_fields_set` để phân biệt giữa "không gửi trường" (giữ nguyên) và "gửi `provider_id: null`" (gỡ liên kết nhà cung cấp dịch vụ thu hộ).
- **Mở rộng xuyên Sprint trên cùng module**: Module `fee_types` giữ nguyên hợp đồng Sprint 1 và được bổ sung thêm quan hệ `current_unit_price` cùng nhánh endpoint `/rates` ở Sprint 2 (`US-14`), và liên kết đầy đủ tới bảng `service_providers` ở Sprint 3 (`US-39`).

### Công nghệ áp dụng
- **Backend**: FastAPI (`routers/fee_types.py`), Pydantic (`schemas/fee.py` với Enum `FeeGroup`, `CalcMethod`, `VehicleType`, `FeeCycle`, `FeeStatus`), SQLAlchemy ORM (`FeeType`, `FeeRate`, `ServiceProvider`, `AuditLog`).
- **Database**: Bảng `fee_types` (`code` unique, khóa ngoại `provider_id` $\rightarrow$ `service_providers.id`, `created_by` $\rightarrow$ `users.id`), `service_providers` (`id`, `name`, `service_type`, `is_active`), `audit_logs`.
- **Frontend**: `FeeCatalogPage.tsx` tại route `/fee-catalog`, `ApiClient` (`getFeeTypes`, `createFeeType`, `updateFeeType`, `deactivateFeeType`, `getServiceProviders`).

### Danh sách User Story

#### US-12

##### Mô tả nhu cầu
Kế toán và Quản trị viên cần định nghĩa, phân loại và cập nhật các khoản thu bắt buộc trong chung cư theo phương pháp tính, chu kỳ thu và tùy chọn thu hộ qua nhà cung cấp dịch vụ.

##### Tiêu chí nghiệm thu
- Cả `ADMIN` và `ACCOUNTANT` đều có quyền gọi `GET/POST/PATCH` trên `/api/v1/fee-types`; `TREASURER` và `RESIDENT` nhận `403 FORBIDDEN`.
- `GET /api/v1/fee-types` hỗ trợ lọc theo `status` (`ACTIVE`, `INACTIVE`), `fee_group` (`MANAGEMENT`, `PARKING`, `UTILITY`, `OTHER`), kiểm tra giá trị enum hợp lệ (`400 VALIDATION_ERROR`) và phân trang (`page`, `page_size`).
- `POST /api/v1/fee-types` chuẩn hóa và kiểm tra trùng `code` (`409 DUPLICATE_FEE_CODE`), bắt buộc có `vehicle_type` khi `calc_method == PER_VEHICLE`, kiểm tra `due_day` trong khoảng `1..31`, xác minh `provider_id` tồn tại và đang hoạt động (`provider.is_active == True`) trong `service_providers` nếu được truyền (`400 VALIDATION_ERROR`), bắt `IntegrityError` cạnh tranh, lưu bản ghi `FeeType`, ghi `AuditLog (CREATE_FEE_TYPE)` và trả `201 Created`.
- `PATCH /api/v1/fee-types/{id:int}` cho phép cập nhật `name`, `unit_label`, `provider_id`, `cycle`, `due_day`, `description`; kiểm tra tồn tại và đang `is_active == True` nếu `provider_id != null`, hỗ trợ đặt `provider_id = null` để gỡ liên kết nhà cung cấp khi `"provider_id" in req.model_fields_set` (khớp `nullable: true` trong `openapi.yaml`), và ghi `AuditLog (UPDATE_FEE_TYPE)`.
- Giao diện `/fee-catalog` (`FeeCatalogPage`) hỗ trợ `PAGE_SIZE = 50`, tìm kiếm/lọc theo nhóm phí và trạng thái, chỉ hiển thị nhà cung cấp `is_active = true` trong dropdown khi thêm/sửa khoản thu hộ, gửi `provider_id: null` khi bỏ chọn nhà cung cấp, và reset đầy đủ form tạo mới sau khi lưu thành công.

#### US-13

##### Mô tả nhu cầu
Kế toán và Quản trị viên cần ngừng áp dụng các khoản thu không còn thu nữa mà không làm hỏng dữ liệu hóa đơn và thống kê cũ.

##### Tiêu chí nghiệm thu
- `POST /api/v1/fee-types/{id:int}/deactivate` (`ADMIN`, `ACCOUNTANT`) trả `404 NOT_FOUND` nếu không tồn tại khoản thu.
- Chuyển `fee_type.status = "INACTIVE"` (nếu đang `ACTIVE`), giữ nguyên các thuộc tính khác và không dùng `DELETE FROM` trên `fee_types`.
- Thao tác mang tính idempotent: gọi lại trên khoản thu đã `INACTIVE` vẫn trả `200 OK` cùng bản ghi hiện tại; ở mỗi lần gọi endpoint, hệ thống đều ghi `AuditLog (DEACTIVATE_FEE)` lưu `old_value` và `new_value`.

### Đặc tả Use Case

#### UC-12

##### Tác nhân
Quản trị viên (`ADMIN`), Kế toán (`ACCOUNTANT`).

##### Luồng xử lý chính
1. Người dùng truy cập `/fee-catalog` (`FeeCatalogPage`); hệ thống nạp `GET /api/v1/fee-types` (`PAGE_SIZE = 50`) và `GET /api/v1/service-providers` để lấy `activeProviders`.
2. Khi tạo khoản thu mới (`Tạo khoản thu mới`): nhập `code`, `name`, chọn `fee_group`, `calc_method`, `vehicle_type` (nếu là `PER_VEHICLE`), `unit_label`, `cycle`, `due_day`, đánh dấu `is_pass_through` và chọn `provider_id` (tùy chọn).
3. `POST /api/v1/fee-types` xác minh `code` chưa tồn tại, kiểm tra `provider_id` tồn tại và đang `is_active`, tạo `FeeType` trạng thái `ACTIVE`, ghi `AuditLog (CREATE_FEE_TYPE)` và trả `201`. Frontend reset form về giá trị mặc định.
4. Khi sửa khoản thu: mở modal Sửa, chỉnh `name`, `unit_label`, `cycle`, `due_day`, `description`, hoặc chọn/gỡ chọn `provider_id` đối với khoản thu hộ; gửi `PATCH /api/v1/fee-types/{id:int}`. Backend xử lý `"provider_id" in req.model_fields_set` để xác thực nhà cung cấp đang `is_active` hoặc xóa liên kết về `NULL` và ghi `AuditLog (UPDATE_FEE_TYPE)`.

##### Ngoại lệ
- Trùng mã khoản thu `code` $\rightarrow$ `409 DUPLICATE_FEE_CODE`.
- `calc_method = PER_VEHICLE` nhưng thiếu `vehicle_type`, hoặc `provider_id` không tồn tại, hoặc `status`/`fee_group` lọc không hợp lệ $\rightarrow$ `400 VALIDATION_ERROR`.
- Khoản thu không tồn tại hoặc `{id}` không phải số nguyên $\rightarrow$ `404 NOT_FOUND`.

#### UC-13

##### Tác nhân
Quản trị viên (`ADMIN`), Kế toán (`ACCOUNTANT`).

##### Luồng xử lý chính
1. Trên dòng khoản thu đang ở trạng thái `ACTIVE` tại `FeeCatalogPage`, người dùng chọn `Ngừng áp dụng` và xác nhận hộp thoại.
2. Frontend gửi `POST /api/v1/fee-types/{id:int}/deactivate`.
3. Backend tìm bản ghi theo `id`; cập nhật `status = "INACTIVE"`, ghi `AuditLog (DEACTIVATE_FEE)` ở mọi lần gọi (kể cả khi trạng thái cũ đã là `INACTIVE`), commit và trả `200 OK` (`FeeType`).
4. Giao diện tải lại bảng và hiển thị badge `INACTIVE`.

##### Ngoại lệ
- Khoản thu không tồn tại $\rightarrow$ `404 NOT_FOUND`.
- Vai trò `TREASURER` hoặc `RESIDENT` gọi API $\rightarrow$ `403 FORBIDDEN`.

### Sơ đồ hoạt động

```mermaid
flowchart TD
    A[ADMIN hoac ACCOUNTANT mo modal Khoan thu] --> B{Thao tac Tao hay Sua}
    B -- Tao moi --> C[POST api v1 fee-types]
    C --> D{Trung code}
    D -- Co --> E[Tra 409 DUPLICATE_FEE_CODE]
    D -- Khong --> F{provider_id hop le neu co}
    F -- Khong --> G[Tra 400 VALIDATION_ERROR]
    F -- Co --> H[Luu FeeType ACTIVE va ghi AuditLog CREATE_FEE_TYPE]
    B -- Sua --> I[PATCH api v1 fee-types id]
    I --> J{provider_id co trong model_fields_set}
    J -- Gia tri null --> K[Go lien ket provider_id thanh NULL]
    J -- Co ID --> L[Kiem tra service_providers va cap nhat]
    J -- Khong truyen --> M[Giu nguyen provider_id hien tai]
    K --> N[Ghi AuditLog UPDATE_FEE_TYPE va tra 200 OK]
    L --> N
    M --> N
```

### Dữ liệu xử lý
- **`fee_types`**: `id`, `code` (`String(50)`, unique), `name`, `fee_group` (`MANAGEMENT`, `PARKING`, `UTILITY`, `OTHER`), `calc_method` (`PER_M2`, `PER_HOUSEHOLD`, `PER_PERSON`, `PER_VEHICLE`, `METERED`), `unit_label`, `vehicle_type` (`MOTORBIKE`, `CAR`, `BICYCLE`, nullable), `is_pass_through` (`Boolean`), `provider_id` (FK `service_providers.id`, nullable), `cycle` (`MONTHLY`, `QUARTERLY`, `YEARLY`), `due_day` (`1..31`), `status` (`ACTIVE`, `INACTIVE`), `description`, `created_by` (FK `users.id`), `created_at`, `updated_at`.
- **`service_providers`**: `id`, `name`, `service_type` (`ELECTRIC`, `WATER`, `INTERNET`, `OTHER`), `contact`, `is_active`.

### Hợp đồng API
Tuân thủ đặc tả tại [docs/openapi.yaml](../../openapi.yaml) và [docs/API_CONTRACT.md](../../API_CONTRACT.md):
- `GET /api/v1/fee-types` (`ADMIN`, `ACCOUNTANT`): Query `page`, `page_size`, `status`, `fee_group` $\rightarrow$ `200 OK` `FeeTypePage`.
- `POST /api/v1/fee-types` (`ADMIN`, `ACCOUNTANT`): Body `FeeTypeCreate` $\rightarrow$ `201 Created` `FeeType`; `409 DUPLICATE_FEE_CODE`, `400 VALIDATION_ERROR`.
- `GET /api/v1/fee-types/{id:int}` (`ADMIN`, `ACCOUNTANT`): Trả `200 OK` `FeeType`; `404 NOT_FOUND`.
- `PATCH /api/v1/fee-types/{id:int}` (`ADMIN`, `ACCOUNTANT`): Body `FeeTypeUpdate` (`provider_id` `nullable: true`) $\rightarrow$ `200 OK` `FeeType`; `404 NOT_FOUND`, `400 VALIDATION_ERROR`.
- `POST /api/v1/fee-types/{id:int}/deactivate` (`ADMIN`, `ACCOUNTANT`): Trả `200 OK` `FeeType`; `404 NOT_FOUND`.

### Thiết kế giao diện
- **Trang Danh mục Khoản thu (`/fee-catalog` — `FeeCatalogPage.tsx`)**: Quyền truy cập `RoleRoute` `['ADMIN', 'ACCOUNTANT']`.
- Bảng danh sách khoản thu hiển thị mã, tên, nhóm phí, phương pháp tính, đơn vị, kỳ thu/hạn nộp, thẻ `Thu hộ` kèm tên nhà cung cấp tra từ `providerMap`, đơn giá hiện hành (`current_unit_price` từ `US-14`), trạng thái `ACTIVE`/`INACTIVE`.
- Bộ lọc trạng thái (`statusFilter`), lọc nhóm phí (`groupFilter`), tìm kiếm từ khóa cục bộ trên trang (`searchKw`), phân trang `PAGE_SIZE = 50`.
- Modal thêm mới (`Tạo khoản thu mới`, `addModalOpen`) reset toàn bộ 11 trường form về mặc định khi thành công; modal chỉnh sửa (`editModalOpen`) hỗ trợ bỏ chọn nhà cung cấp gửi `provider_id: null`; cả hai modal chỉ hiển thị nhà cung cấp đang hoạt động (`activeProviders`); nút `Đơn giá` mở `RatesModal` (mở rộng từ Sprint 2 `US-14`).

### Tiêu chuẩn hoàn thành
- 100% tiêu chí `AC-12.x`, `AC-13.x` vượt qua kiểm thử tại `test_us12_fee_catalog.py`, `test_us13_deactivate_fee.py` và `test_advanced_testing_sprint1.py`.
- Xác nhận đối chiếu route và method chuẩn theo `docs/openapi.yaml` qua `test_contract_drift.py`, và kiểm chứng `provider_id` (`nullable: true`) trong `docs/openapi.yaml` cùng bộ kiểm thử `test_us12_fee_catalog.py`.
- Bảo đảm No Hard Delete và TypeScript không có lỗi biên dịch.

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
- Chưa có đặc tả và thiết kế triển khai cho danh mục khoản thu (`US-12`) và ngừng áp dụng khoản thu (`US-13`).

#### Nội dung mới
- Thiết lập đặc tả nghiệp vụ và kiến trúc Backend ban đầu cho `US-12` và `US-13` (`models/fee.py`, `schemas/fee.py`, `routers/fee_types.py`).
- Định nghĩa mô hình `FeeType`, bộ enum chuẩn (`FeeGroup`, `CalcMethod`, `VehicleType`, `FeeCycle`, `FeeStatus`), cụm endpoint `/api/v1/fee-types` kèm quy tắc không xóa cứng (`status = INACTIVE`) và ghi nhận `AuditLog`.

### v1.1

#### Nội dung cũ
- Tham số `{id}` trên các đường dẫn `/api/v1/fee-types/{id}` chưa ép kiểu `:int`.

#### Nội dung mới
- Xử lý `BUG_BE_US_30_INT_PATH_02`: bổ sung converter `{id:int}` cho toàn bộ route `/api/v1/fee-types/{id:int}` trong `routers/fee_types.py` để chuẩn hóa kiểm tra tham số đường dẫn.

### v1.2

#### Nội dung cũ
- Giao diện quản lý danh mục khoản thu mới dừng ở bản phác thảo giao diện cục bộ dùng dữ liệu mẫu ban đầu, chưa kết nối API Backend và chưa có lớp kiểm soát vai trò tuyến đường.

#### Nội dung mới
- Xây dựng trang `FeeCatalogPage` (`/fee-catalog`) kết nối thực tế với API `/api/v1/fee-types` qua `ApiClient` và bảo vệ tuyến bằng `RoleRoute(['ADMIN', 'ACCOUNTANT'])`.

### v1.3

#### Nội dung cũ
- `POST/PATCH /api/v1/fee-types` chưa kiểm tra `provider_id` tồn tại trong `service_providers` và thiếu bắt `IntegrityError` khi trùng mã khoản thu.
- Giao diện chưa hiển thị cột thu hộ `is_pass_through`, đơn giá hiện hành và kích thước trang còn nhỏ.

#### Nội dung mới
- Xử lý `BUG_BE_US_12_PROVIDER_VALIDATION_05`: bổ sung model `ServiceProvider` cùng khóa ngoại `ForeignKey("service_providers.id")` cho `FeeType.provider_id`, xác minh `provider_id` tồn tại trong `service_providers`, chuẩn hóa `sanitize_ip_address` và bắt `IntegrityError` trả `409 DUPLICATE_FEE_CODE`.
- Mở rộng `current_unit_price` cùng nhánh endpoint đơn giá (`US-14`), nâng cấp `FeeCatalogPage` với `PAGE_SIZE = 50`, cột `is_pass_through` và nút quản lý biểu giá `RatesModal`.

### v1.4

#### Nội dung cũ
- Giao diện `/fee-catalog` hiển thị cả nhà cung cấp đã ngừng hoạt động (`is_active = false`), không gửi `provider_id: null` khi gỡ liên kết nhà cung cấp và không reset toàn bộ trường form sau khi tạo mới.
- Kiểm tra `provider_id` ở Backend mới dừng ở mức kiểm tra tồn tại mà chưa kiểm tra `provider.is_active == True`; `PATCH /api/v1/fee-types/{id:int}` dùng `if req.provider_id is not None:` nên bỏ qua yêu cầu đặt `provider_id = null`, đồng thời `docs/openapi.yaml` chưa khai báo `nullable: true` cho `FeeTypeUpdate.provider_id`.

#### Nội dung mới
- Liên kết danh sách nhà cung cấp dịch vụ thu hộ (mở rộng `US-39`) trên UI và nâng cấp điều kiện kiểm tra ở Backend thành `if not provider or not provider.is_active:` để chặn gắn nhà cung cấp đã ngừng hoạt động.
- Xử lý `BUG_FE_US_12_FEE_CATALOG_FORM_01`: lọc dropdown theo `activeProviders` (`is_active`), chủ động gửi `provider_id: null` khi gỡ chọn và reset toàn bộ 11 state form tạo mới sau khi lưu thành công.
- Xử lý `BUG_BE_US_12_UNLINK_PROVIDER_02`: sử dụng `"provider_id" in req.model_fields_set` để xử lý gỡ liên kết về `NULL`, bổ sung `nullable: true` trong `docs/openapi.yaml`, kèm rà soát đồng bộ đặc tả với CSDL và kết quả kiểm thử liên thông trước nghiệm thu Sprint 1.
