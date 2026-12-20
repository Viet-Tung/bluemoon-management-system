# Đặc tả cụm Thu ngân Biên lai Công nợ

## Phiên bản hiện tại
`v2.1`

## Nội dung

### Người viết
Backend Developer, Frontend Developer

### Phạm vi tính năng
Cụm tính năng Thu ngân, Biên lai Điện tử và Công nợ (`US-18`, `US-19`, `US-20`, `US-21`, `US-22`) thuộc Sprint 3 theo kế hoạch [Plan.pdf](../../Plan.pdf), đảm nhận tra cứu công nợ tại quầy thu ngân (`US-18`), ghi nhận thu phí quản lý/bắt buộc bằng tiền mặt tại quầy (Thủ quỹ) hoặc chuyển khoản (Kế toán) kèm xác nhận thanh toán vượt phải nộp và gạch nợ FIFO hoặc chọn khoản thủ công (`US-19`), cấp số biên lai tuần tự và xuất PDF mẫu `DOC-02` có đóng dấu `BẢN SAO` (`US-20`), theo dõi & xuất báo cáo công nợ quá hạn đa định dạng (`US-21`), và hủy biên lai thu nhầm bởi riêng Kế toán (`US-22`). Riêng phần thu hộ điện/nước/internet thực hiện tách biệt hoàn toàn ngoài kỳ thu bắt buộc tại phân hệ [SERVICE_PROVIDERS.md](./SERVICE_PROVIDERS.md) (`AC-39.1`).

- `US-18`: Tìm kiếm nhanh hộ tại quầy (`GET /api/v1/cashier/search`) trả về tổng công nợ phí bắt buộc (`total_debt` đã khấu trừ `credit_applied`), Số dư có (`credit_balance`), danh sách từng `DebtItem` chưa nộp đủ (`UNPAID`, `PARTIAL`, `OVERDUE`, kèm `due_date`, `days_overdue`) xếp kỳ cũ nhất trước, cùng thông tin phần thu hộ tiện ích tách biệt (`total_utility_debt`, `unpaid_utility_bills`) để hỗ trợ tra cứu tại một đầu mối.
- `US-19`: Ghi nhận thu tiền phí bắt buộc (`POST /api/v1/payments`) bắt buộc header `Idempotency-Key` (`8..100` ký tự), phân quyền `TREASURER` (`CASH`/`BANK_TRANSFER`) và `ACCOUNTANT` (chỉ `BANK_TRANSFER` kèm `note` bắt buộc — chọn `CASH` bị chặn `403 FORBIDDEN` theo `AC-19.8`), hỗ trợ gạch nợ tự động FIFO hoặc theo danh sách `allocations` chọn tay, yêu cầu xác nhận khi thanh toán vượt phải nộp (`confirm_overpayment` / `409 OVERPAYMENT_CONFIRMATION_REQUIRED` theo `AC-19.5`) để hạch toán `OVERPAYMENT` vào `household_credit_ledger` trong 1 transaction ACID.
- `US-20`: Sinh số biên lai tự tăng tuần tự (`BL00000001` từ `document_counters`), xuất PDF biểu mẫu `DOC-02` tiếng Việt (`GET /payments/{id}/receipt` cho `TREASURER`/`ACCOUNTANT` và `GET /portal/payments/{id}/receipt` cho `RESIDENT`), chặn xuất PDF đối với biên lai đã hủy (`409 PAYMENT_CANCELLED`), khóa dòng khi tăng `print_count` và đóng dấu `BẢN SAO` từ lần in thứ `2` trở đi (`X-Receipt-Print-Count`).
- `US-21`: Báo cáo danh sách hộ còn nợ đọng (`GET /api/v1/reports/debt?format=json|xlsx|pdf`, dành cho **`BQT`** và **`ACCOUNTANT`**) hỗ trợ lọc theo kỳ thu, khoản thu, trạng thái (`UNPAID`, `PARTIAL`, `OVERDUE`), cờ `overdue_only` (`AC-21.1`, `AC-21.2`) và tải tệp Excel/PDF tiếng Việt có dấu.
- `US-22`: Hủy biên lai thu sai (`POST /api/v1/payments/{id}/cancel`, **chỉ `ACCOUNTANT`** — `TREASURER` và `BQT` bị chặn `403 FORBIDDEN` kèm log bảo mật theo `AC-22.2`) kèm `cancel_reason` bắt buộc (`AC-22.3`), hoàn trả công nợ `InvoiceItem`/`Invoice`, chèn bút toán âm `REVERSAL` vào sổ cái credit (chặn `409 CREDIT_ALREADY_APPLIED` nếu Số dư có sinh từ biên lai đã bù trừ sang kỳ sau), giữ nguyên chứng từ gốc và ghi `AuditLog (CANCEL_RECEIPT)`. Các cải tiến mở rộng về hoàn tác dây chuyền `credit` qua các kỳ đã chốt (`TD-03`) và hoàn trả Số dư có (`TD-01`) được quản lý riêng tại [TECHNICAL_DEBT.md](../../TECHNICAL_DEBT.md).

### Kiến trúc áp dụng
- **Credit-Adjusted FIFO Breakdown (`services/credit_allocation.py`)**: Dùng chung một nguồn tính toán `compute_item_credit_breakdowns` cho quầy thu, gạch nợ và báo cáo nợ đọng để phần công nợ đã khấu trừ qua `Invoice.credit_applied` luôn đồng nhất theo thứ tự thời gian (`period_month ASC, Invoice.id ASC, InvoiceItem.id ASC`).
- **Role & Channel SoD Matrix (`Ma trận R10/R11/R12`, `D-03`, `D-11`)**:
  - **`ADMIN` bị chặn `403 FORBIDDEN` trên toàn bộ cụm** (`cashier/search`, `payments*`, `households/{id}/credit`, `reports/debt`).
  - `TREASURER`: thu tiền tại quầy (`CASH`/`BANK_TRANSFER`), xem lịch sử biên lai và in PDF; bị chặn `403` trên `/reports/debt` và `POST /payments/{id}/cancel`.
  - `ACCOUNTANT`: chỉ nhập chuyển khoản (`BANK_TRANSFER`, gửi `CASH` trả `403`), hủy biên lai kèm lý do, xem và xuất báo cáo công nợ `/reports/debt`.
  - `BQT`: chỉ xem Số dư có (`GET /households/{id}/credit`) và xem/xuất báo cáo công nợ (`GET /reports/debt`); bị chặn `403` trên quầy thu và hủy biên lai.
- **ACID Counter, Overpayment Confirmation, Idempotency & Row Locking**: Sinh mã biên lai thông qua `generate_next_document_no(db, "RECEIPT", "BL")` khóa dòng `document_counters` (`FOR UPDATE`); tái kiểm tra `Idempotency-Key` sau bước khóa dòng `with_for_update(of=InvoiceItem)` (tránh lỗi outer join PostgreSQL); yêu cầu `confirm_overpayment = true` khi `amount` vượt tổng nợ để tránh ghi nhầm Số dư có.
- **Atomic Print Counter & Cross-Household IDOR Protection**: Endpoint `/receipt` khóa dòng `Payment` xuyên suốt lúc dựng PDF (từ chối `409 PAYMENT_CANCELLED` nếu đã hủy); `/portal/payments/{id}/receipt` trả **`403 FORBIDDEN`** + `AuditLog (ACCESS_DENIED)` nếu cư dân truy cập biên lai của hộ khác (`AC-33.2`, `AC-44.2`).

### Công nghệ áp dụng
- **Backend**: FastAPI, SQLAlchemy ORM (`with_for_update(of=...)`, `selectinload`, `joinedload`, `IntegrityError`), Pydantic (`PaymentCreate`, `PaymentCancel`, `CashierHousehold`, `DebtItem`, `DebtReport`), kết xuất PDF (`reportlab`) & Excel (`openpyxl`) hỗ trợ tiếng Việt có dấu.
- **Database**: PostgreSQL 15+ (bảng `document_counters`, `payments`, `payment_allocations`, `household_credit_ledger`, `invoices`, `invoice_items`, `audit_logs`).
- **Frontend**: React, TypeScript, màn hình Quầy thu ngân / Lịch sử Biên lai / Công nợ, tiện ích `generateIdempotencyKey` & `lookupHouseholdsByKeyword`, giao tiếp `ApiClient`.

### Danh sách User Story

#### US-18

##### Mô tả nhu cầu
Thủ quỹ (`TREASURER`) và Kế toán (`ACCOUNTANT`) cần tìm nhanh hộ theo mã căn hộ hoặc tên chủ hộ ngay tại màn hình ghi nhận nộp tiền để xem tức thì các khoản còn phải nộp của hộ.

##### Tiêu chí nghiệm thu
- `AC-18.1`: Khi người thu nhập một phần mã căn hộ hoặc tên chủ hộ tại quầy thu (`GET /api/v1/cashier/search?q=...`), danh sách gợi ý hộ hiển thị trong tối đa `1` giây (`NFR-005`).
- `AC-18.2`: Khi chọn một hộ từ danh sách gợi ý, toàn bộ các khoản còn phải nộp của hộ (kèm `total_debt`, `credit_balance`, danh sách `unpaid_items` và thông tin `unpaid_utility_bills` tách biệt) hiển thị ngay trên cùng màn hình.

#### US-19

##### Mô tả nhu cầu
Thủ quỹ (`TREASURER`) và Kế toán (`ACCOUNTANT`) cần ghi nhận giao dịch nộp tiền mặt tại quầy hoặc chuyển khoản kèm ngày nộp, số tiền, hình thức và người thu đúng kênh phân quyền để công nợ hộ được gạch nợ chính xác ngay lập tức.

##### Tiêu chí nghiệm thu
- `AC-19.1`: Nộp đủ toàn bộ $\rightarrow$ khoản chuyển trạng thái `PAID` (`Đã nộp đủ` theo `D-09`), lưu `paid_at`, `method`, `collected_by`.
- `AC-19.2`: Nộp một phần (`allocations`) $\rightarrow$ cho phép chọn khoản cụ thể không vượt nợ khoản đó (`409 ALLOCATION_EXCEEDS_DEBT`) và không vượt `amount` (`409 ALLOCATION_EXCEEDS_AMOUNT`), khoản chuyển `PARTIAL` (`Nộp một phần`) và biên lai ghi rõ từng khoản đã gạch.
- `AC-19.3`: Số tiền `amount <= 0` $\rightarrow$ báo lỗi `400 VALIDATION_ERROR` và không ghi nhận giao dịch.
- `AC-19.4`: Quy trình thu tiền tại quầy tối giản $\le 3$ bước, hoàn tất trong tối đa `30` giây.
- `AC-19.5`: Nộp vượt tổng phải nộp (`amount > tổng nợ`) $\rightarrow$ nếu `confirm_overpayment = false`, API trả `409 OVERPAYMENT_CONFIRMATION_REQUIRED` để xác nhận phần tiền dư trước khi lưu; sau khi xác nhận, khoản chuyển `PAID` và phần tiền dư ghi `OVERPAYMENT` vào `household_credit_ledger` bù trừ kỳ sau (`D-10`).
- `AC-19.6`: Không truyền `allocations` cụ thể $\rightarrow$ tự động phân bổ FIFO trừ dần từ khoản nợ cũ nhất trước và ghi rõ trên biên lai.
- `AC-19.7`: Kế toán ghi nhận chuyển khoản (`BANK_TRANSFER`) kèm ghi chú nội dung chuyển khoản bắt buộc (`D-03`) $\rightarrow$ cập nhật `PAID` hoặc `PARTIAL`.
- `AC-19.8`: Kế toán chọn hình thức tiền mặt (`CASH`) $\rightarrow$ hệ thống từ chối `403 FORBIDDEN` do vượt thẩm quyền kênh thu.

#### US-20

##### Mô tả nhu cầu
Thủ quỹ (`TREASURER`) và Kế toán (`ACCOUNTANT`) cần xuất và in biên lai điện tử có số duy nhất tăng dần (`BL...`), đồng thời cư dân tải biên lai của hộ mình trên Portal làm chứng từ hợp lệ.

##### Tiêu chí nghiệm thu
- `AC-20.1`: Biên lai PDF (`GET /payments/{id}/receipt`) định dạng mẫu `DOC-02` có số biên lai duy nhất tăng dần (`BL00000001`), hiển thị tên hộ, từng khoản đã gạch nợ, số tiền (bằng số và bằng chữ tiếng Việt), ngày nộp và người thu.
- `AC-20.2`: Khi in lại từ lần thứ 2 trở đi (`print_count >= 2`), biên lai tự động đóng dấu `BẢN SAO` và giữ nguyên số biên lai gốc. Trả `409 PAYMENT_CANCELLED` nếu biên lai đã bị hủy.

#### US-21

##### Mô tả nhu cầu
Ban Quản Trị (`BQT`) và Kế toán (`ACCOUNTANT`) cần xem danh sách hộ chưa nộp hoặc còn nợ theo từng kỳ thu, từng khoản thu và trạng thái quá hạn để nắm chính xác tình hình thu và đôn đốc.

##### Tiêu chí nghiệm thu
- `AC-21.1`: `GET /api/v1/reports/debt` cho phép lọc theo `billing_period_id`, `fee_type_id`, `status` (`UNPAID`, `PARTIAL`, `OVERDUE`), hiển thị đúng số tiền đã nộp (`paid_amount`), số còn thiếu (`total_debt`), số kỳ nợ (`unpaid_periods`) và xuất Excel/PDF (`format=xlsx|pdf`).
- `AC-21.2`: Khoản/giấy báo đã qua `due_date` mà còn nợ $\rightarrow$ đánh dấu `OVERDUE` (`is_overdue = true`) kèm số ngày quá hạn (`days_overdue`).

#### US-22

##### Mô tả nhu cầu
Kế toán (`ACCOUNTANT`) cần hủy giao dịch thu tiền ghi nhầm kèm lý do bắt buộc mà không chỉnh sửa hay xóa chứng từ đã lập, nhằm hoàn tác công nợ/Số dư có đồng bộ và lưu nhật ký kiểm toán.

##### Tiêu chí nghiệm thu
- `AC-22.1`: `ACCOUNTANT` gọi `POST /api/v1/payments/{id}/cancel` kèm `cancel_reason` bắt buộc $\rightarrow$ giữ nguyên chứng từ gốc và `receipt_no`, chuyển `status = 'CANCELLED'`, vô hiệu xuất PDF (`409 PAYMENT_CANCELLED`), hoàn tác công nợ và Số dư có (`REVERSAL`, chặn `409 CREDIT_ALREADY_APPLIED` nếu Số dư có đã bù trừ kỳ sau) kèm ghi `AuditLog (CANCEL_RECEIPT)`. Lưu ý cơ chế hoàn tác dây chuyền qua các kỳ đã chốt ghi nhận tại `TD-03` ([TECHNICAL_DEBT.md](../../TECHNICAL_DEBT.md)).
- `AC-22.2`: Thủ quỹ (`TREASURER`), Ban Quản Trị (`BQT`) hoặc `ADMIN` cố gắng truy cập hủy giao dịch $\rightarrow$ hệ thống từ chối `403 FORBIDDEN` kèm ghi nhận vào nhật ký bảo mật.
- `AC-22.3`: Bỏ trống lý do hủy (`cancel_reason`) $\rightarrow$ từ chối `400 VALIDATION_ERROR`.

### Đặc tả Use Case

#### UC-18

##### Tác nhân
Thủ quỹ (`TREASURER`), Kế toán (`ACCOUNTANT`).

##### Luồng xử lý chính
1. Tại màn hình Quầy thu ngân, `TREASURER`/`ACCOUNTANT` nhập một phần mã căn hộ hoặc tên chủ hộ để tìm kiếm (`GET /api/v1/cashier/search`).
2. Backend truy vấn tối đa `20` hộ khớp từ khóa (ưu tiên `ACTIVE` trước), tính công nợ sau `credit_applied` qua `compute_item_credit_breakdowns`, đính kèm `unpaid_items` (gồm `due_date`, `days_overdue`, `status`) và phần thu hộ tiện ích tách biệt, trả `List[CashierHousehold]`.
3. Người thu chọn hộ để nạp toàn bộ danh sách khoản nợ lên màn hình thao tác.

##### Ngoại lệ
- `ADMIN`, `BQT`, `RESIDENT` gọi quầy thu ngân $\rightarrow$ `403 FORBIDDEN`.

#### UC-19

##### Tác nhân
Thủ quỹ (`TREASURER`), Kế toán (`ACCOUNTANT`).

##### Luồng xử lý chính
1. Người thu chọn chế độ gạch nợ tự động (`FIFO`) hoặc chọn khoản cụ thể (`allocations`), nhập `amount > 0`, chọn phương thức (`TREASURER`: `CASH`/`BANK_TRANSFER`; `ACCOUNTANT`: bắt buộc `BANK_TRANSFER` + `note`), đính kèm header `Idempotency-Key` (`8..100` ký tự) và gửi `POST /api/v1/payments`.
2. Nếu `amount` vượt tổng nợ mà `confirm_overpayment = false`, API trả `409 OVERPAYMENT_CONFIRMATION_REQUIRED` để giao diện hỏi xác nhận phần dư (`AC-19.5`) trước khi gửi lại với `confirm_overpayment = true`.
3. Backend kiểm tra khóa `Idempotency-Key`, khóa `InvoiceItem`, sinh số `BL...`, lưu `Payment`, `PaymentAllocation`, cập nhật `Invoice`, chèn `OVERPAYMENT` (nếu có) và `AuditLog (CREATE_PAYMENT)` trong cùng 1 transaction ACID.

##### Ngoại lệ
- `ACCOUNTANT` chọn `CASH` $\rightarrow$ `403 FORBIDDEN`; `amount <= 0` $\rightarrow$ `400 VALIDATION_ERROR`.
- Trùng `Idempotency-Key` khác nội dung $\rightarrow$ `409 IDEMPOTENCY_KEY_REUSED`; phân bổ sai $\rightarrow$ `409 ALLOCATION_EXCEEDS_AMOUNT` / `409 ALLOCATION_EXCEEDS_DEBT`.

#### UC-20

##### Tác nhân
Thủ quỹ (`TREASURER`), Kế toán (`ACCOUNTANT`), Cư dân (`RESIDENT`).

##### Luồng xử lý chính
1. Nhấn `Xuất / In biên lai PDF` $\rightarrow$ gọi `GET /api/v1/payments/{id}/receipt` (hoặc `GET /portal/payments/{id}/receipt` đối với `RESIDENT`).
2. Backend khóa dòng `Payment`, kiểm tra không ở trạng thái `CANCELLED`, tăng `print_count += 1`, kết xuất PDF tiếng Việt mẫu `DOC-02` (đóng dấu `BẢN SAO` khi `print_count >= 2`), gán header `X-Receipt-Print-Count` và trả tệp PDF.

##### Ngoại lệ
- Biên lai đã hủy $\rightarrow$ `409 PAYMENT_CANCELLED`; cư dân tải biên lai hộ khác $\rightarrow$ `403 FORBIDDEN` kèm `AuditLog (ACCESS_DENIED)`.

#### UC-21

##### Tác nhân
Ban Quản Trị (`BQT`), Kế toán (`ACCOUNTANT`).

##### Luồng xử lý chính
1. Mở tab/màn hình `Theo dõi Công nợ`, chọn bộ lọc `billing_period_id`, `fee_type_id`, `status` hoặc `overdue_only` và gọi `GET /api/v1/reports/debt?format=json...`.
2. Để lưu trữ/báo cáo cuộc họp, bấm `Xuất Excel` hoặc `Xuất PDF` gọi `/reports/debt?format=xlsx|pdf`.

##### Ngoại lệ
- `ADMIN`, `TREASURER`, `RESIDENT` gọi báo cáo công nợ $\rightarrow$ `403 FORBIDDEN`; tham số `format` sai $\rightarrow$ `400 VALIDATION_ERROR`.

#### UC-22

##### Tác nhân
Kế toán (`ACCOUNTANT`).

##### Luồng xử lý chính
1. Tại `Lịch sử Biên lai`, `ACCOUNTANT` chọn hủy ở biên lai `VALID` và nhập lý do bắt buộc `cancel_reason`.
2. Gửi `POST /api/v1/payments/{id}/cancel`.
3. Backend xác thực vai trò `ACCOUNTANT`, khóa dòng `Payment`, chặn `ALREADY_CANCELLED`, khóa `InvoiceItem` & `Household`, kiểm tra `available_credit >= payment.credit_amount` (`409 CREDIT_ALREADY_APPLIED` nếu đã tiêu thụ), hoàn giảm `paid_amount`, cập nhật `Invoice`, chèn bút toán `REVERSAL`, đặt `status = 'CANCELLED'` kèm `cancelled_by`/`cancelled_at` và ghi `AuditLog (CANCEL_RECEIPT)`.

##### Ngoại lệ
- Đã hủy $\rightarrow$ `409 ALREADY_CANCELLED`; Số dư có đã áp vào kỳ sau $\rightarrow$ `409 CREDIT_ALREADY_APPLIED`; thiếu `cancel_reason` $\rightarrow$ `400 VALIDATION_ERROR`; `TREASURER`/`BQT`/`ADMIN` gọi hủy $\rightarrow$ `403 FORBIDDEN`.

### Sơ đồ hoạt động

```mermaid
flowchart TD
    A[Thu ngan / Ke toan gui POST payments + Idempotency-Key] --> B{Quyen kenh & Replay Key hop le}
    B -- ACCOUNTANT chon CASH --> C0[Tra 403 FORBIDDEN]
    B -- Replay dung payload --> C[Tra 200 OK bien lai cu]
    B -- Sai payload --> D[Tra 409 IDEMPOTENCY_KEY_REUSED]
    B -- Nop thua chua xac nhan --> D2[Tra 409 OVERPAYMENT_CONFIRMATION_REQUIRED]
    B -- Hop le --> E[Lock InvoiceItem with_for_update + tinh effective_outstanding]
    E --> F[Sinh receipt_no tu DocumentCounter + PaymentAllocation + OVERPAYMENT]
    F --> G[Cap nhat Invoice status + AuditLog CREATE_PAYMENT + COMMIT 201]
```

### Dữ liệu xử lý
- **`document_counters`**: `counter_code` (`PK`, `'RECEIPT'` sinh mã `BL00000001`), `last_no`.
- **`payments`**: `id`, `receipt_no` (`UK`), `household_id`, `paid_at`, `amount`, `allocated_amount`, `credit_amount`, `method` (`CASH` | `BANK_TRANSFER`), `reference_no`, `collected_by`, `status` (`VALID` | `CANCELLED`), `cancel_reason`, `cancelled_by`, `cancelled_at`, `print_count`, `idempotency_key` (`UK`), `note`, `created_at`.
- **`payment_allocations`**: `id`, `payment_id`, `invoice_item_id`, `amount` (khóa duy nhất `(payment_id, invoice_item_id)`).
- **`household_credit_ledger`**: Lưu biến động Số dư có (`OVERPAYMENT`, `APPLIED`, `REVERSAL`, `ADJUSTMENT`).

### Hợp đồng API
Tuân thủ [openapi.yaml](../../openapi.yaml):
- `GET /api/v1/cashier/search`: **`TREASURER`, `ACCOUNTANT`**.
- `GET /api/v1/households/{id}/credit`: **`BQT`, `ACCOUNTANT`, `TREASURER`**.
- `GET /api/v1/payments`, `GET /api/v1/payments/{id}`, `GET /api/v1/payments/{id}/receipt`: **`TREASURER`, `ACCOUNTANT`**.
- `POST /api/v1/payments`: **`TREASURER`** (`CASH`/`BANK_TRANSFER`), **`ACCOUNTANT`** (chỉ `BANK_TRANSFER`), bắt buộc `Idempotency-Key`.
- `POST /api/v1/payments/{id}/cancel`: **`ACCOUNTANT`** (`TREASURER`/`BQT`/`ADMIN` $\rightarrow$ `403 FORBIDDEN`).
- `GET /api/v1/portal/payments/{id}/receipt`: **`RESIDENT`** (chỉ biên lai hộ mình; hộ khác $\rightarrow$ `403 FORBIDDEN` + log).
- `GET /api/v1/reports/debt`: **`BQT`, `ACCOUNTANT`** (`format=json|xlsx|pdf`, lọc `billing_period_id`, `fee_type_id`, `overdue_only`, `status`).

### Thiết kế giao diện
- **Màn hình Quầy thu ngân & Lịch sử Biên lai (`/cashier`)**: Mở cho **`TREASURER`** và **`ACCOUNTANT`** (`ADMIN` & `BQT` không vào quầy thu):
  - Tab Quầy thu ngân: Tìm hộ gợi ý trong `<= 1` giây, hiển thị khoản nợ (kèm quá hạn) và thông tin thu hộ tách biệt; `ACCOUNTANT` chỉ chọn được `BANK_TRANSFER` kèm ghi chú; hiển thị hộp xác nhận phần tiền dư khi `amount > tổng nợ` (`AC-19.5`).
  - Tab Lịch sử Biên lai: Xem chi tiết, tải/in biên lai PDF (`BẢN SAO` khi `print_count >= 2`) và nút `Hủy biên lai` chỉ hiện với **`ACCOUNTANT`**.
- **Màn hình / Tab Theo dõi Công nợ (`/reports/debt`)**: Mở cho **`BQT`** và **`ACCOUNTANT`**, lọc kỳ thu, khoản thu, trạng thái (`UNPAID`, `PARTIAL`, `OVERDUE`), đánh dấu quá hạn kèm `days_overdue` và nút `Xuất Excel` / `Xuất PDF`.

### Tiêu chuẩn hoàn thành
- Đạt 100% `AC-18.1..18.2`, `AC-19.1..19.8`, `AC-20.1..20.2`, `AC-21.1..21.2`, `AC-22.1..22.3` và `Ma trận R10/R11/R12` qua unit tests và integration tests PostgreSQL 15+ (chống double-charge `Idempotency-Key`, xác nhận thanh toán vượt phải nộp, SoD kênh `BANK_TRANSFER` cho `ACCOUNTANT` và hủy riêng cho `ACCOUNTANT`, chặn `ADMIN`, khóa dòng khi dựng PDF `print_count`).

### Sơ đồ trạng thái nghiệp vụ (`payments`)

```mermaid
stateDiagram-v2
    [*] --> VALID: POST /payments (TREASURER / ACCOUNTANT, Idempotency-Key)
    VALID --> CANCELLED: POST /payments/{id}/cancel (ACCOUNTANT, hoàn phân bổ & kiểm CREDIT_ALREADY_APPLIED)
    CANCELLED --> [*]
```

*(Ghi chú: `payments` không xóa vật lý; tiền thừa ghi bút toán dương `OVERPAYMENT`, khấu trừ kỳ sau ghi âm `APPLIED`, hủy biên lai ghi âm `REVERSAL` trong `household_credit_ledger`.)*

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Cụm nghiệp vụ `US-18`..`US-22` | Chưa có đặc tả chính thức cho Quầy thu ngân, biên lai và công nợ | Khởi tạo đặc tả cho `US-18`, `US-19`, `US-20`, `US-21`, `US-22` | `US-18`, `US-19`, `US-20`, `US-21`, `US-22` |
| Bảng dữ liệu lõi | Chưa có đặc tả cấu trúc bảng giao dịch thu | Chuẩn hóa trên `document_counters`, `payments`, `payment_allocations`, `household_credit_ledger` | Khởi tạo phiên bản |
| Biểu mẫu `DOC-02` | Chưa có đặc tả xuất PDF biên lai | Bổ sung luồng sinh số biên lai và xuất PDF mẫu `DOC-02` | `DOC-02`, `US-20` |
| Giao diện `CashierPage.tsx` | Chỉ có bản phác thảo cục bộ chưa nối API | Xác định màn hình thao tác `CashierPage.tsx` kết nối API | Khởi tạo phiên bản |
| Module Backend | Chưa có ánh xạ module triển khai | Xác định `models/payment.py`, `routers/cashier.py`, `routers/reports.py`, `services/debt_report.py`, `services/receipt_pdf.py` | Khởi tạo phiên bản |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| `services/credit_allocation.py` | Chưa khấu trừ `Invoice.credit_applied` vào công nợ từng dòng | Bổ sung `compute_item_credit_breakdowns` tính chung FIFO cho quầy thu, gạch nợ và báo cáo nợ | `BUG_BE_US_19_CREDIT_FIFO_01` |
| `Idempotency-Key` | Thiếu tái kiểm tra idempotency sau khi khóa dòng | Bắt buộc header `8..100` ký tự và tái kiểm tra sau khóa dòng | `BUG_BE_US_19_CREDIT_FIFO_01` |
| Khóa dòng `with_for_update` | Dùng `with_for_update()` chung với outer join trên PostgreSQL | Đổi sang `with_for_update(of=InvoiceItem)` tránh xung đột outer join | `BUG_BE_US_19_CREDIT_FIFO_01` |
| `CREDIT_ALREADY_APPLIED` | Thiếu kiểm tra số dư có đã tiêu thụ khi hủy biên lai | Chặn hủy nếu credit đã bù trừ sang kỳ sau | `BUG_BE_US_19_CREDIT_FIFO_01` |
| Múi giờ `_VN_TZ` (`+07:00`) | Lệch múi giờ khi lọc ngày trong `list_payments` | Chuẩn hóa `_VN_TZ` (`+07:00`) khi lọc ngày giao dịch | Đồng bộ phiên bản |
| Khóa dòng khi dựng PDF | Chưa giữ khóa dòng xuyên suốt khi dựng PDF biên lai | Giữ khóa qua `render_payment_receipt_pdf` kèm `print_count_override` và `BẢN SAO` | `BUG_BE_US_20_PDF_SNAPSHOT_SPAN_04` |
| `expose_headers` trên `main.py` | Chưa mở header đếm số lần in cho client | Bổ sung `expose_headers` trên `main.py` | `BUG_BE_US_20_PDF_SNAPSHOT_SPAN_04` |
| Cột nhãn `SPAN` ReportLab | Đặt sai vị trí cột nhãn tổng cộng trong bảng PDF | Đặt nhãn tổng cộng tại cột `0` của vùng `SPAN` | `BUG_BE_US_20_PDF_SNAPSHOT_SPAN_04` |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Nhãn `(Bản sao)` | Hiển thị nhãn `(Bản sao)` từ `print_count >= 1` | Đổi điều kiện thành `p.print_count > 1` (từ lần in thứ 2) | `BUG_FE_US_20_PRINT_COPY_BADGE_01` |
| `allocationMode` | Không tự đặt lại `allocationMode` khi thay đổi hộ | Đồng bộ đặt lại trạng thái `allocationMode` | `BUG_FE_US_18_CANCEL_SYNC_KW_02` |
| `selectedHouseholdRef` / `preferredHidRef` | Đồng bộ nợ hộ chưa dùng tham chiếu ổn định | Dùng `selectedHouseholdRef` và bổ sung `preferredHidRef` giữ hộ đang chọn | `BUG_FE_US_18_CANCEL_SYNC_KW_02` |
| Từ khóa tải lại sau hủy | Chưa ưu tiên mã căn/mã hộ khi tải lại công nợ sau hủy | Ưu tiên `apartment_code \|\| household_code` khi làm mới công nợ | `BUG_FE_US_18_CANCEL_SYNC_KW_02` |

### v1.3

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Xuất `XLSX`/`PDF` báo cáo nợ | Chưa chốt tách bạch chế độ xuất tệp và `format=json` | Rà soát và chốt đặc tả cuối Sprint 3 cho báo cáo công nợ | Nghiệm thu cuối Sprint 3 |
| Đối chiếu `openapi.yaml` & test | Chưa xác nhận đồng bộ cuối kỳ | Khớp `openapi.yaml`, `01_schema.sql`, `test_us18_19_22_cashier_payments.py`, `test_us20_21_receipt_debt.py` | `US-18`, `US-22` |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| RBAC `ADMIN` | Cấp quyền `ADMIN` trên biên lai, công nợ và hủy biên lai | Chặn `ADMIN` (`403 FORBIDDEN`) trên toàn cụm | `AC-22.2` |
| Kênh thu `ACCOUNTANT` | Chưa giới hạn `ACCOUNTANT` chỉ nhập `BANK_TRANSFER` | Chỉ cho `ACCOUNTANT` nhập `BANK_TRANSFER`; chọn `CASH` trả `403` | `AC-19.8` |
| Quyền hủy biên lai | Chưa chốt độc quyền hủy biên lai | Giới hạn `POST /payments/{id}/cancel` chỉ cho `ACCOUNTANT` | `AC-22.2` |
| Quyền `BQT` | Chưa mở quyền xem Số dư có và báo cáo công nợ | Bổ sung `BQT` xem `/households/{id}/credit` và `/reports/debt` | Đồng bộ SSOT |
| `confirm_overpayment` | Chưa có bước xác nhận nộp vượt phải nộp | Bổ sung `409 OVERPAYMENT_CONFIRMATION_REQUIRED` trước khi lưu credit | `AC-19.5` |
| `409 PAYMENT_CANCELLED` | Chưa chặn xuất PDF đối với biên lai đã hủy | Trả `409 PAYMENT_CANCELLED` khi tải PDF biên lai đã hủy | `AC-20.2` |
| Truy cập chéo biên lai Portal | Trả `404` khi cư dân truy cập biên lai hộ khác | Trả `403 FORBIDDEN` kèm `AuditLog (ACCESS_DENIED)` | `AC-33.2` |
| Bộ lọc báo cáo nợ | Thiếu lọc `fee_type_id`, `overdue_only`, `status`, `OVERDUE` | Bổ sung lọc `fee_type_id`, `overdue_only`, `status`, `OVERDUE` và `days_overdue` | `AC-21.1`, `AC-21.2` |
| Liên kết nợ kỹ thuật | Chưa tách `TD-01`, `TD-03` sang tài liệu nợ kỹ thuật | Dẫn chiếu `TD-01`, `TD-03` tại `TECHNICAL_DEBT.md` | `TD-01`, `TD-02`, `TD-03` |
| Nội dung code-first & thuật ngữ cũ | Lẫn chi tiết code-first và thuật ngữ cũ | Đã gỡ chi tiết code-first và chuẩn hóa thuật ngữ SSOT | Đồng bộ SSOT |

### v2.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| `stateDiagram-v2` (`payments`) | Chỉ có `flowchart` luồng nghiệp vụ | Bổ sung sơ đồ `VALID → CANCELLED` kèm ghi chú `OVERPAYMENT / APPLIED / REVERSAL` trên sổ dư có | `01_schema.sql`, `US-19`, `US-22` |
