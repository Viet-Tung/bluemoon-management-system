# Báo cáo lỗi Sprint 2 Đợt 3

## Tester

## Người nhận
Backend Developer

## Danh sách lỗi

### BUG_BE_US_12_PROVIDER_FK_01

#### Khái quát lỗi
Mô hình dữ liệu `FeeType` chưa khai báo khóa ngoại tham chiếu `ServiceProvider`, các endpoint `POST /api/v1/fee-types` và `PATCH /api/v1/fee-types/{id}` chưa kiểm tra tính hợp lệ của `provider_id` và chưa bắt `IntegrityError` trên mã khoản thu trùng lặp.

#### Cách tái hiện
1. Gọi `POST /api/v1/fee-types` hoặc `PATCH /api/v1/fee-types/{id}` kèm `provider_id = 999999` không tồn tại.
2. Quan sát phản hồi trước khi sửa: router vẫn lưu hoặc phát sinh lỗi ràng buộc toàn vẹn `500` thay vì kiểm tra `ServiceProvider` và trả `400 VALIDATION_ERROR` / `409 DUPLICATE_FEE_CODE`.

### BUG_BE_US_36_PLATE_NORM_02

#### Khái quát lỗi
Kiểm tra trùng biển số xe đang hoạt động và bộ lọc `plate_number` tại `/api/v1/vehicles` mới loại bỏ khoảng trắng mà chưa chuẩn hóa dấu `'-'` và `'.'`, dẫn đến cho phép đăng ký trùng cùng một biển số khác dấu định dạng.

#### Cách tái hiện
1. Đăng ký thành công phương tiện biển số `29A-123.45` ở trạng thái `ACTIVE`.
2. Gửi `POST /api/v1/vehicles` với biển số `29A 12345` hoặc `29A12345`, hoặc tìm kiếm `GET /api/v1/vehicles?plate_number=29A12345`.
3. Hệ thống trước khi chuẩn hóa bỏ `' '`, `'-'`, `'.'` không phát hiện xung đột `409 DUPLICATE_PLATE` và lọc không khớp biến thể dấu.

### BUG_BE_US_38_UTILITY_GUARD_03

#### Khái quát lỗi
Phân hệ chỉ số điện nước `utility_readings` gặp 3 sai sót tích hợp: thuộc tính `UtilityReading.apartment_code` truy cập `self.apartment` không tồn tại, `POST /api/v1/utility-readings` không kiểm tra loại phí `METERED`, và `PATCH /api/v1/utility-readings/{id}` vẫn cho sửa khi hóa đơn hộ trong kỳ đã phát sinh thanh toán.

#### Cách tái hiện
1. Truy xuất `GET /api/v1/utility-readings`: truy cập thuộc tính `apartment_code` trên `UtilityReading` khi chưa qua `household.occupancies` phát sinh lỗi thuộc tính.
2. Gửi `POST /api/v1/utility-readings` trỏ tới `fee_type_id` có `calc_method = 'PER_M2'`.
3. Ghi nhận thanh toán cho hóa đơn kỳ `OPEN`, sau đó gọi `PATCH /api/v1/utility-readings/{id}` cho hộ đó nhưng hệ thống không chặn bằng `409 PERIOD_HAS_PAYMENTS`.

### BUG_BE_US_17_BILLING_GAPS_04

#### Khái quát lỗi
Động cơ tính phí `POST /api/v1/billing-periods/{id}/generate` còn thiếu khấu trừ số dư có từ sổ cái `household_credit_ledger`, bỏ qua chu kỳ khoản thu `QUARTERLY`/`YEARLY`, bỏ sót phương pháp tính `PER_PERSON`, ghi đè map phí gửi xe khi có nhiều khoản phí cùng loại xe và không lọc hộ chưa gắn căn hộ hợp lệ theo điều kiện `apartment_area > 0`.

#### Cách tái hiện
1. Nạp số dư có dương vào `household_credit_ledger` cho một hộ gia đình, thiết lập thêm khoản phí `QUARTERLY` (tạo kỳ thu tháng ngoài quý 1/4/7/10), khoản phí `PER_PERSON`, hoặc hộ chưa gắn căn hộ có diện tích hợp lệ (`apartment_area > 0`).
2. Gọi `POST /api/v1/billing-periods/{id}/generate`.
3. Quan sát bảng `invoices`: cột `credit_applied` luôn cố định bằng `0` thay vì đối trừ sổ cái và sinh bút toán `APPLIED`; phí theo quý vẫn xuất hiện ngoài tháng quý; phí `PER_PERSON` chưa được tính; hộ chưa có căn hộ vi phạm `CHECK (apartment_area > 0)`.
