# Thiết kế Frontend cụm Đơn giá Miễn giảm Phí

## Phiên bản hiện tại
v1.2

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [FEE_RATES_EXEMPTIONS.md](../../../specs/sprint_2/FEE_RATES_EXEMPTIONS.md) (`v1.3`)
- Thiết kế Backend tương ứng: [FEE_RATES_EXEMPTIONS.md](../backend/FEE_RATES_EXEMPTIONS.md) (`v1.3`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)

### Kiến trúc thành phần
Quản lý lịch sử đơn giá tích hợp trực tiếp trong `FeeCatalogPage.tsx` (`/fee-catalog`), còn chính sách miễn giảm phí tách thành màn hình độc lập `FeeExemptionsPage.tsx` (`/fee-exemptions`):

```text
frontend/src/
├── App.tsx                                 # Route /fee-catalog và /fee-exemptions (ADMIN, ACCOUNTANT)
├── components/layout/Sidebar.tsx           # Menu "Danh mục khoản thu" và "Chính sách miễn giảm"
├── types/index.ts                          # FeeType, FeeRate, DiscountType, ExemptionStatus, FeeExemption
├── api/index.ts                            # getFeeRates, createFeeRate, getFeeExemptions, createFeeExemption, revokeFeeExemption
└── pages/billing/
    ├── FeeCatalogPage.tsx                  # Chứa Modal lịch sử đơn giá (US-14) và liên kết ServiceProvider (945 dòng)
    └── FeeExemptionsPage.tsx               # Quản lý tạo/lọc/thu hồi miễn giảm phí (557 dòng)
```

### Sơ đồ chuyển màn hình

```mermaid
flowchart LR
    A[Route ADMIN / ACCOUNTANT] --> B[Man hinh FeeCatalogPage]
    A --> C[Man hinh FeeExemptionsPage]
    B --> D[Bam dong khoan thu -> Modal lich su don gia]
    D --> E[Cap nhat don gia moi -> refresh danh sach]
    C --> F[Bam Tao chinh sach mien giam -> Modal tao]
    C --> G[Bam Thu hoi -> POST revoke]
```

### Bố cục màn hình
- **Modal Lịch sử đơn giá (`ratesModalOpen` trong `FeeCatalogPage.tsx`)**: Nếu khoản thu đang `ACTIVE`, phần trên hiển thị form `Thiết lập đơn giá mới` (`unit_price` số nguyên `>= 0` và `effective_from` kiểu `date`) cùng ghi chú tự khép đơn giá mở trước đó; phần dưới là bảng lịch sử xếp từ mới đến cũ với badge `Đang mở hiệu lực` (`success`) và `Đã khép kỳ` (`neutral`).
- **Màn hình Chính sách miễn giảm (`FeeExemptionsPage.tsx`)**: Thanh lọc 3 hộp chọn (`householdFilter`, `feeTypeFilter`, `statusFilter`), bảng phân trang `PAGE_SIZE = 20` hiển thị hộ gia đình, khoản thu, mức giảm (`%` hoặc `VNĐ`), khoảng hiệu lực (`valid_from` - `valid_to`), số quyết định (`decision_no`), lý do (`reason`), trạng thái và nút `Thu hồi` với bản ghi `ACTIVE`; nút `Tạo chính sách miễn giảm` mở Modal nhập liệu (`Tạo chính sách miễn giảm phí`).

### Thành phần giao diện
- `FeeCatalogPage`: Modal nội tuyến lịch sử đơn giá (`openRatesModal`, `handleCreateRate`), bộ nút xem/điều chỉnh đơn giá, sửa và ngừng áp dụng khoản thu (`PAGE_SIZE = 50`).
- `FeeExemptionsPage`: Bảng liệt kê miễn giảm (`PAGE_SIZE = 20`), `Modal` tạo miễn giảm tự đổi nhãn/placeholder theo `DiscountType` (`PERCENT` hay `AMOUNT`) và hộp thoại/xác nhận thu hồi.

### Quản lý trạng thái giao diện
- **Modal đơn giá (`FeeCatalogPage.tsx`)**: `ratesModalOpen`, `ratesTargetFee: FeeType | null`, `ratesList: FeeRate[]`, `loadingRates`, `newUnitPrice`, `newEffectiveFrom`, `submittingRate`.
- **`FeeExemptionsPage`**: `exemptions: FeeExemption[]`, `total`, `page` (`PAGE_SIZE = 20`), `households`, `feeTypes`, `householdFilter`, `feeTypeFilter`, `statusFilter`, cùng state form tạo (`addOpen`, `householdId`, `feeTypeId`, `discountType`, `discountValue`, `validFrom`, `validTo`, `decisionNo`, `reason`).

### Tích hợp API
- Đơn giá (`US-14`): `ApiClient.getFeeType(id)` + `ApiClient.getFeeRates(id)` khi mở modal và sau khi tạo; `ApiClient.createFeeRate(id, { unit_price, effective_from })` $\rightarrow$ `POST /api/v1/fee-types/{id}/rates`.
- Miễn giảm (`US-15`, `US-16`): `ApiClient.fetchAllPages` tải `households` và `feeTypes` cho dropdown; `ApiClient.getFeeExemptions({ page, page_size: 20, household_id, fee_type_id, status })`; `ApiClient.createFeeExemption(...)`; `ApiClient.revokeFeeExemption(id)` $\rightarrow$ `POST /api/v1/fee-exemptions/{id}/revoke`.

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
Bản mẫu `FeeCatalogPage.tsx` ở `2902803` dùng `mockData` và chưa có modal lịch sử đơn giá hay `FeeExemptionsPage.tsx` (đã dọn ở `fb3a1f4`).

#### Nội dung mới
Commit `67dd10f` (`26/11/2026`) triển khai hoàn chỉnh modal lịch sử đơn giá trong `FeeCatalogPage.tsx` và trang `FeeExemptionsPage.tsx` kết nối trực tiếp API `/fee-types/{id}/rates` và `/fee-exemptions`.

### v1.1

#### Nội dung cũ
Màn hình `FeeCatalogPage.tsx` chưa chọn nhà cung cấp thu hộ và khi đóng form tạo mới không đặt lại đầy đủ các trường chọn mặc định.

#### Nội dung mới
Commits Sprint 3 (`1f5b297`, `3b951db`) bổ sung `activeProviders` cho khoản thu hộ và cho phép gỡ `provider_id: null` khi chỉnh sửa, giữ nguyên ổn định hoàn toàn phần modal lịch sử đơn giá và `FeeExemptionsPage.tsx`.

### v1.2

#### Nội dung cũ
Cần chốt phiên bản thiết kế Frontend đồng bộ `HEAD`.

#### Nội dung mới
Xác nhận `FeeCatalogPage.tsx` và `FeeExemptionsPage.tsx` tại `HEAD` khớp hoàn toàn với đặc tả `FEE_RATES_EXEMPTIONS.md v1.3`.
