# Thiết kế Frontend cụm Nhà cung cấp Thu hộ

## Phiên bản hiện tại
v1.2

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [SERVICE_PROVIDERS.md](../../../specs/sprint_3/SERVICE_PROVIDERS.md) (`v1.3`)
- Thiết kế Backend tương ứng: [SERVICE_PROVIDERS.md](../backend/SERVICE_PROVIDERS.md) (`v1.3`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)

### Kiến trúc thành phần
Cụm Nhà cung cấp Thu hộ ở tầng Frontend gồm màn hình quản lý đối soát `/service-providers` (`ServiceProvidersPage.tsx`) và phần tích hợp chọn/gỡ nhà cung cấp thu hộ trên `FeeCatalogPage.tsx`:

```text
frontend/src/
├── App.tsx                                        # Route /service-providers (RoleRoute(['ADMIN', 'ACCOUNTANT']))
├── components/layout/Sidebar.tsx                  # Mục "Nhà cung cấp thu hộ" (ADMIN, ACCOUNTANT)
├── types/index.ts                                 # ServiceType, ServiceProvider, ProviderSettlement, ProviderSettlementStatus
├── api/index.ts                                   # getServiceProviders, createServiceProvider, getProviderSettlements, reconcileProviderSettlement
└── pages/billing/
    ├── ServiceProvidersPage.tsx                   # Màn hình 2 tab: providers | settlements (618 dòng)
    └── FeeCatalogPage.tsx                         # Nạp activeProviders và cho phép gỡ liên kết provider_id: null
```

### Sơ đồ chuyển màn hình

```mermaid
flowchart LR
    A[Menu Nha cung cap thu ho] --> B[RoleRoute ADMIN ACCOUNTANT]
    B --> C[ServiceProvidersPage]
    C --> D[Tab Danh sach Nha cung cap -> Modal Them nha cung cap]
    C --> E[Tab Doi soat thu ho theo ky -> Loc & Modal Ghi nhan nop lai]
    F[FeeCatalogPage] --> G[Gan hoac bo chon activeProviders cho is_pass_through]
```

### Bố cục màn hình
- **Màn hình Nhà cung cấp thu hộ (`ServiceProvidersPage.tsx`)**:
  - Tab `providers` (`Danh sách Nhà cung cấp`): Bảng phân trang `PAGE_SIZE = 20` hiển thị `ID`, tên nhà cung cấp, loại dịch vụ (`ELECTRIC`, `WATER`, `INTERNET`, `OTHER`), thông tin liên hệ và trạng thái hoạt động; nút mở Modal `Thêm nhà cung cấp dịch vụ`.
  - Tab `settlements` (`Đối soát thu hộ theo kỳ`): 3 bộ lọc (`settleProvFilter`, `settlePeriodFilter`, `settleStatusFilter`: `ALL`, `PENDING`, `RECONCILED`), bảng phân trang `PAGE_SIZE = 20` hiển thị nhà cung cấp, kỳ thu, tổng thực thu (`total_collected`), số đã nộp (`amount_remitted`), ngày nộp (`remitted_date`), trạng thái badge và nút đối soát mở Modal `Ghi nhận nộp lại nhà cung cấp`.
- **Liên kết trên `FeeCatalogPage.tsx`**: Hiển thị hộp chọn từ `activeProviders`; khi chỉnh sửa khoản thu `is_pass_through` đã gắn nhà cung cấp ngừng hoạt động sẽ hiện cảnh báo màu vàng cho phép chọn đơn vị mới hoặc `-- Chưa liên kết nhà cung cấp --`.

### Thành phần giao diện
- `ServiceProvidersPage`: Hai `Modal` gồm `Thêm nhà cung cấp dịch vụ` (`provName`, `provType`, `provContact`) và `Ghi nhận nộp lại nhà cung cấp` (`amountRemitted`, `remittedDate`, `reconcileNote`).
- `FeeCatalogPage`: Dùng `activeProviders = providers.filter((p) => p.is_active)` và `providerMap` để kiểm tra tình trạng nhà cung cấp liên kết.

### Quản lý trạng thái giao diện
- **`ServiceProvidersPage`**: `activeTab` (`'providers' | 'settlements'`), `providers`, `allProviders`, `provTotal`, `provPage` (`PAGE_SIZE = 20`), `billingPeriods`, `settlements`, `settleTotal`, `settlePage`, `settleProvFilter`, `settlePeriodFilter`, `settleStatusFilter`, `reconcileTarget`, `amountRemitted`, `remittedDate`, `reconcileNote`.

### Tích hợp API
- `ApiClient.getServiceProviders({ page, page_size: 20 })`, `ApiClient.createServiceProvider(...)`.
- `ApiClient.getProviderSettlements({ page, page_size: 20, provider_id, billing_period_id, status })`.
- `ApiClient.reconcileProviderSettlement(id, { amount_remitted, remitted_date, note })`.
- Trên `FeeCatalogPage.tsx`: `ApiClient.updateFeeType(id, { ..., provider_id: null })` khi bỏ chọn nhà cung cấp thu hộ.

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
- Chưa có thiết kế giao diện Frontend quản lý nhà cung cấp thu hộ và đối soát theo kỳ.

#### Nội dung mới
- Thiết lập thiết kế Frontend ban đầu cho cụm Nhà cung cấp Thu hộ gồm màn hình `ServiceProvidersPage.tsx` (2 tab `providers` và `settlements`), tích hợp chọn/gỡ nhà cung cấp trên `FeeCatalogPage.tsx` và cấu hình tuyến `/service-providers` (`ADMIN`, `ACCOUNTANT`) tại `App.tsx` và `Sidebar.tsx`.

### v1.1

#### Nội dung cũ
- Qua kiểm thử tích hợp trên `FeeCatalogPage.tsx`, phát hiện danh sách chọn hiển thị cả nhà cung cấp ngừng hoạt động, thiếu đặt lại đầy đủ trạng thái biểu mẫu tạo mới và chưa gửi `provider_id: null` khi bỏ chọn nhà cung cấp thu hộ (`BUG_FE_US_39_PROVIDER_RESET_05`).

#### Nội dung mới
- Lọc chỉ hiển thị `activeProviders` (`is_active = true`) trong danh sách chọn của biểu mẫu khoản thu, đặt lại toàn bộ các trường tạo mới để tránh sót dữ liệu cũ và gửi tường minh `provider_id: null` khi gỡ liên kết.

### v1.2

#### Nội dung cũ
- Thiết kế Frontend cần được rà soát đối chiếu đầy đủ trạng thái màn hình, kiểm tra nhà cung cấp ngừng hoạt động và tích hợp API trước khi nghiệm thu cuối Sprint 3.

#### Nội dung mới
- Hoàn thiện và đóng băng tài liệu Thiết kế Frontend cụm Nhà cung cấp Thu hộ cho giai đoạn nghiệm thu cuối Sprint 3.
- Xác nhận đồng bộ nhất quán giữa `ServiceProvidersPage.tsx` và `FeeCatalogPage.tsx` với đặc tả `SERVICE_PROVIDERS.md`, thiết kế Backend tương ứng và hợp đồng API `docs/openapi.yaml`.
