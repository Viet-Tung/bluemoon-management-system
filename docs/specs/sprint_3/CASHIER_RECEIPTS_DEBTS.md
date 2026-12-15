# Đặc tả cụm Thu ngân Biên lai Công nợ

## Phiên bản hiện tại
v1.3

## Nội dung

### Người viết
Backend Developer, Frontend Developer

### Phạm vi tính năng
Cụm tính năng Thu ngân, Biên lai Điện tử và Công nợ (`US-18`, `US-19`, `US-20`, `US-21`, `US-22`) thuộc Sprint 3 (`16/11/2026 - 27/11/2026` theo kế hoạch `Plan.pdf`; xây dựng giao diện ngày `07/12/2026`, triển khai Backend và sửa lỗi đồng bộ ngày `12–13/12/2026`), là phân hệ tài chính trung tâm đảm nhận tra cứu công nợ tại quầy thu ngân, ghi nhận thu tiền mặt/chuyển khoản kèm gạch nợ FIFO hoặc chọn khoản thủ công, hạch toán nộp thừa vào sổ cái số dư có, sinh số biên lai liên tục và kết xuất PDF biểu mẫu `DOC-02` có đóng dấu `BẢN SAO`, báo cáo nợ đọng đa định dạng (`JSON`/`XLSX`/`PDF`) và hủy biên lai sai có kiểm toán.

- `US-18`: Tìm kiếm nhanh hộ tại quầy (`GET /api/v1/cashier/search`) trả về tổng công nợ thực (đã khấu trừ `credit_applied`), số dư có khả dụng và danh sách từng `InvoiceItem` chưa nộp đủ xếp kỳ cũ nhất trước.
- `US-19`: Ghi nhận thu tiền (`POST /api/v1/payments`) bắt buộc header `Idempotency-Key` (`8..100` ký tự), phân quyền `TREASURER` / `ACCOUNTANT`, hỗ trợ gạch nợ tự động FIFO hoặc theo danh sách `allocations` thủ công, chuyển phần nộp thừa thành bút toán `OVERPAYMENT` trong `household_credit_ledger` và cập nhật trạng thái hóa đơn trong một giao dịch ACID duy nhất.
- `US-20`: Sinh số biên lai tự tăng tuần tự (`BL00000001` từ `document_counters`), xuất PDF biểu mẫu `DOC-02` tiếng Việt (`GET /payments/{id}/receipt` và `/portal/payments/{id}/receipt`), khóa dòng khi tăng `print_count` và tự đóng dấu chìm `BẢN SAO` từ lần in thứ `2` trở đi (`X-Receipt-Print-Count`).
- `US-21`: Báo cáo danh sách hộ còn nợ đọng (`GET /api/v1/reports/debt?format=json|xlsx|pdf`, `ADMIN` / `ACCOUNTANT`) tính chính xác sau bù trừ `credit_applied` và hỗ trợ tải file Excel/PDF; kết hợp quầy thu để thu hồi nợ.
- `US-22`: Hủy biên lai thu sai (`POST /api/v1/payments/{id}/cancel`, chỉ `ADMIN` / `ACCOUNTANT`) kèm `cancel_reason` bắt buộc, hoàn trả công nợ `InvoiceItem` và `Invoice`, chèn bút toán âm `REVERSAL` vào sổ cái credit (chặn bằng `409 CREDIT_ALREADY_APPLIED` nếu số dư có đã tiêu thụ), chặn hủy khi kỳ đã `CLOSED` (`409 PERIOD_CLOSED`), giữ nguyên `receipt_no` và ghi `AuditLog (CANCEL_RECEIPT)`.

### Kiến trúc áp dụng
- **Credit-Adjusted FIFO Breakdown (`services/credit_allocation.py`)**: Dùng chung một nguồn chân lý `compute_item_credit_breakdowns` cho cả `cashier_search`, `create_payment`, `build_debt_report` và `sync_provider_settlements`, đảm bảo phần công nợ được khấu trừ qua `Invoice.credit_applied` luôn được tính nhất quán theo thứ tự thời gian (`period_month ASC, Invoice.id ASC, InvoiceItem.id ASC`).
- **ACID Counter, Idempotency & Row Locking**: Sinh mã biên lai thông qua `generate_next_document_no(db, "RECEIPT", "BL")` khóa dòng bảng `document_counters` (`FOR UPDATE`), yêu cầu `Idempotency-Key` (`8..100` ký tự) và tái kiểm tra key sau bước khóa dòng `with_for_update(of=InvoiceItem)` (tránh lỗi outer join của PostgreSQL và chống double-charge khi bấm đúp hoặc gửi song song).
- **Atomic Print Counter & Watermark Snapshot**: Endpoint `/receipt` khóa dòng `Payment` xuyên suốt lúc dựng PDF trong `render_payment_receipt_pdf` để `print_count`, header `X-Receipt-Print-Count` và watermark `BẢN SAO` khớp tuyệt đối dưới tải đồng thời.

### Công nghệ áp dụng
- **Backend**: Python 3.14.2, FastAPI 0.162.0, SQLAlchemy 2.1.6 (`with_for_update(of=...)`, `selectinload`, `joinedload`, `IntegrityError`), Pydantic 2.14.2 (`PaymentCreate`, `PaymentCancel`, `CashierHousehold`, `DebtReport`), `reportlab` (PDF + watermark `BẢN SAO` + font chữ Unicode tiếng Việt), `openpyxl` (xuất Excel `.xlsx`).
- **Database**: PostgreSQL 16 (bảng `document_counters`, `payments`, `payment_allocations`, `household_credit_ledger`, `invoices`, `invoice_items`, `audit_logs`); SQLite `:memory:` cho kiểm thử.
- **Frontend**: React 19.3.1, TypeScript ~7.0.2, `CashierPage.tsx` (2.070 dòng), `utils/format.ts` (`generateIdempotencyKey`, `triggerBlobDownload`), `utils/householdLookup.ts`, `ApiClient`.

### Danh sách User Story

#### US-18

##### Mô tả nhu cầu
Thủ quỹ (`TREASURER`) và Kế toán (`ACCOUNTANT`) cần tra cứu ngay công nợ của hộ theo mã căn hộ, mã hộ hoặc tên chủ hộ tại quầy thu ngân để thu tiền nhanh.

##### Tiêu chí nghiệm thu
- `AC-18.1`: `GET /api/v1/cashier/search?q=...` trả tối đa `20` hộ khớp từ khóa (sắp xếp ưu tiên hộ `ACTIVE` trước theo `(Household.status == "ACTIVE").desc(), Household.id.asc()`), kèm `total_debt`, `credit_balance` và mảng `unpaid_items` sắp xếp theo `period_month ASC, Invoice.id ASC, InvoiceItem.id ASC` đã khấu trừ `credit_applied`.

#### US-19

##### Mô tả nhu cầu
Thủ quỹ/Kế toán cần ghi nhận thu tiền mặt (`CASH`) hoặc chuyển khoản (`BANK_TRANSFER`), hỗ trợ nộp đủ, nộp một phần theo khoản chọn hoặc nộp thừa vào số dư có, chống trùng lặp bấm đúp.

##### Tiêu chí nghiệm thu
- `AC-19.1`: Nộp đủ $\rightarrow$ hóa đơn chuyển trạng thái `PAID`.
- `AC-19.2`: Nộp một phần có `allocations` $\rightarrow$ ưu tiên gạch đúng từng `invoice_item_id` được chọn, chặn vượt `amount` (`409 ALLOCATION_EXCEEDS_AMOUNT`) hoặc vượt nợ thực (`409 ALLOCATION_EXCEEDS_DEBT`).
- `AC-19.5`: Nộp thừa (`amount > tổng nợ gạch`) $\rightarrow$ tự động ghi bút toán `OVERPAYMENT` vào `household_credit_ledger`; gửi lặp cùng `Idempotency-Key` và payload tương đương trả `200 OK` biên lai cũ, khác nội dung trả `409 IDEMPOTENCY_KEY_REUSED`.

#### US-20

##### Mô tả nhu cầu
Thủ quỹ và Cư dân cần xuất biên lai điện tử `DOC-02` định dạng PDF tiếng Việt với số phiếu liên tục không trùng và đóng dấu chìm `BẢN SAO` khi in lại từ lần thứ 2 trở đi.

##### Tiêu chí nghiệm thu
- `AC-20.1`: Mã biên lai định dạng `BL00000001` tăng tuần tự không trùng trong transaction; nội dung PDF tuân thủ mẫu `DOC-02` có đọc số tiền bằng chữ tiếng Việt.
- `AC-20.2`: Lần tải/in thứ 1 trả bản gốc (`X-Receipt-Print-Count: 1`); từ lần thứ 2 trở đi tự động in watermark/nhãn `BẢN SAO` (`is_copy = print_count >= 2`). Cư dân tải qua `GET /portal/payments/{id}/receipt` bị chặn IDOR trả `404` kèm `AuditLog (ACCESS_DENIED)`.

#### US-21

##### Mô tả nhu cầu
Ban Quản Trị và Kế toán cần xem báo cáo công nợ theo kỳ hoặc toàn thời gian, lọc và xuất tệp Excel/PDF phục vụ đôn đốc thu hồi nợ.

##### Tiêu chí nghiệm thu
- `AC-21.1`: `GET /api/v1/reports/debt` trả danh sách `DebtRow` sắp giảm dần theo `total_debt` (`household_code`, `apartment_code`, `head_name`, `head_phone`, `total_debt`, `unpaid_periods`) cùng `total_debt` tổng hợp toàn danh sách; hỗ trợ `format=json`, `format=xlsx` và `format=pdf`.

#### US-22

##### Mô tả nhu cầu
Kế toán trưởng / Ban Quản Trị cần hủy biên lai thu nhầm kèm lý do bắt buộc để hoàn lại công nợ cho hộ gia đình mà không xóa vật lý bản ghi.

##### Tiêu chí nghiệm thu
- `AC-22.1`: Chỉ `ADMIN` hoặc `ACCOUNTANT` được gọi `POST /api/v1/payments/{id}/cancel` với `cancel_reason` bắt buộc; giữ nguyên `receipt_no`, chuyển `status = 'CANCELLED'`, hoàn giảm `paid_amount` trên `InvoiceItem`/`Invoice`, tạo bút toán `REVERSAL` (trừ trường hợp đã tiêu thụ số dư có $\rightarrow$ `409 CREDIT_ALREADY_APPLIED`), chặn hủy nếu liên quan kỳ đã `CLOSED` (`409 PERIOD_CLOSED`), và ghi `AuditLog (CANCEL_RECEIPT)`.

### Đặc tả Use Case

#### UC-18

##### Tác nhân
Thủ quỹ (`TREASURER`), Kế toán (`ACCOUNTANT`).

##### Luồng xử lý chính
1. Mở `/cashier` (tab `Quầy thu ngân`), gõ mã căn, mã hộ hoặc tên chủ hộ vào ô tìm kiếm (`debounce`).
2. `ApiClient.cashierSearch(q)` gọi `GET /api/v1/cashier/search`.
3. Backend truy vấn tối đa `20` hộ khớp từ khóa (ưu tiên `ACTIVE` trước), gọi `compute_item_credit_breakdowns`, tính danh sách `unpaid_items` còn nợ dương và `credit_balance`, trả `List[CashierHousehold]`.
4. Giao diện chọn hộ và điền mặc định `payAmount = total_debt`.

##### Ngoại lệ
- Tài khoản `ADMIN` chỉ xem được tab `Lịch sử Biên lai` và `Theo dõi Công nợ`, không gọi endpoint thu tiền quầy; `RESIDENT` bị chặn `403 FORBIDDEN`.

#### UC-19

##### Tác nhân
Thủ quỹ (`TREASURER`), Kế toán (`ACCOUNTANT`).

##### Luồng xử lý chính
1. Người thu giữ nguyên chế độ `Tự động (Kỳ cũ trước)` hoặc chuyển `Chọn khoản gạch nợ`, chọn `CASH`/`BANK_TRANSFER`, kiểm tra mã chống trùng `idempotencyKey` (UUID client).
2. Gửi `POST /api/v1/payments` kèm header `Idempotency-Key`.
3. Backend kiểm tra Key `8..100` ký tự, kiểm tra replay idempotency, khóa các dòng `InvoiceItem` mục tiêu với `with_for_update(of=InvoiceItem)`, tái kiểm tra Key, sinh số `BL...`, lưu `Payment`, `PaymentAllocation`, cập nhật `InvoiceItem`/`Invoice`, ghi `OVERPAYMENT` (nếu có) và `AuditLog (CREATE_PAYMENT)` rồi `commit`.
4. Giao diện hiển thị modal thu tiền thành công, tái sinh `idempotencyKey` mới và đồng bộ lại số nợ/số dư có của hộ.

##### Ngoại lệ
- Trùng `Idempotency-Key` khác payload $\rightarrow$ `409 IDEMPOTENCY_KEY_REUSED`.
- Phân bổ vượt tiền nộp hoặc vượt nợ thực $\rightarrow$ `409 ALLOCATION_EXCEEDS_AMOUNT` hoặc `409 ALLOCATION_EXCEEDS_DEBT`.

#### UC-20

##### Tác nhân
Thủ quỹ (`TREASURER`), Kế toán (`ACCOUNTANT`), Cư dân (`RESIDENT`).

##### Luồng xử lý chính
1. Bấm nút `Xuất / In biên lai PDF` trên `/cashier` (`ApiClient.downloadPaymentReceipt`) gọi `GET /api/v1/payments/{id}/receipt` (hoặc `/portal/payments/{id}/receipt` với `RESIDENT`).
2. Backend khóa dòng `Payment`, tăng `print_count += 1`, dựng PDF tiếng Việt mẫu `DOC-02` qua `render_payment_receipt_pdf` (đóng dấu `BẢN SAO` nếu `print_count >= 2`), gán header `Content-Disposition` và `X-Receipt-Print-Count`, commit và trả nhị phân `application/pdf`.
3. Giao diện dùng `triggerBlobDownload` mở/tải tệp PDF và làm mới `print_count`.

##### Ngoại lệ
- Không tìm thấy biên lai hoặc cư dân tải biên lai hộ khác $\rightarrow$ `404 NOT_FOUND` (kèm `AuditLog ACCESS_DENIED`).

#### UC-21

##### Tác nhân
Ban Quản Trị (`ADMIN`), Kế toán (`ACCOUNTANT`).

##### Luồng xử lý chính
1. Mở tab `Theo dõi Công nợ` trên `/cashier` (chọn lọc kỳ thu và từ khóa tìm kiếm client).
2. Giao diện gọi `GET /api/v1/reports/debt?format=json&billing_period_id=...` hiển thị bảng hộ nợ đọng.
3. Để kết xuất bản lưu trữ, gọi `/reports/debt?format=xlsx` hoặc `format=pdf` tải tệp Excel/PDF tương ứng; có thể bấm `Thu tiền` trên một dòng nợ để chuyển về tab `Quầy thu ngân` với đúng `household_id` đã chọn (`preferredHidRef`).

##### Ngoại lệ
- `format` ngoài `json`/`xlsx`/`pdf` $\rightarrow$ `400 VALIDATION_ERROR`.

#### UC-22

##### Tác nhân
Ban Quản Trị (`ADMIN`), Kế toán (`ACCOUNTANT`).

##### Luồng xử lý chính
1. Tại tab `Lịch sử Biên lai`, người có quyền `ADMIN`/`ACCOUNTANT` chọn nút hủy ở biên lai `VALID`, nhập lý do bắt buộc `cancelReason`.
2. Gửi `POST /api/v1/payments/{id}/cancel`.
3. Backend khóa dòng `Payment`, chặn `ALREADY_CANCELLED`, khóa `InvoiceItem` kiểm tra không có kỳ nào `CLOSED`, khóa `Household` kiểm tra `available_credit >= payment.credit_amount`, hoàn giảm `paid_amount`, cập nhật `Invoice`, chèn `REVERSAL` nếu có nộp thừa, chuyển `payment.status = 'CANCELLED'`, ghi `AuditLog (CANCEL_RECEIPT)` và commit.
4. Giao diện đóng modal hủy, ưu tiên dùng `apartment_code`/`household_code` làm mới lại công nợ của hộ đang mở ở quầy thu.

##### Ngoại lệ
- Biên lai đã hủy $\rightarrow$ `409 ALREADY_CANCELLED`; kỳ liên quan đã chốt $\rightarrow$ `409 PERIOD_CLOSED`; số dư có đã tiêu thụ $\rightarrow$ `409 CREDIT_ALREADY_APPLIED`; vai trò `TREASURER` $\rightarrow$ `403 FORBIDDEN`.

### Sơ đồ hoạt động

```mermaid
flowchart TD
    A[Thu ngan gui POST payments kem Idempotency-Key] --> B{Hop le key 8..100 ky tu}
    B -- Replay dung payload --> C[Tra 200 OK bien lai cu]
    B -- Sai payload --> D[Tra 409 IDEMPOTENCY_KEY_REUSED]
    B -- Giao dich moi --> E[Lock InvoiceItem with_for_update + tinh effective_outstanding]
    E --> F[Sinh receipt_no tu DocumentCounter + PaymentAllocation + OVERPAYMENT]
    F --> G[Cap nhat Invoice status + AuditLog CREATE_PAYMENT + COMMIT 201]
```

### Dữ liệu xử lý
- **`document_counters`**: `counter_code` (`PK`, `'RECEIPT'` sinh mã `BL00000001`), `last_no`.
- **`payments`**: `id`, `receipt_no` (`UK`), `household_id`, `paid_at`, `amount`, `allocated_amount`, `credit_amount`, `method` (`CASH` | `BANK_TRANSFER`), `reference_no`, `collected_by`, `status` (`VALID` | `CANCELLED`), `cancel_reason`, `cancelled_by`, `cancelled_at`, `print_count`, `idempotency_key` (`UK`), `note`, `created_at`.
- **`payment_allocations`**: `id`, `payment_id`, `invoice_item_id`, `amount` (khóa duy nhất `(payment_id, invoice_item_id)`).
- **`household_credit_ledger`**: Gắn bổ sung các bút toán `OVERPAYMENT` dương khi thu thừa và `REVERSAL` âm khi hủy biên lai có tiền thừa.

### Hợp đồng API
Tuân thủ [openapi.yaml](../../openapi.yaml) và [API_CONTRACT.md](../../API_CONTRACT.md):
- `GET /api/v1/cashier/search`: `TREASURER`, `ACCOUNTANT`.
- `GET /api/v1/households/{id}/credit`, `GET /api/v1/payments`, `GET /api/v1/payments/{id}`: `ADMIN`, `ACCOUNTANT`, `TREASURER`.
- `POST /api/v1/payments`: `TREASURER`, `ACCOUNTANT` (header `Idempotency-Key`).
- `POST /api/v1/payments/{id}/cancel`: `ADMIN`, `ACCOUNTANT`.
- `GET /api/v1/payments/{id}/receipt`: `TREASURER`, `ACCOUNTANT`; `GET /api/v1/portal/payments/{id}/receipt`: `RESIDENT`.
- `GET /api/v1/reports/debt`: `ADMIN`, `ACCOUNTANT`.

### Thiết kế giao diện
- **Màn hình Quầy thu ngân & Công nợ (`/cashier` — `CashierPage.tsx`)**: Hỗ trợ 3 vai trò (`TREASURER`, `ACCOUNTANT`, `ADMIN` với `ADMIN` ẩn tab quầy thu), 3 tab chức năng (`counter`, `receipts`, `debts`), bộ đàm bảo `idempotencyKey`, xem lịch sử sổ dư có, tải biên lai PDF và hủy biên lai sai. Lưu ý: giao diện tab công nợ hiện dùng dữ liệu JSON (`format=json`), trong khi Backend hỗ trợ xuất đầy đủ cả `format=xlsx` và `format=pdf`.

### Tiêu chuẩn hoàn thành
- Toàn bộ `15` ca trong `test_us18_19_22_cashier_payments.py` và `14` ca trong `test_us20_21_receipt_debt.py` (tổng `29` ca) đều đạt `passed`.
- Vượt qua toàn bộ kiểm tra đồng bộ `credit_applied` qua `compute_item_credit_breakdowns`, `with_for_update(of=...)` trên PostgreSQL, giữ snapshot `print_count` khi in PDF và ưu tiên đồng bộ mã căn/mã hộ sau khi hủy biên lai.

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
- Chưa có đặc tả chính thức cho phân hệ Quầy thu ngân, sinh số biên lai, xuất PDF biểu mẫu `DOC-02` và báo cáo nợ đọng; trước đó chỉ có giao diện phác thảo cục bộ ban đầu chưa kết nối API.

#### Nội dung mới
- Thiết lập đặc tả ban đầu cho cụm Thu ngân, Biên lai Điện tử và Công nợ (`US-18`, `US-19`, `US-20`, `US-21`, `US-22`), chuẩn hóa luồng nghiệp vụ, hợp đồng API và cấu trúc dữ liệu trên `document_counters`, `payments`, `payment_allocations` và `household_credit_ledger`.
- Xác định giao diện thao tác trên `CashierPage.tsx` cùng các thành phần Backend `models/payment.py`, `routers/cashier.py`, `routers/reports.py`, `services/debt_report.py` và `services/receipt_pdf.py`.

### v1.1

#### Nội dung cũ
- Qua rà soát thiết kế và kiểm thử tích hợp Backend trên quầy thu, báo cáo nợ và xuất PDF, phát hiện 4 nhóm khiếm khuyết (`BUG_BE_US_19_CREDIT_FIFO_01`..`BUG_BE_US_20_PDF_SNAPSHOT_SPAN_04`): chưa khấu trừ `Invoice.credit_applied` vào công nợ từng dòng, dùng `with_for_update()` chung outer join, thiếu kiểm tra `CREDIT_ALREADY_APPLIED` khi hủy và tái kiểm tra idempotency sau khi khóa dòng, lệch múi giờ lọc ngày `+07:00`, chưa giữ khóa khi dựng PDF và đặt sai vị trí cột nhãn `SPAN` trong ReportLab.

#### Nội dung mới
- Bổ sung `services/credit_allocation.py` (`compute_item_credit_breakdowns`) làm nguồn tính chung phần công nợ sau khấu trừ `credit_applied` theo FIFO nhằm đảm bảo nhất quán giữa quầy thu ngân, gạch nợ và báo cáo nợ.
- Siết bắt buộc header `Idempotency-Key` độ dài `8..100` ký tự kèm tái kiểm tra sau bước khóa dòng `with_for_update(of=InvoiceItem)`, tránh xung đột outer join trên PostgreSQL và ngăn thu trùng dưới tải đồng thời.
- Bổ sung chốt bảo vệ `CREDIT_ALREADY_APPLIED` khi hủy biên lai có số dư có đã tiêu thụ, và chuẩn hóa múi giờ `_VN_TZ` (`+07:00`) trong `list_payments` để lọc ngày chính xác.
- Quy định giữ khóa dòng khi dựng PDF qua `render_payment_receipt_pdf` kèm `print_count_override` để đồng bộ số lần in và dấu `BẢN SAO`, mở `expose_headers` trên `main.py`, và đặt nhãn tổng cộng tại cột `0` của vùng `SPAN` trên biểu mẫu PDF.

### v1.2

#### Nội dung cũ
- Qua kiểm thử tích hợp giao diện `CashierPage.tsx`, phát hiện hiển thị sai nhãn `(Bản sao)` ở lần in `print_count >= 1`, không tự đặt lại `allocationMode`, đồng bộ nợ hộ chưa dùng tham chiếu ổn định và sau hủy biên lai chưa ưu tiên tìm theo mã căn/mã hộ (`BUG_FE_US_20_PRINT_COPY_BADGE_01`, `BUG_FE_US_18_CANCEL_SYNC_KW_02`).

#### Nội dung mới
- Điều chỉnh điều kiện nhãn bản sao thành `p.print_count > 1` để phân biệt đúng bản gốc lần đầu và bản in lại từ lần thứ 2 trở đi.
- Đồng bộ trạng thái qua `allocationMode` và `selectedHouseholdRef`, bổ sung `preferredHidRef` khi chuyển từ danh sách nợ sang quầy thu nhằm giữ đúng hộ đang chọn.
- Ưu tiên từ khóa `apartment_code || household_code` khi làm mới công nợ sau hủy biên lai để tải đúng hộ vừa thao tác.

### v1.3

#### Nội dung cũ
- Đặc tả cần được rà soát toàn diện về khả năng xuất tệp `XLSX`/`PDF` báo cáo công nợ ở Backend (tách bạch với chế độ `format=json` trên giao diện) và đối chiếu các quy tắc nghiệp vụ trước khi nghiệm thu cuối Sprint 3.

#### Nội dung mới
- Hoàn thiện và đóng băng tài liệu Đặc tả cụm Thu ngân Biên lai Công nợ cho giai đoạn nghiệm thu cuối Sprint 3.
- Xác nhận đồng bộ nhất quán giữa đặc tả nghiệp vụ (`US-18`..`US-22`), hợp đồng API `docs/openapi.yaml`, lược đồ cơ sở dữ liệu `database/01_schema.sql`, quy tắc hạch toán/khóa giao dịch và bộ kiểm thử tích hợp (`test_us18_19_22_cashier_payments.py`, `test_us20_21_receipt_debt.py`).
