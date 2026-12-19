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

## Truy vết Tiêu chí nghiệm thu (AC Traceability)

| US / AC | Thành phần thiết kế | Ghi chú |
| :--- | :--- | :--- |
| `US-18` / `AC-18.1` | `CashierRouter.cashier_search` (`GET /api/v1/cashier/search`) | Trả tối đa `20` hộ khớp mã/chủ hộ, ưu tiên `ACTIVE` |
| `US-18` / `AC-18.2` | `CashierRouter.cashier_search`, `CreditAllocationService.compute_item_credit_breakdowns` | Kèm `total_debt`, `credit_balance`, `unpaid_items`, `unpaid_utility_bills` |
| `US-19` / `AC-19.1` | `CashierRouter.create_payment` (`POST /api/v1/payments`), `Payment` | Chuyển `PAID`, lưu `paid_at`, `method`, `collected_by` |
| `US-19` / `AC-19.2` | `CashierRouter.create_payment`, `PaymentAllocation` | Chế độ `MANUAL` kiểm tra nợ từng khoản và tổng phân bổ |
| `US-19` / `AC-19.3` | `PaymentCreate`, `CashierRouter.create_payment` | Chặn `amount <= 0` với `400 VALIDATION_ERROR` |
| `US-19` / `AC-19.4` | `CashierRouter.cashier_search`, `CashierRouter.create_payment` | Một lệnh tìm hộ và một giao dịch thu tiền ACID |
| `US-19` / `AC-19.5` | `PaymentCreate.confirm_overpayment`, `CashierRouter.create_payment`, `household_credit_ledger` | Chặn `409 OVERPAYMENT_CONFIRMATION_REQUIRED` khi chưa xác nhận; ghi `OVERPAYMENT` |
| `US-19` / `AC-19.6` | `CashierRouter.create_payment`, `CreditAllocationService.compute_item_credit_breakdowns` | Phân bổ `AUTO` FIFO theo kỳ cũ trước |
| `US-19` / `AC-19.7` | `CashierRouter.create_payment` | `ACCOUNTANT` ghi `BANK_TRANSFER` kèm `note` bắt buộc |
| `US-19` / `AC-19.8` | `CashierRouter.create_payment` | `ACCOUNTANT` gửi `CASH` trả `403 FORBIDDEN` |
| `US-20` / `AC-20.1` | `DocumentCounter.generate_next_document_no`, `ReceiptPdfService.render_payment_receipt_pdf` | Sinh mã `BL00000001`, xuất PDF `DOC-02` kèm tiền bằng chữ |
| `US-20` / `AC-20.2` | `CashierRouter.get_payment_receipt`, `get_portal_payment_receipt`, `ReceiptPdfService` | Khóa dòng tăng `print_count`, đóng dấu `BẢN SAO` từ lần 2, chặn `409 PAYMENT_CANCELLED` |
| `US-21` / `AC-21.1` | `DebtReportService.build_debt_report`, `export_debt_report_xlsx`, `export_debt_report_pdf` | Lọc kỳ/khoản/trạng thái, xuất JSON/XLSX/PDF |
| `US-21` / `AC-21.2` | `DebtReportService.build_debt_report` | Tính `due_date`, `days_overdue`, `is_overdue`, trạng thái `OVERDUE` |
| `US-22` / `AC-22.1` | `CashierRouter.cancel_payment` (`POST /api/v1/payments/{id}/cancel`) | Giữ chứng từ, chặn `CREDIT_ALREADY_APPLIED`, ghi `REVERSAL` và `AuditLog (CANCEL_RECEIPT)` |
| `US-22` / `AC-22.2` | `CashierRouter` (`require_roles("ACCOUNTANT")`) | Chặn `TREASURER`, `BQT`, `ADMIN` bằng `403 FORBIDDEN` |
| `US-22` / `AC-22.3` | `PaymentCancel`, `CashierRouter.cancel_payment` | Bắt buộc `cancel_reason`, trống trả `400 VALIDATION_ERROR` |

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Kiến trúc Backend thu ngân | Chưa có thiết kế BE thu ngân và công nợ | Gồm `models/payment.py`, `routers/cashier.py`, `routers/reports.py`, `debt_report.py`, `receipt_pdf.py` | Khởi tạo phiên bản |
| Dữ liệu & biểu mẫu `DOC-02` | Chưa định nghĩa bảng giao dịch và luồng xuất PDF/báo cáo | Định nghĩa `document_counters`, `payments`, `payment_allocations`, `household_credit_ledger` và PDF `DOC-02` | `DOC-02` |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| `services/credit_allocation.py` | Bỏ sót `Invoice.credit_applied` trong công nợ từng dòng | Bổ sung `compute_item_credit_breakdowns` dùng chung cho quầy thu, thanh toán và báo cáo nợ | `BUG_BE_US_19_CREDIT_FIFO_01` |
| `Idempotency-Key` | Thiếu tái kiểm tra idempotency sau khi khóa dòng | Kiểm tra kép trước/sau `.with_for_update(of=InvoiceItem)` với khóa `8..100` ký tự | `BUG_BE_US_19_CREDIT_FIFO_01` |
| Khóa dòng `with_for_update` | Dùng `with_for_update()` trên truy vấn có outer join | Tách khóa `.with_for_update(of=InvoiceItem)` tránh lỗi outer join PostgreSQL | `BUG_BE_US_19_CREDIT_FIFO_01` |
| `CREDIT_ALREADY_APPLIED` | Thiếu chốt bảo vệ âm sổ dư có khi hủy biên lai | Bổ sung kiểm tra `CREDIT_ALREADY_APPLIED` trước khi hoàn tác credit | `BUG_BE_US_19_CREDIT_FIFO_01` |
| Múi giờ `_VN_TZ` (`+07:00`) | Chưa chuẩn hóa múi giờ lọc ngày trong `list_payments` | Áp dụng `_VN_TZ` (`+07:00`) cho bộ lọc ngày giao dịch | Đồng bộ phiên bản |
| Khóa dòng khi dựng PDF | Kết thúc giao dịch `print_count` trước khi dựng PDF | Giữ `FOR UPDATE` qua `render_payment_receipt_pdf(..., print_count_override=...)` | `BUG_BE_US_20_PDF_SNAPSHOT_SPAN_04` |
| `expose_headers` & `SPAN` | Chưa mở header đếm in; đặt sai cột nhãn `SPAN` ReportLab | Mở `expose_headers` trên `main.py` và đặt nhãn tổng cộng tại cột `0` vùng `SPAN` | `BUG_BE_US_20_PDF_SNAPSHOT_SPAN_04` |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Docstring `generate_next_document_no` | Ghi sai tiền tố ví dụ `'QD00000001'` | Sửa thành `'QT00000001'` khớp cấu hình bộ đếm `DONATION` | Đồng bộ phiên bản |

### v1.3

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Rà soát giao dịch ACID & khóa dòng | Chưa chốt tài liệu cho giai đoạn nghiệm thu cuối kỳ | Chốt thiết kế Backend cho nghiệm thu cuối Sprint 3 | Nghiệm thu cuối Sprint 3 |
| Đối chiếu `openapi.yaml` & kiểm thử | Chưa xác nhận đồng bộ cuối kỳ với hợp đồng và bộ test | Xác nhận khớp `CASHIER_RECEIPTS_DEBTS.md`, `docs/openapi.yaml`, `database/01_schema.sql`, bộ test tích hợp | Đồng bộ phiên bản |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| RBAC `ADMIN` | Chưa chặn `ADMIN` trên các router cụm thu ngân | Chặn `ADMIN` (`403 FORBIDDEN`) trên toàn cụm | Đồng bộ SSOT |
| Kênh thu & hủy `ACCOUNTANT` | Chưa giới hạn `ACCOUNTANT` chỉ nhập `BANK_TRANSFER` | Ràng buộc `ACCOUNTANT` chỉ thu `BANK_TRANSFER` và giữ quyền `cancel_payment` | Đồng bộ SSOT |
| Quyền `BQT` | Chưa tách quyền `BQT` trên `/reports/debt`, `/households/{id}/credit` | Bổ sung `require_roles("BQT", ...)` trên 2 endpoint tra cứu | Đồng bộ SSOT |
| `confirm_overpayment` | Thiếu xử lý xác nhận nộp thừa | Bổ sung `409 OVERPAYMENT_CONFIRMATION_REQUIRED` | Đồng bộ SSOT |
| `PAYMENT_CANCELLED` | Chưa chặn xuất PDF biên lai đã hủy | Trả `409 PAYMENT_CANCELLED` khi biên lai ở trạng thái `CANCELLED` | Đồng bộ SSOT |
| IDOR Portal | Trả `404` khi cư dân tải biên lai hộ khác | Trả `403 FORBIDDEN` kèm `AuditLog (ACCESS_DENIED)` | `AC-33.2` |
| `DebtReportService` | Thiếu lọc `fee_type_id`, `overdue_only`, `status` | Bổ sung 3 bộ lọc và tính `due_date`, `days_overdue`, `is_overdue` | Đồng bộ SSOT |
| `cashier_search` | Chưa đính kèm thông tin thu hộ tách biệt | Đính kèm `total_utility_debt`, `unpaid_utility_bills` tách biệt | Đồng bộ SSOT |
| Liên kết `API_CONTRACT.md` | Còn dead link `API_CONTRACT.md` | Đã gỡ dead link `API_CONTRACT.md` | Đồng bộ SSOT |
