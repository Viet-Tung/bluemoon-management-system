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

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phân trang | Giao diện phác thảo cục bộ ban đầu (`ResidentsPage.tsx`) sử dụng lời gọi hàm chưa chuẩn `getResidents()` thay vì endpoint phân trang nhân khẩu theo hộ gia đình. | Xây dựng màn hình hai cột `ResidentsPage.tsx` (`/residents`) và modal tái sử dụng `ExcelImportModal.tsx` thay thế giao diện phác thảo cục bộ ban đầu. | Khởi tạo phiên bản |
| Thay đổi #2 | — | Tích hợp thanh tìm kiếm toàn cục Omnibox trên `Header.tsx` kết nối `ApiClient.globalSearch` với debounce `300ms` và modal xem nhanh cho vai trò `TREASURER`. | Khởi tạo phiên bản |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phạm vi kiểm thử | Qua kiểm thử giao diện phát hiện 3 vấn đề: `Header` truyền nguyên chuỗi tiêu đề kèm tiền tố nhãn vào query `?q=` khi điều hướng (`BUG_FE_US_23_OMNIBOX_PREFIX_01`), Omnibox vẫn hoạt động khi `must_change_password = true` (`BUG_FE_US_29_OMNIBOX_PW_LOCK_02`), và `ResidenceStatus` thiếu giá trị `DA_QUA_DOI` (`BUG_FE_US_05_DA_QUA_DOI_03`). | Bổ sung hàm `extractSearchKeyword` trong `Header.tsx` để loại bỏ tiền tố nhãn trước khi điều hướng `?q=`, đồng thời bổ sung điều kiện `!user?.must_change_password` cho `canSearch`. | `BUG_FE_US_23_OMNIBOX_PREFIX_01`, `BUG_FE_US_29_OMNIBOX_PW_LOCK_02`, `BUG_FE_US_05_DA_QUA_DOI_03` |
| Thay đổi #2 | — | Thêm giá trị `DA_QUA_DOI` vào `ResidenceStatus` trong `types/index.ts`, cùng bộ lọc và badge hiển thị trên `ResidentsPage.tsx`. | Đồng bộ theo phiên bản |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Thay đổi #1 | `ResidentsPage` chưa hiển thị tab/modal ghi nhận biến động cư trú và modal xem nhanh Omnibox của `TREASURER` hiển thị nút chuyển quầy thu ngay cả khi kết quả không có `household_id`. | Trong giai đoạn Sprint 3, mở rộng `ResidentsPage.tsx` với modal biến động cư trú và ẩn nút thao tác trên dòng đã xóa mềm, đồng thời siết điều kiện `canOpenCashierFromPreview` theo `household_id` trên `Header.tsx`. | Đồng bộ theo phiên bản |
| Hợp đồng OpenAPI | — | Cập nhật rà soát tài liệu thiết kế Frontend cuối Sprint, đồng bộ với đặc tả `RESIDENTS_SEARCH.md` (`v1.3`), thiết kế Backend, `docs/openapi.yaml` và kiểm thử tích hợp. | Đồng bộ theo phiên bản |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Nghiệp vụ hộ / cư dân | Thiết kế Frontend `v1.2` cho `ADMIN` và `ACCOUNTANT` truy cập `/residents`, `ExcelImportModal` mới chỉ import 1 bước, thiếu trường `permanent_address`/`no_cccd_reason`/`created_accounts`, thanh Omnibox mở cả cho `ADMIN`/`TREASURER` và thiếu `FEE_TYPE`, còn chứa tên biến state nội bộ và thuật ngữ `Hộ gia đình`. | Đồng bộ chuẩn 4 SSOT (`CR-FE-01`): đặt `RoleRoute(['BQT'])` cho `/residents`, nâng cấp `ExcelImportModal` sang quy trình 2 bước (`previewImportExcel` $\rightarrow$ `importExcel` hiển thị `created_accounts`), bổ sung `permanent_address` & `no_cccd_reason`, thu hẹp Omnibox về `BQT` & `ACCOUNTANT` có thêm `FEE_TYPE` và ẩn PII cho `ACCOUNTANT` (`NFR-011`), hiển thị `"Không tìm thấy kết quả"`, chuẩn hóa thuật ngữ `Hộ` và văn phong Design-Before-Code. | `CR-FE-01`, `NFR-011` |
