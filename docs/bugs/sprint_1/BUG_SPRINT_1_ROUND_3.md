# Báo cáo lỗi Sprint 1 Đợt 3

## Tester

## Người nhận
Backend Developer, Frontend Developer, Database Specialist

## Danh sách lỗi

### BUG_FE_US_28_AUTH_SESSION_01

#### Khái quát lỗi
Frontend lưu trạng thái người dùng mặc định bằng mock data trong `localStorage`, làm sai luồng giữ phiên sau khi F5 và vẫn hiển thị nút chuyển vai trò demo.

#### Cách tái hiện
1. Mở trang `/login` hoặc tải lại trang (`F5`) khi trong `localStorage` đang lưu dữ liệu cũ hoặc token hết hạn.
2. Quan sát giao diện tự động đăng nhập bằng `INITIAL_USERS` thay vì gọi `GET /api/v1/auth/me` xác thực phiên JWT thật.
3. Thử đăng nhập sai 5 lần: giao diện không hiển thị cảnh báo khóa tài khoản `ACCOUNT_LOCKED` đúng luồng API thật.

### BUG_BE_US_28_ENUMERATION_02

#### Khái quát lỗi
API đăng nhập trả về số lần thử còn lại (`Bạn còn X lần thử`) khi nhập sai mật khẩu của tài khoản tồn tại, làm lộ thông tin username tồn tại trên hệ thống.

#### Cách tái hiện
1. Gửi `POST /api/v1/auth/login` với `username` có thật và sai mật khẩu, sau đó gửi tiếp với `username` không tồn tại.
2. So sánh nội dung trường `message` trong JSON trả về `401 INVALID_CREDENTIALS`.
3. Tài khoản có thật trả kèm chuỗi đếm ngược lần thử, giúp dò quét danh sách username hợp lệ.

### BUG_FE_US_29_FIRST_LOGIN_03

#### Khái quát lỗi
Hộp thoại đổi mật khẩu lần đầu cho phép đóng modal tự do, ẩn ô nhập mật khẩu tạm thời và không đồng bộ lại trạng thái `user` sau khi đổi xong.

#### Cách tái hiện
1. Đăng nhập tài khoản có `must_change_password = True`.
2. Trên modal bắt buộc đổi mật khẩu: bấm nút đóng hoặc vùng nền ngoài modal khiến modal đóng được; đồng thời form không cho nhập mật khẩu tạm thời cũ.
3. Nếu hoàn tất đổi mật khẩu thành công, context không gọi `refreshUser()`, khiến UI vẫn kẹt trạng thái chưa kích hoạt.

### BUG_FE_US_01_RBAC_DECIMAL_04

#### Khái quát lỗi
Phân quyền tuyến đường UI cho phép truy cập chéo vai trò vào trang quản trị, ô diện tích căn hộ nhập số thập phân bị lỗi parse số nguyên và thiếu thao tác sửa/đổi chủ hộ trên UI.

#### Cách tái hiện
1. Đăng nhập bằng vai trò không phải `ADMIN` (hoặc `ACCOUNTANT`) rồi truy cập trực tiếp URL `/admin/users`, `/admin/backups`, `/apartments`.
2. Mở form tạo/sửa căn hộ nhập diện tích lẻ (VD `72.5` m²) và quan sát state kiểu `number` xử lý sai.
3. Mở tab Hộ gia đình trên `/apartments`: thiếu thao tác sửa liên hệ hộ và đổi chủ hộ.

### BUG_DB_US_03_SAME_DAY_TRANSFER_05

#### Khái quát lỗi
Ràng buộc `EXCLUDE USING gist` trên bảng `apartment_occupancies` dùng khoảng đóng `'[]'` khiến căn hộ không thể thực hiện chuyển nhượng trong cùng một ngày.

#### Cách tái hiện
1. Tạo căn hộ và hộ A bắt đầu cư trú từ ngày `D`.
2. Trong cùng ngày `D`, thực hiện chuyển nhượng căn hộ sang hộ B (`effective_date = D`) qua `POST /api/v1/households/{id}/transfer`.
3. PostgreSQL báo lỗi vi phạm exclusion constraint vì đoạn `[D, D]` giao biên với `[D, null)` khi dùng kiểu `'[]'` thay vì `'[)'`.
