# Báo cáo lỗi Sprint 3 Đợt 4

## Tester

## Người nhận
Backend Developer, Frontend Developer

## Danh sách lỗi

### BUG_BE_US_39_PROVIDER_UNLINK_01

#### Khái quát lỗi
Endpoint `PATCH /api/v1/fee-types/{id}` kiểm tra `if req.provider_id is not None` nên bỏ qua yêu cầu khi client gửi tường minh `"provider_id": null` để gỡ liên kết nhà cung cấp thu hộ; đồng thời schema `FeeTypeUpdate.provider_id` trong `docs/openapi.yaml` thiếu khai báo `nullable: true`.

#### Cách tái hiện
1. Tạo khoản thu `is_pass_through = true` gắn `provider_id = 1`.
2. Gửi `PATCH /api/v1/fee-types/{id}` với JSON `{"provider_id": null}` bằng tài khoản `ADMIN` hoặc `ACCOUNTANT`.
3. Phản hồi `200 OK` vẫn giữ nguyên `provider_id: 1` thay vì cập nhật về `null`.

### BUG_FE_US_18_CANCEL_SYNC_KW_02

#### Khái quát lỗi
Sau khi hủy biên lai trên `CashierPage`, luồng tự động tải lại công nợ của hộ đang mở ưu tiên dùng từ khóa `debouncedSearch` trước `apartment_code`/`household_code`, dẫn đến kết quả tìm lại có thể chứa danh sách rộng hoặc không khớp ổn định hộ vừa hủy biên lai.

#### Cách tái hiện
1. Tại tab `Quầy thu ngân`, tìm hộ theo tên hoặc chuỗi rộng `debouncedSearch`, sau đó hủy một biên lai của hộ đang chọn ở tab `Lịch sử Biên lai`.
2. Quan sát lời gọi `ApiClient.cashierSearch(refreshKw)` chạy ngay sau khi hủy biên lai: truy vấn dùng `debouncedSearch` thay vì ưu tiên `activeHh.apartment_code || activeHh.household_code`.
