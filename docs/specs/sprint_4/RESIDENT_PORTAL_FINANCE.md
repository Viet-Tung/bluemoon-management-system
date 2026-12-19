# Đặc tả cụm Cổng Cư dân Tài chính

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Người viết
Backend Developer, Frontend Developer

### Phạm vi tính năng
Cụm tính năng Cổng Cư dân Tài chính (`US-35` và liên thông `US-15`, `US-20`, `US-47`) thuộc Sprint 4 theo kế hoạch [Plan.pdf](../../Plan.pdf), cho phép tài khoản `RESIDENT` tra cứu tổng công nợ, Số dư có và danh sách giấy báo phí của chính hộ mình (`GET /portal/invoices`), xem chi tiết căn cứ tính từng khoản và tải PDF giấy báo phí (`GET /portal/invoices/{id}`, `GET /portal/invoices/{id}/notice`), theo dõi lịch sử nộp tiền phí quản lý & tải biên lai PDF (`GET /portal/payments`, `GET /portal/payments/{id}/receipt`), và theo dõi chỉ số tiêu thụ, hóa đơn thu hộ & lịch sử nộp tiền tiện ích (`GET /portal/utility-readings`, `GET /portal/utility-bills`, `GET /portal/utility-payments`, `GET /portal/utility-payments/{id}/receipt`).

- `US-35`: Cư dân xem tức thì tình trạng công nợ (`UNPAID`, `PARTIAL`, `OVERDUE`, `PAID` theo `D-09`, cập nhật trong `<= 2 giây` sau khi thu tiền theo `AC-35.2`, `AC-35.3`), xem công thức chi tiết từng khoản (`area_m2`, đơn giá $\times$ số lượng, miễn giảm, nợ cũ, Số dư có), tải PDF giấy báo phí và biên lai `DOC-02`, đồng thời theo dõi chỉ số điện/nước, cước internet và biên lai thu hộ tiện ích của riêng hộ mình (`AC-35.5`).

### Kiến trúc áp dụng
- **Zero-Trust Token Household Derivation (`AC-33.2`, `AC-44.2`)**: Toàn bộ endpoints `/portal/*` chỉ dành cho **`RESIDENT`** và suy xuất duy nhất `household_id` từ token đăng nhập (`current_user.household_id`). Khi cư dân cố truy cập `{id}` hóa đơn, biên lai phí quản lý hoặc biên lai thu hộ thuộc hộ khác $\rightarrow$ trả **`403 FORBIDDEN`** kèm ghi nhận `AuditLog (ACCESS_DENIED)`.
- **Real-Time Payment & Invoice Sync (`AC-35.2`, `AC-35.3`, `NFR-005`)**: Không lưu cache cũ trạng thái hóa đơn trên client hay server; mọi truy vấn `/portal/invoices*` và `/portal/utility-bills` đọc trực tiếp từ bản ghi đã commit ACID sau mỗi giao dịch `POST /payments` hoặc `POST /utility-payments`, bảo đảm phản ánh đúng `PAID` / `PARTIAL` / `OVERDUE` trong tối đa `2` giây.
- **Pass-Through Utility Transparency (`AC-35.5`, `D-14`)**: Tách rõ danh sách giấy báo phí bắt buộc (`/portal/invoices`) với danh sách hóa đơn/chỉ số/biên lai thu hộ tiện ích (`/portal/utility-readings`, `/portal/utility-bills`, `/portal/utility-payments`) để cư dân đối chiếu từng nhà cung cấp và biểu giá bậc thang mà không lẫn vào công nợ phí quản lý.

### Công nghệ áp dụng
- **Backend**: FastAPI, SQLAlchemy ORM (`select`, `joinedload`, `with_for_update`), Pydantic (`PortalInvoicePage`, `InvoiceDetail`, `PaymentPage`, `UtilityReadingPage`, `UtilityBillPage`, `UtilityPaymentPage`), dịch vụ kết xuất PDF giấy báo phí (`DOC-01`/`D-04`) và biên lai thu tiền (`DOC-02`).
- **Database**: PostgreSQL 15+ (bảng `invoices`, `invoice_items`, `payments`, `payment_allocations`, `household_credit_ledger`, `utility_readings`, `utility_bills`, `utility_payments`, `utility_payment_allocations`, `audit_logs`).
- **Frontend**: React, TypeScript, Cổng cư dân `/portal` (các tab Công nợ & Giấy báo phí, Lịch sử nộp tiền & Biên lai, Tiện ích & Thu hộ), giao tiếp `ApiClient`.

### Danh sách User Story

#### US-35

##### Mô tả nhu cầu
Cư dân (`RESIDENT`) cần xem công nợ, chi tiết giấy báo phí, lịch sử nộp tiền, tải biên lai và tra cứu chỉ số thu hộ tiện ích của chính hộ mình để chủ động nộp đúng hạn và đối chiếu minh bạch từng khoản.

##### Tiêu chí nghiệm thu
- `AC-35.1`: Cư dân đã đăng nhập mở `Chi tiết giấy báo phí` (`GET /api/v1/portal/invoices/{id}` hoặc tải PDF `GET /portal/invoices/{id}/notice`) $\rightarrow$ hiển thị rõ căn cứ tính (`apartment_area`), đơn giá (`unit_price`), số lượng (`quantity`), thành tiền từng khoản, phần miễn giảm (`discount_amount`, `exemption_reason`), nợ cũ (`previous_debt`), Số dư có (`credit_applied`) và tổng tiền phải nộp (`total_due`), kèm hạn nộp (`due_date`) và số ngày quá hạn (`days_overdue`).
- `AC-35.2`: Ngay sau khi giao dịch nộp đủ toàn bộ công nợ của hộ được ghi nhận thành công, cư dân mở màn hình công nợ trên Portal (`GET /api/v1/portal/invoices`) $\rightarrow$ trạng thái cập nhật thành `PAID` (`Đã nộp đủ`) và `total_debt = 0` trong tối đa `2` giây.
- `AC-35.3`: Ngay sau khi giao dịch nộp một phần công nợ của hộ được ghi nhận thành công, cư dân mở màn hình công nợ trên Portal $\rightarrow$ trạng thái cập nhật thành `PARTIAL` (`Nộp một phần`) kèm đúng số tiền còn thiếu trong tối đa `2` giây.
- `AC-35.4`: Hộ của cư dân có giao dịch nộp tiền hợp lệ (`VALID`) $\rightarrow$ `GET /api/v1/portal/payments/{id}/receipt` xuất đúng file PDF biên lai `DOC-02` của chính hộ mình (đánh dấu `BẢN SAO` từ lần tải thứ 2; trả `409 PAYMENT_CANCELLED` nếu đã hủy và `403 FORBIDDEN` + log bảo mật nếu thuộc hộ khác).
- `AC-35.5`: Hộ đã có chỉ số tiêu thụ hoặc giao dịch thu hộ tiện ích $\rightarrow$ Cư dân mở mục Tiện ích trên Portal gọi `GET /portal/utility-readings`, `GET /portal/utility-bills` và `GET /portal/utility-payments` (kèm tải PDF biên lai thu hộ `GET /portal/utility-payments/{id}/receipt`) hiển thị đầy đủ sản lượng, bậc thang (`tier_breakdown`), gói Internet (`package_name`) và lịch sử thu hộ của chính hộ mình.

### Đặc tả Use Case

#### UC-35

##### Tác nhân
Cư dân (`RESIDENT`).

##### Luồng xử lý chính
1. Tài khoản `RESIDENT` mở Cổng cư dân (`/portal`), chuyển sang tab `Công nợ & Giấy báo phí`: giao diện gọi `GET /api/v1/portal/invoices` hiển thị tổng nợ (`total_debt`), Số dư có (`credit_balance`) và danh sách giấy báo phí phân trang.
2. Bấm vào một giấy báo $\rightarrow$ gọi `GET /api/v1/portal/invoices/{id}` hiển thị chi tiết từng khoản (`InvoiceItem`) và công thức tính; bấm `Tải giấy báo PDF` $\rightarrow$ `GET /api/v1/portal/invoices/{id}/notice`.
3. Chuyển sang khu vực `Lịch sử nộp tiền` $\rightarrow$ gọi `GET /api/v1/portal/payments`, bấm `Tải biên lai PDF` $\rightarrow$ gọi `GET /api/v1/portal/payments/{id}/receipt`.
4. Chuyển sang khu vực `Chỉ số & Thu hộ tiện ích` $\rightarrow$ gọi song song `/portal/utility-readings`, `/portal/utility-bills` và `/portal/utility-payments`, cho phép tải biên lai thu hộ `/portal/utility-payments/{id}/receipt`.

##### Ngoại lệ
- Cư dân truyền `{id}` hóa đơn hoặc biên lai thuộc hộ khác $\rightarrow$ **`403 FORBIDDEN`** + ghi `AuditLog (ACCESS_DENIED)` (`AC-33.2`, `AC-44.2`).
- Tải biên lai PDF của giao dịch đã bị hủy $\rightarrow$ `409 PAYMENT_CANCELLED`.
- Vai trò không phải `RESIDENT` (`ADMIN`, `BQT`, `ACCOUNTANT`, `TREASURER`) gọi `/portal/*` $\rightarrow$ `403 FORBIDDEN`.

### Sơ đồ hoạt động

```mermaid
flowchart TD
    A[RESIDENT truy cap Cong tai chinh /portal] --> B{Phan he tra cuu}
    B -- Giay bao phi --> C[GET /portal/invoices & /portal/invoices/id & notice PDF]
    B -- Bien lai thu phi --> D[GET /portal/payments & /portal/payments/id/receipt]
    B -- Tien ich thu ho --> E[GET /portal/utility-readings, utility-bills, utility-payments & receipt]
    C --> F{Tai nguyen thuoc household_id cua token?}
    D --> F
    E --> F
    F -- Khac ho --> G[403 FORBIDDEN + AuditLog ACCESS_DENIED]
    F -- Chinh ho & hop le --> H[Tra JSON / Stream PDF trong <= 2 giay]
```

### Dữ liệu xử lý
- **`invoices` & `invoice_items`**: Giấy báo phí bắt buộc đã snapshot (`apartment_area`, `unit_price`, `quantity`, `gross_amount`, `discount_amount`, `net_amount`, `credit_applied`, `previous_debt`, `total_due`, `paid_amount`, `status`, `due_date`).
- **`payments` & `payment_allocations`**: Chứng từ thu phí quản lý (`receipt_no`, `method`, `amount`, `status`, `print_count`).
- **`utility_readings`, `utility_bills`, `utility_payments`**: Chỉ số điện/nước, chi tiết bậc thang (`tier_breakdown`), gói Internet và lịch sử biên lai thu hộ tách biệt.

### Hợp đồng API
Tuân thủ [openapi.yaml](../../openapi.yaml) — Toàn bộ thuộc quyền **`RESIDENT`**:
- `GET /api/v1/portal/invoices`, `GET /api/v1/portal/invoices/{id}`, `GET /api/v1/portal/invoices/{id}/notice`.
- `GET /api/v1/portal/payments`, `GET /api/v1/portal/payments/{id}/receipt`.
- `GET /api/v1/portal/utility-readings`, `GET /api/v1/portal/utility-bills`, `GET /api/v1/portal/utility-payments`, `GET /api/v1/portal/utility-payments/{id}/receipt`.

### Thiết kế giao diện
- **Cổng cư dân (`/portal`) — Phân hệ Tài chính & Tiện ích**:
  - Tab **Công nợ & Giấy báo phí**: Thẻ tổng quan `Tổng công nợ hiện tại`, `Số dư có khả dụng`, bảng danh sách giấy báo (đánh dấu `Chưa nộp`, `Nộp một phần`, `Quá hạn`, `Đã nộp đủ`), modal xem chi tiết công thức từng khoản và nút tải PDF giấy báo phí.
  - Tab **Lịch sử nộp tiền**: Bảng danh sách biên lai thu tiền quản lý kèm nút tải PDF biên lai `DOC-02` (`BẢN SAO` từ lần thứ 2; vô hiệu hóa nếu biên lai đã hủy).
  - Tab **Tiện ích & Thu hộ**: Bảng lịch sử chỉ số điện/nước (chỉ số cũ/mới, sản lượng), bảng hóa đơn tiện ích theo nhà cung cấp (chi tiết bậc thang / gói Internet) và lịch sử nộp tiền thu hộ kèm tải biên lai PDF `TH...`.

### Tiêu chuẩn hoàn thành
- Đạt 100% `AC-35.1..35.5`, `AC-33.2` và `NFR-005` (`<= 2` giây cập nhật trạng thái công nợ sau giao dịch thu) qua unit tests và integration tests PostgreSQL 15+ (chống IDOR `403` + log `ACCESS_DENIED` trên cả 4 loại tài nguyên `{id}`, `409 PAYMENT_CANCELLED`, đối khớp số dư có và chi tiết bậc thang).

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phạm vi `US-35` | Chưa có | Đặc tả tra cứu công nợ, giấy báo phí, lịch sử nộp tiền và tiện ích thu hộ cho `RESIDENT`. | `US-35`, [Plan.pdf](../../Plan.pdf) |
| `GET /portal/invoices*` | Chưa có | Đặc tả danh sách phân trang, chi tiết công thức tính và tải PDF giấy báo phí (`/notice`). | `AC-35.1`, `AC-35.2`, `AC-35.3`, [openapi.yaml](../../openapi.yaml) |
| `GET /portal/payments*` | Chưa có | Đặc tả lịch sử nộp phí và tải biên lai `DOC-02` (`BẢN SAO` từ lần 2; `409 PAYMENT_CANCELLED` nếu hủy). | `AC-35.4`, [openapi.yaml](../../openapi.yaml) |
| `GET /portal/utility-*` | Chưa có | Đặc tả 4 endpoint chỉ số, hóa đơn, thanh toán và PDF biên lai thu hộ tiện ích tách biệt. | `AC-35.5`, `D-14`, [openapi.yaml](../../openapi.yaml) |
| Chống IDOR & cô lập hộ | Chưa có | Suy xuất `household_id` từ token; trả `403 FORBIDDEN` và ghi `AuditLog (ACCESS_DENIED)` khi khác hộ. | `AC-33.2`, `AC-44.2` |
| Đồng bộ trạng thái công nợ | Chưa có | Đọc trực tiếp bản ghi ACID không cache cũ; phản ánh `PAID`/`PARTIAL` trong `<= 2` giây. | `AC-35.2`, `AC-35.3`, `NFR-005` |
| Use Case `UC-35` & sơ đồ | Chưa có | Bổ sung luồng chính, ngoại lệ (`403`, `409`) và sơ đồ hoạt động phân hệ `/portal`. | `US-35` |
| Dữ liệu & giao diện `/portal` | Chưa có | Liệt kê bảng `invoices`, `payments`, `utility_*`, `audit_logs` và 3 tab tài chính/tiện ích. | [01_schema.sql](../../../database/01_schema.sql), `US-35` |
| Tiêu chuẩn hoàn thành | Chưa có | Định nghĩa kiểm thử `AC-35.1..35.5`, chống IDOR 4 loại `{id}`, `409` và hiệu năng `<= 2` giây. | `AC-35.1`, `AC-35.5`, `AC-33.2`, `NFR-005` |
