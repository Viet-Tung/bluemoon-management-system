# Báo cáo lỗi Sprint 2 Đợt 2

## Tester

## Người nhận
Backend Developer

## Danh sách lỗi

### BUG_BE_US_05_HEAD_STATUS_FILTER_01

#### Khái quát lỗi
Kiểm tra chủ hộ duy nhất khi thêm nhân khẩu qua `POST /api/v1/households/{household_id}/residents` chưa lọc theo trạng thái cư trú đang hoạt động (`THUONG_TRU`, `TAM_VANG`) và chưa bắt lỗi `IntegrityError` ở tầng CSDL.

#### Cách tái hiện
1. Trong một hộ `ACTIVE`, ghi nhận chủ hộ cũ đã chuyển đi (`DA_CHUYEN_DI`) hoặc qua đời (`DA_QUA_DOI`) nhưng cờ `is_head` vẫn còn trên bản ghi lịch sử.
2. Gọi `POST /api/v1/households/{household_id}/residents` với `is_head = true` để khai báo chủ hộ mới cho hộ gia đình đó.
3. Thực tế hệ thống truy vấn `Resident.is_head.is_(True), Resident.is_deleted.is_(False)` không lọc `residence_status IN ('THUONG_TRU', 'TAM_VANG')` nên trả sai lỗi `409 HEAD_ALREADY_EXISTS`; đồng thời chưa bắt `IntegrityError` đồng thời trên chỉ mục `ux_residents_one_head` và `ux_residents_cccd`.

### BUG_BE_US_05_PATCH_AGE14_LOCK_02

#### Khái quát lỗi
Endpoint `PATCH /api/v1/residents/{resident_id}` kiểm tra bắt buộc có số `CCCD` cho mọi nhân khẩu từ 14 tuổi trở lên ngay cả khi yêu cầu chỉ cập nhật số điện thoại, email hoặc quan hệ với chủ hộ, và chưa bắt `IntegrityError` khi cập nhật trùng `CCCD`.

#### Cách tái hiện
1. Tạo nhân khẩu trẻ em chưa có `cccd` tại thời điểm dưới 14 tuổi; sau đó ngày sinh của nhân khẩu bước sang ngưỡng từ 14 tuổi trở lên trên hệ thống.
2. Gọi `PATCH /api/v1/residents/{resident_id}` chỉ truyền `{"phone": "0912345678"}` mà không gửi `date_of_birth` hoặc `cccd`.
3. Hệ thống từ chối `400 VALIDATION_ERROR` thay vì chỉ ép kiểm tra quy tắc `>= 14` tuổi khi request có chỉnh sửa `date_of_birth` hoặc `cccd`; đồng thời thiếu `try/except IntegrityError` sau `db.flush()`.

### BUG_BE_US_06_DELETE_REASON_03

#### Khái quát lỗi
Endpoint `DELETE /api/v1/residents/{resident_id}` chưa tiếp nhận tham số truy vấn tùy chọn `reason` để lưu lý do xóa logic vào `delete_reason` và `AuditLog`, cũng như chưa từ chối chuỗi lý do chỉ gồm khoảng trắng.

#### Cách tái hiện
1. Gọi `DELETE /api/v1/residents/{resident_id}?reason=Nhap%20trung%20ho%20so` hoặc `?reason=%20%20%20`.
2. Hệ thống bỏ qua tham số `reason`, luôn ghi cứng `'Xóa logic bởi quản trị viên'` vào `resident.delete_reason` và không trả `400 VALIDATION_ERROR` với `reason` rỗng toàn khoảng trắng.

### BUG_BE_US_23_PLATE_SEARCH_04

#### Khái quát lỗi
Công cụ tìm kiếm Omnibox `GET /api/v1/search` chỉ so khớp `Vehicle.plate_number` nguyên văn bằng `ilike`, không tìm thấy phương tiện khi từ khóa bỏ dấu gạch nối, dấu chấm hoặc khoảng trắng.

#### Cách tái hiện
1. Đăng ký xe có biển số `29A-123.45` trong bảng `vehicles`.
2. Gọi `GET /api/v1/search?q=29A12345` bằng tài khoản nhân sự hợp lệ.
3. Kết quả trả về thiếu bản ghi xe `29A-123.45` do chưa chuẩn hóa ký tự `' '`, `'-'`, `'.'` hai vế khi truy vấn.
