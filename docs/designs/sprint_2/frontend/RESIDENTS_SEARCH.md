# Thiết kế Frontend cụm Nhân khẩu Tìm kiếm

## Phiên bản hiện tại
v1.2

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [RESIDENTS_SEARCH.md](../../../specs/sprint_2/RESIDENTS_SEARCH.md) (`v1.3`)
- Thiết kế Backend tương ứng: [RESIDENTS_SEARCH.md](../backend/RESIDENTS_SEARCH.md) (`v1.3`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)

### Kiến trúc thành phần
Cụm Nhân khẩu và Tìm kiếm gồm trang quản lý nhân khẩu hai cột, modal nhập tệp Excel tái sử dụng trên cả `/residents` và `/apartments`, và thành phần tìm kiếm toàn cục Omnibox trên `Header`:

```text
frontend/src/
├── App.tsx                                    # Route /residents trong RoleRoute(['ADMIN', 'ACCOUNTANT'])
├── types/index.ts                             # Gender, ResidenceStatus, Resident, ImportResult, SearchHit, SearchResult
├── api/index.ts                               # getHouseholdResidents, createResident, updateResident, deleteResident, importExcel, globalSearch
├── components/
│   ├── common/ExcelImportModal.tsx            # Modal chọn .xlsx (<= 10MB) & bảng lỗi chi tiết theo dòng (252 dòng)
│   └── layout/Header.tsx                      # Thanh tìm kiếm Omnibox toàn cục & Modal xem nhanh cho TREASURER (445 dòng)
└── pages/residents/ResidentsPage.tsx          # Màn hình chọn hộ & quản lý danh sách nhân khẩu (1.287 dòng)
```

### Sơ đồ chuyển màn hình

```mermaid
flowchart LR
    A[Sidebar Nhan khau / Header Omnibox] --> B{Chon tu Omnibox}
    B -- ADMIN / ACCOUNTANT --> C[Dieu huong /residents /apartments /vehicles kem ?q= hoac ?household_id=]
    B -- TREASURER --> D[Mo Modal thong tin tra cuu nhanh]
    D -- Co household_id --> E[Nut Mo tai Quay thu ngan]
    C --> F[ResidentsPage]
    F --> G[ExcelImportModal]
    F --> H[Modal Them Sua Chi tiet Xoa mem Bien dong]
```

### Bố cục màn hình
- **Màn hình Nhân khẩu (`ResidentsPage.tsx`)**: Chia 2 vùng chính: danh sách/chọn hộ gia đình bên trái (có ô tìm hộ `debouncedHhSearch` và tự chọn hộ theo query `?household_id=`), và khu vực chi tiết bên phải gồm bộ lọc `statusFilter` (`ALL`, `THUONG_TRU`, `TAM_VANG`, `DA_CHUYEN_DI`, `DA_QUA_DOI`), hộp kiểm `includeDeleted` (chỉ `ADMIN`), bảng nhân khẩu `PAGE_SIZE = 20` và các nút thêm nhân khẩu, nhập Excel (chỉ `ADMIN`).
- **Modal Nhập Excel (`ExcelImportModal.tsx`)**: Khung tải tệp `.xlsx` giới hạn `10 MB`, hiển thị thống kê kết quả (`imported_rows/total_rows`) hoặc danh sách `rowErrors` từng dòng sai định dạng từ `ApiError.details`.
- **Thanh tìm kiếm Omnibox (`Header.tsx`)**: Đặt trên header, ẩn/vô hiệu hóa khi `must_change_password = true` hoặc vai trò `RESIDENT`, thả xuống danh sách tối đa 10 kết quả kèm badge phân loại thực thể (`Căn hộ`, `Hộ gia đình`, `Nhân khẩu`, `Phương tiện`).

### Thành phần giao diện
- `ResidentsPage`: 4 modal cơ bản Sprint 2 (`Thêm nhân khẩu mới`, `Cập nhật nhân khẩu`, `Hồ sơ nhân khẩu`, `Xác nhận xóa nhân khẩu` có `deleteReason` tùy chọn) kèm `ExcelImportModal` (và modal biến động nhân khẩu mở rộng ở Sprint 3).
- `ExcelImportModal`: Tái sử dụng tại cả `ResidentsPage` lẫn `ApartmentsPage`.
- `Header` (`Omnibox`): Hàm `extractSearchKeyword` loại bỏ tiền tố nhãn (`Căn hộ `, `Hộ `, `Biển số `) trước khi truyền `?q=` khi điều hướng.

### Quản lý trạng thái giao diện
- **`ResidentsPage`**: `households`, `hhSearch`, `debouncedHhSearch`, `selectedHouseholdId`, `selectedHousehold`, `residents`, `totalResidents`, `page` (`PAGE_SIZE = 20`), `statusFilter`, `includeDeleted`, `importOpen`, cùng state của các modal tạo (`fullName`, `dob`, `gender`, `cccd`, `phone`, `email`, `relationship`, `isHead`), sửa (`editTarget`, ...), chi tiết (`detailResident`) và xóa mềm (`deleteTarget`, `deleteReason`).
- **`ExcelImportModal`**: `selectedFile`, `uploading`, `result: ImportResult | null`, `errorSummary`, `rowErrors: ApiErrorDetail[]`.
- **`Header`**: `searchQuery`, `searchOpen`, `searching`, `searchHits: SearchHit[]`, `searchError`, `previewHit: SearchHit | null`, `canSearch = !user?.must_change_password && hasRole('ADMIN', 'ACCOUNTANT', 'TREASURER')`.

### Tích hợp API
- `ApiClient.getHouseholdResidents(householdId, { page, page_size: PAGE_SIZE, residence_status, include_deleted })`.
- `ApiClient.createResident(householdId, payload)`, `getResident(residentId)`, `updateResident(residentId, payload)`, `deleteResident(residentId, reason)`.
- `ApiClient.importExcel(file)` dùng `FormData` upload `.xlsx` (`multipart/form-data`, tránh gắn cứng `Content-Type: application/json`).
- `ApiClient.globalSearch(q, 10)` gọi sau `300ms` debounce trên `Header.tsx`.

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
Bản mẫu `ResidentsPage.tsx` ở `f8e4d27`/`f9536d4` gọi endpoint không chuẩn `getResidents()` và đã bị xóa tại `fb3a1f4`.

#### Nội dung mới
Commits `40f3dbb` và `0971acd` (`26/11/2026`) xây dựng mới hoàn toàn `ResidentsPage.tsx`, `ExcelImportModal.tsx` và tích hợp Omnibox trên `Header.tsx`. Ở bản này, `Header` truyền nguyên chuỗi tiêu đề có tiền tố khi nhảy trang, Omnibox chưa chặn khi chưa đổi mật khẩu và `ResidenceStatus` thiếu `DA_QUA_DOI`.

### v1.1

#### Nội dung cũ
Sai tiền tố điều hướng `?q=`, Omnibox vẫn hoạt động khi `must_change_password = true`, thiếu `DA_QUA_DOI` (`BUG_FE_US_23_OMNIBOX_PREFIX_01`, `BUG_FE_US_29_OMNIBOX_PW_LOCK_02`, `BUG_FE_US_05_DA_QUA_DOI_03`).

#### Nội dung mới
Commits `704945d` và `d8388a6` (`27/11/2026`) bổ sung `extractSearchKeyword`, điều kiện `!user?.must_change_password` cho `canSearch`, và thêm `DA_QUA_DOI` vào `types/index.ts` cùng bộ lọc/badge `ResidentsPage`.

### v1.2

#### Nội dung cũ
`ResidentsPage` chưa hiển thị tab/modal ghi nhận biến động cư trú và modal xem nhanh Omnibox của `TREASURER` hiển thị nút chuyển quầy thu ngay cả khi kết quả không có `household_id`.

#### Nội dung mới
Sprint 3 mở rộng `ResidentsPage.tsx` (`84eb6d0`) với modal biến động cư trú và ẩn nút thao tác trên dòng đã xóa mềm, đồng thời `3b951db` (`12/12/2026`) siết điều kiện `canOpenCashierFromPreview` trên `Header.tsx`.
