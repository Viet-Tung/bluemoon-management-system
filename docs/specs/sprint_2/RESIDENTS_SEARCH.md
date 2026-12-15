# Đặc tả cụm Nhân khẩu Tìm kiếm

## Phiên bản hiện tại
v1.3

## Nội dung

### Người viết
Backend Developer, Frontend Developer

### Phạm vi tính năng
Cụm tính năng Nhân khẩu và Tìm kiếm (`US-04`, `US-05`, `US-06`, `US-23`) thuộc Sprint 2 (`02/11/2026 - 13/11/2026` theo kế hoạch `Plan.pdf`; triển khai trên Git từ `23/11/2026` đến `28/11/2026`, kèm mở rộng biến động cư trú tại Sprint 3), bảo đảm nhập dữ liệu hàng loạt từ Excel theo giao dịch ACID, quản lý nhân khẩu chuẩn hóa định danh CCCD/Chủ hộ, xóa mềm có truy vết và tìm kiếm nhanh đa thực thể qua Omnibox.

- `US-04`: Import hàng loạt căn hộ, hộ gia đình, tài khoản cư dân và nhân khẩu từ tệp `.xlsx` (`docs/DOC-01_MAU_IMPORT_CU_DAN.xlsx`) trong một giao dịch ACID; phát hiện và trả toàn bộ lỗi theo từng dòng (`row`, `field`, `message`) với mã `422 IMPORT_FAILED`.
- `US-05`: Thêm mới và cập nhật thông tin nhân khẩu trong hộ, ràng buộc mỗi hộ tối đa 1 chủ hộ đang hoạt động, không trùng CCCD và cho phép trẻ dưới 14 tuổi chưa có CCCD.
- `US-06`: Tra cứu chi tiết, lọc nhân khẩu theo trạng thái cư trú (`THUONG_TRU`, `TAM_VANG`, `DA_CHUYEN_DI`, `DA_QUA_DOI`) và xóa logic (`is_deleted = True`, `CANNOT_DELETE_HEAD`).
- `US-23`: Thanh tìm kiếm đa tiêu chí Omnibox (`GET /api/v1/search`) tra cứu tức thời trên `HOUSEHOLD`, `APARTMENT`, `RESIDENT` và `VEHICLE`, xếp hạng độ liên quan và điều hướng đúng màn hình đích theo phân quyền vai trò.

### Kiến trúc áp dụng
- **Two-Phase Validate & Atomic ACID Import**: Service `import_residents_excel` phân tích toàn bộ workbook qua `openpyxl`, thu thập danh sách lỗi cả ở mức dòng (kiểu dữ liệu, định dạng CCCD/ngày sinh/giới tính/email, mâu thuẫn căn hộ-hộ trong file) lẫn mức CSDL (căn hộ đang có hộ ở, trùng mã hộ, trùng CCCD) trước khi ghi; nếu có ít nhất 1 lỗi thì `rollback()` và trả `422 IMPORT_FAILED`; khi sạch 100% mới ghi đồng loạt `Apartment`, `Household`, `ApartmentOccupancy`, `User` (`RESIDENT`), `Resident` và `AuditLog (IMPORT_EXCEL)` trong 1 commit duy nhất.
- **Role-Scoped Soft Delete & Partial Index Alignment**: Endpoint `list_household_residents` chỉ mở cờ `include_deleted = True` cho vai trò `ADMIN`; `create_resident` đối chiếu điều kiện chủ hộ trùng khớp partial unique index `ux_residents_one_head` (`is_head AND NOT is_deleted AND residence_status IN ('THUONG_TRU', 'TAM_VANG')`); `update_resident` chỉ bắt CCCD `>= 14` tuổi khi request sửa `date_of_birth` hoặc `cccd`.
- **Canonical Plate Normalization & Scored Omnibox Search**: `global_search` thoát ký tự wildcard `\`, `%`, `_`, dùng `selectinload` tránh nhân bản kết quả `limit`, chuẩn hóa biển số `' '`/`'-'`/`'.'` và sắp xếp kết quả theo điểm `_calc_relevance_score` (`0` khớp hoàn toàn $\rightarrow$ `1` tiền tố $\rightarrow$ `2` chuỗi con).

### Công nghệ áp dụng
- **Backend**: Python 3.14.2, FastAPI 0.162.0, `openpyxl`, SQLAlchemy 2.1.6 (`selectinload`, `joinedload`, `IntegrityError`, `func.replace`), Pydantic 2.14.2 (`ResidentCreate`, `ResidentUpdate`, `ImportResult`, `SearchResult`).
- **Database**: PostgreSQL 16 (`apartments`, `households`, `apartment_occupancies`, `residents`, `users`, `vehicles`, `audit_logs`; chỉ mục partial `ux_residents_one_head`, `ux_residents_cccd`); SQLite `:memory:` cho kiểm thử tự động.
- **Frontend**: React 19.3.1, TypeScript ~7.0.2, `ResidentsPage.tsx`, `ExcelImportModal.tsx`, `Header.tsx`.

### Danh sách User Story

#### US-04

##### Mô tả nhu cầu
Ban Quản Trị (`ADMIN`) cần nhập danh sách căn hộ, hộ gia đình và nhân khẩu ban đầu từ biểu mẫu Excel `DOC-01` để khởi tạo dữ liệu hàng loạt thay cho nhập tay từng hộ.

##### Tiêu chí nghiệm thu
- `AC-04.1`: Chỉ `ADMIN` được tải tệp `.xlsx` (`<= 10MB`), phải chứa các cột bắt buộc (`apartment_code`, `floor`, `area_m2`, `household_code`, `full_name`, `date_of_birth`, `gender`); hệ thống gom đủ lỗi từng dòng (`422 IMPORT_FAILED`) và rollback 100% nếu có sai phạm.
- Tự động sinh hộ gia đình, `ApartmentOccupancy`, tài khoản `RESIDENT` (`must_change_password = True`), các bản ghi `Resident` và `AuditLog (IMPORT_EXCEL)` trong một transaction duy nhất.

#### US-05

##### Mô tả nhu cầu
Ban Quản Trị cần thêm mới và chỉnh sửa nhân khẩu thuộc từng hộ gia đình kèm kiểm tra chặt chẽ ngày sinh, giới tính, CCCD và vị trí chủ hộ.

##### Tiêu chí nghiệm thu
- `AC-05.1`: Mỗi hộ đang `ACTIVE` chỉ có duy nhất 1 Chủ hộ đang hoạt động (`THUONG_TRU` hoặc `TAM_VANG`).
- `AC-05.2`: Số CCCD (`9` hoặc `12` chữ số) không trùng với bất kỳ nhân khẩu chưa bị xóa mềm trên toàn hệ thống (`409 DUPLICATE_CCCD`).
- `AC-05.3`: Cho phép bỏ trống `cccd` với trẻ em dưới `14` tuổi; nhân khẩu từ `14` tuổi trở lên bắt buộc có CCCD hợp lệ khi tạo mới hoặc khi sửa đổi `date_of_birth`/`cccd`.

#### US-06

##### Mô tả nhu cầu
Ban Quản Trị và Kế toán cần xem chi tiết danh sách nhân khẩu theo hộ; Ban Quản Trị cần xóa logic bản ghi nhập nhầm mà không làm hỏng dữ liệu chủ hộ.

##### Tiêu chí nghiệm thu
- `AC-06.1`: Hiển thị danh sách nhân khẩu phân trang, lọc theo `residence_status` và cho phép `ADMIN` bật `include_deleted`; chặn xóa Chủ hộ khi hộ vẫn đang hoạt động (`409 CANNOT_DELETE_HEAD`); không sử dụng `DELETE FROM`.

#### US-23

##### Mô tả nhu cầu
Ban Quản Trị, Kế toán và Thủ quỹ cần thanh tìm kiếm toàn cục Omnibox để tra cứu tức thời hộ gia đình, căn hộ, cư dân hoặc phương tiện mà không phải chuyển qua từng màn hình danh mục.

##### Tiêu chí nghiệm thu
- `AC-23.1`: Endpoint `GET /api/v1/search` nhận `q` (`1..255`), `limit` (`1..50`), tìm trên `HOUSEHOLD` (`household_code`, `contact_phone`), `RESIDENT` (`full_name`, `cccd`, `phone`), `APARTMENT` (`code`) và `VEHICLE` (`plate_number` gồm dạng bỏ dấu), sắp theo độ liên quan; giao diện `Header.tsx` debounce `300ms`, bóc tiền tố tiêu đề khi điều hướng cho `ADMIN`/`ACCOUNTANT` và mở modal xem nhanh cho `TREASURER`. Lưu ý: `SearchEntityType` hiện tại trong `search.py` và `openapi.yaml` không bao gồm `FEE_TYPE`.

### Đặc tả Use Case

#### UC-04

##### Tác nhân
Ban Quản Trị (`ADMIN`).

##### Luồng xử lý chính
1. Tại `/residents` (hoặc nút Import trên `/apartments`), `ADMIN` mở `ExcelImportModal`, chọn tệp `.xlsx` (`<= 10MB`) và bấm tải lên.
2. `import_data.py` kiểm tra đuôi `.xlsx`, kích thước `1..10MB`, trích xuất `sanitize_ip_address` và gọi `import_residents_excel`.
3. Service đọc sheet đầu tiên, ánh xạ tiêu đề cột, bỏ qua dòng trắng hoàn toàn, kiểm tra tất cả ràng buộc từng dòng và đối chiếu trùng lặp DB.
4. Nếu không có lỗi, khởi tạo `Apartment` (nếu chưa có), `Household`, `ApartmentOccupancy`, `User (RESIDENT)`, `Resident`, `AuditLog (IMPORT_EXCEL)` rồi `db.commit()`, trả `ImportResult(total_rows, imported_rows)`.

##### Ngoại lệ
- Sai đuôi tệp, tệp rỗng, quá `10MB`, thiếu cột bắt buộc hoặc toàn bộ sheet chỉ có dòng trắng $\rightarrow$ `400 VALIDATION_ERROR`.
- Bất kỳ dòng nào vi phạm dữ liệu hoặc xung đột DB $\rightarrow$ `db.rollback()`, trả `422 IMPORT_FAILED` kèm `details` sắp xếp theo `row`.

#### UC-05

##### Tác nhân
Ban Quản Trị (`ADMIN`), Kế toán (`ACCOUNTANT`, chỉ xem).

##### Luồng xử lý chính
1. `ADMIN` chọn hộ gia đình trên cột trái của `ResidentsPage`, mở modal thêm/sửa nhân khẩu.
2. Backend kiểm tra hộ tồn tại (`404 NOT_FOUND`), kiểm tra ngày sinh không ở tương lai, độ tuổi `>= 14` với CCCD, chuẩn hóa họ tên và kiểm tra trùng CCCD / trùng Chủ hộ.
3. Lưu thay đổi, ghi `AuditLog (CREATE_RESIDENT | UPDATE_RESIDENT)` và trả `201`/`200` (`ResidentResponse`).

##### Ngoại lệ
- Hộ gia đình không tồn tại $\rightarrow$ `404 NOT_FOUND`.
- Trùng CCCD $\rightarrow$ `409 DUPLICATE_CCCD`; hộ đã có chủ hộ hoạt động $\rightarrow$ `409 HEAD_ALREADY_EXISTS`.

#### UC-06

##### Tác nhân
Ban Quản Trị (`ADMIN`), Kế toán (`ACCOUNTANT`, chỉ xem).

##### Luồng xử lý chính
1. Người dùng lọc danh sách nhân khẩu theo trạng thái cư trú (`THUONG_TRU`, `TAM_VANG`, `DA_CHUYEN_DI`, `DA_QUA_DOI`) hoặc xem chi tiết một nhân khẩu (`GET /api/v1/residents/{id}`).
2. Khi `ADMIN` chọn xóa mềm và nhập `reason` tùy chọn, gọi `DELETE /api/v1/residents/{id}`.
3. Backend kiểm tra nhân khẩu không bị xóa trước đó, hộ không `ACTIVE` nếu là Chủ hộ (`is_head`), cập nhật `is_deleted = True`, `deleted_at`, `deleted_by`, `delete_reason`, ghi `AuditLog (DELETE_RESIDENT)` và trả `204 No Content`.

##### Ngoại lệ
- Truyền `reason` chỉ có khoảng trắng $\rightarrow$ `400 VALIDATION_ERROR`.
- Xóa nhân khẩu đang là Chủ hộ của hộ `ACTIVE` $\rightarrow$ `409 CANNOT_DELETE_HEAD`.

#### UC-23

##### Tác nhân
Ban Quản Trị (`ADMIN`), Kế toán (`ACCOUNTANT`), Thủ quỹ (`TREASURER`).

##### Luồng xử lý chính
1. Người dùng (đã hoàn tất đổi mật khẩu lần đầu) gõ từ khóa vào thanh tìm kiếm trên `Header.tsx`.
2. Sau `300ms` debounce, `ApiClient.globalSearch(q, 10)` gọi `GET /api/v1/search`.
3. Backend truy vấn 4 nhóm thực thể (`HOUSEHOLD`, `RESIDENT`, `APARTMENT`, `VEHICLE`), tính điểm liên quan và trả danh sách tối đa `limit` mục.
4. Khi chọn một dòng kết quả: `ADMIN`/`ACCOUNTANT` điều hướng thẳng tới màn hình quản lý tương ứng kèm từ khóa đã bỏ tiền tố nhãn; `TREASURER` mở `Modal` xem nhanh (và chuyển sang `/cashier` nếu kết quả gắn `household_id`).

##### Ngoại lệ
- Từ khóa `q` rỗng hoặc toàn khoảng trắng $\rightarrow$ `400 VALIDATION_ERROR`.
- Tài khoản `RESIDENT` hoặc chưa đổi mật khẩu lần đầu $\rightarrow$ UI ẩn/vô hiệu hóa thanh tìm kiếm; API trả `403 FORBIDDEN` hoặc `403 PASSWORD_CHANGE_REQUIRED`.

### Sơ đồ hoạt động

```mermaid
flowchart TD
    A[ADMIN tai tep Excel len POST import excel] --> B{Dinh dang .xlsx va kich thuoc <= 10MB}
    B -- Khong --> C[Tra 400 VALIDATION_ERROR]
    B -- Co --> D[Doc sheet va anh xa cot bat buoc]
    D --> E[Quet tung dong + kiem tra trung Apartment Household CCCD trong DB]
    E --> F{Co bat ky loi nao}
    F -- Co --> G[Rollback va tra 422 IMPORT_FAILED kem chi tiet tung dong]
    F -- Khong --> H[Tao Apartment Household Occupancy User Resident + AuditLog]
    H --> I[COMMIT 1 giao dich ACID va tra ImportResult]
```

### Dữ liệu xử lý
- **`residents`**: `id`, `household_id`, `full_name`, `date_of_birth`, `gender`, `cccd`, `phone`, `email`, `relationship_to_head`, `is_head`, `residence_status`, `status_effective_date`, `status_reason`, `is_deleted`, `deleted_at`, `deleted_by`, `delete_reason`, `created_at`, `updated_at`.
- **`ImportResult`**: `total_rows`, `imported_rows`.
- **`SearchResult`**: `items: List[SearchHit]` với `entity_type` (`HOUSEHOLD`, `APARTMENT`, `RESIDENT`, `VEHICLE`), `entity_id`, `household_id`, `title`, `subtitle`.

### Hợp đồng API
Tuân thủ [openapi.yaml](../../openapi.yaml) và [API_CONTRACT.md](../../API_CONTRACT.md):
- `GET /api/v1/households/{household_id}/residents`: Quyền `ADMIN`, `ACCOUNTANT`; query `page`, `page_size`, `residence_status`, `include_deleted` (chỉ có hiệu lực với `ADMIN`).
- `POST /api/v1/households/{household_id}/residents`: Quyền `ADMIN`; body `ResidentCreate`, trả `201 Created`.
- `GET /api/v1/residents/{resident_id}`: Quyền `ADMIN`, `ACCOUNTANT`; trả `ResidentResponse`.
- `PATCH /api/v1/residents/{resident_id}`: Quyền `ADMIN`; body `ResidentUpdate`, trả `ResidentResponse`.
- `DELETE /api/v1/residents/{resident_id}`: Quyền `ADMIN`; query tùy chọn `reason`, trả `204 No Content`.
- `POST /api/v1/import/excel`: Quyền `ADMIN`; `multipart/form-data` (`file`), trả `200 OK` (`ImportResult`) hoặc `422 IMPORT_FAILED`.
- `GET /api/v1/search`: Quyền `ADMIN`, `ACCOUNTANT`, `TREASURER`; query `q`, `limit` (`1..50`), trả `200 OK` (`SearchResult`).

### Thiết kế giao diện
- **Màn hình Nhân khẩu & Nhập Excel (`/residents` — `ResidentsPage.tsx` và `ExcelImportModal.tsx`)**: Khung chia hai cột chọn hộ bên trái (`debounce`) và danh sách thành viên bên phải (`PAGE_SIZE = 20`, lọc `residence_status` 4 trạng thái và hộp kiểm `include_deleted` cho `ADMIN`), kèm các modal thêm/sửa/chi tiết/xóa mềm/import Excel (và mở rộng modal biến động ở Sprint 3).
- **Thanh tìm kiếm toàn cục (`Header.tsx`)**: Ô nhập tìm kiếm nhanh ở header cho `ADMIN`, `ACCOUNTANT`, `TREASURER` (vô hiệu khi `must_change_password = true`), hiển thị badge phân loại theo thực thể và modal xem nhanh cho Thủ quỹ.

### Tiêu chuẩn hoàn thành
- Toàn bộ `27` ca trong `test_us04_import_excel.py`, `34` ca trong `test_us05_residents.py` và `28` ca trong `test_us23_omnibox_search.py` (tổng `89` ca) đều đạt `passed`.
- Xác nhận đồng bộ các tham số `residence_status`, `include_deleted` và `reason` tùy chọn trên `docs/openapi.yaml` (`df5a494`).

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
- Chưa có API quản lý nhân khẩu (`US-05`, `US-06`), import Excel hàng loạt (`US-04`) và tìm kiếm đa thực thể (`US-23`).

#### Nội dung mới
- Thiết lập router `residents.py` và `schemas/resident.py` đáp ứng các thao tác tạo, cập nhật, xem chi tiết, lọc danh sách và xóa mềm nhân khẩu theo hộ gia đình.
- Triển khai `import_data.py` và `services/import_service.py` cho phép nạp dữ liệu căn hộ, hộ gia đình, cư dân và nhân khẩu từ tệp `.xlsx` theo giao dịch ACID.
- Khởi tạo router `search.py` cung cấp tìm kiếm toàn cục Omnibox (`GET /api/v1/search`) trên 4 nhóm thực thể `HOUSEHOLD`, `APARTMENT`, `RESIDENT`, `VEHICLE`.

### v1.1

#### Nội dung cũ
- Qua kiểm thử tích hợp phát hiện 5 vấn đề: `create_resident` chưa lọc `residence_status IN ('THUONG_TRU', 'TAM_VANG')` khi kiểm tra Chủ hộ (`BUG_BE_US_05_HEAD_STATUS_FILTER_01`); `update_resident` ép kiểm tra `>= 14` tuổi mọi lúc ngay cả khi không sửa ngày sinh/CCCD (`BUG_BE_US_05_PATCH_AGE14_LOCK_02`); `delete_resident` chưa nhận tham số `reason` (`BUG_BE_US_06_DELETE_REASON_03`); `search.py` chưa chuẩn hóa dấu `'-'`/`. '` trên biển số (`BUG_BE_US_23_PLATE_SEARCH_04`); và các router truyền IP thô chưa qua `sanitize_ip_address` (`BUG_BE_US_04_IMPORT_IP_INET_02`).

#### Nội dung mới
- Bổ sung lọc trạng thái Chủ hộ đang hoạt động khớp với partial index `ux_residents_one_head`, chỉ kiểm tra quy tắc CCCD tuổi `>= 14` khi request có sửa `date_of_birth` hoặc `cccd`.
- Hỗ trợ tham số query `reason` tùy chọn khi xóa logic nhân khẩu, chuẩn hóa bỏ `' '`, `'-'`, `'.'` trên biển số ở `global_search`, áp dụng `sanitize_ip_address` đồng bộ và bổ sung bộ test kiểm chứng cho `US-04`/`US-05`.

### v1.2

#### Nội dung cũ
- Chưa có màn hình quản lý nhân khẩu kết nối API thực tế; trong quá trình tích hợp giao diện phát hiện thanh tìm kiếm `Header` giữ nguyên tiền tố tiêu đề khi điều hướng (`BUG_FE_US_23_OMNIBOX_PREFIX_01`), chưa chặn tìm kiếm khi `must_change_password = true` (`BUG_FE_US_29_OMNIBOX_PW_LOCK_02`) và `ResidenceStatus` thiếu `DA_QUA_DOI` (`BUG_FE_US_05_DA_QUA_DOI_03`).

#### Nội dung mới
- Xây dựng hoàn chỉnh `ResidentsPage.tsx`, `ExcelImportModal.tsx` và tích hợp thanh tìm kiếm Omnibox trên `Header.tsx`.
- Bổ sung cơ chế bóc tiền tố tiêu đề khi điều hướng `?q=`, khóa Omnibox theo cờ đổi mật khẩu lần đầu, bổ sung trạng thái `DA_QUA_DOI` và đồng bộ các tham số lọc/xóa vào `docs/openapi.yaml`.

### v1.3

#### Nội dung cũ
- Màn hình `ResidentsPage` chưa có chức năng ghi nhận và xem lịch sử biến động cư trú (`US-07`/`US-11`); hộp thoại xem nhanh Omnibox cho `TREASURER` hiển thị nút chuyển quầy thu ngay cả khi kết quả căn hộ/cư dân không gắn `household_id`.

#### Nội dung mới
- Trong giai đoạn Sprint 3, mở rộng `ResidentsPage.tsx` với chức năng biến động cư trú, chỉ hiển thị thao tác biến động trên nhân khẩu chưa xóa mềm và siết điều kiện mở quầy thu ngân theo `household_id` trong `Header.tsx`.
- Hoàn thiện rà soát đặc tả cuối Sprint, đối chiếu đồng bộ với `docs/openapi.yaml`, lược đồ CSDL và toàn bộ `89` ca kiểm thử tích hợp.
