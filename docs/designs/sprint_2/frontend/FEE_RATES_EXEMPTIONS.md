# Thiết kế Frontend cụm Đơn giá Miễn giảm Phí

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [FEE_RATES_EXEMPTIONS.md](../../../specs/sprint_2/FEE_RATES_EXEMPTIONS.md) (`v2.0`)
- Thiết kế Backend tương ứng: [FEE_RATES_EXEMPTIONS.md](../backend/FEE_RATES_EXEMPTIONS.md) (`v2.0`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)

### Kiến trúc thành phần
Quản lý lịch sử đơn giá (đồng giá và bậc thang) đặt trong modal trên `FeeCatalogPage` (`/fee-catalog`), còn quy trình đề xuất, phê duyệt và thu hồi miễn giảm đặt tại màn hình `FeeExemptionsPage` (`/fee-exemptions` — `RoleRoute(['BQT', 'ACCOUNTANT'])`):

```text
frontend/src/
├── App.tsx                                 # Route /fee-catalog và /fee-exemptions (RoleRoute(['BQT', 'ACCOUNTANT']))
├── components/layout/Sidebar.tsx           # Menu "Danh mục khoản thu" và "Chính sách miễn giảm" (chỉ BQT & ACCOUNTANT)
├── types/index.ts                          # FeeType, FeeTierRate, FeeRate, DiscountType, ExemptionStatus (PENDING|ACTIVE|EXPIRED|REVOKED), FeeExemption
├── api/index.ts                            # getFeeRates, createFeeRate, getFeeExemptions, createFeeExemption, approveExemption, revokeExemption
└── pages/billing/
    ├── FeeCatalogPage.tsx                  # Chứa Modal lịch sử đơn giá & bậc thang (US-14; ACCOUNTANT ghi, BQT chỉ xem)
    └── FeeExemptionsPage.tsx               # Quy trình 2 bước SoD: ACCOUNTANT lập đề xuất, BQT phê duyệt / thu hồi (US-16)
```

### Sơ đồ chuyển màn hình

```mermaid
flowchart LR
    A[Route BQT / ACCOUNTANT] --> B[Man hinh FeeCatalogPage]
    A --> C[Man hinh FeeExemptionsPage]
    B --> D[Modal lich su don gia - dong gia hoac bac thang]
    D -- ACCOUNTANT --> E[Luu don gia moi -> refresh]
    C -- ACCOUNTANT --> F[Modal Lap de xuat PENDING]
    C -- BQT --> G[Nut Phe duyet PENDING -> ACTIVE]
    C -- BQT --> H[Modal Thu hoi kem ly do bat buoc]
```

### Bố cục màn hình
- **Modal Lịch sử đơn giá (`FeeCatalogPage`)**: Nếu người dùng là `ACCOUNTANT` và khoản thu đang `ACTIVE`, phần trên hiển thị form `Thiết lập đơn giá mới` gồm `effective_from` và tùy chọn chế độ nhập **Đơn giá cố định (`unit_price`)** hoặc **Biểu giá bậc thang (`tier_rates` — ngưỡng từ, ngưỡng đến, đơn giá từng bậc)**; `BQT` chỉ xem phần bảng lịch sử (`Đang mở hiệu lực` / `Đã khép kỳ`).
- **Màn hình Chính sách miễn giảm (`FeeExemptionsPage`)**: Thanh lọc theo Hộ, Khoản thu, Trạng thái (`ALL`, `PENDING`, `ACTIVE`, `EXPIRED`, `REVOKED`) và Kỳ thu; bảng phân trang `PAGE_SIZE = 20` hiển thị Hộ, Khoản thu, mức giảm (`%` hoặc `VNĐ`), khoảng hiệu lực, số quyết định (`decision_no`), lý do, trạng thái badge và nhóm nút hành động theo vai trò:
  - **`ACCOUNTANT`**: Hiển thị nút *Lập đề xuất miễn giảm* (bắt buộc nhập `decision_no` và `reason`); ẩn nút *Phê duyệt* và *Thu hồi*.
  - **`BQT`**: Ẩn nút *Lập đề xuất*; hiển thị nút **Phê duyệt** trên bản ghi `PENDING` và nút **Thu hồi** kèm hộp thoại nhập lý do bắt buộc trên bản ghi `ACTIVE`.

### Thành phần giao diện
- `FeeCatalogPage`: Modal nội tuyến lịch sử đơn giá đồng giá/bậc thang (`PAGE_SIZE = 50` cho bảng khoản thu), phân tách quyền chỉ xem cho `BQT`.
- `FeeExemptionsPage`: Bảng liệt kê miễn giảm (`PAGE_SIZE = 20`), Modal lập đề xuất (`ExemptionCreate` với `decision_no` bắt buộc, đổi nhãn/placeholder theo `PERCENT`/`AMOUNT`), nút xác nhận Phê duyệt (`BQT`) và Modal nhập lý do Thu hồi (`ExemptionRevoke.reason` bắt buộc cho `BQT`).

### Quản lý trạng thái giao diện
- **Modal đơn giá (`FeeCatalogPage`)**: Dữ liệu khoản thu mục tiêu, danh sách `FeeRate[]`, trạng thái tải/gửi, chế độ nhập đồng giá vs mảng bậc thang `FeeTierRate[]` và ngày hiệu lực mới.
- **`FeeExemptionsPage`**: Danh sách phân trang `FeeExemption[]` (`PAGE_SIZE = 20`), tổng bản ghi, danh mục Hộ & Khoản thu tham chiếu, giá trị bộ lọc (Hộ, Khoản thu, Trạng thái, Kỳ thu), dữ liệu form đề xuất mới và dữ liệu lý do thu hồi đang xác nhận.

### Tích hợp API
- Đơn giá (`US-14`): `ApiClient.getFeeType(id)`, `getFeeRates(id)`, `createFeeRate(id, { unit_price, tier_rates, effective_from })` $\rightarrow$ `/api/v1/fee-types/{id}/rates`.
- Miễn giảm (`US-16`): `ApiClient.getFeeExemptions({ page, page_size: 20, household_id, fee_type_id, status, billing_period_id })`, `createFeeExemption(...)`, `approveExemption(id)` $\rightarrow$ `POST /api/v1/fee-exemptions/{id}/approve`, `revokeExemption(id, { reason })` $\rightarrow$ `POST /api/v1/fee-exemptions/{id}/revoke`.

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Thay đổi #1 | Giao diện phác thảo cục bộ ban đầu (`FeeCatalogPage.tsx`) mới sử dụng dữ liệu tĩnh cục bộ, chưa có modal lịch sử đơn giá và chưa có màn hình `FeeExemptionsPage.tsx`. | Triển khai modal lịch sử đơn giá trong `FeeCatalogPage.tsx` và xây dựng màn hình `FeeExemptionsPage.tsx` (`PAGE_SIZE = 20`), thay thế giao diện phác thảo cục bộ ban đầu. | Khởi tạo phiên bản |
| Bề mặt API | — | Kết nối trực tiếp các endpoint `/api/v1/fee-types/{id}/rates` và `/api/v1/fee-exemptions` thông qua `ApiClient`. | Khởi tạo phiên bản |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Nghiệp vụ hộ / cư dân | Màn hình `FeeCatalogPage.tsx` chưa chọn nhà cung cấp thu hộ và khi đóng form tạo mới không đặt lại đầy đủ các trường chọn mặc định. | Trong giai đoạn Sprint 3, bổ sung danh sách `activeProviders` cho khoản thu hộ, đặt lại đầy đủ các trường form tạo mới khi đóng và cho phép gửi `provider_id: null` khi chỉnh sửa, giữ ổn định phần modal lịch sử đơn giá và `FeeExemptionsPage.tsx`. | Đồng bộ theo phiên bản |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Hợp đồng OpenAPI | Chưa rà soát cập nhật phiên bản thiết kế Frontend cuối Sprint đồng bộ với đặc tả và hợp đồng API. | Cập nhật rà soát tài liệu thiết kế Frontend cuối Sprint, xác nhận `FeeCatalogPage.tsx` và `FeeExemptionsPage.tsx` khớp với đặc tả `FEE_RATES_EXEMPTIONS.md` (`v1.3`), thiết kế Backend, `docs/openapi.yaml`, CSDL và kiểm thử tích hợp. | Đồng bộ theo phiên bản |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Xuất báo cáo | Thiết kế Frontend `v1.2` gán `RoleRoute(['ADMIN', 'ACCOUNTANT'])`, thiếu hỗ trợ nhập biểu giá bậc thang `tier_rates`, gộp thao tác tạo và thu hồi miễn giảm không phân tách `ACCOUNTANT` vs `BQT`, thiếu trạng thái `PENDING`/`EXPIRED`, thiếu nút Phê duyệt (`/approve`) và modal nhập lý do Thu hồi (`reason`), còn chứa tên biến state nội bộ và thuật ngữ `hộ gia đình`. | Đồng bộ chuẩn 4 SSOT (`CR-FE-01`): cập nhật `RoleRoute(['BQT', 'ACCOUNTANT'])` (chỉ `BQT` & `ACCOUNTANT`), tách quyền tạo/duyệt/thu hồi SoD (`ACCOUNTANT` lập đề xuất `PENDING`, `BQT` Phê duyệt / Thu hồi kèm lý do), hỗ trợ `FeeTierRate[]` trong Modal đơn giá (`BQT` chỉ xem), bổ sung lọc `billing_period_id`, chuẩn hóa thuật ngữ `Hộ` và gỡ biến state nội bộ khỏi tài liệu thiết kế. | `CR-FE-01` |
