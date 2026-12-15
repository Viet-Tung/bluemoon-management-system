# Đặc tả cụm Động cơ Tính phí

## Phiên bản hiện tại
v1.3

## Nội dung

### Người viết
Backend Developer, Frontend Developer

### Phạm vi tính năng
Cụm tính năng Động cơ Tính phí (`US-17`, `US-47`) thuộc Sprint 2 (`02/11/2026 - 13/11/2026` theo kế hoạch `Plan.pdf`; triển khai trên Git từ `24/11/2026` đến `28/11/2026`), đảm nhiệm vòng đời kỳ thu hàng tháng (`DRAFT` $\rightarrow$ `OPEN` $\rightarrow$ `CLOSED`), động cơ tổng hợp tính phí tự động cho toàn bộ hộ gia đình đang hoạt động, và tra cứu/in giấy báo nộp phí chi tiết từng khoản thu.

- `US-17`: Tạo kỳ thu theo tháng (`period_month`, `name`, `due_date`), chạy động cơ tính phí cho toàn bộ hộ (`PER_VEHICLE`, `PER_M2`, `PER_HOUSEHOLD`, `PER_PERSON`, `UtilityReading`), snapshot diện tích căn hộ và đơn giá `FeeRate` vào `invoices`/`invoice_items`, cộng nợ kỳ trước, trừ số dư có từ `household_credit_ledger` và chốt kỳ thu (`CLOSED`).
- `US-47`: Lọc danh sách giấy báo nộp phí theo kỳ thu, hộ gia đình, trạng thái (`UNPAID`, `PARTIAL`, `PAID`), xem chi tiết bảng kê từng dòng khoản thu và kết xuất bản in giấy báo nộp phí qua cửa sổ in chuyên dụng của trình duyệt (`window.print()`, `.print-portal-root`).

### Kiến trúc áp dụng
- **Snapshot-Immutable Billing Engine**: Toàn bộ diện tích căn hộ (`apartment_area`), đơn giá (`unit_price`), công nợ kỳ trước (`previous_debt`) và khấu trừ số dư có (`credit_applied`) tại thời điểm chạy `generate_invoices` đều đóng băng vào `invoices` và `invoice_items`, bảo đảm báo cáo lịch sử không biến động khi đổi giá về sau.
- **Idempotent Regeneration Before Payment**: Trước khi phát sinh thanh toán (`paid_amount > 0`) và trước khi kỳ thu chốt (`CLOSED`), cho phép chạy lại `POST /api/v1/billing-periods/{id}/generate` bằng cách xóa sạch bút toán `HouseholdCreditLedger(entry_type='APPLIED')`, `InvoiceItem` và `Invoice` của kỳ đó rồi tính lại toàn bộ trong 1 transaction ACID.
- **Batch Pre-Fetch (Zero N+1)**: Nạp theo lô `Household`, `FeeType` khớp chu kỳ (`_is_fee_applicable_for_period`), `FeeRate`, `ApartmentOccupancy` hiệu lực trong tháng kỳ thu, `Vehicle`, `FeeExemption`, `UtilityReading`, tổng nợ cũ các kỳ `< period_month`, số dư có từ `HouseholdCreditLedger` và nhân khẩu (`THUONG_TRU`, `TAM_VANG`) nhằm đáp ứng ngưỡng hiệu năng $\le 10$ giây cho `1.000` hộ (`NFR-005`).

### Công nghệ áp dụng
- **Backend**: Python 3.14.2, FastAPI 0.162.0, SQLAlchemy 2.1.6 (`select`, `delete`, `func.sum`, `joinedload`, `selectinload`), `Decimal` (`ROUND_HALF_UP`), Pydantic 2.14.2 (`_round_vnd`, `BillingPeriodCreate`, `GenerateResult`, `Invoice`, `InvoiceDetail`).
- **Database**: PostgreSQL 16 (bảng `billing_periods`, `invoices`, `invoice_items`, `household_credit_ledger`, `fee_types`, `fee_rates`, `fee_exemptions`, `utility_readings`); SQLite `:memory:` trong `pytest`.
- **Frontend**: React 19.3.1, TypeScript ~7.0.2, `BillingPage.tsx`, `createPortal`, Print CSS (`index.css` `@media print`).

### Danh sách User Story

#### US-17

##### Mô tả nhu cầu
Kế toán (`ACCOUNTANT`) cần khởi tạo kỳ thu theo từng tháng, chạy tính phí tự động cho toàn bộ hộ gia đình và chốt kỳ sau khi rà soát xong số liệu.

##### Tiêu chí nghiệm thu
- `AC-17.1`: Tính chính xác theo công thức $\text{Tổng phải nộp} = \max(0, \sum(\text{Phí kỳ này} - \text{Miễn giảm}) + \text{Nợ cũ} - \text{Số dư có})$; bỏ qua hộ chưa gắn căn hộ có `area_m2 > 0`; ghi bút toán âm `APPLIED` vào `household_credit_ledger` tương ứng với `credit_applied`; trạng thái hóa đơn là `PAID` nếu `total_due == 0`, ngược lại là `UNPAID`.
- Chặn trùng tháng kỳ thu (`409 DUPLICATE_PERIOD`), chặn chạy lại khi kỳ đã `CLOSED` (`409 PERIOD_CLOSED`) hoặc đã có hộ nộp tiền (`409 PERIOD_HAS_PAYMENTS`), chặn chốt kỳ chưa chạy tính phí (`409 PERIOD_NOT_GENERATED`).

#### US-47

##### Mô tả nhu cầu
Kế toán cần tra cứu danh sách giấy báo nộp phí hàng tháng, lọc theo kỳ/hộ/trạng thái và in thông báo chi tiết từng khoản phí, miễn giảm, nợ cũ và số dư ứng trước để gửi tới từng hộ.

##### Tiêu chí nghiệm thu
- `AC-47.1`: `GET /api/v1/invoices` hỗ trợ lọc `billing_period_id`, `household_id`, `status` và phân trang; `GET /api/v1/invoices/{id}` trả đầy đủ `InvoiceDetail` kèm danh sách `InvoiceItem`; trên giao diện `/billing`, kế toán mở xem chi tiết bất kỳ hóa đơn nào trong kỳ và in qua mẫu in `.print-portal-root` hiển thị đầy đủ mã hộ, căn hộ, diện tích, từng dòng phí, tổng miễn giảm, nợ cũ, khấu trừ ứng trước và số còn phải nộp. Lưu ý thực tế: trong phiên bản hiện tại của `openapi.yaml` và `BillingPage.tsx`, việc in giấy báo phí thực hiện cho từng phiếu đã chọn qua print stylesheet trình duyệt, chưa tách endpoint xuất gộp PDF/Excel hàng loạt riêng trên server.

### Đặc tả Use Case

#### UC-17

##### Tác nhân
Ban Quản Trị (`ADMIN`), Kế toán (`ACCOUNTANT`).

##### Luồng xử lý chính
1. Kế toán mở `/billing` (tab `Kỳ thu phí`), bấm `Tạo kỳ thu mới`, nhập `period_month` (ngày 01 của tháng), `name` và `due_date >= period_month`.
2. Backend tạo bản ghi `BillingPeriod` (`status = 'DRAFT'`), ghi `AuditLog (CREATE_BILLING_PERIOD)` và trả `201 Created`.
3. Sau khi nhập xong chỉ số điện/nước (`US-38`), kế toán bấm `Tính phí tự động` $\rightarrow$ `POST /api/v1/billing-periods/{id}/generate`.
4. Động cơ kiểm tra kỳ không `CLOSED` và chưa có `paid_amount > 0`, xóa dữ liệu tính tạm cũ của kỳ (nếu chạy lại), tổng hợp toàn bộ khoản thu theo chu kỳ, tính `gross`, `discount`, `net`, nợ cũ, khấu trừ số dư có `APPLIED`, lưu `Invoice`/`InvoiceItem`, cập nhật kỳ sang `OPEN` (`generated_at`) và ghi `AuditLog (GENERATE_INVOICES)`.
5. Khi hoàn tất đối chiếu, kế toán bấm `Chốt kỳ thu` $\rightarrow$ `POST /api/v1/billing-periods/{id}/close` chuyển `status = 'CLOSED'`.

##### Ngoại lệ
- Trùng tháng $\rightarrow$ `409 DUPLICATE_PERIOD`.
- Chạy lại khi đã thu tiền $\rightarrow$ `409 PERIOD_HAS_PAYMENTS`; khi đã chốt $\rightarrow$ `409 PERIOD_CLOSED`.
- Chốt kỳ chưa chạy tính phí $\rightarrow$ `409 PERIOD_NOT_GENERATED`.

#### UC-47

##### Tác nhân
Ban Quản Trị (`ADMIN`), Kế toán (`ACCOUNTANT`).

##### Luồng xử lý chính
1. Kế toán chuyển sang tab `Giấy báo nộp phí` trên `/billing` (hoặc bấm nút xem giấy báo từ kỳ thu đã chạy).
2. `BillingPage` gọi `GET /api/v1/invoices` kèm các bộ lọc `billing_period_id`, `household_id`, `status` và `page_size = 20`.
3. Khi chọn một giấy báo phí, giao diện gọi `GET /api/v1/invoices/{id}`, hiển thị `InvoiceDetail` trong modal cùng bản in đồng bộ qua `createPortal(..., document.body)`.
4. Kế toán bấm `In giấy báo phí` kích hoạt `window.print()`, vùng `.no-print` bị ẩn và chỉ biểu mẫu `GIẤY BÁO NỘP PHÍ DỊCH VỤ` được xuất ra máy in/PDF của trình duyệt.

##### Ngoại lệ
- Không tìm thấy `invoice_id` $\rightarrow$ `404 NOT_FOUND`.

### Sơ đồ hoạt động

```mermaid
flowchart TD
    A[Ke toan kich hoat POST generate] --> B{Period ton tai chua CLOSED va chua co payment}
    B -- Khong --> C[Tra 404 hoac 409 PERIOD_CLOSED / PERIOD_HAS_PAYMENTS]
    B -- Co --> D[Xoa Invoice InvoiceItem Ledger APPLIED cu neu chay lai]
    D --> E[Pre-fetch Households Occupancy Vehicles Rates Exemptions Utility Debt Credit Residents]
    E --> F[Lap tung ho tinh cac loai phi theo chu ky + previous_debt - credit_applied]
    F --> G[Luu Invoice InvoiceItem va but toan APPLIED am vao ledger]
    G --> H[Cap nhat Period OPEN + AuditLog GENERATE_INVOICES va tra GenerateResult]
```

### Dữ liệu xử lý
- **`billing_periods`**: `id`, `period_month` (`DATE UK`), `name`, `due_date`, `status` (`DRAFT` | `OPEN` | `CLOSED`), `generated_at`, `closed_at`, `created_by`, `created_at`, `updated_at`.
- **`invoices`**: `id`, `billing_period_id` (`NOT NULL` trên `01_schema.sql`, `nullable=True` trên ORM `models/billing.py`), `household_id`, `apartment_id`, `apartment_area` (`CHECK (apartment_area > 0)` trên `01_schema.sql`; ORM khai báo `>= 0` và lọc `> 0` khi sinh hóa đơn), `fee_amount`, `discount_amount`, `previous_debt`, `credit_applied`, `total_due`, `paid_amount`, `status` (`UNPAID` | `PARTIAL` | `PAID`), `created_at`, `updated_at`.
- **`invoice_items`**: `id`, `invoice_id`, `fee_type_id`, `quantity`, `unit_price`, `gross_amount`, `discount_amount`, `net_amount`, `paid_amount`, `description`.
- **`household_credit_ledger`**: `id`, `household_id`, `entry_type` (`OVERPAYMENT` | `APPLIED` | `REVERSAL` | `ADJUSTMENT`), `amount`, `payment_id`, `invoice_id`, `note`, `created_by`, `created_at`.

### Hợp đồng API
Tuân thủ [openapi.yaml](../../openapi.yaml) và [API_CONTRACT.md](../../API_CONTRACT.md):
- `GET /api/v1/billing-periods`, `POST /api/v1/billing-periods`, `GET /api/v1/billing-periods/{id}`: Quyền `ADMIN`, `ACCOUNTANT`.
- `POST /api/v1/billing-periods/{id}/generate`: Quyền `ADMIN`, `ACCOUNTANT`; trả `GenerateResult` (`households_processed`, `invoices_created`, `total_fee_amount`).
- `POST /api/v1/billing-periods/{id}/close`: Quyền `ADMIN`, `ACCOUNTANT`; trả `BillingPeriod`.
- `GET /api/v1/invoices`, `GET /api/v1/invoices/{id}`: Quyền `ADMIN`, `ACCOUNTANT`; trả `InvoicePage`, `InvoiceDetail`.

### Thiết kế giao diện
- **Màn hình Kỳ thu & Giấy báo phí (`/billing` — `BillingPage.tsx`)**: Tổ chức theo 3 tab (`Kỳ thu phí`, `Chỉ số điện nước`, `Giấy báo nộp phí`), phân trang `PAGE_SIZE = 20`, modal kết quả chạy tính phí tự động có nút chuyển thẳng sang danh sách giấy báo phí, và modal chi tiết/in giấy báo nộp phí dùng `createPortal` + `.print-portal-root`.

### Tiêu chuẩn hoàn thành
- Toàn bộ `30` ca trong `test_us17_billing_engine.py` và `28` ca trong `test_us47_invoices.py` (tổng `58` ca) đều `passed`.
- Đảm bảo công thức đối trừ `credit_applied` khớp với sổ cái `household_credit_ledger`, kiểm tra đúng chu kỳ `MONTHLY`/`QUARTERLY`/`YEARLY`, và làm tròn `ROUND_HALF_UP` nhất quán toàn tuyến.

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
- Chưa có động cơ tính phí, quản lý kỳ thu và bảng kê giấy báo nộp phí.

#### Nội dung mới
- Khởi tạo mô hình `BillingPeriod`, `Invoice`, `InvoiceItem` phục vụ vòng đời kỳ thu (`DRAFT` $\rightarrow$ `OPEN` $\rightarrow$ `CLOSED`) cho `US-17` và tra cứu bảng kê giấy báo nộp phí cho `US-47`.
- Thiết lập động cơ tổng hợp tính phí bước đầu theo kỳ thu (tính phí gửi xe, phí dịch vụ, miễn giảm, công nợ kỳ trước) và các endpoint `/api/v1/billing-periods*`, `/api/v1/invoices*`.

### v1.1

#### Nội dung cũ
- Qua rà soát và kiểm thử động cơ tính phí (`BUG_BE_US_17_BILLING_GAPS_04`), phát hiện các khoảng trống nghiệp vụ: `credit_applied` cố định bằng `Decimal("0")` do chưa kết nối `household_credit_ledger`, chưa lọc chu kỳ khoản thu `QUARTERLY`/`YEARLY`, thiếu nhánh tính phí `PER_PERSON`, ghi đè map `parking_fee_types` khi có nhiều khoản phí cùng loại xe, chưa lọc `apartment_area > 0` cùng giới hạn `start_date <= period_end_date`, và IP `AuditLog` chưa qua `sanitize_ip_address`.

#### Nội dung mới
- Bổ sung mô hình `HouseholdCreditLedger`, hạch toán bút toán âm `APPLIED` tương ứng `credit_applied` khi sinh hóa đơn và hoàn tác các bút toán `APPLIED` cũ khi chạy lại `generate_invoices`.
- Bổ sung `_is_fee_applicable_for_period` kiểm tra chu kỳ `MONTHLY`/`QUARTERLY`/`YEARLY`, thêm nhánh tính phí theo nhân khẩu `PER_PERSON`, và chuyển `parking_fee_types` thành `Dict[str, List[FeeType]]` tránh ghi đè.
- Lọc `ApartmentOccupancy` theo `start_date <= period_end_date`, bỏ qua hộ chưa gắn căn hộ hợp lệ (`apartment_area > 0`) và chuẩn hóa gọi `sanitize_ip_address` khi ghi `AuditLog`.

### v1.2

#### Nội dung cũ
- Giao diện phác thảo cục bộ ban đầu (`BillingPeriodsPage.tsx`) mới sử dụng bộ đếm `setTimeout` mô phỏng luồng tính phí, chưa tích hợp API thực tế và thiếu mẫu in giấy báo nộp phí.
- Tài liệu `docs/openapi.yaml` chưa khai báo tham số lọc `year` trên endpoint `/billing-periods`.

#### Nội dung mới
- Bổ sung lớp `.print-portal-root` và quy tắc `@media print` trong `index.css` để cô lập biểu mẫu khi in.
- Xây dựng hoàn chỉnh màn hình `BillingPage.tsx` gồm 3 tab (`periods`, `utilities`, `invoices`) thay thế giao diện phác thảo cục bộ ban đầu, kèm bản in `invoicePrintSheet` qua `createPortal`.
- Đồng bộ tham số lọc `year` trên `GET /api/v1/billing-periods` vào `docs/openapi.yaml`.

### v1.3

#### Nội dung cũ
- Giai đoạn Sprint 2 chưa kiểm chứng đồng bộ khấu trừ `credit_applied` và gạch nợ hóa đơn khi kết hợp với luồng thu tiền tại quầy thu ngân.

#### Nội dung mới
- Trong giai đoạn Sprint 3, bổ sung hoàn chỉnh nghiệp vụ thanh toán tại quầy và tái kiểm thử tương tác ACID với `invoices.credit_applied` và `household_credit_ledger`.
- Hoàn thiện rà soát đặc tả cuối Sprint, đối chiếu đồng bộ với `docs/openapi.yaml`, lược đồ CSDL và bộ kiểm thử tích hợp (`58` ca đạt `passed`).
