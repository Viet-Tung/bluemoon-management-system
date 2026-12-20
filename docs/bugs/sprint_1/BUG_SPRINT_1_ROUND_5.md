# Báo cáo lỗi Sprint 1 Đợt 5

## Tester

## Người nhận
Frontend Developer

## Danh sách lỗi

### BUG_FE_US_29_BACKGROUND_QUERIES_01

#### Khái quát lỗi
Khi tài khoản có `must_change_password = True`, `AppShell` vẫn mount `<Outlet />` và thanh `Header` vẫn bật tìm kiếm nhanh khiến các API nền bắn ra và bị chặn `403`.

#### Cách tái hiện
1. Đăng nhập tài khoản đang có cờ `must_change_password = True`.
2. Quan sát tab Network khi vừa vào giao diện chính và thử gõ vào ô tìm kiếm trên `Header`.
3. Các component con trong `<Outlet />` và `Header` vẫn gọi API lấy dữ liệu dù người dùng chưa hoàn tất đổi mật khẩu bắt buộc.

### BUG_FE_US_01_APARTMENT_FLOOR_SEARCH_02

#### Khái quát lỗi
Tài khoản `ACCOUNTANT` không tải được bộ lọc danh sách tầng trên trang Căn hộ, tìm kiếm từ thanh Omnibox giữ nguyên tiền tố chữ gây rỗng kết quả và form thêm hộ không reset ngày sinh/giới tính chủ hộ.

#### Cách tái hiện
1. Đăng nhập vai trò `ACCOUNTANT`, mở `/apartments`: dropdown lọc tầng thiếu danh sách đầy đủ do chỉ tải cho `ADMIN`.
2. Chọn kết quả `Căn hộ B1204` hoặc `Hộ GD-01` trên Omnibox: URL truyền `?q=Căn hộ B1204` giữ nguyên tiền tố nên tìm kiếm không khớp mã.
3. Tạo mới 1 hộ thành công ở modal thêm hộ và mở lại modal: trường ngày sinh, giới tính chủ hộ không đặt lại giá trị mặc định.

### BUG_FE_US_45_BACKUP_PAGINATION_03

#### Khái quát lỗi
Trang lịch sử sao lưu chỉ hiển thị tối đa 50 bản ghi cố định và đếm sai tổng số phiên sao lưu theo độ dài trang hiện tại thay vì tổng thực tế từ API.

#### Cách tái hiện
1. Tạo hơn 20 bản ghi `backup_jobs` trong DB và truy cập `/admin/backups`.
2. Quan sát nhãn "Tổng số" chỉ hiển thị `jobs.length` và giao diện không có thanh chuyển trang `Trang trước / Trang sau`.
