# Thiết kế Frontend cụm Phương tiện Chỉ số Tiện ích

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [VEHICLES_UTILITIES.md](../../../specs/sprint_2/VEHICLES_UTILITIES.md) (`v2.0`)
- Thiết kế Backend tương ứng: [VEHICLES_UTILITIES.md](../backend/VEHICLES_UTILITIES.md) (`v2.0`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)

### Kiến trúc thành phần
Quản lý phương tiện đặt tại màn hình `/vehicles` (`RoleRoute(['BQT', 'ACCOUNTANT'])` — `BQT` đọc/ghi, `ACCOUNTANT` chỉ xem), còn quản lý đầu vào thu hộ tách biệt kỳ thu (`utility_readings`, `utility_subscriptions`, `utility_bills`) tổ chức thành phân hệ/tab Thu hộ tiện ích riêng theo `billing_month`:

```text
frontend/src/
├── App.tsx                                 # Route /vehicles và /utilities (RoleRoute(['BQT', 'ACCOUNTANT']))
├── components/layout/Sidebar.tsx           # Menu "Phương tiện gửi xe" và "Thu hộ Tiện ích"
├── types/index.ts                          # VehicleType, VehicleStatus, Vehicle (plate_number nullable), UtilityReading (+ tier_breakdown), UtilitySubscription, UtilityBill
├── api/index.ts                            # getVehicles, createVehicle, updateVehicle, unregisterVehicle, get/create/updateUtilityReadings, get/create/deactivateUtilitySubscriptions, get/generateUtilityBills
└── pages/
    ├── vehicles/VehiclesPage.tsx           # Màn hình quản lý phương tiện gửi xe (chỉ BQT ghi, ACCOUNTANT chỉ xem)
    └── utilities/UtilitiesPage.tsx         # Màn hình Thu hộ Tiện ích /utilities theo billing_month (chỉ số, gói cước, utility-bills)
```

### Sơ đồ chuyển màn hình

```mermaid
flowchart LR
    A[Route BQT / ACCOUNTANT] --> B[Man hinh VehiclesPage]
    A --> C[Phan he Thu ho theo billing_month]
    B -- Chi BQT --> D[Modal Dang ky / Cap nhat / Huy xe - Xe dap khong can bien so]
    C -- ACCOUNTANT --> E[Nhap chi so dong gia / bac thang]
    C -- ACCOUNTANT --> F[Dang ky / Ngung goi cuoc Internet]
    C -- ACCOUNTANT --> G[Tong hop hoa don thu ho utility-bills]
```

### Bố cục màn hình
- **Màn hình Phương tiện gửi xe (`VehiclesPage`)**: Thanh lọc gồm ô tìm kiếm biển số (nhận `?q=` từ Omnibox cho `BQT`), lọc Hộ, loại xe (`MOTORBIKE`, `CAR`, `BICYCLE`) và trạng thái (`ACTIVE`, `INACTIVE`); bảng `PAGE_SIZE = 20`; nút `Đăng ký xe mới`, Sửa và Hủy đăng ký chỉ hiển thị với **`BQT`** (ẩn với `ACCOUNTANT`). Trên modal tạo/sửa, trường biển số chỉ bắt buộc với xe máy/ô tô và không bắt buộc khi chọn loại xe `BICYCLE` (`AC-36.3`).
- **Phân hệ Chỉ số, Gói cước & Hóa đơn thu hộ (tách ngoài Kỳ thu bắt buộc)**:
  - **Chỉ số điện/nước (`utility-readings`)**: Chọn `billing_month` (`YYYY-MM`, không dùng `billing_period_id`), khoản thu `METERED` và Hộ; modal nhập chỉ số cũ/mới (kiểm tra `current >= previous`) và bảng hiển thị sản lượng, đơn giá hoặc chi tiết bậc thang (`tier_breakdown`) cùng thành tiền. Nút nhập/sửa chỉ hiện cho **`ACCOUNTANT`** (`BQT` chỉ xem).
  - **Gói cước cố định (`utility-subscriptions`) & Hóa đơn thu hộ (`utility-bills`)**: Danh sách gói cước Internet theo Hộ/Nhà cung cấp (đăng ký mới & ngừng gói bởi `ACCOUNTANT`), bảng hóa đơn thu hộ riêng (`billing_month`, `due_date`, `amount`, `paid_amount`, `outstanding`, `status`) và nút *Tổng hợp hóa đơn thu hộ* (`POST /utility-bills/generate`) của `ACCOUNTANT`.

### Thành phần giao diện
- `VehiclesPage`: 3 modal chức năng (*Đăng ký phương tiện*, *Cập nhật phương tiện*, *Hủy đăng ký gửi xe*) giới hạn cho `BQT`; hỗ trợ `plate_number` tùy chọn với `BICYCLE`.
- Giao diện Thu hộ tiện ích (`US-38` tại `/utilities` — `UtilitiesPage`): Tách biệt hoàn toàn khỏi kỳ thu phí quản lý (`BillingPage`), tổ chức quản trị theo `billing_month` (chỉ số điện nước bậc thang, gói cước cố định và hóa đơn thu hộ); cảnh báo lỗi `409 TARIFF_NOT_CONFIGURED`, `DUPLICATE_READING`, `UTILITY_BILL_ALREADY_PAID`, `DUPLICATE_UTILITY_BILL`.

### Quản lý trạng thái giao diện
- **`VehiclesPage`**: Danh sách phân trang phương tiện (`PAGE_SIZE = 20`), tổng bản ghi, danh mục Hộ tham chiếu, các giá trị lọc (từ khóa biển số có debounce, Hộ, loại xe, trạng thái) và dữ liệu biểu mẫu các modal tạo/sửa/hủy.
- **Thu hộ tiện ích**: Tháng thu hộ `billing_month`, danh mục Hộ/Nhà cung cấp/Khoản thu tham chiếu, danh sách chỉ số/gói cước/hóa đơn thu hộ phân trang (`PAGE_SIZE = 20`), và dữ liệu các modal nhập chỉ số, đăng ký gói cước, sinh hóa đơn thu hộ.

### Tích hợp API
- Phương tiện: `ApiClient.getVehicles({ page, page_size: 20, household_id, status, vehicle_type, plate_number })`, `createVehicle`, `updateVehicle`, `unregisterVehicle`.
- Chỉ số điện/nước: `ApiClient.getUtilityReadings({ page, page_size: 20, billing_month, provider_id, fee_type_id, household_id })`, `createUtilityReading`, `updateUtilityReading`.
- Gói cước & Hóa đơn thu hộ: `ApiClient.getUtilitySubscriptions`, `createUtilitySubscription`, `deactivateUtilitySubscription`, `getUtilityBills`, `generateUtilityBills`, `getUtilityBill`.

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phân quyền (RBAC) | Chưa có giao diện Frontend quản lý phương tiện và chỉ số công tơ điện nước. | Thiết kế và cập nhật màn hình `VehiclesPage.tsx` (`/vehicles`) hỗ trợ tra cứu, đăng ký, cập nhật và hủy đăng ký phương tiện theo phân quyền `ADMIN`/`ACCOUNTANT`. | Khởi tạo phiên bản |
| Thay đổi #2 | — | Triển khai tab `utilities` trong `BillingPage.tsx` (`/billing`) phục vụ lọc, nhập mới và chỉnh sửa chỉ số công tơ điện nước (`UtilityReading`) kết nối đầy đủ tới API Sprint 2. | Khởi tạo phiên bản |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Thay đổi #1 | Thanh tìm kiếm Omnibox trên `Header.tsx` khi điều hướng sang `/vehicles?q=...` còn giữ tiền tố `Biển số ` khiến ô lọc `plateSearch` trên `/vehicles` không tự khớp biển số xe. | Chuẩn hóa cơ chế bóc tách tiền tố nhãn từ Omnibox (`extractSearchKeyword`), bảo đảm luồng tìm kiếm chuyển thẳng sang `/vehicles?q=...` điền đúng biển số vào `plateSearch`. | Đồng bộ theo phiên bản |
| Hợp đồng OpenAPI | — | Cập nhật rà soát tài liệu thiết kế Frontend cuối Sprint, đồng bộ với đặc tả `VEHICLES_UTILITIES.md` (`v1.3`), thiết kế Backend (`v1.2`), `docs/openapi.yaml` và kiểm thử tích hợp. | Đồng bộ theo phiên bản |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Tách luồng dữ liệu | Thiết kế Frontend `v1.1` gán quyền phương tiện/kỳ thu cho `ADMIN`, yêu cầu biển số mọi xe, gắn tab chỉ số điện nước vào `billing_period_id`, thiếu gói cước Internet (`/utility-subscriptions`) và hóa đơn thu hộ riêng (`/utility-bills`), đồng thời chứa tên biến state nội bộ, số dòng code và thuật ngữ `hộ gia đình`. | Đồng bộ chuẩn 4 SSOT & *Phương án A* (`CR-FE-01`): cập nhật `RoleRoute(['BQT', 'ACCOUNTANT'])` (chỉ `BQT` ghi phương tiện, `ACCOUNTANT` ghi chỉ số/gói cước/hóa đơn thu hộ), hỗ trợ `BICYCLE` không bắt buộc biển số (`AC-36.3`), chuyển luồng chỉ số sang `billing_month` kèm hiển thị `tier_breakdown`, bổ sung giao diện quản lý gói cước cố định và hóa đơn thu hộ riêng (`AC-38.4`), chuẩn hóa thuật ngữ `Hộ` và văn phong Design-Before-Code. | `CR-FE-01`, `AC-36.3`, `AC-38.4` |
