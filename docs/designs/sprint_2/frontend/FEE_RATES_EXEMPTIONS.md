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
- Giao diện phác thảo cục bộ ban đầu (`FeeCatalogPage.tsx`) mới sử dụng dữ liệu tĩnh cục bộ, chưa có modal lịch sử đơn giá và chưa có màn hình `FeeExemptionsPage.tsx`.

#### Nội dung mới
- Triển khai hoàn chỉnh modal lịch sử đơn giá trong `FeeCatalogPage.tsx` và xây dựng màn hình `FeeExemptionsPage.tsx` (`PAGE_SIZE = 20`), thay thế giao diện phác thảo cục bộ ban đầu.
- Kết nối trực tiếp các endpoint `/api/v1/fee-types/{id}/rates` và `/api/v1/fee-exemptions` thông qua `ApiClient`.

### v1.1

#### Nội dung cũ
- Màn hình `FeeCatalogPage.tsx` chưa chọn nhà cung cấp thu hộ và khi đóng form tạo mới không đặt lại đầy đủ các trường chọn mặc định.

#### Nội dung mới
- Trong giai đoạn Sprint 3, bổ sung danh sách `activeProviders` cho khoản thu hộ, đặt lại đầy đủ các trường form tạo mới khi đóng và cho phép gửi `provider_id: null` khi chỉnh sửa, giữ ổn định hoàn toàn phần modal lịch sử đơn giá và `FeeExemptionsPage.tsx`.

### v1.2

#### Nội dung cũ
- Chưa rà soát hoàn thiện phiên bản thiết kế Frontend cuối Sprint đồng bộ với đặc tả và hợp đồng API.

#### Nội dung mới
- Hoàn thiện rà soát tài liệu thiết kế Frontend cuối Sprint, xác nhận `FeeCatalogPage.tsx` và `FeeExemptionsPage.tsx` khớp hoàn toàn với đặc tả `FEE_RATES_EXEMPTIONS.md` (`v1.3`), thiết kế Backend, `docs/openapi.yaml`, CSDL và kiểm thử tích hợp.
