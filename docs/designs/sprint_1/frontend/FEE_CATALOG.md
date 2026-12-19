# Thiết kế Frontend cụm Danh mục Khoản thu

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [FEE_CATALOG.md](../../../specs/sprint_1/FEE_CATALOG.md) (`v2.0`)
- Thiết kế Backend tương ứng: [FEE_CATALOG.md](../backend/FEE_CATALOG.md) (`v2.0`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)

### Kiến trúc thành phần
Cụm Danh mục Khoản thu trên Frontend đặt tại `FeeCatalogPage` (tuyến `/fee-catalog`, phân quyền `RoleRoute(['BQT', 'ACCOUNTANT'])`) kết nối `ApiClient` và hệ thống component dùng chung:

```text
frontend/src/
├── App.tsx                               # Route /fee-catalog với RoleRoute(['BQT', 'ACCOUNTANT'])
├── types/index.ts                        # FeeGroup, CalcMethod, VehicleType, FeeCycle, FeeStatus, FeeType (có is_mandatory), ServiceProvider
├── api/index.ts                          # getFeeTypes, createFeeType, updateFeeType, deactivateFeeType, getServiceProviders
└── pages/billing/FeeCatalogPage.tsx      # Bảng danh mục khoản thu, bộ lọc, modal Thêm/Sửa & Ngừng áp dụng (ACCOUNTANT ghi, BQT chỉ xem)
```

### Sơ đồ chuyển màn hình

```mermaid
flowchart TD
    A[Sidebar Danh muc Khoan thu] --> B[FeeCatalogPage /fee-catalog]
    B --> C[Loc theo nhom phi, trang thai, tu khoa]
    B --> D[Modal Tao khoan thu moi - chi ACCOUNTANT]
    B --> E[Modal Cap nhat khoan thu - chi ACCOUNTANT]
    B --> F[Hop thoai Ngung ap dung - chi ACCOUNTANT]
```

### Bố cục màn hình
- **Thanh tiêu đề & Bộ lọc**: Tiêu đề Danh mục Khoản thu kèm nút `Tạo khoản thu mới` (chỉ hiển thị với `ACCOUNTANT`); ô tìm từ khóa cục bộ, bộ lọc nhóm phí (`ALL`, `MANAGEMENT`, `PARKING`, `UTILITY`, `OTHER`) và trạng thái (`ALL`, `ACTIVE`, `INACTIVE`).
- **Bảng danh mục (`PAGE_SIZE = 50`)**: Hiển thị mã, tên, nhóm phí, phương pháp tính (`PER_M2`, `PER_HOUSEHOLD`, `PER_PERSON`, `PER_VEHICLE`, `METERED`), đơn vị (`unit_label`), phân loại bắt buộc (`is_mandatory`), thông tin thu hộ (`is_pass_through` + tên nhà cung cấp), chu kỳ/hạn nộp, đơn giá hiện hành, trạng thái `ACTIVE`/`INACTIVE` và nhóm nút thao tác (Sửa, Ngừng áp dụng — chỉ hiển thị cho `ACCOUNTANT` với bản ghi đang `ACTIVE`; ẩn với `BQT` và khoản đã `INACTIVE`; không có nút xóa cứng).
- **Modal Tạo mới (`ACCOUNTANT` — `FeeTypeCreate`)**:
  - Nhập `code`, `name`, `fee_group`, `calc_method`, `vehicle_type` (hiển thị khi `PER_VEHICLE`), `unit_label`, `is_mandatory`, `is_pass_through`, dropdown nhà cung cấp (chỉ hiển thị khi `is_pass_through = true`, lọc `is_active = true`, bỏ qua `provider_id` khỏi payload nếu không chọn), `cycle`, `due_day`, `description`; làm sạch toàn bộ trường sau khi tạo mới thành công.
- **Modal Chỉnh sửa (`ACCOUNTANT` — `FeeTypeUpdate`)**:
  - Chỉ hiển thị và cho phép cập nhật 8 trường thuộc `FeeTypeUpdate` (`code`, `name`, `calc_method`, `unit_label`, `provider_id`, `cycle`, `due_day`, `description`; giữ chỉ đọc các trường cố định như `fee_group`, `is_mandatory`, `is_pass_through`, `vehicle_type`).
  - Cho phép chỉnh sửa và hiển thị cảnh báo rõ ràng nếu máy chủ trả `409 FEE_TYPE_IN_USE` khi đổi `code`/`calc_method` của khoản đã phát sinh chứng từ; hỗ trợ bỏ chọn nhà cung cấp (khi `is_pass_through = true`) để gửi tường minh `provider_id: null`, và hiển thị an toàn tên nhà cung cấp hiện tại nếu nhà cung cấp gắn sẵn đã bị đặt `is_active = false`.

### Thành phần giao diện
- `FeeCatalogPage`: Tải danh sách khoản thu phân trang và tải danh mục nhà cung cấp theo chế độ *non-blocking* (phân trang `page_size <= 100`) phục vụ ánh xạ tên & chọn liên kết thu hộ; ẩn các hành động biến đổi dữ liệu khi vai trò là `BQT`.
- Dropdown nhà cung cấp: Chỉ bật khi `is_pass_through = true`, liệt kê nhà cung cấp đang hoạt động (`is_active = true`) kèm tùy chọn rỗng để gỡ liên kết ở chế độ Sửa.

### Quản lý trạng thái giao diện
- Dữ liệu danh sách phân trang (`PAGE_SIZE = 50`), tổng bản ghi, danh sách nhà cung cấp đang hoạt động, tham số lọc/tìm kiếm, dữ liệu form Tạo mới/Chỉnh sửa (được reset sạch khi tạo mới thành công), trạng thái xác nhận Ngừng áp dụng và quyền thao tác theo vai trò (`ACCOUNTANT` vs `BQT`).

### Tích hợp API
- `ApiClient.getFeeTypes({ page, page_size: PAGE_SIZE, status, fee_group })` $\rightarrow$ `GET /api/v1/fee-types`.
- `ApiClient.createFeeType(payload)` $\rightarrow$ `POST /api/v1/fee-types` (kèm `is_mandatory`).
- `ApiClient.updateFeeType(id, payload)` $\rightarrow$ `PATCH /api/v1/fee-types/{id}` (gửi `provider_id: null` khi gỡ liên kết nhà cung cấp).
- `ApiClient.deactivateFeeType(id)` $\rightarrow$ `POST /api/v1/fee-types/{id}/deactivate` (xử lý `409 ALREADY_INACTIVE`).
- `ApiClient.getServiceProviders(...)` $\rightarrow$ nạp danh sách nhà cung cấp phân trang (`page_size <= 100`, non-blocking do thuộc Sprint 3) phục vụ dropdown và hiển thị tên.

## Truy vết Tiêu chí nghiệm thu (AC Traceability)

| US / AC | Thành phần thiết kế | Ghi chú |
| :--- | :--- | :--- |
| `US-12` / `AC-12.1` | `App.tsx` (`RoleRoute(['BQT', 'ACCOUNTANT'])`), `FeeCatalogPage`, Modal Tạo mới | Hiển thị cột `is_mandatory`; ẩn nút Tạo/Sửa/Ngừng áp dụng với `BQT` |
| `US-12` / `AC-12.2` | Modal Tạo mới, Dropdown nhà cung cấp, `ApiClient.createFeeType` | Chọn `vehicle_type` khi `PER_VEHICLE`, lọc nhà cung cấp `is_active = true` khi `is_pass_through = true`, xử lý trùng `code`/`name` |
| `US-12` / `AC-12.3` | `FeeCatalogPage` (Bảng danh mục), Modal Tạo mới | Phân loại rõ `is_mandatory` và `is_pass_through` để tách khoản tự nguyện và thu hộ |
| `US-13` / `AC-13.1` | Modal Chỉnh sửa, `ApiClient.updateFeeType` | Cập nhật 8 trường của `FeeTypeUpdate` cho bản ghi `ACTIVE`, hỗ trợ gỡ `provider_id: null` |
| `US-13` / `AC-13.2` | Modal Chỉnh sửa, `FeeCatalogPage` (Bảng danh mục) | Hiển thị cảnh báo `409 FEE_TYPE_IN_USE` khi đổi `code`/`calc_method` khoản đã có chứng từ; không có nút xóa cứng |
| `US-13` / `AC-13.3` | Hộp thoại Ngừng áp dụng, `ApiClient.deactivateFeeType` | Chỉ hiển thị nút Ngừng áp dụng cho `ACCOUNTANT` với bản ghi `ACTIVE`; xử lý `409 ALREADY_INACTIVE` |
| `US-13` / `AC-13.4` | Hộp thoại Ngừng áp dụng, `FeeCatalogPage` (Bảng danh mục) | Không có chức năng xóa; cập nhật hiển thị trạng thái `INACTIVE` trên bảng |
| `US-13` / `AC-13.5` | `FeeCatalogPage` (Bảng danh mục) | Hiển thị đơn giá hiện hành và giữ nguyên trạng thái lịch sử trên giao diện |

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0..v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| RBAC mặc định | Thiết kế cấp quyền ghi cho `ADMIN` | Khởi tạo quyền ghi cho `ADMIN` | `CR-FE-01` |
| Dropdown nhà cung cấp | Chưa lọc trạng thái active và gỡ liên kết | Lọc `is_active = true`; truyền `provider_id: null` khi gỡ liên kết | `US-12` |
| Reset biểu mẫu | Chưa làm sạch form sau tạo mới | Làm sạch form sau khi tạo khoản thu thành công | `US-12` |
| Phạm vi `US-14` | Chưa tách modal đơn giá | Trộn `RatesModal` (`US-14`) vào tài liệu Sprint 1 | `US-14` |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| RBAC | Cấp quyền ghi cho `ADMIN` | `RoleRoute(['BQT', 'ACCOUNTANT'])`; chỉ `ACCOUNTANT` thao tác ghi trên bản ghi `ACTIVE` | `CR-FE-01` |
| `is_mandatory` | Thiếu trường phân loại bắt buộc/tự nguyện | Bổ sung hiển thị và nhập `is_mandatory` | `CR-FE-01`, `AC-12.1` |
| Modal Tạo / Sửa | Chưa tách rõ phạm vi trường theo schema | Tách rõ Modal Tạo mới (`FeeTypeCreate`) và Modal Chỉnh sửa (`FeeTypeUpdate`) | `CR-FE-01` |
| Mã lỗi xung đột | Chưa xử lý `DUPLICATE_FEE_NAME`, `FEE_TYPE_IN_USE`, `ALREADY_INACTIVE` | Xử lý thông báo rõ ràng cho cả 3 mã xung đột | `CR-FE-01`, `AC-12.2`, `AC-13.2`, `AC-13.3` |
| Nhà cung cấp ngừng | Chưa nêu cách hiển thị nhà cung cấp đã tắt | Hiển thị an toàn tên nhà cung cấp đã đặt `is_active = false` | `CR-FE-01` |
| `getServiceProviders` | Chưa nêu chế độ nạp non-blocking | Nạp phân trang (`page_size <= 100`) non-blocking | `CR-FE-01` |
| `RatesModal` (`US-14`) | Lẫn trong thiết kế Sprint 1 | Đã gỡ; tách về `FEE_RATES_EXEMPTIONS` (Sprint 2) | `US-14` |
| Văn phong thiết kế | Lẫn tên biến state nội bộ | Đã gỡ; giữ mô tả thành phần và luồng API | `CR-FE-01` |
