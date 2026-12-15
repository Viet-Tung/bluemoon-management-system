# Thiết kế Backend cụm Thu ngân Biên lai Công nợ

## Phiên bản hiện tại
v1.3

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [CASHIER_RECEIPTS_DEBTS.md](../../../specs/sprint_3/CASHIER_RECEIPTS_DEBTS.md) (`v1.3`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml) và [API_CONTRACT.md](../../../API_CONTRACT.md)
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
    └── portal.py                     # GET /api/v1/portal/payments/{id}/receipt (chống IDOR trả 404)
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
        +cashier_search(q, db) List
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
        +build_debt_report(db, billing_period_id) Tuple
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
- `counter_code` (`PK`, ví dụ `'RECEIPT'`), `last_no` (`BIGINT` trên `01_schema.sql`, `BigInteger().with_variant(Integer, "sqlite")` trên ORM).

##### Phương thức
- `generate_next_document_no(db, counter_code, prefix, width=8)`: khóa dòng bằng `.with_for_update()` trong transaction hiện tại, tăng `last_no += 1`, sinh chuỗi `{prefix}{last_no:08d}`; rollback sẽ hoàn lại số không gây hổng số biên lai.

#### Payment

##### Thuộc tính
- `id`, `receipt_no` (`UK`), `household_id`, `paid_at`, `amount`, `allocated_amount`, `credit_amount`, `method` (`CASH` | `BANK_TRANSFER`), `reference_no`, `collected_by`, `status` (`VALID` | `CANCELLED`), `cancel_reason`, `cancelled_by`, `cancelled_at`, `print_count`, `idempotency_key` (`UK`).

##### Phương thức
- Ánh xạ các thuộc tính tiện ích `household_code`, `apartment_code`, `head_name`, `collector_name` cùng danh sách con `allocations: List[PaymentAllocation]`.

#### CreditAllocationService

##### Thuộc tính
- Trả ánh xạ `Dict[int, ItemCreditBreakdown]` chứa `net_amount`, `cash_paid_amount`, `credit_covered_amount`, `effective_paid_amount`, `effective_outstanding`.

##### Phương thức
- `compute_item_credit_breakdowns(db, household_ids)`: tái hiện phân bổ số dư có `Invoice.credit_applied` theo thứ tự FIFO thời gian (`period_month ASC, Invoice.id ASC, InvoiceItem.id ASC`) qua từng kỳ hóa đơn của hộ.

#### CashierRouter

##### Thuộc tính
- `_CASHIER_SEARCH_LIMIT = 20`, `_VN_TZ = timezone(timedelta(hours=7))`, `_IDEMPOTENCY_MIN_LEN = 8`, `_IDEMPOTENCY_MAX_LEN = 100`.

##### Phương thức
- `cashier_search(q, db)`: tìm tối đa `20` hộ khớp mã hộ/căn hộ/chủ hộ (sắp xếp ưu tiên hộ `ACTIVE` trước), trừ sẵn `credit_applied` bằng `compute_item_credit_breakdowns`.
- `create_payment(...)`: bắt buộc `Idempotency-Key`, kiểm tra replay trước và sau khi khóa dòng `.with_for_update(of=InvoiceItem)`, sinh `BL...`, gạch nợ `MANUAL` hoặc `AUTO` FIFO, cập nhật `Invoice` (`_recompute_invoice_status`), ghi `OVERPAYMENT` và `AuditLog (CREATE_PAYMENT)`.
- `cancel_payment(...)`: khóa `Payment`, `InvoiceItem`, `Household`; kiểm tra `PERIOD_CLOSED` và `available_credit >= credit_amount` (`CREDIT_ALREADY_APPLIED`), hoàn trừ `InvoiceItem`/`Invoice`, ghi `REVERSAL` và `AuditLog (CANCEL_RECEIPT)`.
- `get_payment_receipt(...)`: khóa dòng `Payment` qua `.with_for_update()`, tăng `next_print_count = print_count + 1`, gọi `build_receipt_pdf_response(..., print_count_override=next_print_count)` rồi mới `commit()`.

#### ReceiptPdfService

##### Thuộc tính
- Hằng font tiếng Việt `_FONT_CANDIDATES` được bảo vệ bởi `_FONT_LOCK`.

##### Phương thức
- `amount_to_vietnamese_words(amount)`: đọc số tiền bằng chữ tiếng Việt chuẩn tài chính.
- `render_payment_receipt_pdf(payment, print_count_override)`: dựng PDF khổ `A4` mẫu `DOC-02` bằng `reportlab`, đặt nhãn tổng cộng tại cột `0` trong ô `SPAN`, vẽ watermark `BẢN SAO` xoay góc khi `print_count >= 2` (và trạng thái hủy nếu `CANCELLED`).

#### DebtReportService

##### Thuộc tính
- `_VN_TZ`, `_ACTIVE_RESIDENT_STATUSES`.

##### Phương thức
- `build_debt_report(db, billing_period_id)`: dùng `compute_item_credit_breakdowns` tổng hợp hộ còn `effective_outstanding > 0`, xếp giảm dần theo `total_debt`.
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
    R->>R: next_print_count = print_count + 1
    R->>DB: UPDATE print_count + FLUSH (giu khoa den khi xong PDF)
    R->>P: render_payment_receipt_pdf(payment, next_print_count)
    P-->>R: PDF bytes (co BAN SAO neu count >= 2)
    R->>DB: COMMIT
    R-->>C: 200 application/pdf + X-Receipt-Print-Count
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

### v1.0

#### Nội dung cũ
Chưa có hệ thống quầy thu ngân, sinh biên lai PDF và báo cáo công nợ.

#### Nội dung mới
Commits `d87f8ca` và `34bddd7` (`12/12/2026`) xây dựng hoàn chỉnh `models/payment.py`, `routers/cashier.py`, `routers/reports.py`, `services/debt_report.py` và `services/receipt_pdf.py`. Phiên bản đầu này chưa tính phần `Invoice.credit_applied` vào công nợ từng dòng, dùng `with_for_update()` trên truy vấn có outer join, thiếu kiểm tra `CREDIT_ALREADY_APPLIED` khi hủy và commit `print_count` trước khi dựng PDF.

### v1.1

#### Nội dung cũ
Xảy ra 4 nhóm lỗi tích hợp Backend: bỏ sót `credit_applied`, lỗ hổng khóa dòng và idempotency, thiếu bảo vệ âm sổ dư khi hủy và lỗi snapshot/SPAN khi xuất PDF (`BUG_BE_US_19_CREDIT_FIFO_01`..`BUG_BE_US_20_PDF_SNAPSHOT_SPAN_04`).

#### Nội dung mới
Commits `b99d0e5`, `eaf7ddd` và `28c1d4a` (`12/12/2026`) tạo `credit_allocation.py`, ép `Idempotency-Key` `8..100` ký tự và tách `AUTO`/`MANUAL`, đổi sang `with_for_update(of=...)`, bổ sung `CREDIT_ALREADY_APPLIED`, dùng `_VN_TZ` trong `list_payments`, giữ khóa `FOR UPDATE` khi sinh PDF và sửa nhãn cột `0` cho ReportLab `SPAN` cùng `expose_headers`.

### v1.2

#### Nội dung cũ
Docstring `generate_next_document_no` ghi sai tiền tố ví dụ `'QD00000001'` thay cho `'QT00000001'`.

#### Nội dung mới
Commit `05e1ba3` (`12/12/2026`) chỉnh lại docstring `'QT00000001'` trong `models/payment.py`.

### v1.3

#### Nội dung cũ
Cần chốt đồng bộ thiết kế Backend khớp phiên bản ổn định cuối Sprint 3.

#### Nội dung mới
Xác nhận và hoàn tất đồng bộ Thiết kế Backend cụm Thu ngân Biên lai Công nợ tại `HEAD`.
