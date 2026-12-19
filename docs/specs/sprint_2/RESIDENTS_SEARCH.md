# Đặc tả cụm Nhân khẩu Tìm kiếm

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Người viết
Backend Developer, Frontend Developer

### Phạm vi tính năng
Cụm tính năng Nhân khẩu và Tìm kiếm (`US-04`, `US-05`, `US-06`, `US-23`) thuộc Sprint 2 (`02/11/2026 - 13/11/2026`), bảo đảm nhập dữ liệu hàng loạt từ Excel qua quy trình **2 bước Xem trước $\rightarrow$ Xác nhận ACID**, quản lý nhân khẩu chuẩn hóa nơi thường trú/CCCD/Chủ hộ, ngừng theo dõi/xóa mềm có truy vết và tìm kiếm nhanh đa thực thể qua Omnibox tuân thủ bảo mật PII (`NFR-011`).

- `US-04`: Xem trước kết quả kiểm tra tệp `.xlsx` (`POST /api/v1/import/excel/preview` theo biểu mẫu [DOC-01_MAU_IMPORT_CU_DAN.xlsx](../../DOC-01_MAU_IMPORT_CU_DAN.xlsx)) trước khi nhập chính thức (`POST /api/v1/import/excel`) trong một giao dịch ACID; rollback hoàn toàn nếu có lỗi (`422 IMPORT_FAILED`) hoặc mất kết nối (`AC-04.4`).
- `US-05`: Thêm mới và cập nhật thông tin nhân khẩu trong Hộ đang hoạt động (`permanent_address` bắt buộc, `no_cccd_reason` cho trẻ nhỏ chưa cấp định danh theo `D-08`), ràng buộc mỗi Hộ tối đa 1 Chủ hộ đang hoạt động, chống trùng CCCD toàn hệ thống kèm Mã căn hộ đối chiếu (`AC-05.2`).
- `US-06`: Tra cứu chi tiết, lọc nhân khẩu theo trạng thái cư trú (`THUONG_TRU`, `TAM_VANG`, `DA_CHUYEN_DI`, `DA_QUA_DOI`), chỉnh sửa kể cả Chủ hộ và ngừng theo dõi/xóa mềm nhân khẩu không phải Chủ hộ (`is_deleted = True`, `CANNOT_DELETE_HEAD`). *(Biên xử lý chủ hộ độc thân `1` nhân khẩu ghi nhận tại [TECHNICAL_DEBT.md](../../TECHNICAL_DEBT.md) — `TD-02`).*
- `US-23`: Thanh tìm kiếm đa tiêu chí Omnibox (`GET /api/v1/search`) không dấu tiếng Việt trong tối đa `1` giây (`AC-23.1`, `AC-23.2`), phân tách phạm vi dữ liệu giữa `BQT` (`HOUSEHOLD`, `APARTMENT`, `RESIDENT`, `VEHICLE`, `FEE_TYPE`) và `ACCOUNTANT` (chỉ `HOUSEHOLD` theo Mã căn hộ/tên chủ hộ, `APARTMENT`, `FEE_TYPE`; không tra CCCD hay nhân khẩu cá nhân theo `AC-23.5`, `NFR-011`).

### Kiến trúc áp dụng
- **Two-Step Preview & Atomic ACID Import**: Endpoint xem trước kiểm tra cấu trúc cột, diện tích `> 0`, địa chỉ căn hộ/nơi thường trú, trùng Mã căn hộ/hộ/CCCD và quy tắc miễn CCCD trẻ nhỏ (`D-08`) mà không ghi DB (`ImportPreviewResult`); khi xác nhận nhập chính thức, toàn bộ `Apartment`, `Household`, `ApartmentOccupancy`, tài khoản `User (RESIDENT)`, `Resident` và `AuditLog (IMPORT_EXCEL)` chỉ commit khi sạch 100% lỗi (`rollback()` hoàn toàn khi có lỗi hoặc gián đoạn kết nối).
- **Strict SoD & Privacy Boundary (`Ma trận R6/R14`, `NFR-011`)**: Thẩm quyền quản lý và tra cứu chi tiết nhân khẩu/import thuộc riêng **`BQT`** (`ADMIN` và `ACCOUNTANT` bị chặn `403 FORBIDDEN` tại `/households/{id}/residents`, `/residents/*` và `/import/excel*`); chỉ `BQT` mới bật được cờ `include_deleted = True`.
- **Unaccented Scored Search (`US-23`)**: `GET /api/v1/search` chỉ mở cho **`BQT` và `ACCOUNTANT`**, hỗ trợ tìm không dấu tiếng Việt & không phân biệt hoa/thường trên tối đa `1.000` hộ / `5.000` nhân khẩu (`<= 1` giây), chuẩn hóa biển số xe cho `BQT`, và lọc chặt tập thực thể trả về cho `ACCOUNTANT` để không lộ PII nhạy cảm (`NFR-011`, `AC-23.5`).

### Công nghệ áp dụng
- **Backend**: Python, FastAPI, `openpyxl`, SQLAlchemy ORM (`Apartment`, `Household`, `ApartmentOccupancy`, `Resident`, `Vehicle`, `FeeType`, `User`, `AuditLog`), Pydantic (`ResidentCreate`, `ResidentUpdate`, `ImportPreviewResult`, `ImportResult`, `SearchResult`).
- **Database**: PostgreSQL 15+ (`residents` gồm `permanent_address`, `no_cccd_reason`, partial unique index `ux_residents_one_head`, `ux_residents_cccd`; `gin_trgm_ops` hỗ trợ tìm kiếm không dấu).
- **Frontend**: React, TypeScript, màn hình Nhân khẩu (`/residents`), Modal Import 2 bước (`ExcelImportModal`) và Omnibox trên `Header`.

### Danh sách User Story

#### US-04

##### Mô tả nhu cầu
Ban quản trị (`BQT`) cần xem trước kết quả kiểm tra và nhập hàng loạt danh sách Căn hộ, Hộ và Nhân khẩu từ tệp Excel hiện có theo biểu mẫu chuẩn để khởi tạo dữ liệu nhanh chóng và không phát sinh dữ liệu dở dang.

##### Tiêu chí nghiệm thu
- `AC-04.1`: Chỉ `BQT` được sử dụng bước Xem trước (`POST /api/v1/import/excel/preview`) cho tệp `.xlsx` (`<= 10MB`); kiểm tra cấu trúc biểu mẫu, diện tích `> 0`, địa chỉ căn hộ, nơi thường trú, trùng Mã căn hộ/mã hộ/CCCD và miễn trừ CCCD cho trẻ nhỏ kèm lý do (`D-08`), trả về `ImportPreviewResult` (`total_rows`, `valid_rows`, `error_rows`, `errors` chi tiết dòng và trường) mà chưa ghi DB.
- `AC-04.2`: Khi xác nhận nhập chính thức (`POST /api/v1/import/excel`) nếu tệp còn dòng lỗi (thiếu định danh không kèm lý do, trùng Mã căn hộ/CCCD...), từ chối lưu toàn bộ tệp và trả `422 IMPORT_FAILED` kèm danh sách chi tiết lỗi theo dòng và cột/trường.
- `AC-04.3`: Khi tệp sạch lỗi và `BQT` xác nhận nhập, lưu đồng thời toàn bộ Căn hộ, Hộ, `ApartmentOccupancy`, `Resident` và tài khoản `RESIDENT` tương ứng trong 1 transaction ACID, ghi `AuditLog (IMPORT_EXCEL)` và trả `ImportResult` (`households_created`, `residents_created`, `created_accounts`).
- `AC-04.4`: Nếu quá trình lưu hàng loạt bị gián đoạn kết nối giữa chừng, toàn bộ giao dịch được rollback hoàn toàn không để lại dữ liệu dở dang và thông báo để `BQT` thực hiện lại.

#### US-05

##### Mô tả nhu cầu
Ban quản trị (`BQT`) cần thêm mới và chỉnh sửa nhân khẩu vào Hộ đang hoạt động với đầy đủ thông tin bắt buộc (họ tên, ngày sinh, giới tính, quan hệ với chủ hộ, nơi thường trú và CCCD hoặc lý do chưa cấp cho trẻ nhỏ).

##### Tiêu chí nghiệm thu
- `AC-05.1`: Thêm nhân khẩu vào hộ đang `ACTIVE` (`HOUSEHOLD_INACTIVE` nếu hộ đã ngừng) với đầy đủ `full_name`, `date_of_birth`, `gender`, `relationship_to_head`, `permanent_address`, và mỗi hộ chỉ có duy nhất `1` Chủ hộ đang hoạt động (`THUONG_TRU` hoặc `TAM_VANG`, `409 HEAD_ALREADY_EXISTS`).
- `AC-05.2`: Số CCCD (`9` hoặc `12` chữ số) không trùng với bất kỳ nhân khẩu chưa xóa mềm trên hệ thống (`409 DUPLICATE_CCCD`), khi trùng trả kèm thông tin **Mã căn hộ** đang giữ hồ sơ trong `details` để `BQT` đối chiếu.
- `AC-05.3`: Cho phép bỏ trống `cccd` đối với trẻ nhỏ chưa được cấp số định danh khi cung cấp `no_cccd_reason` hợp lệ (`D-08`); nhân khẩu đủ điều kiện cấp định danh thiếu `cccd` hoặc thiếu `no_cccd_reason` bị từ chối `400 VALIDATION_ERROR`.

#### US-06

##### Mô tả nhu cầu
`BQT` cần chỉnh sửa thông tin cá nhân hoặc ngừng theo dõi/xóa logic nhân khẩu nhập nhầm không còn thuộc hộ trong khi vẫn giữ lại toàn bộ lịch sử dữ liệu và bảo vệ vai trò Chủ hộ.

##### Tiêu chí nghiệm thu
- `AC-06.1`: Cho phép `BQT` chỉnh sửa thông tin hợp lệ của bất kỳ nhân khẩu nào kể cả Chủ hộ (`PATCH /api/v1/residents/{id}`) và ghi `AuditLog (UPDATE_RESIDENT)`.
- `AC-06.2`: Khi nhân khẩu đang giữ vai trò Chủ hộ của hộ đang hoạt động, từ chối thao tác xóa/ngừng theo dõi (`DELETE /api/v1/residents/{id}` trả `409 CANNOT_DELETE_HEAD`) và yêu cầu thực hiện đổi Chủ hộ trước (`PUT /households/{id}/head`).
- `AC-06.3`: Nhân khẩu không phải Chủ hộ khi ngừng theo dõi chuyển sang trạng thái đã xóa mềm (`is_deleted = True`), vẫn bảo toàn toàn bộ lịch sử dữ liệu (`no hard delete`), hỗ trợ `BQT` tra cứu với `include_deleted = True` và ghi `AuditLog (DELETE_RESIDENT)`.

#### US-23

##### Mô tả nhu cầu
`BQT` và Kế toán (`ACCOUNTANT`) cần thanh tìm kiếm tổng hợp Omnibox để tra cứu nhanh trong giới hạn thẩm quyền (hộ, nhân khẩu, CCCD, căn hộ, xe, khoản thu đối với `BQT`; chỉ Mã căn hộ, tên chủ hộ và tên khoản thu đối với `ACCOUNTANT`).

##### Tiêu chí nghiệm thu
- `AC-23.1`: Tìm kiếm không dấu tiếng Việt và không phân biệt chữ hoa/thường (`nguyen` khớp `Nguyễn`) qua `GET /api/v1/search`.
- `AC-23.2`: Trên quy mô dữ liệu `1.000` Hộ và `5.000` Nhân khẩu (`D-01`), kết quả tìm kiếm trả về trong tối đa `1` giây.
- `AC-23.3`: Khi không có bản ghi phù hợp, giao diện hiển thị thông báo rõ ràng `"Không tìm thấy kết quả"`.
- `AC-23.4`: Hỗ trợ tìm kiếm theo tên khoản thu (`SearchHit.entity_type = FEE_TYPE`) không phân biệt dấu và hoa/thường cho cả `BQT` và `ACCOUNTANT`.
- `AC-23.5`: Khi vai trò truy vấn là `ACCOUNTANT`, hệ thống giới hạn tìm kiếm chỉ trên `APARTMENT` (Mã căn hộ), `HOUSEHOLD` (tên chủ hộ/mã hộ) và `FEE_TYPE` (tên khoản thu); **không** tìm theo số CCCD và **không** trả về `RESIDENT` hay danh sách nhân khẩu cá nhân (`NFR-011`).

### Đặc tả Use Case

#### UC-04

##### Tác nhân
Ban quản trị (`BQT`).

##### Luồng xử lý chính
1. Tại `/residents` hoặc `/apartments`, `BQT` mở modal Import Excel, chọn tệp `.xlsx` (`<= 10MB`).
2. **Bước 1 (Xem trước):** Client gửi tệp qua `POST /api/v1/import/excel/preview`. Backend phân tích toàn bộ sheet, kiểm tra định dạng, diện tích `> 0`, địa chỉ, quy tắc CCCD/`no_cccd_reason` (`D-08`) và đối chiếu trùng Mã căn hộ/mã hộ/CCCD trên DB mà không lưu, trả về `ImportPreviewResult` (`total_rows`, `valid_rows`, `error_rows`, `errors`).
3. **Bước 2 (Xác nhận nhập):** Khi `error_rows == 0`, `BQT` nhấn Xác nhận nhập $\rightarrow$ Client gọi `POST /api/v1/import/excel`. Backend lưu đồng loạt `Apartment`, `Household`, `ApartmentOccupancy`, `User (RESIDENT)`, `Resident` và `AuditLog (IMPORT_EXCEL)` trong 1 transaction ACID, trả `200 OK` (`ImportResult` gồm danh sách tài khoản Cư dân vừa khởi tạo).

##### Ngoại lệ
- Sai định dạng tệp, tệp rỗng, quá `10MB`, thiếu cột bắt buộc $\rightarrow$ `400 VALIDATION_ERROR`.
- Tệp xác nhận nhập còn dòng lỗi hoặc xung đột DB $\rightarrow$ rollback toàn bộ, trả `422 IMPORT_FAILED` kèm `details` theo dòng và cột.
- Gián đoạn kết nối trong lúc ghi $\rightarrow$ rollback sạch transaction, thông báo để `BQT` thao tác lại.

#### UC-05 & UC-06

##### Tác nhân
Ban quản trị (`BQT`).

##### Luồng xử lý chính
1. `BQT` mở màn hình Nhân khẩu (`/residents`), chọn Hộ bên trái và xem danh sách nhân khẩu (lọc theo `residence_status` hoặc bật `include_deleted`).
2. Khi thêm (`POST /households/{id}/residents`) hoặc sửa (`PATCH /residents/{id}`): nhập đầy đủ họ tên, ngày sinh, giới tính, quan hệ với chủ hộ, `permanent_address`, và `cccd` hoặc `no_cccd_reason` (trẻ nhỏ), tùy chọn `arrival_event`. Backend kiểm tra hộ `ACTIVE`, không trùng CCCD (kèm Mã căn hộ nếu trùng), duy nhất 1 Chủ hộ hoạt động, ghi `AuditLog`.
3. Khi ngừng theo dõi/xóa logic (`DELETE /residents/{id}` kèm `reason` tùy chọn): Backend kiểm tra không phải Chủ hộ của hộ `ACTIVE`, đặt `is_deleted = True` (không xóa vật lý), ghi `AuditLog (DELETE_RESIDENT)` và trả `204`.

##### Ngoại lệ
- Thêm nhân khẩu vào hộ đã ngừng quản lý $\rightarrow$ `409 HOUSEHOLD_INACTIVE`.
- Trùng CCCD $\rightarrow$ `409 DUPLICATE_CCCD` (trả Mã căn hộ đang giữ hồ sơ trong `details`); hộ đã có Chủ hộ hoạt động $\rightarrow$ `409 HEAD_ALREADY_EXISTS`.
- Ngừng theo dõi Chủ hộ đang hoạt động $\rightarrow$ `409 CANNOT_DELETE_HEAD`; `reason` toàn khoảng trắng $\rightarrow$ `400 VALIDATION_ERROR`.
- Vai trò `ADMIN`, `ACCOUNTANT`, `TREASURER`, `RESIDENT` gọi endpoint nhân khẩu $\rightarrow$ `403 FORBIDDEN`.

#### UC-23

##### Tác nhân
Ban quản trị (`BQT`), Kế toán (`ACCOUNTANT`).

##### Luồng xử lý chính
1. Người dùng (đã đổi mật khẩu lần đầu) gõ từ khóa vào Omnibox trên thanh tiêu đề (chờ `300ms` debounce).
2. Client gọi `GET /api/v1/search?q=...&limit=10`.
3. Backend chuẩn hóa từ khóa không dấu tiếng Việt, không phân biệt hoa/thường và phân nhánh theo vai trò: `BQT` tìm cả `HOUSEHOLD`, `APARTMENT`, `RESIDENT` (tên, CCCD, SĐT), `VEHICLE` (biển số) và `FEE_TYPE`; `ACCOUNTANT` chỉ tìm `HOUSEHOLD` (Mã căn hộ, tên chủ hộ), `APARTMENT` và `FEE_TYPE`.
4. Nếu không có kết quả hiển thị `"Không tìm thấy kết quả"`; khi chọn một mục sẽ điều hướng tới màn hình tương ứng trong phạm vi thẩm quyền.

##### Ngoại lệ
- Từ khóa `q` rỗng $\rightarrow$ `400 VALIDATION_ERROR`.
- `ADMIN`, `TREASURER`, `RESIDENT` hoặc tài khoản chưa đổi mật khẩu lần đầu $\rightarrow$ `403 FORBIDDEN` / `403 PASSWORD_CHANGE_REQUIRED`.

### Sơ đồ hoạt động

```mermaid
flowchart TD
    A[BQT chon tep .xlsx] --> B[Buoc 1 POST import excel preview]
    B --> C{error_rows == 0}
    C -- Khong --> D[Hien thi bang chi tiet dong/cot loi khong luu DB]
    C -- Co --> E[BQT xac nhan POST import excel]
    E --> F{Kiem tra DB va giao dich ACID sach loi}
    F -- Co loi / mat ket noi --> G[Rollback va tra 422 IMPORT_FAILED]
    F -- Hop le --> H[Tao Apartment Household Occupancy User Resident + AuditLog]
    H --> I[COMMIT va tra ImportResult kem created_accounts]
```

### Dữ liệu xử lý
- **`residents`**: `id`, `household_id`, `full_name`, `date_of_birth`, `gender`, `cccd`, `no_cccd_reason`, `permanent_address`, `phone`, `email`, `relationship_to_head`, `is_head`, `residence_status`, `status_effective_date`, `status_reason`, `is_deleted`, `deleted_at`, `deleted_by`, `delete_reason`, `created_at`, `updated_at`.
- **`ImportPreviewResult`**: `total_rows`, `valid_rows`, `error_rows`, `errors` (`ErrorDetail[]`).
- **`ImportResult`**: `total_rows`, `imported_rows`, `households_created`, `residents_created`, `created_accounts` (`ResidentAccount[]`).
- **`SearchResult`**: `items: SearchHit[]` với `entity_type` (`HOUSEHOLD`, `APARTMENT`, `RESIDENT`, `VEHICLE`, `FEE_TYPE`), `entity_id`, `household_id`, `title`, `subtitle`.

### Hợp đồng API
Tuân thủ đầy đủ đặc tả tại [openapi.yaml](../../openapi.yaml):
- `POST /api/v1/import/excel/preview` (`BQT`): `multipart/form-data` (`file`) $\rightarrow$ `200 OK` (`ImportPreviewResult`), `400 VALIDATION_ERROR`.
- `POST /api/v1/import/excel` (`BQT`): `multipart/form-data` (`file`) $\rightarrow$ `200 OK` (`ImportResult`) hoặc `422 IMPORT_FAILED`.
- `GET /api/v1/households/{household_id}/residents` (`BQT`): Query `page`, `page_size`, `residence_status`, `include_deleted` $\rightarrow$ `200 OK` (`ResidentPage`).
- `POST /api/v1/households/{household_id}/residents` (`BQT`): `ResidentCreate` $\rightarrow$ `201 Created` (`Resident`); `409 DUPLICATE_CCCD`, `HEAD_ALREADY_EXISTS`, `HOUSEHOLD_INACTIVE`.
- `GET /api/v1/residents/{resident_id}` (`BQT`): `200 OK` (`Resident`).
- `PATCH /api/v1/residents/{resident_id}` (`BQT`): `ResidentUpdate` $\rightarrow$ `200 OK` (`Resident`); `409 DUPLICATE_CCCD`.
- `DELETE /api/v1/residents/{resident_id}` (`BQT`): Query `reason` $\rightarrow$ `204 No Content`; `409 CANNOT_DELETE_HEAD`.
- `GET /api/v1/search` (`BQT`, `ACCOUNTANT`): Query `q`, `limit` (`1..50`) $\rightarrow$ `200 OK` (`SearchResult`).

### Thiết kế giao diện
- **Màn hình Nhân khẩu (`/residents` — `ResidentsPage`)**: Chỉ mở cho `BQT`; khung hai cột chọn Hộ bên trái và danh sách nhân khẩu bên phải (`PAGE_SIZE = 20`, lọc `residence_status`, `include_deleted`), modal thêm/sửa có trường `permanent_address` và lý do chưa cấp CCCD (`no_cccd_reason`), modal chi tiết và xác nhận xóa mềm.
- **Modal Import Excel 2 bước (`ExcelImportModal`)**: Chỉ `BQT` sử dụng; Bước 1 tải `.xlsx` gọi `/import/excel/preview` hiển thị bảng dòng hợp lệ & lỗi chi tiết; Bước 2 nút xác nhận gọi `/import/excel` và hiển thị kết quả kèm danh sách tài khoản `RESIDENT` khởi tạo.
- **Thanh tìm kiếm Omnibox (`Header`)**: Chỉ hiển thị cho `BQT` và `ACCOUNTANT` (khi đã đổi mật khẩu lần đầu); phân loại 5 thực thể (bao gồm `Khoản thu`), giới hạn phạm vi `ACCOUNTANT` không hiển thị thực thể `Nhân khẩu` và hiển thị `"Không tìm thấy kết quả"` khi rỗng.

### Tiêu chuẩn hoàn thành
- Đạt 100% `AC-04.1..04.4`, `AC-05.1..05.3`, `AC-06.1..06.3`, `AC-23.1..23.5` và `NFR-005`/`NFR-011` (`<= 1` giây trên `1.000` Hộ / `5.000` Nhân khẩu) qua unit tests và integration tests PostgreSQL 15+.
- Đảm bảo `ADMIN` & `ACCOUNTANT` bị chặn `403` trên toàn bộ endpoints nhân khẩu/import, và `ACCOUNTANT` không thể tra CCCD hay nhận dữ liệu nhân khẩu cá nhân từ `/search`.

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| `residents.py` & `schemas/resident.py` | Chưa có | Thiết lập CRUD, lọc và xóa mềm nhân khẩu | `US-05`, `US-06` |
| `import_data.py` & `import_service.py` | Chưa có | Triển khai nạp `.xlsx` (căn hộ, hộ, nhân khẩu) theo giao dịch ACID | `US-04` |
| `search.py` | Chưa có | Khởi tạo `GET /api/v1/search` trên 4 thực thể (`HOUSEHOLD`, `APARTMENT`, `RESIDENT`, `VEHICLE`) | `US-23` |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Kiểm tra Chủ hộ khi tạo | Chưa lọc `residence_status IN ('THUONG_TRU', 'TAM_VANG')` | Bổ sung lọc trạng thái hoạt động khớp `ux_residents_one_head` | `BUG_BE_US_05_HEAD_STATUS_FILTER_01` |
| Kiểm tra tuổi `>= 14` khi sửa | Ép kiểm tra ngay cả khi không sửa ngày sinh/CCCD | Chỉ kiểm tra khi request có sửa `date_of_birth` hoặc `cccd` | `BUG_BE_US_05_PATCH_AGE14_LOCK_02` |
| `DELETE /residents/{id}` `reason` | Chưa nhận tham số `reason` | Bổ sung query `reason` tùy chọn khi xóa logic | `BUG_BE_US_06_DELETE_REASON_03` |
| Chuẩn hóa biển số `global_search` | Chưa bỏ dấu `'-'`, `'.'` | Bỏ `' '`, `'-'`, `'.'` khi tìm biển số | `BUG_BE_US_23_PLATE_SEARCH_04` |
| Ghi nhận IP `AuditLog` | Truyền IP thô chưa chuẩn hóa | Áp dụng `sanitize_ip_address` đồng bộ và bổ sung test `US-04`/`US-05` | `BUG_BE_US_04_IMPORT_IP_INET_02` |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| `ResidentsPage.tsx` & `ExcelImportModal.tsx` | Chưa có màn hình kết nối API thực tế | Xây dựng màn hình nhân khẩu, modal import và Omnibox trên `Header.tsx` | `US-04`, `US-05`, `US-06`, `US-23` |
| Tiền tố tiêu đề `?q=` | Giữ nguyên tiền tố nhãn khi điều hướng | Bóc tiền tố tiêu đề trước khi truyền `?q=` | `BUG_FE_US_23_OMNIBOX_PREFIX_01` |
| Khóa Omnibox đổi mật khẩu | Chưa chặn khi `must_change_password = true` | Khóa Omnibox khi chưa đổi mật khẩu lần đầu | `BUG_FE_US_29_OMNIBOX_PW_LOCK_02` |
| `ResidenceStatus.DA_QUA_DOI` | Thiếu giá trị `DA_QUA_DOI` | Bổ sung `DA_QUA_DOI` và đồng bộ tham số lọc/xóa vào `docs/openapi.yaml` | `BUG_FE_US_05_DA_QUA_DOI_03` |

### v1.3

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Biến động cư trú trên `ResidentsPage.tsx` | Chưa có thao tác ghi nhận/xem biến động | Mở rộng Sprint 3, chỉ bật cho nhân khẩu chưa xóa mềm | `US-07`, `US-11` |
| Nút chuyển quầy thu Omnibox | Hiện cả khi kết quả không có `household_id` | Siết điều kiện mở quầy thu theo `household_id` trong `Header.tsx` | Đồng bộ theo phiên bản |
| Đối chiếu cuối Sprint | Chưa rà soát đối chiếu cuối Sprint | Đối chiếu `docs/openapi.yaml`, lược đồ CSDL và `89` ca kiểm thử | Đồng bộ theo phiên bản |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| RBAC nhân khẩu & import | Gán cho `ADMIN` và cho `ACCOUNTANT` xem CCCD | Chuyển về **`BQT`**; gỡ quyền `ACCOUNTANT` trên nhân khẩu chi tiết | `CR-BE-01`, `CR-FE-01`, `NFR-011` |
| `POST /import/excel/preview` | Chưa có bước xem trước trước khi nhập | Bổ sung bước xem trước `ImportPreviewResult` và rollback khi gián đoạn | `AC-04.1`, `AC-04.4`, `CR-BE-01` |
| `ImportResult.created_accounts` | Thiếu danh sách tài khoản Cư dân khởi tạo | Bổ sung `created_accounts` | `AC-04.3`, `CR-DB-01` |
| `permanent_address` & `no_cccd_reason` | Thiếu trong đặc tả nhân khẩu | Bổ sung hai trường và quy tắc miễn CCCD trẻ nhỏ | `AC-05.1`, `AC-05.3`, `D-08` |
| `HOUSEHOLD_INACTIVE` & `arrival_event` | Thiếu mã lỗi và trường sự kiện đến | Bổ sung `HOUSEHOLD_INACTIVE`, `arrival_event` và `DUPLICATE_CCCD` kèm Mã căn hộ | `AC-05.1`, `AC-05.2` |
| `GET /search` RBAC & `FEE_TYPE` | Mở cho `ADMIN`/`TREASURER`, thiếu `FEE_TYPE` | Thu hẹp về `BQT`/`ACCOUNTANT`, thêm `FEE_TYPE` và tìm không dấu | `AC-23.1`, `AC-23.4`, `CR-BE-01` |
| Giới hạn PII `ACCOUNTANT` | Chưa khóa tra cứu CCCD/`RESIDENT` | Loại trừ `RESIDENT`/CCCD khỏi kết quả tìm kiếm của `ACCOUNTANT` | `AC-23.5`, `NFR-011` |
| `TD-02` & `API_CONTRACT.md` | Còn liên kết `API_CONTRACT.md`, chưa dẫn `TD-02` | Dẫn chiếu `TD-02` (`TECHNICAL_DEBT.md`), gỡ `API_CONTRACT.md` | `CR-BE-01`, `CR-FE-01` |
| Thuật ngữ & văn phong | Còn `hộ gia đình`, `thành viên` và số liệu code/test | Chuẩn hóa `Hộ`/`Nhân khẩu`/`Mã căn hộ` và văn phong Spec-First | `CR-BE-01`, `CR-FE-01` |
