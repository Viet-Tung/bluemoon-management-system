# Thiết kế Backend cụm Thu ngân Biên lai Công nợ

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [CASHIER_RECEIPTS_DEBTS.md](../../../specs/sprint_3/CASHIER_RECEIPTS_DEBTS.md) (`v2.0`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)
- Lược đồ cơ sở dữ liệu chuẩn: [01_schema.sql](../../../../database/01_schema.sql)

### Kiến trúc gói
Cụm Thu ngân, Biên lai Điện tử và Công nợ phân tách rõ tầng mô hình (`models/payment.py`), schema (`payment.py`, `report.py`), router nghiệp vụ (`routers/cashier.py`, `routers/reports.py`, kèm `/portal/payments/{id}/receipt` trong `routers/portal.py`) và 3 service độc lập (`credit_allocation.py`, `receipt_pdf.py`, `debt_report.py`):

```text
backend/app/
├── main.py                           # expose_headers Content-Disposition, X-Receipt-Print-Count
├── models/
│   └── payment.py                    # DocumentCounter, generate_next_document_no, Payment, PaymentAllocation
├── schemas/
│   ├── payment.py                    # CashierHousehold, DebtItem, PaymentCreate/Cancel/Page, HouseholdCredit
│   └── report.py                     # ReportFormat (json/xlsx/pdf), DebtRow, DebtReport
├── services/
│   ├── credit_allocation.py          # ItemCreditBreakdown, compute_item_credit_breakdowns (FIFO credit_applied)
│   ├── receipt_pdf.py                # render_payment_receipt_pdf (DOC-02, BẢN SAO khi print_count >= 2)
│   └── debt_report.py                # build_debt_report, export_debt_report_xlsx, export_debt_report_pdf
└── routers/
    ├── cashier.py                    # /cashier/search, /households/{id}/credit, /payments*, /payments/{id}/receipt
    ├── reports.py                    # GET /api/v1/reports/debt?format=json|xlsx|pdf
    └── portal.py                     # GET /api/v1/portal/payments/{id}/receipt (IDOR -> 403 + ACCESS_DENIED; cancelled -> 409)
```

### Sơ đồ lớp thiết kế

```mermaid
classDiagram
    class DocumentCounter {
        +str counter_code
        +int last_no
        +generate_next_document_no(db, counter_code, prefix, width) str
    }
    class Payment {
        +int id
        +str receipt_no
        +int household_id
        +Decimal amount
        +Decimal allocated_amount
        +Decimal credit_amount
        +str method
        +str status
        +int print_count
        +str idempotency_key
    }
    class CreditAllocationService {
        +compute_item_credit_breakdowns(db, household_ids) Dict
    }
    class CashierRouter {
        +cashier_search(q, db) List~CashierHousehold~
        +get_household_credit(id, db) HouseholdCredit
        +list_payments(...) PaymentPage
        +create_payment(payload, request, response, idempotency_key, db, current_user) Payment
        +get_payment(id, db) Payment
        +cancel_payment(id, payload, request, db, current_user) Payment
        +get_payment_receipt(id, db) Response
    }
    class ReceiptPdfService {
        +amount_to_vietnamese_words(amount) str
        +render_payment_receipt_pdf(payment, print_count_override) bytes
    }
    class DebtReportService {
        +build_debt_report(db, billing_period_id, fee_type_id, overdue_only, status) DebtReport
        +export_debt_report_xlsx(report, period_name) bytes
        +export_debt_report_pdf(report, period_name) bytes
    }
    CashierRouter --> CreditAllocationService : "computes net outstanding"
    CashierRouter --> DocumentCounter : "allocates BL00000001"
    CashierRouter --> ReceiptPdfService : "renders DOC-02 PDF"
    CashierRouter --> Payment : "writes ACID & locks row"
    DebtReportService --> CreditAllocationService : "uses same debt source"
```

#### DocumentCounter

##### Thuộc tính
- `counter_code` (`PK`, `'RECEIPT'` cho `BL...`, `'UTILITY_RECEIPT'` cho `TH...`, `'DONATION'` cho `QT...`), `last_no` (`BIGINT` trên `01_schema.sql`).

##### Phương thức
- `generate_next_document_no(db, counter_code, prefix, width=8)`: khóa dòng bằng `.with_for_update()` trong transaction hiện tại, tăng `last_no += 1`, sinh chuỗi `{prefix}{last_no:08d}`; rollback sẽ hoàn lại số không gây hổng số biên lai.

#### Payment

##### Thuộc tính
- `id`, `receipt_no` (`UK`), `household_id`, `paid_at`, `amount`, `allocated_amount`, `credit_amount`, `method` (`CASH` | `BANK_TRANSFER`), `reference_no`, `collected_by`, `status` (`VALID` | `CANCELLED`), `cancel_reason`, `cancelled_by`, `cancelled_at`, `print_count`, `idempotency_key` (`UK`).

##### Phương thức
- Ánh xạ các thuộc tính `household_code`, `apartment_code`, `head_name`, `collector_name` cùng danh sách `allocations: List[PaymentAllocation]`; `PaymentCreate` chứa cờ `confirm_overpayment: bool = False`.

#### CreditAllocationService

##### Thuộc tính
- Trả ánh xạ `Dict[int, ItemCreditBreakdown]` chứa `net_amount`, `cash_paid_amount`, `credit_covered_amount`, `effective_paid_amount`, `effective_outstanding`.

##### Phương thức
- `compute_item_credit_breakdowns(db, household_ids)`: tái hiện phân bổ Số dư có `Invoice.credit_applied` theo thứ tự FIFO thời gian (`period_month ASC, Invoice.id ASC, InvoiceItem.id ASC`) qua từng kỳ hóa đơn của hộ.

#### CashierRouter

##### Thuộc tính
- Kiểm soát phân quyền từng nhóm endpoint (`ADMIN` bị chặn `403` trên toàn cụm):
  - `/cashier/search`, `POST /payments`, `/payments/{id}/receipt`: `require_roles("TREASURER", "ACCOUNTANT")`.
  - `/households/{id}/credit`: `require_roles("BQT", "ACCOUNTANT", "TREASURER")`.
  - `GET /payments`, `GET /payments/{id}`: `require_roles("ACCOUNTANT", "TREASURER")`.
  - `POST /payments/{id}/cancel`: `require_roles("ACCOUNTANT")`.

##### Phương thức
- `cashier_search(q, db)`: tìm tối đa `20` hộ khớp mã hộ/căn hộ/chủ hộ (sắp xếp ưu tiên `ACTIVE` trước), trừ `credit_applied` bằng `compute_item_credit_breakdowns`, tính `due_date`, `days_overdue`, `status` (`UNPAID`, `PARTIAL`, `OVERDUE`) và đính kèm `total_utility_debt`/`unpaid_utility_bills` tách biệt.
- `create_payment(...)`: kiểm tra kênh thu (`ACCOUNTANT` chỉ nhập `BANK_TRANSFER` kèm `note`, gửi `CASH` $\rightarrow$ `403 FORBIDDEN`), bắt buộc `Idempotency-Key` + kiểm tra kép sau `.with_for_update(of=InvoiceItem)`, kiểm tra thanh toán vượt phải nộp (`amount > tổng nợ && not confirm_overpayment` $\rightarrow$ `409 OVERPAYMENT_CONFIRMATION_REQUIRED`), sinh `BL...`, gạch nợ `MANUAL` hoặc `AUTO` FIFO, cập nhật `Invoice`, ghi `OVERPAYMENT` và `AuditLog (CREATE_PAYMENT)`.
- `cancel_payment(...)`: khóa `Payment`, `InvoiceItem`, `Household`; kiểm tra `ALREADY_CANCELLED` và `available_credit >= credit_amount` (`CREDIT_ALREADY_APPLIED`), hoàn trừ `InvoiceItem`/`Invoice`, ghi `REVERSAL` và `AuditLog (CANCEL_RECEIPT)`.
- `get_payment_receipt(...)` & `get_portal_payment_receipt(...)` (`portal.py`): khóa dòng `Payment` qua `.with_for_update(of=Payment)`, từ chối `409 PAYMENT_CANCELLED` nếu biên lai đã hủy (riêng Portal kiểm tra hộ sở hữu, khác hộ trả `403 FORBIDDEN` + `AuditLog (ACCESS_DENIED)`), tăng `next_print_count = print_count + 1`, dựng PDF rồi `commit()`.

#### ReceiptPdfService

##### Thuộc tính
- Hằng font tiếng Việt bảo đảm dấu chuẩn Unicode khổ `A4`.

##### Phương thức
- `amount_to_vietnamese_words(amount)`: đọc số tiền bằng chữ tiếng Việt chuẩn tài chính.
- `render_payment_receipt_pdf(payment, print_count_override)`: dựng PDF khổ `A4` mẫu `DOC-02` bằng `reportlab`, đặt nhãn tổng cộng tại cột `0` trong ô `SPAN`, vẽ watermark `BẢN SAO` xoay góc khi `print_count >= 2`.

#### DebtReportService

##### Thuộc tính
- `ReportsRouter` bảo vệ `GET /api/v1/reports/debt` với `require_roles("BQT", "ACCOUNTANT")` (`ADMIN` và `TREASURER` bị chặn `403`).

##### Phương thức
- `build_debt_report(db, billing_period_id, fee_type_id, overdue_only, status)`: dùng `compute_item_credit_breakdowns` tổng hợp hộ còn `effective_outstanding > 0`, hỗ trợ lọc theo kỳ thu, khoản thu, trạng thái (`UNPAID`, `PARTIAL`, `OVERDUE`) và `overdue_only`, tính `due_date`, `days_overdue`, `is_overdue`, xếp giảm dần theo `total_debt`.
- `export_debt_report_xlsx(...)` & `export_debt_report_pdf(...)`: xuất tệp `.xlsx` (`openpyxl`) và `.pdf` (`reportlab`) đặt nhãn `TỔNG CỘNG` tại cột `0` vùng `SPAN`.

### Sơ đồ trình tự

```mermaid
sequenceDiagram
    participant C as Accountant / Treasurer
    participant R as CashierRouter
    participant P as ReceiptPdfService
    participant DB as PostgreSQL

    C->>R: GET /api/v1/payments/{id}/receipt
    R->>DB: SELECT Payment FOR UPDATE
    alt Bien lai da CANCELLED
        R-->>C: 409 PAYMENT_CANCELLED
    else VALID
        R->>R: next_print_count = print_count + 1
        R->>DB: UPDATE print_count + FLUSH (giu khoa den khi xong PDF)
        R->>P: render_payment_receipt_pdf(payment, next_print_count)
        P-->>R: PDF bytes (co BAN SAO neu count >= 2)
        R->>DB: COMMIT
        R-->>C: 200 application/pdf + X-Receipt-Print-Count
    end
```

### Thiết kế cơ sở dữ liệu

#### Sơ đồ thực thể

```mermaid
erDiagram
    document_counters {
        varchar counter_code PK
        bigint last_no
    }
    households ||--o{ payments : "nop tien"
    payments ||--o{ payment_allocations : "phan bo"
    invoice_items ||--o{ payment_allocations : "gach no"
    households ||--o{ household_credit_ledger : "bien dong credit"
    payments {
        bigint id PK
        varchar receipt_no UK
        bigint household_id FK
        numeric amount
        numeric allocated_amount
        numeric credit_amount
        varchar method
        varchar status
        integer print_count
        varchar idempotency_key UK
    }
    payment_allocations {
        bigint id PK
        bigint payment_id FK
        bigint invoice_item_id FK
        numeric amount
    }
```

#### Danh sách bảng
- **`document_counters`**: Quản lý tuần tự mã chứng từ (`'RECEIPT'` cho `BL...`, `'DONATION'` cho `QT...`) an toàn dưới tranh chấp đồng thời PostgreSQL.
- **`payments`** & **`payment_allocations`**: Lưu chứng từ thu và bảng chi tiết phân bổ trên từng `invoice_item_id`; bảo toàn vĩnh viễn khi hủy (`status = 'CANCELLED'`).
- **`household_credit_ledger`**: Gắn khóa `payment_id` cho bút toán `OVERPAYMENT` / `REVERSAL`.

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Thay đổi #1 | Chưa có thiết kế Backend cho hệ thống quầy thu ngân, sinh số biên lai PDF và báo cáo công nợ. | Thiết lập thiết kế Backend ban đầu cho cụm Thu ngân, Biên lai Điện tử và Công nợ với `models/payment.py`, `routers/cashier.py`, `routers/reports.py`, `services/debt_report.py` và `services/receipt_pdf.py`. | Khởi tạo phiên bản |
| Xuất báo cáo | — | Định nghĩa cấu trúc dữ liệu trên `document_counters`, `payments`, `payment_allocations` và `household_credit_ledger`, cùng các luồng nghiệp vụ thu tiền, kết xuất PDF biểu mẫu `DOC-02` và báo cáo nợ đa định dạng. | `DOC-02` |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Idempotency | Qua rà soát thiết kế giao dịch và kiểm thử tích hợp Backend, phát hiện 4 nhóm khiếm khuyết (`BUG_BE_US_19_CREDIT_FIFO_01`..`BUG_BE_US_20_PDF_SNAPSHOT_SPAN_04`): bỏ sót `Invoice.credit_applied` trong công nợ từng dòng, dùng `with_for_update()` trên truy vấn có outer join, thiếu chốt bảo vệ âm sổ dư có khi hủy biên lai và tái kiểm tra idempotency sau khóa dòng, chưa chuẩn hóa múi giờ lọc ngày, kết thúc giao dịch `print_count` trước khi dựng PDF và đặt sai cột nhãn `SPAN` trong ReportLab. | Bổ sung `services/credit_allocation.py` (`compute_item_credit_breakdowns`) làm nguồn tính toán chung công nợ sau khấu trừ `credit_applied` cho quầy thu, thanh toán và báo cáo nợ. | `BUG_BE_US_19_CREDIT_FIFO_01`, `BUG_BE_US_20_PDF_SNAPSHOT_SPAN_04` |
| Idempotency | — | Chuẩn hóa cơ chế `Idempotency-Key` (`8..100` ký tự) với kiểm tra kép trước và sau khi khóa dòng `.with_for_update(of=InvoiceItem)`, tách luồng gạch nợ `AUTO`/`MANUAL` và tránh lỗi khóa outer join trên PostgreSQL. | Đồng bộ theo phiên bản |
| Thay đổi #3 | — | Bổ sung kiểm tra `CREDIT_ALREADY_APPLIED` khi hủy biên lai và áp dụng `_VN_TZ` (`+07:00`) trong `list_payments` để lọc ngày chính xác. | Đồng bộ theo phiên bản |
| Thay đổi #4 | — | Giữ khóa dòng `FOR UPDATE` xuyên suốt lúc dựng PDF (`render_payment_receipt_pdf(..., print_count_override=...)`), mở `expose_headers` trên `main.py` và đặt nhãn tổng cộng tại cột `0` của vùng `SPAN` trên biểu mẫu ReportLab. | Đồng bộ theo phiên bản |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Thay đổi #1 | Qua rà soát mã nguồn và tài liệu mô hình, phát hiện docstring hàm `generate_next_document_no` ghi sai tiền tố ví dụ `'QD00000001'` thay cho `'QT00000001'`. | Hiệu chỉnh docstring hàm `generate_next_document_no` trong `models/payment.py` sang tiền tố ví dụ `'QT00000001'` để thống nhất với cấu hình bộ sinh mã `DONATION` của `DocumentCounter`. | Đồng bộ theo phiên bản |

### v1.3

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Thay đổi #1 | Thiết kế Backend cần được rà soát về giao dịch ACID, khóa dòng PostgreSQL và hợp đồng API trước khi nghiệm thu cuối Sprint 3. | chốt phiên bản tài liệu Thiết kế Backend cụm Thu ngân Biên lai Công nợ cho giai đoạn nghiệm thu cuối Sprint 3. | Đồng bộ theo phiên bản |
| Hợp đồng OpenAPI | — | Xác nhận đồng bộ nhất quán giữa thiết kế lớp/trình tự/CSDL với đặc tả `CASHIER_RECEIPTS_DEBTS.md`, hợp đồng API `docs/openapi.yaml`, lược đồ `database/01_schema.sql` và bộ kiểm thử tích hợp (`test_us18_19_22_cashier_payments.py`, `test_us20_21_receipt_debt.py`). | Đồng bộ theo phiên bản |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phân quyền (RBAC) | Phân quyền cụm chưa chặn `ADMIN`, chưa giới hạn kênh `BANK_TRANSFER` cho `ACCOUNTANT`, chưa tách quyền `BQT` trên `/reports/debt` và `/households/{id}/credit`, thiếu kiểm tra `confirm_overpayment`, `PAYMENT_CANCELLED`, bộ lọc `fee_type_id`/`overdue_only`/`status` trên `DebtReportService`, trả `404` cho IDOR Portal và dẫn dead link `API_CONTRACT.md`. | Bổ sung phân quyền SoD chuẩn từng router (`ADMIN` $\rightarrow$ `403`, `ACCOUNTANT` chỉ `BANK_TRANSFER` và giữ quyền `cancel_payment`, `BQT` xem Số dư có & `/reports/debt`), xử lý `409 OVERPAYMENT_CONFIRMATION_REQUIRED`, `409 PAYMENT_CANCELLED`, `403 FORBIDDEN` + `AuditLog` cho IDOR Portal (`AC-33.2`). | `AC-33.2` |
| Tham chiếu tài liệu | — | Cập nhật `DebtReportService` hỗ trợ lọc `fee_type_id`, `overdue_only`, `status` và tính `due_date`, `days_overdue`, `is_overdue`, gắn thông tin thu hộ tách biệt trong `cashier_search`, gỡ dead link `API_CONTRACT.md`. | Đồng bộ theo phiên bản |
