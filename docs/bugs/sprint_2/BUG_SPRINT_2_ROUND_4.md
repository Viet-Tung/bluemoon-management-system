# Báo cáo lỗi Sprint 2 Đợt 4

## Tester

## Người nhận
Frontend Developer

## Danh sách lỗi

### BUG_FE_US_23_OMNIBOX_PREFIX_01

#### Khái quát lỗi
Thanh tìm kiếm toàn cục Omnibox trên `Header` truyền nguyên chuỗi tiêu đề có tiền tố (`Căn hộ `, `Hộ `, `Biển số `) sang tham số `?q=` của trang đích khi người dùng chọn kết quả gợi ý.

#### Cách tái hiện
1. Đăng nhập tài khoản `ADMIN` hoặc `ACCOUNTANT`, gõ mã căn hộ `P.1001` hoặc biển số `29A-12345` vào thanh tìm kiếm trên `Header`.
2. Chọn kết quả dạng `Căn hộ P.1001` hoặc `Biển số 29A-12345`.
3. Trình duyệt điều hướng tới `/apartments?tab=apartments&q=C%C4%83n%20h%E1%BB%99%20P.1001` hoặc `/vehicles?q=Bi%E1%BB%83n%20s%E1%BB%91%2029A-12345`, khiến ô tìm kiếm trang đích không khớp bản ghi tương ứng.

### BUG_FE_US_29_OMNIBOX_PW_LOCK_02

#### Khái quát lỗi
Người dùng mới đăng nhập lần đầu còn cờ `must_change_password = true` vẫn thấy hoặc kích hoạt được tìm kiếm Omnibox trên `Header` và tải nền thống kê trên `DashboardPage` trước khi hoàn tất đổi mật khẩu tạm thời.

#### Cách tái hiện
1. Đăng nhập bằng tài khoản nhân sự mới được cấp mật khẩu tạm (`must_change_password = true`).
2. Quan sát các request tự động phát sinh khi mở `/` hoặc gõ vào thanh tìm kiếm `Header` trước lúc đóng `ChangePasswordModal`.
3. Hệ thống gọi API thống kê hoặc tìm kiếm khi Backend chưa mở quyền trước khi đổi mật khẩu, phát sinh cảnh báo `403 PASSWORD_CHANGE_REQUIRED`.

### BUG_FE_US_05_DA_QUA_DOI_03

#### Khái quát lỗi
Kiểu `ResidenceStatus` cùng bộ lọc và nhãn trạng thái cư trú trên `ResidentsPage` thiếu giá trị `DA_QUA_DOI` (`Đã qua đời`), khiến nhân khẩu qua đời hiển thị badge thô và không lọc được trong giao diện.

#### Cách tái hiện
1. Có nhân khẩu trong hệ thống mang `residence_status = 'DA_QUA_DOI'`.
2. Truy cập `/residents`, mở hộp chọn lọc trạng thái cư trú và quan sát cột trạng thái trong bảng nhân khẩu.
3. Danh sách lựa chọn thiếu tùy chọn `Đã qua đời` (`DA_QUA_DOI`) và hàm render badge rơi về nhánh `default` hiển thị mã chuỗi thô.

### BUG_FE_US_32_AUDIT_DEBOUNCE_04

#### Khái quát lỗi
Trang `AuditLogsPage` gọi API `getAuditLogs` ngay lập tức theo từng ký tự gõ mà chưa debounce `300ms`, danh sách gợi ý `<datalist>` chứa mã hành động không khớp Backend (`CREATE_HOUSEHOLD`, `CLOSE_PERIOD`), và `DashboardPage` hiển thị nhãn tiếng Anh thô cho trạng thái sao lưu.

#### Cách tái hiện
1. Mở `/admin/audit-logs`, gõ nhanh chuỗi `CHANGE_ROLE` vào ô lọc hành động và quan sát tab Network của trình duyệt gửi nhiều request liên tiếp mỗi ký tự.
2. Bấm vào ô gợi ý `<datalist>` của trường `Hành động` và `Đối tượng` đối chiếu với mã thực tế từ `audit_logs`.
3. Kiểm tra thẻ trạng thái sao lưu trên `/dashboard`: nhãn hiển thị chuỗi `SUCCEEDED`/`QUEUED` thay vì `Thành công`/`Chờ xử lý`.
