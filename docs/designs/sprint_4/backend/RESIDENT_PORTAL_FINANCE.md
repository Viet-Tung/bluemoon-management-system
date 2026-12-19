# Thiết kế Backend cụm Cổng Cư dân Tài chính

## Phiên bản hiện tại
`v2.1`

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [RESIDENT_PORTAL_FINANCE.md](../../../specs/sprint_4/RESIDENT_PORTAL_FINANCE.md) (`v2.0`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)
- Lược đồ cơ sở dữ liệu chuẩn: [01_schema.sql](../../../../database/01_schema.sql)

### Kiến trúc gói
Cụm Cổng Cư dân Tài chính mở rộng `routers/portal.py` và `schemas/portal.py` (tái sử dụng dịch vụ tính công nợ `services/credit_allocation.py` và toàn bộ các hàm kết xuất PDF trong `services/receipt_pdf.py`: `render_invoice_notice_pdf`, `render_payment_receipt_pdf`, `render_donation_receipt_pdf`, `render_utility_payment_receipt_pdf`):

```text
backend/app/
├── schemas/
│   └── portal.py                     # PortalInvoicePage (gồm total_debt, credit_balance), InvoiceDetail, PaymentPage, UtilityReadingPage, UtilityBillPage, UtilityPaymentPage
├── services/
│   ├── credit_allocation.py          # Tính total_debt & credit_balance đồng bộ theo hộ
│   └── receipt_pdf.py                # Kết xuất PDF giấy báo phí, biên lai DOC-02, phiếu đóng góp QT... và biên lai thu hộ TH...
└── routers/
    └── portal.py                     # Toàn bộ GET /portal/invoices*, /portal/payments*, /portal/donations*, /portal/utility-* (require_roles("RESIDENT"))
```

### Sơ đồ lớp thiết kế

```mermaid
classDiagram
    class PortalFinanceRouter {
        -_require_resident_household(db, current_user) Household
        -_assert_household_ownership(resource_household_id, current_household_id, db, current_user) None
        +get_portal_invoices(page, page_size, db, current_user) PortalInvoicePage
        +get_portal_invoice_detail(id, db, current_user) InvoiceDetail
        +get_portal_invoice_notice(id, db, current_user) PDF
        +get_portal_payments(page, page_size, db, current_user) PaymentPage
        +get_portal_payment_receipt(id, db, current_user) PDF
        +get_portal_utility_readings(page, page_size, billing_month, db, current_user) UtilityReadingPage
        +get_portal_utility_bills(page, page_size, billing_month, status, db, current_user) UtilityBillPage
        +get_portal_utility_payments(page, page_size, billing_month, db, current_user) UtilityPaymentPage
        +get_portal_utility_payment_receipt(id, db, current_user) PDF
    }
    class PortalInvoicePage {
        +int page
        +int page_size
        +int total
        +int total_pages
        +List~Invoice~ items
        +int total_debt
        +int credit_balance
    }
    PortalFinanceRouter --> PortalInvoicePage : "returns household debt snapshot"
```

#### PortalFinanceRouter

##### Thuộc tính
- Tất cả 9 endpoint tài chính và tiện ích trên `/portal/*` đều khóa bằng `require_roles("RESIDENT")` và lấy duy nhất `household_id` qua `_require_resident_household(db, current_user)`.

##### Phương thức
- `_assert_household_ownership(...)`: khi cư dân truy cập `{id}` hóa đơn, giấy báo phí, biên lai phí quản lý hoặc biên lai thu hộ thuộc về một `household_id` khác $\rightarrow$ ghi ngay `AuditLog (ACCESS_DENIED)` (tự commit bảo mật kể cả khi ném HTTPException) và trả về **`403 FORBIDDEN`** (`AC-33.2`, `AC-44.2`). Nếu `{id}` thực sự không tồn tại mới trả `404 NOT_FOUND`.
- `get_portal_invoices`: tính trực tiếp `total_debt` sau `credit_applied` và `credit_balance` từ sổ cái, tính trạng thái `OVERDUE`/`days_overdue` động theo `due_date`, bảo đảm phản ánh tức thì trạng thái `PAID`/`PARTIAL` trong `<= 2` giây sau thu tiền (`AC-35.2`, `AC-35.3`).
- `get_portal_invoice_detail` & `get_portal_invoice_notice`: trả chi tiết `InvoiceDetail` (diện tích `apartment_area`, từng `InvoiceItem` với `quantity`, `unit_price`, `gross_amount`, `discount_amount`, `net_amount`, `credit_applied`, `paid_amount`, `exemption_reason`) và tải PDF giấy báo phí (`AC-35.1`).
- `get_portal_payment_receipt` & `get_portal_utility_payment_receipt`: khóa dòng biên lai `.with_for_update()`, từ chối nếu đã hủy (`409 PAYMENT_CANCELLED`), tăng `print_count` và kết xuất PDF có đóng dấu `BẢN SAO` từ lần thứ 2 (`AC-35.4`, `AC-35.5`).
- `get_portal_utility_readings`, `get_portal_utility_bills`, `get_portal_utility_payments`: lọc chặt `WHERE household_id = current_user.household_id`, cho phép lọc theo `billing_month` và `status` (`AC-35.5`).

### Sơ đồ trình tự

```mermaid
sequenceDiagram
    participant R as Resident
    participant P as PortalRouter
    participant DB as PostgreSQL

    R->>P: GET /api/v1/portal/invoices/{id}/notice (hoac payments/id/receipt)
    P->>P: Lay household_id duy nhat tu JWT token
    P->>DB: SELECT resource WHERE id = {id}
    alt Khong ton tai
        P-->>R: 404 NOT_FOUND
    else Thuoc ho khac (IDOR)
        P->>DB: INSERT AuditLog (ACCESS_DENIED)
        P-->>R: 403 FORBIDDEN
    else Thuoc chinh ho
        P->>DB: Nap chi tiet hoac tang print_count FOR UPDATE
        P-->>R: 200 OK (InvoiceDetail / PDF)
    end
```

### Thiết kế cơ sở dữ liệu

#### Sơ đồ thực thể

```mermaid
erDiagram
    households ||--o{ invoices : "giay bao ho"
    invoices ||--o{ invoice_items : "chi tiet khoan"
    households ||--o{ payments : "lich su nop phi"
    households ||--o{ utility_readings : "chi so dien nuoc"
    households ||--o{ utility_bills : "hoa don thu ho"
    households ||--o{ utility_payments : "bien lai thu ho"
```

#### Danh sách bảng
- Tái sử dụng hoàn toàn các bảng hiện hữu ở Sprint 2–3 (`invoices`, `invoice_items`, `payments`, `household_credit_ledger`, `utility_readings`, `utility_bills`, `utility_payments`, `audit_logs`) thông qua chỉ mục theo `household_id` giúp truy vấn dưới `2` giây.

## Truy vết Tiêu chí nghiệm thu (AC Traceability)

| US / AC | Thành phần thiết kế | Ghi chú |
| :--- | :--- | :--- |
| `US-35 / AC-35.1` | `PortalFinanceRouter` (`get_portal_invoice_detail`, `get_portal_invoice_notice`), `InvoiceDetail`, `services/receipt_pdf.py` (`render_invoice_notice_pdf`) | Trả diện tích, `InvoiceItem` (số lượng, đơn giá, miễn giảm, Số dư có) và xuất PDF giấy báo phí. |
| `US-35 / AC-35.2` | `PortalFinanceRouter` (`get_portal_invoices`), `PortalInvoicePage`, `services/credit_allocation.py` | Tính trực tiếp `total_debt` sau `credit_applied` và `credit_balance`, phản ánh `PAID` trong `<= 2` giây. |
| `US-35 / AC-35.3` | `PortalFinanceRouter` (`get_portal_invoices`), `PortalInvoicePage`, `services/credit_allocation.py` | Tính trạng thái `PARTIAL`/`OVERDUE`/`days_overdue` động từ DB, không dùng cache cũ. |
| `US-35 / AC-35.4` | `PortalFinanceRouter` (`get_portal_payments`, `get_portal_payment_receipt`), `PaymentPage`, `services/receipt_pdf.py` (`render_payment_receipt_pdf`) | Khóa `.with_for_update()`, trả `409 PAYMENT_CANCELLED` nếu hủy, tăng `print_count` và đóng dấu `BẢN SAO` từ lần 2. |
| `US-35 / AC-35.5` | `PortalFinanceRouter` (`get_portal_utility_readings`, `get_portal_utility_bills`, `get_portal_utility_payments`, `get_portal_utility_payment_receipt`), `services/receipt_pdf.py` (`render_utility_payment_receipt_pdf`) | Lọc `WHERE household_id = current_user.household_id`, hỗ trợ `billing_month`/`status` và xuất biên lai PDF `TH...`. |
| `US-33 / AC-33.2` (tham chiếu) | `PortalFinanceRouter` (`_require_resident_household`, `_assert_household_ownership`) | Suy xuất `household_id` từ JWT; trả `403 FORBIDDEN` và commit `AuditLog (ACCESS_DENIED)` khi truy cập hộ khác. |
| `US-44 / AC-44.2` (tham chiếu) | `PortalFinanceRouter` (`_assert_household_ownership`) | Chặn truy cập chéo biên lai/giấy báo hộ khác bằng `403 FORBIDDEN` + `AuditLog (ACCESS_DENIED)`. |

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Kiến trúc gói `/portal` | Chưa có | Mở rộng `routers/portal.py`, `schemas/portal.py` và dùng chung `services/credit_allocation.py`. | `US-35`, [openapi.yaml](../../../openapi.yaml) |
| 9 endpoint tài chính & tiện ích | Chưa có | Thiết kế `PortalFinanceRouter` cho `/portal/invoices*`, `/portal/payments*`, `/portal/utility-*` với `require_roles("RESIDENT")`. | `US-35`, `AC-35.1`, `AC-35.5` |
| Chống IDOR & `AuditLog` | Chưa có | Thiết kế `_require_resident_household`, `_assert_household_ownership` trả `403` + `AuditLog (ACCESS_DENIED)`. | `AC-33.2`, `AC-44.2` |
| In biên lai khóa dòng | Chưa có | Thiết kế `.with_for_update()`, chặn `409 PAYMENT_CANCELLED`, tăng `print_count` và đóng dấu `BẢN SAO`. | `AC-35.4`, `AC-35.5` |
| Sơ đồ lớp, trình tự & ER | Chưa có | Bổ sung `classDiagram`, `sequenceDiagram` kiểm tra sở hữu hộ và ER các bảng tái sử dụng. | `US-35`, [01_schema.sql](../../../../database/01_schema.sql) |

### v2.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| PDF giấy báo phí | Dự kiến file riêng `services/invoice_notice_pdf.py`. | Dùng chung `render_invoice_notice_pdf` trong `services/receipt_pdf.py`. | `3bdb557` |
| PDF biên lai thu hộ | Dự kiến file riêng `services/utility_receipt_pdf.py`. | Dùng chung `render_utility_payment_receipt_pdf` trong `services/receipt_pdf.py` (cùng `BL...`, `QT...`). | `3bdb557` |
