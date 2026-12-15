# Báo cáo lỗi Sprint 3 Đợt 1

## Tester

## Người nhận
Backend Developer

## Danh sách lỗi

### BUG_BE_US_19_CREDIT_FIFO_01

#### Khái quát lỗi
Tra cứu công nợ quầy thu `cashier_search`, ghi nhận thu tiền `create_payment`, báo cáo công nợ `build_debt_report` và đồng bộ đối soát nhà cung cấp `sync_provider_settlements` chỉ tính phần thiếu từ `InvoiceItem.net_amount - InvoiceItem.paid_amount` mà bỏ qua khoản số dư có đã bù trừ `Invoice.credit_applied` từ các kỳ trước.

#### Cách tái hiện
1. Tạo hộ có số dư có (`OVERPAYMENT`) trong `household_credit_ledger`, sau đó chạy tính phí kỳ thu mới để hệ thống sinh hóa đơn có `credit_applied > 0`.
2. Gọi `GET /api/v1/cashier/search`, `POST /api/v1/payments`, `GET /api/v1/reports/debt` hoặc `GET /api/v1/provider-settlements`.
3. Quan sát số công nợ còn phải thu và `total_collected` thu hộ: số tiền chưa trừ phần `credit_applied`, dẫn đến báo dư nợ hoặc cho phép thu vượt nợ thực tế.

### BUG_BE_US_19_IDEMPOTENCY_CONCURRENCY_02

#### Khái quát lỗi
Endpoint `POST /api/v1/payments` cho phép bỏ qua header `Idempotency-Key`, đối chiếu `_payload_matches_existing_payment` chưa phân biệt rõ chế độ `AUTO` và `MANUAL`, không kiểm tra lại `Idempotency-Key` sau khi giành khóa dòng, và gọi `.with_for_update()` trên truy vấn có `outerjoin` gây lỗi PostgreSQL.

#### Cách tái hiện
1. Gửi `POST /api/v1/payments` thiếu `Idempotency-Key` hoặc dài hơn 100 ký tự, hoặc gửi trùng `Idempotency-Key` giữa chế độ tự động (không truyền `allocations`) và thủ công.
2. Thực thi hai giao dịch thu tiền đồng thời trên PostgreSQL với truy vấn có `outerjoin(BillingPeriod, ...).with_for_update()`.
3. Quan sát PostgreSQL báo lỗi không cho phép `FOR UPDATE` trên phía outer join hoặc phát sinh tranh chấp idempotency.

### BUG_BE_US_22_CANCEL_CREDIT_GUARD_03

#### Khái quát lỗi
Endpoint `POST /api/v1/payments/{id}/cancel` chưa khóa bản ghi `Household` và chưa kiểm tra số dư có khả dụng trong `household_credit_ledger` trước khi hoàn trừ `credit_amount` (`REVERSAL`), dễ làm tổng sổ dư có bị âm nếu số tiền thừa đó đã dùng để khấu trừ ở kỳ sau; ngoài ra `list_payments` lọc ngày theo UTC thay vì múi giờ Việt Nam `+07:00`.

#### Cách tái hiện
1. Thu thừa cho hộ để tạo số dư có `OVERPAYMENT`, sau đó chạy kỳ thu mới tiêu thụ hết số dư đó (`APPLIED` / `credit_applied > 0`).
2. Gọi `POST /api/v1/payments/{id}/cancel` để hủy biên lai nộp thừa ban đầu.
3. Hệ thống trước khi kiểm tra `CREDIT_ALREADY_APPLIED` vẫn chèn bút toán âm `REVERSAL`, kéo tổng số dư có của hộ xuống dưới `0`.

### BUG_BE_US_20_PDF_SNAPSHOT_SPAN_04

#### Khái quát lỗi
Endpoints xuất biên lai PDF `get_payment_receipt` và `get_portal_payment_receipt` commit `print_count` trước khi dựng tệp PDF khiến số lần in và dấu `BẢN SAO` có thể lệch khi có request song song; cấu hình CORS `main.py` chưa mở header `Content-Disposition`/`X-Receipt-Print-Count`; nhãn dòng tổng cộng trong `receipt_pdf.py` và `debt_report.py` đặt sai ô cột cuối của vùng `SPAN`.

#### Cách tái hiện
1. Xuất biên lai PDF hoặc báo cáo công nợ PDF kiểm tra hiển thị chữ `TỔNG SỐ TIỀN ĐÃ THU` / `TỔNG CỘNG` trong ô `SPAN` ReportLab.
2. Quan sát response headers từ trình duyệt cross-origin: `Content-Disposition` và `X-Receipt-Print-Count` không nằm trong `expose_headers` của `CORSMiddleware`.
3. Gọi đồng thời hai request `/receipt` trước khi giữ khóa `FOR UPDATE` xuyên suốt quá trình render PDF.
