# Báo cáo lỗi Sprint 3 Đợt 2

## Tester

## Người nhận
Backend Developer

## Danh sách lỗi

### BUG_BE_US_07_RESIDENCY_GUARDS_01

#### Khái quát lỗi
Endpoint `POST /api/v1/residents/{resident_id}/events` cho phép ghi nhận biến động đối với hộ gia đình đã `INACTIVE`, nhân khẩu đã qua đời (`DA_QUA_DOI`), cho phép ghi nhận biến động `TRO_VE` khi nhân khẩu đang ở trạng thái `THUONG_TRU`, và cho phép ghi nhận `CHUYEN_DI`/`QUA_DOI` trực tiếp cho Chủ hộ đang hoạt động.

#### Cách tái hiện
1. Tạo nhân khẩu ở hộ `INACTIVE`, hoặc nhân khẩu có `residence_status = 'DA_QUA_DOI'`, hoặc nhân khẩu đang là `is_head = true` của hộ `ACTIVE`.
2. Gửi `POST /api/v1/residents/{resident_id}/events` với các loại biến động `CHUYEN_DEN`, `CHUYEN_DI`, `QUA_DOI` hoặc `TRO_VE`.
3. Quan sát hệ thống chưa trả các mã chặn nghiệp vụ `409 HOUSEHOLD_INACTIVE`, `409 INVALID_STATE_TRANSITION` hoặc `409 CANNOT_DELETE_HEAD`.

### BUG_BE_US_08_STAY_LOCK_CONFLICT_02

#### Khái quát lỗi
Endpoint `POST /api/v1/temporary-stays` chưa chặn trường hợp căn hộ đích đang có hộ gia đình khác cư trú; `end_temporary_stay` và `return_temporary_absence` gắn `with_for_update()` cùng `joinedload` (vi phạm quy tắc PostgreSQL đối với `LEFT OUTER JOIN`), đồng thời `end_temporary_stay` gán `effective_date = date.today()` bất chấp `stay.start_date`.

#### Cách tái hiện
1. Đăng ký tạm trú `POST /api/v1/temporary-stays` ghép `household_id` của hộ A với `apartment_id` đang gắn hộ B có `end_date IS NULL`.
2. Tạo bản ghi tạm trú có `start_date` ở tương lai rồi gọi ngay `POST /api/v1/temporary-stays/{id}/end`, hoặc gọi `end_temporary_stay`/`return_temporary_absence` trên PostgreSQL.
3. Quan sát PostgreSQL báo lỗi `FOR UPDATE cannot be applied to the nullable side of an outer join` và `effective_date` nhỏ hơn `start_date`.

### BUG_BE_US_34_PORTAL_ROLE_GUARD_03

#### Khái quát lỗi
Phân hệ Portal cho phép gửi hoặc phê duyệt `ProfileChangeRequest` trên hộ đã `INACTIVE` hoặc nhân khẩu không còn cư trú (`DA_CHUYEN_DI`, `DA_QUA_DOI`), và chưa chặn cư dân tự đề xuất đặt hoặc gỡ giá trị quan hệ `'CHỦ HỘ'` trái quy trình Đổi chủ hộ.

#### Cách tái hiện
1. Đăng nhập tài khoản `RESIDENT`, gửi `POST /api/v1/portal/change-requests` (`ADD_RESIDENT` hoặc `UPDATE_RESIDENT`) với `proposed_data.relationship_to_head = "Chủ hộ"` hoặc chỉnh sửa nhân khẩu `DA_CHUYEN_DI`.
2. Dùng tài khoản `ADMIN` gọi `PUT /api/v1/change-requests/{id}/approve` sau khi hộ gia đình đã chuyển trạng thái `INACTIVE`.
3. Hệ thống chưa trả lỗi `400 VALIDATION_ERROR`, `409 HOUSEHOLD_INACTIVE` hoặc `409 INVALID_STATE_TRANSITION`.

### BUG_BE_US_41_DONATION_CONFLICT_04

#### Khái quát lỗi
Endpoint `POST /api/v1/donations` chưa bọc khối `try/except IntegrityError` bao quanh `db.flush()`, ghi `AuditLog` và `db.commit()` để trả về `409 CONFLICT` có kiểm soát khi xảy ra xung đột toàn vẹn dữ liệu; ngoài ra docstring `generate_next_document_no` ghi nhầm tiền tố mẫu `'QD00000001'` thay vì `'QT00000001'`.

#### Cách tái hiện
1. Thực hiện ghi nhận đóng góp `POST /api/v1/donations` trong tình huống phát sinh xung đột ràng buộc `IntegrityError` tại bước `flush()` hoặc `commit()`.
2. Hệ thống để thoát ngoại lệ chưa bắt làm trả HTTP `500 INTERNAL_SERVER_ERROR` thay vì rollback an toàn và trả `409 CONFLICT`.
