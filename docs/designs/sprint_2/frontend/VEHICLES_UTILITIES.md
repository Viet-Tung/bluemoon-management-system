# Thiết kế Frontend cụm Phương tiện Chỉ số Tiện ích

## Phiên bản hiện tại
v1.1

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [VEHICLES_UTILITIES.md](../../../specs/sprint_2/VEHICLES_UTILITIES.md) (`v1.3`)
- Thiết kế Backend tương ứng: [VEHICLES_UTILITIES.md](../backend/VEHICLES_UTILITIES.md) (`v1.2`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)

### Kiến trúc thành phần
Quản lý phương tiện đặt tại màn hình riêng `/vehicles` (`VehiclesPage.tsx`), còn quản lý nhập và chỉnh sửa chỉ số công tơ điện/nước tích hợp thành tab `utilities` trong `BillingPage.tsx` (`/billing`):

```text
frontend/src/
├── App.tsx                                 # Route /vehicles và /billing (RoleRoute(['ADMIN', 'ACCOUNTANT']))
├── components/layout/Sidebar.tsx           # Menu "Phương tiện gửi xe" và "Kỳ thu & Giấy báo phí"
├── types/index.ts                          # VehicleType, VehicleStatus, Vehicle, UtilityReading
├── api/index.ts                            # getVehicles, createVehicle, updateVehicle, unregisterVehicle, getUtilityReadings, createUtilityReading, updateUtilityReading
└── pages/
    ├── vehicles/VehiclesPage.tsx           # Màn hình quản lý phương tiện gửi xe (648 dòng)
    └── billing/BillingPage.tsx             # Tab 'utilities' nhập & sửa chỉ số công tơ
```

### Sơ đồ chuyển màn hình

```mermaid
flowchart LR
    A[Route ADMIN / ACCOUNTANT] --> B[Man hinh VehiclesPage]
    A --> C[Man hinh BillingPage]
    B --> D[Modal Dang ky xe moi ADMIN]
    B --> E[Modal Cap nhat / Huy dang ky xe ADMIN]
    C --> F[Tab Chi so dien nuoc]
    F --> G[Modal Nhap chi so / Cap nhat chi so]
```

### Bố cục màn hình
- **Màn hình Phương tiện gửi xe (`VehiclesPage.tsx`)**: Thanh lọc gồm ô tìm kiếm biển số (`plateSearch`, tự nhận query `?q=` khi điều hướng từ Omnibox), lọc hộ gia đình (`householdFilter`), lọc loại xe (`typeFilter`) và trạng thái (`statusFilter`); bảng danh sách `PAGE_SIZE = 20` hiển thị biển số, loại xe, hãng/màu, hộ sở hữu, ngày đăng ký/hủy và trạng thái badge; nút `Đăng ký xe mới` chỉ hiện cho `ADMIN`.
- **Tab Chỉ số điện nước (`BillingPage.tsx` tab `'utilities'`)**: Lọc theo kỳ thu (`utilPeriodFilter`), khoản thu (`utilFeeFilter`, lọc khoản thu tính theo chỉ số) và hộ gia đình (`utilHouseholdFilter`); bảng chỉ số hiển thị hộ, dịch vụ, kỳ thu, chỉ số đầu, chỉ số cuối, tiêu thụ, đơn giá và thành tiền, kèm modal tạo và sửa chỉ số.

### Thành phần giao diện
- `VehiclesPage`: 3 modal chức năng gồm `Đăng ký phương tiện gửi xe mới`, `Cập nhật phương tiện <biển số>` và `Hủy đăng ký gửi xe` (cho phép chọn ngày hủy mặc định hôm nay).
- `BillingPage` (`tab = 'utilities'`): Modal `Nhập chỉ số Điện / Nước` (có tùy chọn nhập `unit_price` riêng hoặc để trống lấy tự động từ biểu giá kỳ) và modal `Cập nhật chỉ số — Hộ <mã hộ>`.

### Quản lý trạng thái giao diện
- **`VehiclesPage`**: `vehicles: Vehicle[]`, `total`, `page` (`PAGE_SIZE = 20`), `households: Household[]`, `plateSearch`, `debouncedPlate`, `householdFilter`, `typeFilter`, `statusFilter`, cùng state cho modal thêm (`addOpen`, `newHouseholdId`, `newPlateNumber`, `newVehicleType`, `newBrand`, `newColor`, `newRegisteredDate`), sửa (`editTarget`, ...) và hủy (`unregisterTarget`, `unregisterDate`).
- **`BillingPage` (tab `'utilities'`)**: `readings: UtilityReading[]`, `readingsTotal`, `readingsPage`, `utilPeriodFilter`, `utilFeeFilter`, `utilHouseholdFilter`, state modal tạo (`addReadingOpen`, `readPeriodId`, `readHouseholdId`, `readFeeTypeId`, `prevIndex`, `currIndex`, `readUnitPrice`) và sửa (`editReadingOpen`, `editReadingTarget`, `editPrevIndex`, `editCurrIndex`, `editReadUnitPrice`).

### Tích hợp API
- Phương tiện: `ApiClient.getVehicles({ page, page_size: 20, household_id, status, vehicle_type, plate_number })`; `ApiClient.createVehicle`; `ApiClient.updateVehicle`; `ApiClient.unregisterVehicle(id, { unregistered_date })`.
- Chỉ số điện/nước: `ApiClient.getUtilityReadings({ page, page_size: 20, billing_period_id, fee_type_id, household_id })`; `ApiClient.createUtilityReading`; `ApiClient.updateUtilityReading`.

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
- Chưa có giao diện Frontend quản lý phương tiện và chỉ số công tơ điện nước.

#### Nội dung mới
- Thiết kế và hoàn thiện màn hình `VehiclesPage.tsx` (`/vehicles`) hỗ trợ tra cứu, đăng ký, cập nhật và hủy đăng ký phương tiện theo phân quyền `ADMIN`/`ACCOUNTANT`.
- Triển khai tab `utilities` trong `BillingPage.tsx` (`/billing`) phục vụ lọc, nhập mới và chỉnh sửa chỉ số công tơ điện nước (`UtilityReading`) kết nối đầy đủ tới API Sprint 2.

### v1.1

#### Nội dung cũ
- Thanh tìm kiếm Omnibox trên `Header.tsx` khi điều hướng sang `/vehicles?q=...` còn giữ tiền tố `Biển số ` khiến ô lọc `plateSearch` trên `/vehicles` không tự khớp biển số xe.

#### Nội dung mới
- Chuẩn hóa cơ chế bóc tách tiền tố nhãn từ Omnibox (`extractSearchKeyword`), bảo đảm luồng tìm kiếm chuyển thẳng sang `/vehicles?q=...` điền đúng biển số vào `plateSearch`.
- Hoàn thiện rà soát tài liệu thiết kế Frontend cuối Sprint, đồng bộ với đặc tả `VEHICLES_UTILITIES.md` (`v1.3`), thiết kế Backend (`v1.2`), `docs/openapi.yaml` và kiểm thử tích hợp.
