# Báo cáo lỗi Sprint 3 Đợt 3

## Tester

## Người nhận
Frontend Developer

## Danh sách lỗi

### BUG_FE_US_20_PRINT_COPY_BADGE_01

#### Khái quát lỗi
Trang `CashierPage` hiển thị nhãn `' (Bản sao)'` ngay từ lần in thứ nhất (`p.print_count >= 1`), chưa đặt lại `allocationMode` về `'auto'` khi số khoản nợ `unpaid_items` bằng `0`, và khi tìm kiếm/đồng bộ lại hộ đang mở không giữ chính xác `selectedHouseholdRef`.

#### Cách tái hiện
1. Mở `/cashier` (tab `Lịch sử Biên lai`), bấm in biên lai lần đầu (`print_count = 1`): bảng hiển thị `Đã in: 1 lần (Bản sao)` thay vì chỉ hiện `(Bản sao)` khi `print_count > 1`.
2. Chọn chế độ phân bổ thủ công `manual`, thu đủ toàn bộ khoản nợ để `unpaid_items.length === 0`, sau đó quan sát trạng thái `allocationMode` và payload gửi ở giao dịch kế tiếp.

### BUG_FE_US_34_PORTAL_EVIDENCE_02

#### Khái quát lỗi
Trên `PortalPage`, kiểm tra `CCCD` cho nhân khẩu từ 14 tuổi chạy cả khi không thay đổi ngày sinh hay CCCD, ô nhập `evidenceInput` bị bỏ qua nếu người dùng bấm gửi luôn mà chưa bấm nút `Thêm tệp`, cột `vehicle_type` in mã thô tiếng Anh, và `Badge` trạng thái cư trú chỉ phân nhánh `THUONG_TRU` với `TAM_VANG`.

#### Cách tái hiện
1. Mở `/portal`, mở modal `Gửi đề nghị chỉnh sửa thông tin`, sửa số điện thoại của nhân khẩu chưa có CCCD dù đã sang tuổi 14, hoặc gõ đường dẫn vào ô tệp minh chứng rồi bấm thẳng nút gửi.
2. Quan sát lỗi báo thiếu CCCD ngoài ý muốn hoặc `evidence_files` không đính kèm giá trị vừa nhập; kiểm tra bảng phương tiện thấy `MOTORBIKE`/`CAR` thay vì tiếng Việt.

### BUG_FE_US_07_RESIDENT_EVENTS_BTN_03

#### Khái quát lỗi
Bảng thành viên trên `ResidentsPage` hiển thị nút mở modal `Lịch sử & ghi nhận biến động cư trú` đối với cả nhân khẩu đã xóa logic (`is_deleted = true`).

#### Cách tái hiện
1. Đăng nhập tài khoản `ADMIN`, mở `/residents` và bật chế độ hiển thị nhân khẩu đã xóa mềm (`includeDeleted = true`).
2. Quan sát cột thao tác ở các dòng có `is_deleted = true`: nút `Lịch sử & ghi nhận biến động cư trú` vẫn kích hoạt được và gọi API trả `404 NOT_FOUND`.

### BUG_FE_US_23_TREASURER_PREVIEW_04

#### Khái quát lỗi
Hộp thoại xem nhanh kết quả tìm kiếm Omnibox trên `Header` hiển thị nút `Mở tại Quầy thu ngân` cho vai trò `TREASURER` ngay cả khi kết quả `APARTMENT` hoặc `RESIDENT` chưa gắn `household_id`.

#### Cách tái hiện
1. Đăng nhập tài khoản `TREASURER`, gõ mã một căn hộ trống (`household_id = null`) trên thanh Omnibox và mở hộp thoại `Thông tin tra cứu nhanh`.
2. Quan sát nút `Mở tại Quầy thu ngân` vẫn xuất hiện dù không có hộ gia đình để gạch nợ tại `/cashier`.

### BUG_FE_US_39_PROVIDER_RESET_05

#### Khái quát lỗi
Màn hình `FeeCatalogPage` hiển thị cả nhà cung cấp ngừng hoạt động (`is_active = false`) trong danh sách chọn, không reset đầy đủ các trường mặc định của form tạo mới sau khi lưu, và không cho phép bỏ chọn nhà cung cấp để gửi `provider_id: null`.

#### Cách tái hiện
1. Mở `/fee-catalog`, tạo mới một khoản thu hộ xong mở lại modal tạo lần nữa thấy giữ lại giá trị form cũ.
2. Mở modal `Chỉnh sửa khoản thu` cho khoản thu hộ đang liên kết nhà cung cấp: không có tùy chọn `-- Chưa liên kết nhà cung cấp --` để gỡ liên kết.
