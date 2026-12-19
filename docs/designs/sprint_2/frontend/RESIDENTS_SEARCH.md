# Thiết kế Frontend cụm Nhân khẩu Tìm kiếm

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [RESIDENTS_SEARCH.md](../../../specs/sprint_2/RESIDENTS_SEARCH.md) (`v2.0`)
- Thiết kế Backend tương ứng: [RESIDENTS_SEARCH.md](../backend/RESIDENTS_SEARCH.md) (`v2.0`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)

### Kiến trúc thành phần
Cụm Nhân khẩu và Tìm kiếm gồm trang quản lý nhân khẩu hai cột (`/residents` — chỉ **`BQT`**), modal nhập tệp Excel 2 bước tái sử dụng trên `/residents` và `/apartments` (`BQT`), và thành phần tìm kiếm tổng hợp Omnibox trên `Header` (`BQT` và `ACCOUNTANT`):

```text
frontend/src/
├── App.tsx                                    # Route /residents trong RoleRoute(['BQT'])
├── types/index.ts                             # Gender, ResidenceStatus, Resident, ImportPreviewResult, ImportResult, SearchEntityType (+ FEE_TYPE), SearchHit
├── api/index.ts                               # getHouseholdResidents, createResident, updateResident, deleteResident, previewImportExcel, importExcel, globalSearch
├── components/
│   ├── common/ExcelImportModal.tsx            # Quy trình 2 bước Xem trước -> Xác nhận nhập .xlsx (<= 10MB)
│   └── layout/Header.tsx                      # Thanh tìm kiếm Omnibox cho BQT & ACCOUNTANT (tuân NFR-011)
└── pages/residents/ResidentsPage.tsx          # Màn hình chọn hộ & quản lý danh sách nhân khẩu (chỉ BQT)
```

### Sơ đồ chuyển màn hình

```mermaid
flowchart LR
    A[Sidebar Nhan khau / Header Omnibox] --> B{Phan quyen Omnibox}
    B -- BQT --> C[Tim 5 loai thuc the & Dieu huong /residents /apartments /vehicles /fee-catalog]
    B -- ACCOUNTANT --> D[Chi tim HOUSEHOLD APARTMENT FEE_TYPE -> Dieu huong /apartments /fee-catalog]
    C --> E[ResidentsPage chi BQT]
    E --> F[ExcelImportModal Buoc 1 Xem truoc -> Buoc 2 Xac nhan]
    E --> G[Modal Them Sua Chi tiet Xoa mem]
```

### Bố cục màn hình
- **Màn hình Nhân khẩu (`ResidentsPage` — chỉ `BQT`)**: Chia 2 vùng chính: danh sách/chọn Hộ bên trái (có tìm Hộ và chọn theo query `?household_id=`), và khu vực chi tiết bên phải gồm bộ lọc `residence_status` (`THUONG_TRU`, `TAM_VANG`, `DA_CHUYEN_DI`, `DA_QUA_DOI`), tùy chọn xem bản ghi đã xóa mềm (`include_deleted`), bảng nhân khẩu `PAGE_SIZE = 20` và các nút thêm nhân khẩu, nhập Excel (`BQT`).
- **Modal Nhập Excel 2 bước (`ExcelImportModal`)**:
  - **Bước 1 (Xem trước):** Chọn tệp `.xlsx` (`<= 10 MB`), gọi `POST /import/excel/preview` hiển thị thống kê `valid_rows`/`error_rows` và bảng chi tiết từng dòng/cột lỗi mà chưa lưu DB.
  - **Bước 2 (Xác nhận nhập):** Chỉ mở nút xác nhận khi sạch lỗi, gọi `POST /import/excel`, hiển thị `households_created`, `residents_created` và danh sách tài khoản Cư dân vừa khởi tạo (`created_accounts`) hoặc danh sách lỗi chi tiết nếu gặp `422 IMPORT_FAILED`.
- **Thanh tìm kiếm Omnibox (`Header`)**: Chỉ hiển thị cho **`BQT`** và **`ACCOUNTANT`** (sau khi hoàn tất đổi mật khẩu lần đầu); thả xuống danh sách kết quả kèm badge phân loại thực thể (`Căn hộ`, `Hộ`, `Nhân khẩu`, `Phương tiện`, `Khoản thu` — với `ACCOUNTANT` chỉ hiển thị `Căn hộ`, `Hộ`, `Khoản thu`), và hiển thị `"Không tìm thấy kết quả"` khi rỗng (`AC-23.3`).

### Thành phần giao diện
- `ResidentsPage`: 4 modal cơ bản (`Thêm nhân khẩu mới`, `Cập nhật nhân khẩu` kèm trường bắt buộc `permanent_address` và lý do chưa cấp CCCD `no_cccd_reason`, `Hồ sơ nhân khẩu`, `Xác nhận ngừng theo dõi/xóa nhân khẩu`), tích hợp `ExcelImportModal`.
- `ExcelImportModal`: Tái sử dụng tại cả `ResidentsPage` và `ApartmentsPage` cho `BQT`.
- `Header` (`Omnibox`): Tách bỏ tiền tố nhãn tiêu đề khi truyền `?q=` sang màn hình đích đúng thẩm quyền vai trò (`ACCOUNTANT` không điều hướng sang `/residents`).

### Quản lý trạng thái giao diện
- **`ResidentsPage`**: Danh sách Hộ & trạng thái tìm kiếm chọn hộ, dữ liệu danh sách nhân khẩu phân trang (`PAGE_SIZE = 20`, tổng bản ghi), bộ lọc trạng thái cư trú & cờ `include_deleted`, trạng thái hiển thị các modal thêm/sửa/chi tiết/xóa mềm/import.
- **`ExcelImportModal`**: Tệp `.xlsx` đã chọn, trạng thái tải lên ở Bước 1/Bước 2, kết quả xem trước `ImportPreviewResult`, danh sách lỗi theo dòng, kết quả nhập `ImportResult` kèm danh sách tài khoản Cư dân khởi tạo.
- **`Header` (`Omnibox`)**: Chuỗi tìm kiếm có debounce `300ms`, danh sách kết quả `SearchHit[]`, trạng thái đang tìm/không có kết quả và quyền hiển thị Omnibox theo `BQT` / `ACCOUNTANT` sau đổi mật khẩu lần đầu.

### Tích hợp API
- `ApiClient.getHouseholdResidents(householdId, { page, page_size: PAGE_SIZE, residence_status, include_deleted })`.
- `ApiClient.createResident(householdId, payload)`, `getResident(residentId)`, `updateResident(residentId, payload)`, `deleteResident(residentId, reason)`.
- `ApiClient.previewImportExcel(file)` $\rightarrow$ `POST /api/v1/import/excel/preview`; `ApiClient.importExcel(file)` $\rightarrow$ `POST /api/v1/import/excel` (`multipart/form-data`).
- `ApiClient.globalSearch(q, 10)` $\rightarrow$ `GET /api/v1/search` (gọi sau `300ms` debounce).

## Truy vết Tiêu chí nghiệm thu (AC Traceability)

| US / AC | Thành phần thiết kế | Ghi chú |
| :--- | :--- | :--- |
| `AC-04.1` | `ExcelImportModal` (Bước 1), `ApiClient.previewImportExcel` | Tải `.xlsx` (`<= 10 MB`) gọi `POST /import/excel/preview`, hiện `valid_rows`/`error_rows` và bảng lỗi chi tiết |
| `AC-04.2` | `ExcelImportModal` (Bước 2), `ApiClient.importExcel` | Khóa nút xác nhận khi có lỗi; hiện chi tiết lỗi dòng/cột khi gặp `422 IMPORT_FAILED` |
| `AC-04.3` | `ExcelImportModal` (Bước 2), `ImportResult` | Hiển thị `households_created`, `residents_created` và danh sách `created_accounts` |
| `AC-04.4` | `ExcelImportModal` | Thông báo lỗi kết nối và cho phép thao tác lại khi transaction backend rollback |
| `AC-05.1` | `ResidentsPage` (Modal `Thêm nhân khẩu mới`), `createResident` | Chỉ `BQT` truy cập; có trường bắt buộc `permanent_address`, kiểm tra hộ `ACTIVE` và Chủ hộ |
| `AC-05.2` | `ResidentsPage` (Modal thêm/sửa), `createResident`, `updateResident` | Hiển thị thông báo lỗi `DUPLICATE_CCCD` kèm Mã căn hộ đối chiếu từ backend |
| `AC-05.3` | `ResidentsPage` (Modal thêm/sửa) | Cho phép bỏ trống `cccd` đối với trẻ nhỏ khi nhập `no_cccd_reason` |
| `AC-06.1` | `ResidentsPage` (Modal `Cập nhật nhân khẩu`), `updateResident` | Cho phép `BQT` cập nhật thông tin kể cả Chủ hộ |
| `AC-06.2` | `ResidentsPage` (Modal xác nhận xóa mềm), `deleteResident` | Hiển thị lỗi khi backend từ chối xóa Chủ hộ (`CANNOT_DELETE_HEAD`) |
| `AC-06.3` | `ResidentsPage` (lọc `include_deleted`), `deleteResident` | Xóa mềm qua `deleteResident(residentId, reason)`, hỗ trợ `BQT` bật `include_deleted` tra cứu |
| `AC-23.1` | `Header` (Omnibox), `ApiClient.globalSearch` | Gõ từ khóa không dấu tiếng Việt, debounce `300ms` gọi `GET /api/v1/search` |
| `AC-23.2` | `Header` (Omnibox), `ApiClient.globalSearch` | Dùng debounce `300ms` và hiển thị trạng thái đang tìm, đáp ứng `<= 1s` |
| `AC-23.3` | `Header` (Omnibox) | Hiển thị đúng chuỗi `"Không tìm thấy kết quả"` khi danh sách kết quả rỗng |
| `AC-23.4` | `Header` (Omnibox), `SearchEntityType` (`FEE_TYPE`) | Hiển thị badge phân loại `Khoản thu` và điều hướng `/fee-catalog` |
| `AC-23.5` | `Header` (Omnibox), `RoleRoute(['BQT'])` | `ACCOUNTANT` chỉ thấy `Căn hộ`, `Hộ`, `Khoản thu` (không có `Nhân khẩu`, không điều hướng `/residents`, tuân `NFR-011`) |

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| `ResidentsPage.tsx` & `ExcelImportModal.tsx` | Bản phác thảo dùng hàm chưa chuẩn `getResidents()` | Xây dựng màn hình 2 cột `/residents` và modal import Excel tái sử dụng | Khởi tạo phiên bản |
| Omnibox trên `Header.tsx` | Chưa có thanh tìm kiếm tổng hợp | Tích hợp `ApiClient.globalSearch` (debounce `300ms`) và xem nhanh `TREASURER` | Khởi tạo phiên bản |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| `extractSearchKeyword` | `Header` truyền nguyên tiền tố nhãn vào `?q=` | Bóc tiền tố nhãn trước khi điều hướng `?q=` | `BUG_FE_US_23_OMNIBOX_PREFIX_01` |
| Khóa Omnibox `canSearch` | Vẫn tìm được khi `must_change_password = true` | Bổ sung điều kiện `!user?.must_change_password` | `BUG_FE_US_29_OMNIBOX_PW_LOCK_02` |
| `ResidenceStatus.DA_QUA_DOI` | Thiếu giá trị `DA_QUA_DOI` trong `types/index.ts` | Bổ sung `DA_QUA_DOI` kèm bộ lọc và badge trên `ResidentsPage.tsx` | `BUG_FE_US_05_DA_QUA_DOI_03` |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Modal biến động cư trú | Chưa có trên `ResidentsPage.tsx` | Bổ sung Sprint 3, ẩn nút thao tác trên dòng đã xóa mềm | Đồng bộ theo phiên bản |
| `canOpenCashierFromPreview` | Hiện nút quầy thu cả khi thiếu `household_id` | Siết điều kiện theo `household_id` trên `Header.tsx` | Đồng bộ theo phiên bản |
| Đối chiếu cuối Sprint | Chưa rà soát đối chiếu cuối Sprint | Đối chiếu `RESIDENTS_SEARCH.md` (`v1.3`), BE, `docs/openapi.yaml` và kiểm thử | Đồng bộ theo phiên bản |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| RBAC `/residents` | Cho `ADMIN` và `ACCOUNTANT` truy cập `/residents` | Đặt `RoleRoute(['BQT'])` chỉ cho `BQT` | `CR-FE-01`, `NFR-011` |
| `ExcelImportModal` 2 bước | Chỉ import 1 bước | Nâng cấp `previewImportExcel` → `importExcel`, hiện `created_accounts` | `CR-FE-01` |
| `permanent_address` & `no_cccd_reason` | Thiếu hai trường trên form nhân khẩu | Bổ sung hai trường trong modal thêm/sửa nhân khẩu | `CR-FE-01` |
| Omnibox RBAC & `FEE_TYPE` | Mở cho `ADMIN`/`TREASURER`, thiếu `FEE_TYPE` | Thu hẹp `BQT`/`ACCOUNTANT`, thêm `FEE_TYPE`, ẩn PII với `ACCOUNTANT` | `CR-FE-01`, `NFR-011` |
| Trạng thái rỗng & thuật ngữ | Còn biến state nội bộ và `Hộ gia đình` | Hiển thị `"Không tìm thấy kết quả"`, chuẩn hóa `Hộ` và Design-Before-Code | `CR-FE-01` |
