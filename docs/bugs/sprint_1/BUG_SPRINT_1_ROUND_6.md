# Báo cáo lỗi Sprint 1 Đợt 6

## Tester

## Người nhận
Backend Developer, Frontend Developer

## Danh sách lỗi

### BUG_FE_US_12_FEE_CATALOG_FORM_01

#### Khái quát lỗi
Trang danh mục khoản thu hiển thị cả nhà cung cấp đã ngừng hoạt động, không thể gỡ liên kết nhà cung cấp khi sửa khoản thu thu hộ và không reset toàn bộ trường form sau khi tạo mới.

#### Cách tái hiện
1. Tạo một nhà cung cấp đã khóa (`is_active = false`), vào `/fee-catalog` mở modal thêm/sửa khoản thu thu hộ: dropdown vẫn liệt kê nhà cung cấp đã khóa.
2. Chọn sửa một khoản thu thu hộ đã có `provider_id`, chọn bỏ liên kết nhà cung cấp rồi lưu: giá trị `provider_id` không được gửi `null` lên API.
3. Tạo mới 1 khoản thu kèm chu kỳ, hạn nộp, đơn vị khác mặc định rồi mở lại modal thêm mới: các trường cũ chưa được reset về mặc định.

### BUG_BE_US_12_UNLINK_PROVIDER_02

#### Khái quát lỗi
API `PATCH /api/v1/fee-types/{id}` bỏ qua trường `provider_id` khi client truyền `null`, đồng thời `openapi.yaml` chưa khai báo `nullable: true` cho `FeeTypeUpdate.provider_id`.

#### Cách tái hiện
1. Tạo khoản thu `is_pass_through = true` đã gắn `provider_id = 1`.
2. Gửi `PATCH /api/v1/fee-types/{id}` với body `{"provider_id": null}`.
3. Do backend kiểm tra `if req.provider_id is not None:`, trường `provider_id` không bị xóa về `NULL` trong CSDL.
