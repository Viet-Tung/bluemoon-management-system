# Thiết kế Frontend cụm Căn hộ Hộ gia đình

## Phiên bản hiện tại
v1.2

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [APARTMENTS_HOUSEHOLDS.md](../../../specs/sprint_1/APARTMENTS_HOUSEHOLDS.md) (`v1.4`)
- Thiết kế Backend tương ứng: [APARTMENTS_HOUSEHOLDS.md](../backend/APARTMENTS_HOUSEHOLDS.md) (`v1.4`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)

### Kiến trúc thành phần
Cụm Căn hộ Hộ gia đình ở tầng giao diện được triển khai trong `ApartmentsPage.tsx` (tuyến `/apartments`, bảo vệ bởi `RoleRoute(['ADMIN', 'ACCOUNTANT'])`) kết hợp điều hướng tìm kiếm nhanh từ `Header.tsx`:

```text
frontend/src/
├── App.tsx                                   # Route /apartments với RoleRoute(['ADMIN', 'ACCOUNTANT'])
├── types/index.ts                            # Apartment, Household, ResidentAccount, HouseholdCreated, Resident
├── api/index.ts                              # getApartments, createApartment, updateApartment, getHouseholds,
│                                             # createHousehold, updateHousehold, deactivateHousehold, transferApartment, changeHead
├── components/layout/Header.tsx              # Omnibox điều hướng tới /apartments?tab=...&q=...
└── pages/apartments/ApartmentsPage.tsx       # Hai tab Căn hộ & Hộ gia đình kèm đầy đủ modal nghiệp vụ
```

### Sơ đồ chuyển màn hình

```mermaid
flowchart TD
    A[Sidebar hoac Omnibox] --> B[ApartmentsPage /apartments]
    B --> C[Tab Can ho activeTab apartments]
    B --> D[Tab Ho gia dinh activeTab households]
    C --> E[Modal Them Sua Can ho area_m2 chuoi]
    D --> F[Modal Them Ho va Chu ho + createdHhResult]
    D --> G[Modal Sua Ho editHhOpen]
    D --> H[Modal Doi Chu ho changeHeadOpen]
    D --> I[Modal Chuyen nhuong transferOpen]
    D --> J[Modal Ngung quan ly deactivateOpen]
```

### Bố cục màn hình
- **Thanh chuyển Tab và Tiêu đề**: Chuyển đổi qua lại giữa tab `Danh sách Căn hộ ({aptTotal})` (`apartments`) và tab `Danh sách Hộ gia đình ({hhTotal})` (`households`), đồng bộ tham số truy vấn URL `?tab=&q=` (nếu xuất phát từ thanh tìm kiếm Omnibox), kèm nút tác vụ chính `Thêm căn hộ mới` / `Khai báo hộ gia đình` (theo `isAdmin`).
- **Tab `Danh sách Căn hộ ({aptTotal})`**: Thanh lọc gồm ô tìm mã căn (`aptSearch`), dropdown chọn tầng (nạp đủ cho cả `ADMIN` và `ACCOUNTANT` từ `allApartments`), dropdown trạng thái (`ACTIVE`/`INACTIVE`) và bảng căn hộ (`PAGE_SIZE = 20`) kèm nút Sửa (`isAdmin`).
- **Tab `Danh sách Hộ gia đình ({hhTotal})`**: Ô tìm kiếm debounce `300ms`, bộ lọc trạng thái (`hhStatusFilter`), bảng danh sách hộ (`PAGE_SIZE = 20`) hiển thị mã hộ, căn hộ đang ở, chủ hộ, số nhân khẩu, trạng thái và các thao tác Sửa hộ, Đổi chủ hộ, Chuyển nhượng, Ngừng quản lý (`isAdmin`).
- **Nhóm Modal nghiệp vụ**: `Thêm căn hộ mới` / Sửa căn hộ; `Khai báo hộ gia đình` kèm thông tin chủ hộ và hộp thoại hiển thị `createdHhResult` (`username`, `temporary_password`); Sửa liên hệ hộ; Đổi chủ hộ; Chuyển nhượng căn hộ; Ngừng quản lý hộ; Nhập Excel cư dân (`importOpen`, mở rộng Sprint 2 `US-04`).

### Thành phần giao diện
- `ApartmentsPage`: Component điều phối hai luồng dữ liệu Căn hộ và Hộ gia đình trên cùng trang `/apartments`, ẩn nút ghi nếu người dùng không có quyền `ADMIN`.
- Form nhập `area_m2`: Lưu trữ bằng chuỗi (`aptArea`, `editArea`) và chuyển đổi bằng `parseFloat` khi submit để hỗ trợ số diện tích thập phân.
- Modal Đổi chủ hộ (`changeHeadOpen`): Tải ứng viên hợp lệ trong hộ qua `ApiClient.getHouseholdResidents` (lọc `!r.is_deleted` và `THUONG_TRU`/`TAM_VANG`).
- Modal Tạo hộ (`addHhOpen`) và `createdHhResult`: Tự động reset `headDob` (`1990-01-01`), `headGender` (`NAM`) cùng toàn bộ trường khác sau khi khai báo hộ thành công.

### Quản lý trạng thái giao diện
- **Chuyển tab và tải tham chiếu**: `activeTab` (`'apartments' | 'households'`), `allApartments`, `allApartmentsLoaded`, `allActiveHouseholds`, `loading`, `errorMessage`.
- **Quản lý Căn hộ**: `apartments`, `aptTotal`, `aptPage` (`PAGE_SIZE = 20`), `aptSearch`, `aptFloorFilter`, `aptStatusFilter`, `addAptOpen`, `aptCode`, `aptFloor`, `aptArea`, `aptNote`, `editAptOpen`, `selectedApt`, `editFloor`, `editArea`, `editStatus`, `editNote`.
- **Quản lý Hộ gia đình**: `households`, `hhTotal`, `hhPage`, `hhSearch`, `debouncedHhSearch`, `hhStatusFilter`, trạng thái modal tạo (`addHhOpen`, `hhCode`, `hhApartmentId`, `headName`, `headDob`, `headGender`, `headCccd`, ...), `createdHhResult`, modal sửa (`editHhOpen`), modal đổi chủ hộ (`changeHeadOpen`, `headCandidates`, `loadingHeadCandidates`, `newHeadResidentId`, `changeHeadDate`, `changeHeadReason`), modal chuyển nhượng (`transferOpen`, `transferSourceHh`, `transferTargetHhId`, `transferDate`, `transferReason`) và modal ngừng hộ (`deactivateOpen`, `targetHh`, `deactivateReason`).

### Tích hợp API
- `ApiClient.fetchAllPages((page, pageSize) => ApiClient.getApartments({ page, page_size: pageSize }))` nạp toàn bộ danh sách tầng/căn hộ tham chiếu cho cả `ADMIN` và `ACCOUNTANT`.
- `ApiClient.getApartments`, `createApartment`, `updateApartment` $\rightarrow$ cụm endpoints `/api/v1/apartments*`.
- `ApiClient.getHouseholds`, `createHousehold`, `updateHousehold`, `deactivateHousehold`, `transferApartment`, `changeHead` $\rightarrow$ cụm endpoints `/api/v1/households*`.
- `ApiClient.getHouseholdResidents(hh.id, { page: 1, page_size: 100 })` $\rightarrow$ lấy danh sách nhân khẩu ứng viên cho modal Đổi chủ hộ.

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
- Giao diện quản lý căn hộ mới dừng ở bản phác thảo giao diện cục bộ dùng dữ liệu mẫu ban đầu, chưa kết nối API Backend `/api/v1/apartments` và `/api/v1/households`.

#### Nội dung mới
- Xây dựng hoàn chỉnh trang `ApartmentsPage` (`/apartments`) với hai tab Căn hộ và Hộ gia đình, tích hợp `ApiClient` kết nối thực tế tới cụm API `/api/v1/apartments` và `/api/v1/households`.

### v1.1

#### Nội dung cũ
- Trường diện tích `area_m2` dùng state số nguyên làm mất dấu thập phân khi nhập liệu.
- Thiếu modal sửa thông tin hộ và đổi chủ hộ trên tab Hộ gia đình; tuyến `/apartments` chưa có lớp bảo vệ `RoleRoute`.

#### Nội dung mới
- Xử lý `BUG_FE_US_01_RBAC_DECIMAL_04` (nhập liệu): chuyển `aptArea`/`editArea` sang state chuỗi kết hợp `parseFloat` khi gửi yêu cầu để giữ chính xác giá trị thập phân của `area_m2`.
- Xử lý `BUG_FE_US_01_RBAC_DECIMAL_04` (nghiệp vụ & phân quyền): bổ sung modal sửa thông tin hộ (`editHhOpen`), modal đổi chủ hộ (`changeHeadOpen`) và gắn `RoleRoute(['ADMIN', 'ACCOUNTANT'])` bảo vệ tuyến `/apartments`.

### v1.2

#### Nội dung cũ
- `loadReferenceOptions` chỉ tải `allApartments` khi người dùng là `ADMIN`, khiến `ACCOUNTANT` thiếu danh sách tầng lọc căn hộ.
- Điều hướng từ Omnibox truyền `?q=` còn nguyên tiền tố chữ gây rỗng kết quả; modal thêm hộ không reset `headDob` và `headGender`.

#### Nội dung mới
- Mở rộng quyền tải danh sách tầng tham chiếu cho cả `ADMIN` và `ACCOUNTANT` thông qua `fetchAllPages`, đồng thời hoàn thiện luồng xem chi tiết và lọc danh sách hộ gia đình.
- Xử lý `BUG_FE_US_01_APARTMENT_FLOOR_SEARCH_02`: tách tiền tố chuỗi điều hướng Omnibox (`?tab=&q=`), reset đầy đủ `headDob` (`1990-01-01`) và `headGender` (`NAM`) sau khi tạo hộ thành công, kèm rà soát đồng bộ thiết kế Frontend với đặc tả `APARTMENTS_HOUSEHOLDS.md` (`v1.4`), `docs/openapi.yaml` và kết quả kiểm thử liên thông trước nghiệm thu Sprint 1.
