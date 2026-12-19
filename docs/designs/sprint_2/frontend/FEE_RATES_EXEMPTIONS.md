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

## Truy vết Tiêu chí nghiệm thu (AC Traceability)

| US / AC | Thành phần thiết kế | Ghi chú |
| :--- | :--- | :--- |
| `AC-14.1` | `FeeCatalogPage` (Modal lịch sử đơn giá), `createFeeRate`, `FeeTierRate` | `ACCOUNTANT` nhập `unit_price` hoặc `tier_rates` kèm `effective_from` (`BQT` chỉ xem) |
| `AC-14.2` | `FeeCatalogPage` (bảng lịch sử đơn giá), `getFeeRates` | Hiển thị rõ mốc giá `Đang mở hiệu lực` và `Đã khép kỳ` theo ngày hiệu lực |
| `AC-14.3` | `FeeCatalogPage` (form thiết lập đơn giá mới), `createFeeRate` | Hiển thị thông báo lỗi từ server khi trùng/chồng lấn ngày (`409 RATE_OVERLAP`) |
| `AC-14.4` | `FeeCatalogPage`, `ApiClient.createFeeRate` | Giao dịch phát hành đơn giá mới kích hoạt `AuditLog (CREATE_FEE_RATE)` ở backend |
| `AC-14.5` | `FeeCatalogPage`, `getFeeType`, `getFeeRates` | Quản lý đơn giá hiệu lực cho khoản thu `PER_HOUSEHOLD` |
| `AC-14.6` | `FeeCatalogPage`, `getFeeType`, `getFeeRates` | Quản lý đơn giá hiệu lực cho khoản thu `PER_PERSON` |
| `AC-15.1` | `FeeCatalogPage` (`/fee-catalog`) | Quản lý chu kỳ và hạn nộp thuộc cấu hình khoản thu (kết hợp `BillingPage` cho `due_date`) |
| `AC-15.2` | `FeeCatalogPage` / `FeeExemptionsPage` (`RoleRoute(['BQT', 'ACCOUNTANT'])`) | Phối hợp hiển thị trạng thái quá hạn `OVERDUE` trên màn hình Kỳ thu/Giấy báo và Báo cáo công nợ |
| `AC-16.1` | `FeeExemptionsPage` (bảng danh sách `PAGE_SIZE = 20`), `getFeeExemptions` | Hiển thị `discount_type`, mức giảm, `decision_no`, lý do và badge trạng thái `ACTIVE` |
| `AC-16.2` | `FeeExemptionsPage` (Modal lập đề xuất), `createFeeExemption` | Chỉ `ACCOUNTANT` thấy nút lập đề xuất `PENDING`, bắt buộc nhập `decision_no` và `reason` |
| `AC-16.3` | `FeeExemptionsPage` (nút `Phê duyệt`), `approveExemption` | Chỉ `BQT` thấy nút Phê duyệt trên dòng `PENDING` để chuyển sang `ACTIVE` |
| `AC-16.4` | `FeeExemptionsPage` (Modal Thu hồi), `revokeExemption` | Chỉ `BQT` thấy nút Thu hồi trên dòng `ACTIVE`, bắt buộc nhập lý do (`ExemptionRevoke.reason`) |
| `AC-16.5` | `FeeExemptionsPage`, `createFeeExemption`, `approveExemption` | Phản hồi lỗi `409 EXEMPTION_OVERLAP` khi trùng khoảng hiệu lực với `PENDING`/`ACTIVE` |

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Modal đơn giá & `FeeExemptionsPage.tsx` | Bản phác thảo `FeeCatalogPage.tsx` dùng dữ liệu tĩnh | Xây dựng modal lịch sử đơn giá và màn hình `FeeExemptionsPage.tsx` (`PAGE_SIZE = 20`) | Khởi tạo phiên bản |
| Kết nối `ApiClient` | Chưa gọi API thực tế | Kết nối `/api/v1/fee-types/{id}/rates` và `/api/v1/fee-exemptions` | Khởi tạo phiên bản |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| `activeProviders` & `provider_id` | Chưa chọn nhà cung cấp và chưa reset form đầy đủ | Thêm `activeProviders`, reset form khi đóng và cho phép gửi `provider_id: null` | Đồng bộ theo phiên bản |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Đối chiếu cuối Sprint | Chưa rà soát đồng bộ cuối Sprint | Đối chiếu `FEE_RATES_EXEMPTIONS.md` (`v1.3`), thiết kế BE, `docs/openapi.yaml` và kiểm thử | Đồng bộ theo phiên bản |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| RBAC `RoleRoute` | `RoleRoute(['ADMIN', 'ACCOUNTANT'])` | Đổi sang `RoleRoute(['BQT', 'ACCOUNTANT'])` | `CR-FE-01` |
| Phân tách nút SoD | Gộp thao tác tạo/thu hồi không tách vai trò | `ACCOUNTANT` lập đề xuất `PENDING`; `BQT` Phê duyệt / Thu hồi | `CR-FE-01` |
| `FeeTierRate[]` | Thiếu chế độ nhập biểu giá bậc thang | Hỗ trợ chuyển đổi `unit_price` và `tier_rates` (`BQT` chỉ xem) | `CR-FE-01` |
| Trạng thái `PENDING` / `EXPIRED` | Thiếu trong bộ lọc và badge | Bổ sung đủ `PENDING`, `ACTIVE`, `EXPIRED`, `REVOKED` | `CR-FE-01` |
| Nút Phê duyệt & Modal Thu hồi | Thiếu `/approve` và lý do thu hồi bắt buộc | Bổ sung nút Phê duyệt và Modal nhập `reason` bắt buộc | `CR-FE-01` |
| Lọc `billing_period_id` | Chưa có lọc theo kỳ thu | Bổ sung tham số lọc `billing_period_id` | `CR-FE-01` |
| Thuật ngữ & biến nội bộ | Còn biến state nội bộ và `hộ gia đình` | Chuẩn hóa `Hộ` và gỡ tên biến state nội bộ | `CR-FE-01` |
