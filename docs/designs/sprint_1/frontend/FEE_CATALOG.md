# Thiết kế Frontend cụm Danh mục Khoản thu

## Phiên bản hiện tại
v1.2

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [FEE_CATALOG.md](../../../specs/sprint_1/FEE_CATALOG.md) (`v1.4`)
- Thiết kế Backend tương ứng: [FEE_CATALOG.md](../backend/FEE_CATALOG.md) (`v1.4`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)

### Kiến trúc thành phần
Cụm Danh mục Khoản thu được đặt tại trang `FeeCatalogPage.tsx` (tuyến `/fee-catalog`, giới hạn `RoleRoute(['ADMIN', 'ACCOUNTANT'])`) kết nối `ApiClient` và hệ thống component dùng chung (`Button`, `Input`, `Badge`, `Modal`, `ToastContext`):

```text
frontend/src/
├── App.tsx                               # Route /fee-catalog với RoleRoute(['ADMIN', 'ACCOUNTANT'])
├── types/index.ts                        # FeeGroup, CalcMethod, VehicleType, FeeCycle, FeeStatus, FeeType, FeeRate, ServiceProvider
├── api/index.ts                          # getFeeTypes, createFeeType, updateFeeType, deactivateFeeType, getServiceProviders
└── pages/billing/FeeCatalogPage.tsx      # Bảng danh mục khoản thu, bộ lọc, modal Thêm/Sửa và RatesModal (US-14)
```

### Sơ đồ chuyển màn hình

```mermaid
flowchart TD
    A[Sidebar Danh muc Khoan thu] --> B[FeeCatalogPage /fee-catalog]
    B --> C[Modal Them khoan thu addModalOpen]
    B --> D[Modal Sua khoan thu editModalOpen]
    B --> E[Hop thoai Ngung ap dung]
    B --> F[Modal Don gia ratesModalOpen US-14]
```

### Bố cục màn hình
- **Thanh tiêu đề**: Tiêu đề Danh mục Khoản thu kèm nút `Tạo khoản thu mới`.
- **Thanh bộ lọc**: Ô tìm kiếm từ khóa cục bộ theo tên/mã (`searchKw`), bộ lọc nhóm phí (`groupFilter`: `ALL`, `MANAGEMENT`, `PARKING`, `UTILITY`, `OTHER`) và bộ lọc trạng thái (`statusFilter`: `ALL`, `ACTIVE`, `INACTIVE`).
- **Bảng khoản thu (`PAGE_SIZE = 50`)**: Hiển thị cột mã khoản thu, tên khoản thu, nhãn nhóm phí, phương pháp tính (`PER_M2`, `PER_HOUSEHOLD`, `PER_PERSON`, `PER_VEHICLE`, `METERED`), đơn vị (`unit_label`), thông tin thu hộ (`is_pass_through` + tên nhà cung cấp từ `providerMap`), chu kỳ và hạn nộp (`cycle`, `due_day`), đơn giá hiện hành (`current_unit_price`), trạng thái `ACTIVE`/`INACTIVE` và các nút thao tác Sửa, `Đơn giá`, Ngừng áp dụng.
- **Hộp thoại Thêm mới và Chỉnh sửa**: Form có cấu trúc chọn `fee_group`, `calc_method`, hiển thị có điều kiện `vehicle_type` khi `calc_method === 'PER_VEHICLE'`, checkbox `is_pass_through` và dropdown nhà cung cấp chỉ liệt kê `activeProviders` (`is_active = true`).

### Thành phần giao diện
- `FeeCatalogPage`: Component chính quản lý tải danh sách khoản thu, nạp song song danh sách nhà cung cấp qua `fetchAllPages` phục vụ ánh xạ tên hiển thị và chọn liên kết thu hộ.
- Dropdown `provider_id` trong modal Tạo mới (`addModalOpen`) và Chỉnh sửa (`editModalOpen`): Lọc qua `activeProviders` (`providers.filter((p) => p.is_active)`), kèm tùy chọn rỗng cho phép bỏ liên kết nhà cung cấp khi sửa khoản thu hộ.
- Modal Quản lý đơn giá (`RatesModal`, mở rộng từ Sprint 2 `US-14`): Nối trực tiếp trên từng dòng khoản thu để cấu hình lịch sử đơn giá mà không tách khỏi màn hình danh mục.

### Quản lý trạng thái giao diện
- **Danh sách và Phân trang**: `feeTypes: FeeType[]`, `total: number`, `page: number` (`PAGE_SIZE = 50`), `loading`, `errorMessage`, `providers: ServiceProvider[]`, `searchKw`, `statusFilter`, `groupFilter`.
- **Tạo mới (`addModalOpen`)**: `code`, `name`, `feeGroup`, `calcMethod`, `unitLabel`, `vehicleType`, `isPassThrough`, `providerId`, `cycle`, `dueDay`, `description` (được reset toàn bộ về mặc định sau khi tạo thành công).
- **Chỉnh sửa (`editModalOpen`)**: `selectedFee`, `editName`, `editUnitLabel`, `editProviderId`, `editCycle`, `editDueDay`, `editDescription`.
- **Đơn giá (`ratesModalOpen`, `US-14`)**: `ratesTargetFee`, `ratesList`, `loadingRates`, `newUnitPrice`, `newEffectiveFrom`, `submittingRate`.

### Tích hợp API
- `ApiClient.getFeeTypes({ page, page_size: PAGE_SIZE, status, fee_group })` $\rightarrow$ `GET /api/v1/fee-types`.
- `ApiClient.createFeeType(payload)` $\rightarrow$ `POST /api/v1/fee-types` (chỉ gắn `vehicle_type` khi `calcMethod === 'PER_VEHICLE'` và gắn `provider_id` nếu `isPassThrough && providerId`).
- `ApiClient.updateFeeType(id, payload)` $\rightarrow$ `PATCH /api/v1/fee-types/{id}`: đối với khoản thu hộ (`selectedFee.is_pass_through`), gửi `{ provider_id: Number(editProviderId) }` nếu có chọn hoặc chủ động gửi `{ provider_id: null }` nếu trước đó có liên kết nhưng đã bỏ chọn.
- `ApiClient.deactivateFeeType(id)` $\rightarrow$ `POST /api/v1/fee-types/{id}/deactivate`.
- `ApiClient.fetchAllPages((p, ps) => ApiClient.getServiceProviders({ page: p, page_size: ps }))` $\rightarrow$ nạp `providers` cho dropdown và `providerMap`.

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
- Frontend chưa có trang cấu hình danh mục khoản thu kết nối API `/api/v1/fee-types` và cơ chế bảo vệ vai trò tuyến đường.

#### Nội dung mới
- Xây dựng trang `FeeCatalogPage` (`/fee-catalog`) từ bản phác thảo giao diện cục bộ dùng dữ liệu mẫu ban đầu lên tích hợp `ApiClient` kết nối thực tế với `/api/v1/fee-types`, đồng thời bọc tuyến đường bằng `RoleRoute(['ADMIN', 'ACCOUNTANT'])`.

### v1.1

#### Nội dung cũ
- Danh sách khoản thu dùng kích thước trang nhỏ và chưa tích hợp hiển thị cột thu hộ `is_pass_through` cũng như quản lý biểu giá.

#### Nội dung mới
- Nâng cấp `FeeCatalogPage` hỗ trợ phân trang `PAGE_SIZE = 50`, bổ sung cột hiển thị `is_pass_through`, đơn giá hiện hành `current_unit_price` và mở modal quản lý biểu giá `RatesModal` (`US-14`).

### v1.2

#### Nội dung cũ
- Dropdown chọn nhà cung cấp hiển thị cả nhà cung cấp đã ngừng hoạt động (`is_active = false`).
- Khi sửa khoản thu hộ và bỏ chọn nhà cung cấp, Frontend không gửi `provider_id: null`.
- Sau khi tạo khoản thu mới, các state `cycle`, `dueDay`, `unitLabel`, `isPassThrough`, `providerId` không được reset về mặc định.

#### Nội dung mới
- Tích hợp danh mục nhà cung cấp dịch vụ thu hộ (`ServiceProvider`) qua `ApiClient.getServiceProviders` và ánh xạ tên hiển thị qua `providerMap`.
- Xử lý `BUG_FE_US_12_FEE_CATALOG_FORM_01`: lọc dropdown theo `activeProviders` (`is_active = true`), truyền chủ động `{ provider_id: null }` khi gỡ chọn nhà cung cấp trong modal chỉnh sửa, và reset toàn bộ 11 state form tạo mới về mặc định sau khi lưu thành công.
- Rà soát đồng bộ thiết kế Frontend với đặc tả `FEE_CATALOG.md` (`v1.4`), `docs/openapi.yaml` và kết quả kiểm thử liên thông trước nghiệm thu Sprint 1.
