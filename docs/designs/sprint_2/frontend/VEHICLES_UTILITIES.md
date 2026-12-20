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

## Truy vết Tiêu chí nghiệm thu (AC Traceability)

| US / AC | Thành phần thiết kế | Ghi chú |
| :--- | :--- | :--- |
| `AC-36.1` | `VehiclesPage` (Modal `Đăng ký phương tiện`), `ApiClient.createVehicle`, `getVehicles` | Chỉ `BQT` thấy nút đăng ký; lọc theo biển số, Hộ, loại xe, trạng thái |
| `AC-36.2` | `VehiclesPage` (Modal `Hủy đăng ký gửi xe`), `ApiClient.unregisterVehicle` | Chuyển `INACTIVE` không xóa cứng; chỉ hiển thị nút hủy cho `BQT` |
| `AC-36.3` | `VehiclesPage` (modal tạo/sửa phương tiện) | Trường `plate_number` không bắt buộc khi chọn `vehicle_type = BICYCLE` |
| `AC-36.4` | `VehiclesPage`, `createVehicle`, `updateVehicle` | Hiển thị thông báo khi backend trả `409 DUPLICATE_PLATE` |
| `AC-37.1` | `VehiclesPage` (`getVehicles`, trạng thái `ACTIVE`) | Hiển thị danh sách xe `ACTIVE` theo loại xe phục vụ đối chiếu `ACCOUNTANT` trước khi chạy kỳ thu |
| `AC-37.2` | `VehiclesPage` (lọc `household_id`, `vehicle_type`, `status`) | Đối chiếu số lượng xe máy/ô tô `ACTIVE` của từng Hộ |
| `AC-38.1` | `UtilitiesPage` (`/utilities`, tab chỉ số), `getUtilityReadings`, `createUtilityReading`, `updateUtilityReading` | Nhập/sửa theo `billing_month`; cảnh báo `TARIFF_NOT_CONFIGURED`, `DUPLICATE_READING`, `UTILITY_BILL_ALREADY_PAID` |
| `AC-38.2` | `UtilitiesPage` (modal nhập chỉ số cũ/mới) | Kiểm tra `current >= previous` ở form và hiển thị lỗi `400 VALIDATION_ERROR` |
| `AC-38.3` | `UtilitiesPage`, `UtilityReading` (`tier_breakdown`) | Hiển thị đơn giá đồng giá hoặc bảng chi tiết bậc thang `tier_breakdown` |
| `AC-38.4` | `UtilitiesPage`, `getUtilitySubscriptions`, `createUtilitySubscription`, `deactivateUtilitySubscription`, `getUtilityBills`, `generateUtilityBills`, `getUtilityBill` | Quản lý gói cước cố định và hóa đơn thu hộ riêng theo `billing_month`, tách khỏi `BillingPage` (`AC-39.1`, `D-14`) |

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| `VehiclesPage.tsx` | Chưa có giao diện quản lý phương tiện | Xây dựng `/vehicles` tra cứu, đăng ký, cập nhật, hủy xe (`ADMIN`/`ACCOUNTANT`) | Khởi tạo phiên bản |
| Tab `utilities` trong `BillingPage.tsx` | Chưa có giao diện nhập chỉ số điện nước | Triển khai tab `utilities` kết nối API chỉ số Sprint 2 | Khởi tạo phiên bản |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| `extractSearchKeyword` (`?q=`) | Omnibox giữ tiền tố `Biển số ` khi sang `/vehicles?q=...` | Bóc tiền tố nhãn để điền đúng biển số vào `plateSearch` | Đồng bộ theo phiên bản |
| Đối chiếu cuối Sprint | Chưa rà soát đối chiếu cuối Sprint | Đối chiếu `VEHICLES_UTILITIES.md` (`v1.3`), thiết kế BE (`v1.2`), `docs/openapi.yaml` và test | Đồng bộ theo phiên bản |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| RBAC `RoleRoute` | Gán quyền phương tiện/kỳ thu cho `ADMIN` | Đổi `RoleRoute(['BQT', 'ACCOUNTANT'])`: `BQT` ghi xe, `ACCOUNTANT` ghi thu hộ | `CR-FE-01` |
| `BICYCLE.plate_number` | Bắt buộc biển số mọi loại xe | Cho phép để trống biển số khi chọn `BICYCLE` | `AC-36.3`, `CR-FE-01` |
| Tách `/utilities` theo `billing_month` | Gắn tab chỉ số vào `billing_period_id` | Tách sang `UtilitiesPage.tsx` theo `billing_month`, hiển thị `tier_breakdown` | `CR-FE-01` |
| Gói cước & hóa đơn thu hộ | Thiếu `/utility-subscriptions` và `/utility-bills` | Bổ sung giao diện gói cước cố định và hóa đơn thu hộ riêng | `AC-38.4`, `CR-FE-01` |
| Thuật ngữ & văn phong | Còn biến state nội bộ, số dòng code và `hộ gia đình` | Chuẩn hóa `Hộ` và văn phong Design-Before-Code | `CR-FE-01` |
