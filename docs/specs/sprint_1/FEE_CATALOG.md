# Đặc tả cụm Danh mục Khoản thu

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Người viết
Backend Developer, Frontend Developer

### Phạm vi tính năng
Cụm tính năng Danh mục Khoản thu (`US-12`, `US-13`) thuộc Sprint 1 (`13/10/2026 - 30/10/2026`), thiết lập từ điển các khoản thu hợp lệ làm nền cho cấu hình biểu giá, kỳ thu bắt buộc và thu hộ tiện ích ở các Sprint sau.

- `US-12`: Quản lý danh mục khoản thu gồm tra cứu phân trang/lọc (`GET /api/v1/fee-types`), khai báo khoản thu mới (`POST /api/v1/fee-types`), xem chi tiết và cập nhật (`GET/PATCH /api/v1/fee-types/{id}`), phân biệt khoản thu bắt buộc (`is_mandatory = true`) với khoản đóng góp tự nguyện (`AC-12.1`) và tách rõ khoản thu hộ tiện ích (`is_pass_through = true` / `calc_method = METERED`) ra ngoài kỳ thu phí quản lý (`D-14`, `AC-39.1`).
- `US-13`: Chỉnh sửa khoản thu cho kỳ chưa phát hành và ngừng áp dụng khoản thu (`POST /api/v1/fee-types/{id}/deactivate`) theo nguyên tắc **No Hard Delete** (`status = INACTIVE`) để bảo toàn toàn vẹn dữ liệu lịch sử hóa đơn/biên lai.

*(Các trường `calc_method`, `cycle`, `due_day` được khai báo sẵn trên `FeeTypeCreate` theo [openapi.yaml](../../openapi.yaml); còn nghiệp vụ cấu hình đơn giá theo ngày hiệu lực/bậc thang `US-14`, theo dõi quá hạn theo chu kỳ `US-15` và chính sách miễn giảm `US-16` thuộc phạm vi Sprint 2 trong [FEE_RATES_EXEMPTIONS.md](../sprint_2/FEE_RATES_EXEMPTIONS.md)).*

### Kiến trúc áp dụng
- **No Hard Delete (`AGENTS.md` / `openapi.yaml`)**: Tuân thủ quy tắc bảo toàn lịch sử nghiêm ngặt — hệ thống hoàn toàn không có nút xóa hay endpoint `DELETE /fee-types/{id}`; mọi thao tác ngừng sử dụng chỉ thực hiện qua chức năng *Ngừng áp dụng* (`POST /deactivate` $\rightarrow$ `INACTIVE`).
- **Quy tắc cơ cấu Phí vệ sinh (`D-07`)**: Phí vệ sinh nằm trong phí dịch vụ, không tạo khoản thu riêng; chỉ cấu hình thành khoản riêng khi có chủ trương của `BQT` và do `ACCOUNTANT` trực tiếp cấu hình.
- **Immutability khi đã phát sinh chứng từ (`FEE_TYPE_IN_USE`)**: Khi khoản thu đã gắn giấy báo hoặc hóa đơn thu hộ, chặn thay đổi `code` và `calc_method` (`409 FEE_TYPE_IN_USE`).
- **Tách luồng Thu hộ & Liên kết Nhà cung cấp (`D-14`)**: Khoản thu có `is_pass_through = true` hoặc `calc_method = METERED` chỉ vận hành trên luồng thu hộ tiện ích tách biệt ngoài kỳ thu bắt buộc; khi cập nhật `PATCH` cho phép gỡ liên kết `provider_id = null` tường minh và kiểm tra nhà cung cấp mới phải đang `is_active = true`.
- **Phân quyền SoD (`AC-12..13`)**: **`ACCOUNTANT`** thao tác tạo/sửa/ngừng áp dụng; **`BQT`** chỉ có quyền xem (`GET`).

### Công nghệ áp dụng
- **Backend**: Python, FastAPI, Pydantic (`FeeGroup`, `CalcMethod`, `VehicleType`, `FeeCycle`, `FeeStatus`), SQLAlchemy ORM (`FeeType`, `ServiceProvider`, `AuditLog`).
- **Database**: PostgreSQL 15+ (`fee_types` có `is_mandatory`, `code` `UNIQUE` ở CSDL và kiểm tra duy nhất `name` ở tầng ứng dụng; `service_providers`; `audit_logs`).
- **Frontend**: React, TypeScript, trang Danh mục Khoản thu (`/fee-catalog`).

### Danh sách User Story

#### US-12

##### Mô tả nhu cầu
Kế toán (`ACCOUNTANT`) cần tạo khoản thu kèm mã, tên duy nhất và phân loại rõ bắt buộc hay tự nguyện, còn `BQT` cần xem danh mục để giám sát cơ cấu thu của tòa nhà.

##### Tiêu chí nghiệm thu
- `AC-12.1`: Phân biệt rõ khoản thu bắt buộc (`is_mandatory = true`) với khoản vận động tự nguyện (`EP-10`), áp dụng quy tắc Phí vệ sinh (`D-07`); `GET/POST/PATCH /api/v1/fee-types` kiểm soát chặt phân quyền (`ACCOUNTANT` tạo/sửa, `BQT` chỉ xem; vai trò khác nhận `403 FORBIDDEN`).
- `AC-12.2`: Mã `code` và tên `name` không được trùng (`409 DUPLICATE_FEE_CODE`, `409 DUPLICATE_FEE_NAME`); nếu `calc_method = PER_VEHICLE` bắt buộc có `vehicle_type`; nếu gắn `provider_id` phải thuộc nhà cung cấp tồn tại và đang `is_active = true`; ghi `AuditLog (CREATE_FEE_TYPE)`.
- `AC-12.3`: Các khoản tự nguyện không đưa vào kỳ thu bắt buộc (`EP-03`) mà thu qua đợt vận động ở phân hệ Quỹ tự nguyện (`EP-10`).

#### US-13

##### Mô tả nhu cầu
Kế toán cần chỉnh sửa thông tin khoản thu hoặc ngừng áp dụng các khoản thu không còn thu mà vẫn bảo toàn dữ liệu hóa đơn, đơn giá và biên lai các kỳ trước.

##### Tiêu chí nghiệm thu
- `AC-13.1`..`AC-13.2`: Cho phép chỉnh sửa thông tin khoản thu đang `ACTIVE` cho kỳ chưa phát hành kèm `AuditLog (UPDATE_FEE_TYPE)` (chặn sửa bản ghi `INACTIVE` với `409 ALREADY_INACTIVE`); chặn sửa `code`, `calc_method` khi đã phát sinh giấy báo hoặc hóa đơn thu hộ (`409 FEE_TYPE_IN_USE`), và chỉ cung cấp duy nhất thao tác *Ngừng áp dụng* (không tồn tại nút xóa hay chức năng xóa cứng nào trên giao diện và API).
- `AC-13.3`..`AC-13.4`: `POST /api/v1/fee-types/{id}/deactivate` (`ACCOUNTANT`) chuyển `status = "INACTIVE"` (không dùng `DELETE FROM`), từ chối nếu đã `INACTIVE` trước đó (`409 ALREADY_INACTIVE`), không đưa vào kỳ thu mới và ghi `AuditLog (DEACTIVATE_FEE)`.
- `AC-13.5`: Mọi hóa đơn và biên lai của các kỳ trước giữ nguyên toàn bộ snapshot đơn giá, số lượng và số tiền đã lập (`unit_price`, `quantity`, `gross_amount`, `net_amount`, `description`). *(Trong `v1.0`, trường tên khoản thu và đơn vị tính hiển thị theo danh mục `fee_types`, hạn chế sửa tên sau khi phát sinh chứng từ và lộ trình bổ sung snapshot tên được quản lý tại [TECHNICAL_DEBT.md](../../TECHNICAL_DEBT.md) — `TD-06`).*

### Đặc tả Use Case

#### UC-12

##### Tác nhân
Kế toán (`ACCOUNTANT`), Ban quản trị (`BQT` — chỉ xem).

##### Luồng xử lý chính
1. Người dùng truy cập `/fee-catalog`, hệ thống tải danh sách khoản thu phân trang (`PAGE_SIZE = 50`) và tải danh sách nhà cung cấp đang hoạt động theo chế độ *non-blocking* (do cụm nhà cung cấp thuộc Sprint 3 `US-39`).
2. `ACCOUNTANT` mở form tạo khoản thu, nhập `code`, `name`, `fee_group`, `calc_method`, `vehicle_type` (nếu là `PER_VEHICLE`), `unit_label`, `is_mandatory`, `is_pass_through`, `provider_id` (tùy chọn), `cycle`, `due_day`, `description`.
3. Backend chuẩn hóa và xác minh không trùng `code` và `name` (so sánh không phân biệt hoa thường), xác minh `provider_id` hợp lệ và đang `is_active = true`, lưu bản ghi `FeeType (ACTIVE)`, ghi `AuditLog (CREATE_FEE_TYPE)` và trả `201 Created`.
4. Khi cập nhật (`PATCH /fee-types/{id}`): cho phép sửa thông tin hoặc gỡ liên kết `provider_id = null`; nếu khoản thu đã phát sinh hóa đơn/thu hộ mà thay đổi `code` hoặc `calc_method` thì chặn `409 FEE_TYPE_IN_USE`; ghi `AuditLog (UPDATE_FEE_TYPE)`.

##### Ngoại lệ
- Chưa xác thực $\rightarrow$ `401 UNAUTHENTICATED`; vai trò không có quyền (`BQT` khi ghi, `ADMIN`, `TREASURER`, `RESIDENT`) $\rightarrow$ `403 FORBIDDEN` kèm `AuditLog (ACCESS_DENIED)`.
- Trùng `code` $\rightarrow$ `409 DUPLICATE_FEE_CODE`; trùng `name` $\rightarrow$ `409 DUPLICATE_FEE_NAME`.
- Sửa `code`/`calc_method` của khoản thu đã phát sinh giao dịch $\rightarrow$ `409 FEE_TYPE_IN_USE`.
- Thiếu `vehicle_type` khi `PER_VEHICLE` (kể cả khi `PATCH` đổi `calc_method -> PER_VEHICLE` nhưng khoản thu chưa có `vehicle_type`), tổ hợp vô lý (`METERED` nhưng `is_pass_through = false`, hoặc `is_mandatory = false` đi kèm `is_pass_through = true`/`METERED`), tên/mã rỗng, sai enum hoặc gắn `provider_id` không tồn tại/ngừng hoạt động $\rightarrow$ `400 VALIDATION_ERROR`.
- Không tìm thấy khoản thu $\rightarrow$ `404 NOT_FOUND`.

#### UC-13

##### Tác nhân
Kế toán (`ACCOUNTANT`).

##### Luồng xử lý chính
1. Tại danh sách khoản thu, `ACCOUNTANT` chọn thao tác *Ngừng áp dụng* trên khoản thu đang `ACTIVE` và xác nhận.
2. Client gửi `POST /api/v1/fee-types/{id}/deactivate`.
3. Backend kiểm tra khoản thu tồn tại và đang `ACTIVE`, cập nhật `status = "INACTIVE"`, ghi `AuditLog (DEACTIVATE_FEE)`, commit và trả `200 OK` (`FeeType`).
4. Màn hình cập nhật trạng thái `INACTIVE` trên bảng dữ liệu.

##### Ngoại lệ
- Khoản thu không tồn tại $\rightarrow$ `404 NOT_FOUND`.
- Khoản thu đã ở trạng thái `INACTIVE` $\rightarrow$ `409 ALREADY_INACTIVE`.
- `BQT`, `ADMIN`, `TREASURER` hoặc `RESIDENT` gọi endpoint ghi/ngừng áp dụng $\rightarrow$ `403 FORBIDDEN`.

### Sơ đồ hoạt động

```mermaid
flowchart TD
    A[ACCOUNTANT thao tac Khoan thu] --> B{Loai thao tac}
    B -- Tao moi POST --> C{Trung code hoac name}
    C -- Co --> D[409 DUPLICATE_FEE_CODE / DUPLICATE_FEE_NAME]
    C -- Khong --> E[Kiem tra vehicle_type va provider_id active -> Luu ACTIVE + AuditLog]
    B -- Sua PATCH --> F{Da phat sinh hoa don ma sua code/calc_method}
    F -- Co --> G[409 FEE_TYPE_IN_USE]
    F -- Khong --> H[Cap nhat, ho tro provider_id null + AuditLog]
    B -- Ngung ap dung --> I{Dang ACTIVE}
    I -- Khong --> J[409 ALREADY_INACTIVE]
    I -- Co --> K[Chuyen INACTIVE + AuditLog]
```

### Dữ liệu xử lý
- **`fee_types`**: `id`, `code` (`UNIQUE` tầng CSDL), `name` (kiểm tra duy nhất ở tầng ứng dụng theo `AC-12.2`), `fee_group` (`MANAGEMENT`, `PARKING`, `UTILITY`, `OTHER`), `calc_method` (`PER_M2`, `PER_HOUSEHOLD`, `PER_PERSON`, `PER_VEHICLE`, `METERED`), `unit_label`, `vehicle_type` (`MOTORBIKE`, `CAR`, `BICYCLE`, nullable), `is_mandatory` (`Boolean`, default `true`), `is_pass_through` (`Boolean`, default `false`), `provider_id` (FK `service_providers.id`, nullable), `cycle` (`MONTHLY`, `QUARTERLY`, `YEARLY`, default `MONTHLY`), `due_day` (`1..31`, nullable), `status` (`ACTIVE`, `INACTIVE`, default `ACTIVE`), `description` (nullable), `created_by` (nullable), `created_at`, `updated_at`.
- **`service_providers`**: `id`, `name`, `service_type` (`ELECTRIC`, `WATER`, `INTERNET`, `OTHER`), `contact`, `is_active`.

### Hợp đồng API
Tuân thủ đầy đủ đặc tả tại [docs/openapi.yaml](../../openapi.yaml):
- `GET /api/v1/fee-types` (`BQT`, `ACCOUNTANT`): Query `page`, `page_size`, `status`, `fee_group` $\rightarrow$ `200 OK` `FeeTypePage`.
- `POST /api/v1/fee-types` (`ACCOUNTANT`): `FeeTypeCreate` $\rightarrow$ `201 Created` `FeeType`; `400 VALIDATION_ERROR`, `409 DUPLICATE_FEE_CODE`, `DUPLICATE_FEE_NAME`.
- `GET /api/v1/fee-types/{id}` (`BQT`, `ACCOUNTANT`): `200 OK` `FeeType`; `404 NOT_FOUND`.
- `PATCH /api/v1/fee-types/{id}` (`ACCOUNTANT`): `FeeTypeUpdate` (`code`, `name`, `calc_method`, `unit_label`, `provider_id` `nullable: true`, `cycle`, `due_day`, `description`) $\rightarrow$ `200 OK` `FeeType`; `400 VALIDATION_ERROR`, `404 NOT_FOUND`, `409 FEE_TYPE_IN_USE`, `DUPLICATE_FEE_CODE`, `DUPLICATE_FEE_NAME`.
- `POST /api/v1/fee-types/{id}/deactivate` (`ACCOUNTANT`): `200 OK` `FeeType`; `404 NOT_FOUND`, `409 ALREADY_INACTIVE`.

### Thiết kế giao diện
- **Trang Danh mục Khoản thu (`/fee-catalog` — `FeeCatalogPage`)**: Bảo vệ tuyến cho `ACCOUNTANT` (đọc/ghi) và `BQT` (chỉ xem — ẩn các nút Tạo mới, Sửa, Ngừng áp dụng).
- Bảng khoản thu (`PAGE_SIZE = 50`) hiển thị mã, tên, nhóm phí, phương pháp tính, đơn vị, tính chất bắt buộc (`is_mandatory`), thông tin thu hộ (`is_pass_through` + nhà cung cấp), chu kỳ/hạn nộp, đơn giá hiện hành (tham chiếu từ Sprint 2) và trạng thái `ACTIVE`/`INACTIVE`, kèm lọc theo nhóm phí, trạng thái và tìm kiếm từ khóa.
- Form Tạo mới (`FeeTypeCreate`: không gửi `provider_id` nếu không chọn) và Form Chỉnh sửa (`FeeTypeUpdate`: cho phép bỏ chọn nhà cung cấp để gửi tường minh `provider_id: null`), chỉ liệt kê nhà cung cấp `is_active = true` khi khoản thu có `is_pass_through = true` và làm sạch form sau khi tạo mới.

### Tiêu chuẩn hoàn thành
- Đạt 100% `AC-12.1..12.3`, `AC-13.1..13.5` qua unit/integration tests trên `pytest` và đối chiếu [openapi.yaml](../../openapi.yaml).
- Bảo đảm No Hard Delete, `BQT` chỉ có quyền xem (`403` khi gọi `POST`/`PATCH`/`deactivate`) và không còn chi tiết lạc Sprint 2 trong tài liệu Sprint 1.

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0..v1.4

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Mô hình `FeeType` | Chưa có đặc tả danh mục khoản thu | Khởi tạo đặc tả `US-12`, `US-13` (giai đoạn đầu gộp quyền `ADMIN` và `ACCOUNTANT`) | `US-12`, `US-13` |
| Liên kết `provider_id` | Chưa kiểm tra trạng thái nhà cung cấp | Kiểm tra `is_active = true` và hỗ trợ `provider_id: null` để gỡ liên kết | `US-12`, `D-14` |
| `POST /deactivate` | Trả `200` khi gọi lặp trên bản ghi đã ngừng | Khởi tạo hành vi idempotent không báo xung đột | `US-13` |
| Phạm vi `US-14` | Chưa tách phần cấu hình đơn giá | Trộn chi tiết `RatesModal` (`US-14`) vào tài liệu Sprint 1 | `US-14` |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| RBAC | Cả `ADMIN` và `ACCOUNTANT` đều có quyền ghi | `ACCOUNTANT` thao tác ghi; `BQT` chỉ xem | `CR-BE-01`, `CR-FE-01` |
| `fee_types.is_mandatory` | Thiếu trường phân loại bắt buộc/tự nguyện | Bổ sung `is_mandatory` phân biệt với quỹ tự nguyện | `CR-DB-01`, `CR-BE-01`, `CR-FE-01` |
| Quy tắc `D-07` | Chưa ghi quy tắc cơ cấu Phí vệ sinh | Phí vệ sinh thuộc phí dịch vụ trừ khi `BQT` có chủ trương tách | `D-07` |
| Mã lỗi xung đột | Thiếu `DUPLICATE_FEE_NAME`, `FEE_TYPE_IN_USE`, `ALREADY_INACTIVE` | Bổ sung đủ 3 mã lỗi `409` cho tạo/sửa/ngừng áp dụng | `CR-BE-01`, `CR-FE-01` |
| Phạm vi schema | Chưa tách rõ trường tạo mới và cập nhật | Phân biệt trường `FeeTypeCreate` và `FeeTypeUpdate` | `CR-BE-01`, `CR-FE-01` |
| Ràng buộc duy nhất | Chưa nêu rõ nơi kiểm tra `code` vs `name` | `code` `UNIQUE` tầng CSDL; `name` kiểm tra ở tầng ứng dụng | `CR-DB-01`, `CR-BE-01` |
| `service-providers` | Chưa ghi chế độ nạp danh mục nhà cung cấp | Tải `service-providers` non-blocking (thuộc Sprint 3) | `CR-FE-01`, `US-39` |
| Tách thu hộ `D-14` | Chưa nêu rõ ranh giới thu hộ tiện ích | `is_pass_through`/`METERED` tách khỏi kỳ thu bắt buộc | `D-14` |
| Phạm vi Sprint 2 | Lẫn `RatesModal` (`US-14`) và biến state nội bộ | Đã gỡ; tách `US-14`, `US-15..16` về `FEE_RATES_EXEMPTIONS.md` | `US-14`, `US-15..16` |
| `API_CONTRACT.md` | Tham chiếu `docs/API_CONTRACT.md` | Đã gỡ; tham chiếu `docs/openapi.yaml` | `CR-BE-01` |
