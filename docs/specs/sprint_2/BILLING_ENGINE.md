# Đặc tả cụm Động cơ Tính phí

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Người viết
Backend Developer, Frontend Developer

### Phạm vi tính năng
Cụm tính năng Động cơ Tính phí (`US-17`, `US-47`) thuộc Sprint 2 (`02/11/2026 - 13/11/2026`), đảm nhiệm vòng đời kỳ thu phí quản lý/dịch vụ bắt buộc (`DRAFT` $\rightarrow$ `OPEN` $\rightarrow$ `CLOSED`), động cơ tính phí tự động trong giới hạn $\le 10$ giây cho `1.000` Hộ (tách biệt hoàn toàn ngoài thu hộ tiện ích và quỹ tự nguyện), và tra cứu/kết xuất PDF hoặc Excel giấy báo nộp phí cho từng Hộ hoặc hàng loạt Hộ.

- `US-17`: Tạo kỳ thu (`period_month`, `name`, `cycle`, `due_date`), chạy động cơ tính phí cho toàn bộ Hộ đang hoạt động trên các khoản thu bắt buộc (`is_mandatory = true`, `is_pass_through = false`: `PER_VEHICLE`, `PER_M2`, `PER_HOUSEHOLD`, `PER_PERSON`), snapshot diện tích căn hộ và đơn giá `FeeRate` vào `invoices`/`invoice_items` (gồm `credit_applied`, `exemption_reason`), cộng nợ cũ lũy kế, trừ Số dư có từ `household_credit_ledger` và chốt kỳ thu (`CLOSED`).
- `US-47`: Tra cứu danh sách giấy báo nộp phí theo kỳ thu, Hộ, trạng thái (`UNPAID`, `PARTIAL`, `PAID`, `OVERDUE`), xem chi tiết bảng kê từng khoản thu và xuất/in giấy báo cho **một hộ** (`GET /api/v1/invoices/{id}/notice`) hoặc **hàng loạt tối đa `1.000` hộ** (`GET /api/v1/billing-periods/{id}/notices` dạng PDF/Excel).

### Kiến trúc áp dụng
- **Snapshot-Immutable Mandatory Engine (`AC-17.1`, `D-14`)**: Chỉ tổng hợp khoản thu **bắt buộc không phải thu hộ** (`is_mandatory = true AND is_pass_through = false`). Toàn bộ diện tích (`apartment_area`), đơn giá (`unit_price`), miễn giảm (`discount_amount`, `exemption_reason`), nợ cũ (`previous_debt`) và khấu trừ Số dư có (`credit_applied` trên cả `Invoice` và `InvoiceItem`) đều đóng băng tại thời điểm tính phí.
- **No Double-Counting Debt & Collection Formula (`AC-17.1`)**:
  - **Nợ cũ lũy kế (`previous_debt`):** Tổng phần phí bắt buộc còn thiếu chưa thanh toán của tất cả các kỳ trước của Hộ ($\sum (\text{net\_amount} - \text{credit\_applied} - \text{paid\_amount})$ theo kỳ), **không cộng trùng** nợ chuyển tiếp qua nhiều bảng kê và **không** gộp thu hộ tiện ích hay quỹ tự nguyện.
  - **`Invoice.paid_amount`:** Chỉ ghi nhận tổng thực thu gạch nợ vào `InvoiceItem` của **chính kỳ đó** (`<= fee_amount - discount_amount - credit_applied`); tiền nộp trả nợ cũ gạch trực tiếp vào `InvoiceItem` kỳ cũ.
  - **Tỷ lệ hoàn thành thu (`collection_rate_pct`):** Tổng tiền đã thu gạch nợ hợp lệ cho kỳ đó chia tổng phải thu của kỳ nhân `100%` (không tính giao dịch hủy hay phần thu vượt chưa bù trừ, giới hạn tối đa `100%` và bằng `0%` khi tổng phải thu bằng `0`).
- **Idempotent Regeneration Before Payment (`AC-17.5`)**: Trước khi phát sinh thanh toán (`paid_amount > 0`) và trước khi kỳ thu chốt (`CLOSED`), cho phép chạy lại `POST /api/v1/billing-periods/{id}/generate` bằng cách xóa sạch bút toán `HouseholdCreditLedger (APPLIED)`, `InvoiceItem` và `Invoice` của kỳ đó rồi tính lại toàn bộ trong 1 transaction ACID.
- **Batch Pre-Fetch $\le 10\text{s}$ (`AC-17.3`, `NFR-005`)**: Nạp theo lô `Household`, `FeeType` khớp chu kỳ (`MONTHLY`, `QUARTERLY`, `YEARLY`), `FeeRate`, `ApartmentOccupancy`, `Vehicle`, `FeeExemption (ACTIVE)`, `previous_debt`, `HouseholdCreditLedger` và nhân khẩu (`THUONG_TRU`, `TAM_VANG` chưa xóa mềm) nhằm đáp ứng tối đa `10` giây cho `1.000` Hộ.
- **Phân quyền SoD (`Ma trận R10`)**: **`ACCOUNTANT`** tạo/tính phí/đóng kỳ thu; **`BQT`** chỉ xem danh sách kỳ thu, giấy báo và tải/in giấy báo (`GET`); **`ADMIN` bị chặn `403 FORBIDDEN`** toàn cụm.

### Công nghệ áp dụng
- **Backend**: Python, FastAPI, SQLAlchemy ORM (`BillingPeriod`, `Invoice`, `InvoiceItem`, `HouseholdCreditLedger`, `FeeType`, `FeeRate`, `FeeExemption`, `Vehicle`, `Resident`, `AuditLog`), Pydantic (`BillingPeriodCreate`, `BillingPeriod`, `GenerateResult`, `Invoice`, `InvoiceDetail`, `InvoiceItem`), bộ kết xuất PDF/Excel (`notice` & `notices`).
- **Database**: PostgreSQL 15+ (`billing_periods`, `invoices`, `invoice_items`, `household_credit_ledger`, `fee_types`, `fee_rates`, `fee_exemptions`).
- **Frontend**: React, TypeScript, màn hình Kỳ thu & Giấy báo nộp phí (`/billing`).

### Danh sách User Story

#### US-17

##### Mô tả nhu cầu
Kế toán (`ACCOUNTANT`) cần tạo kỳ thu theo chu kỳ, chạy tính phí tự động cho toàn bộ Hộ theo đơn giá, miễn giảm, nợ cũ và Số dư có, rồi đóng kỳ thu để khóa số liệu kỳ đã chốt (trong khi `BQT` theo dõi đối chiếu).

##### Tiêu chí nghiệm thu
- `AC-17.1`: Lập bảng phải nộp cho từng Hộ đang `ACTIVE` có căn hộ `area_m2 > 0`: $\text{Tổng phải nộp} = \max(0, \sum(\text{Phí kỳ này} - \text{Miễn giảm}) + \text{Nợ cũ lũy kế} - \text{Số dư có})$, phân bổ `credit_applied` vào từng `InvoiceItem` (`credit_applied + paid_amount <= net_amount`) và ghi bút toán âm `APPLIED` vào `household_credit_ledger`, bảo đảm quy ước nợ cũ lũy kế và tỷ lệ hoàn thành thu thống nhất (tách hoàn toàn ngoài thu hộ tiện ích và quỹ tự nguyện).
- `AC-17.2`: Tạo kỳ thu trùng `period_month` bị từ chối với `409 DUPLICATE_PERIOD` (thông báo kỳ thu đã tồn tại).
- `AC-17.3`: Trên quy mô `1.000` Hộ đang quản lý, quá trình tính toán và lưu kỳ thu hoàn tất trong tối đa `10` giây (`NFR-005`).
- `AC-17.4`: Khi Hộ có Số dư có lớn hơn tổng phí phát sinh sau miễn giảm cộng nợ cũ, `total_due` của kỳ bằng `0` đồng (`status = 'PAID'`) và phần Số dư có còn dư tiếp tục bảo lưu sang kỳ sau.
- `AC-17.5`: Đóng kỳ thu (`POST /api/v1/billing-periods/{id}/close`) chuyển trạng thái sang `CLOSED` và khóa mọi thao tác tính lại phí của kỳ đó (`409 PERIOD_CLOSED`); chặn tính lại khi đã có nộp tiền (`409 PERIOD_HAS_PAYMENTS`) và chặn đóng kỳ chưa chạy tính phí (`409 PERIOD_NOT_GENERATED`).

#### US-47

##### Mô tả nhu cầu
Kế toán (`ACCOUNTANT`) và Ban quản trị (`BQT` — chỉ xem) cần tra cứu, xuất và in giấy báo nộp phí cho từng Hộ hoặc hàng loạt Hộ hiển thị rõ căn cứ tính, đơn giá, số tiền từng khoản, miễn giảm, nợ cũ, Số dư có, tổng phải nộp và hạn nộp.

##### Tiêu chí nghiệm thu
- `AC-47.1`: `GET /api/v1/invoices` (`BQT`, `ACCOUNTANT`) lọc theo `billing_period_id`, `household_id`, `status` (`UNPAID`, `PARTIAL`, `PAID`, `OVERDUE`) và phân trang; `GET /api/v1/invoices/{id}` trả `InvoiceDetail` kèm `InvoiceItem[]` (có `fee_name`, `description`, `credit_applied`, `paid_amount`, `exemption_reason`); hỗ trợ xuất PDF giấy báo từng Hộ qua `GET /api/v1/invoices/{id}/notice` và xuất PDF gộp hoặc bảng kê Excel hàng loạt tối đa `1.000` Hộ qua `GET /api/v1/billing-periods/{id}/notices` hiển thị đầy đủ căn cứ tính, đơn giá, miễn giảm (`exemption_reason`), nợ cũ, Số dư có, tổng phải nộp và hạn nộp (`due_date`).

### Đặc tả Use Case

#### UC-17

##### Tác nhân
Kế toán (`ACCOUNTANT`), Ban quản trị (`BQT` — chỉ xem).

##### Luồng xử lý chính
1. `ACCOUNTANT` mở `/billing` (tab `Kỳ thu phí`), bấm *Tạo kỳ thu mới*, nhập `period_month` (`YYYY-MM-01`), `name`, `cycle` (`MONTHLY`, `QUARTERLY`, `YEARLY`) và `due_date >= period_month`.
2. Backend tạo `BillingPeriod` (`status = 'DRAFT'`), ghi `AuditLog (CREATE_BILLING_PERIOD)` và trả `201 Created`.
3. `ACCOUNTANT` kích hoạt *Tính phí tự động* (`POST /api/v1/billing-periods/{id}/generate`).
4. Động cơ kiểm tra kỳ chưa `CLOSED` và chưa có `paid_amount > 0`, xóa dữ liệu tính tạm cũ nếu chạy lại, nạp lô các khoản thu bắt buộc khớp chu kỳ, tính phí theo 4 phương thức (`PER_M2`, `PER_HOUSEHOLD`, `PER_PERSON`, `PER_VEHICLE`), áp dụng miễn giảm `ACTIVE`, cộng `previous_debt`, khấu trừ `credit_applied`, lưu `Invoice`/`InvoiceItem`/bút toán `APPLIED`, chuyển kỳ sang `OPEN` và ghi `AuditLog (GENERATE_INVOICES)`.
5. Khi hoàn tất rà soát, `ACCOUNTANT` bấm *Chốt kỳ thu* (`POST /api/v1/billing-periods/{id}/close`) chuyển sang `CLOSED` và ghi `AuditLog (CLOSE_BILLING_PERIOD)`.

##### Ngoại lệ
- Trùng tháng $\rightarrow$ `409 DUPLICATE_PERIOD`; `due_date < period_month` $\rightarrow$ `400 VALIDATION_ERROR`.
- Chạy lại khi đã thu tiền $\rightarrow$ `409 PERIOD_HAS_PAYMENTS`; khi đã chốt $\rightarrow$ `409 PERIOD_CLOSED`.
- Chốt kỳ chưa chạy tính phí $\rightarrow$ `409 PERIOD_NOT_GENERATED`.
- `BQT` gọi thao tác tạo/tính/đóng kỳ, hoặc `ADMIN`/`TREASURER`/`RESIDENT` gọi endpoint $\rightarrow$ `403 FORBIDDEN`.

#### UC-47

##### Tác nhân
Kế toán (`ACCOUNTANT`), Ban quản trị (`BQT` — chỉ xem).

##### Luồng xử lý chính
1. Người dùng truy cập danh sách *Giấy báo nộp phí* trên `/billing`, lọc theo `billing_period_id`, `household_id`, `status` (`UNPAID`, `PARTIAL`, `PAID`, `OVERDUE`).
2. Giao diện gọi `GET /api/v1/invoices` (`PAGE_SIZE = 20`); khi mở một phiếu sẽ gọi `GET /api/v1/invoices/{id}` hiển thị `InvoiceDetail`.
3. Người dùng chọn tải PDF từng giấy báo (`GET /api/v1/invoices/{id}/notice`), in qua hộp thoại in trình duyệt, hoặc chọn **Xuất giấy báo hàng loạt** (`GET /api/v1/billing-periods/{id}/notices?format=pdf|xlsx`) để tải trọn bộ giấy báo của kỳ thu.

##### Ngoại lệ
- Không tìm thấy kỳ thu hoặc giấy báo $\rightarrow$ `404 NOT_FOUND`.
- `format` không hợp lệ ở `/notices` $\rightarrow$ `400 VALIDATION_ERROR`.

### Sơ đồ hoạt động

```mermaid
flowchart TD
    A[ACCOUNTANT kich hoat POST generate] --> B{Period ton tai chua CLOSED va chua co payment}
    B -- Khong --> C[Tra 404 hoac 409 PERIOD_CLOSED / PERIOD_HAS_PAYMENTS]
    B -- Co --> D[Xoa Invoice InvoiceItem Ledger APPLIED cu neu chay lai]
    D --> E[Pre-fetch Households MandatoryFeeTypes Rates Occupancies Vehicles Exemptions Debt Credit Residents]
    E --> F[Lap tung ho tinh 4 nhom phi bat buoc + previous_debt - credit_applied]
    F --> G[Luu Invoice InvoiceItem va but toan APPLIED am vao ledger trong <= 10s]
    G --> H[Cap nhat Period OPEN + AuditLog GENERATE_INVOICES va tra GenerateResult]
```

### Dữ liệu xử lý
- **`billing_periods`**: `id`, `period_month` (`DATE UK`), `name`, `cycle` (`MONTHLY` | `QUARTERLY` | `YEARLY`), `due_date` (`NOT NULL`), `status` (`DRAFT` | `OPEN` | `CLOSED`), `generated_at`, `closed_at`, `created_by`, `created_at`, `updated_at` *(cột `cycle` và `due_date NOT NULL` đồng bộ theo `openapi.yaml` và yêu cầu nâng cấp CSDL `CR-DB-04`; xem hiện trạng `database/01_schema.sql` L381-392 trước khi áp migration)*.
- **`invoices`**: `id`, `billing_period_id` (`NOT NULL`), `household_id`, `apartment_id`, `apartment_area` (`> 0`), `fee_amount`, `discount_amount`, `previous_debt`, `credit_applied`, `total_due`, `paid_amount`, `status` (`UNPAID` | `PARTIAL` | `PAID`; API mở rộng tính **`OVERDUE`** kèm `due_date`, `days_overdue`), `created_at`, `updated_at`.
- **`invoice_items`**: `id`, `invoice_id`, `fee_type_id`, `quantity`, `unit_price`, `gross_amount`, `discount_amount`, `net_amount`, `credit_applied`, `paid_amount`, `exemption_reason`, `description`.
- **`household_credit_ledger`**: `id`, `household_id`, `entry_type` (`OVERPAYMENT` | `APPLIED` | `REVERSAL` | `ADJUSTMENT`), `amount`, `payment_id`, `invoice_id`, `note`, `created_by`, `created_at`.

### Hợp đồng API
Tuân thủ đầy đủ đặc tả tại [openapi.yaml](../../openapi.yaml):
- `GET /api/v1/billing-periods`, `GET /api/v1/billing-periods/{id}` (`BQT`, `ACCOUNTANT`): `200 OK` (`BillingPeriodPage`, `BillingPeriod`).
- `POST /api/v1/billing-periods` (`ACCOUNTANT`): `BillingPeriodCreate` (`cycle`, `due_date` bắt buộc) $\rightarrow$ `201 Created` (`BillingPeriod`); `409 DUPLICATE_PERIOD`.
- `POST /api/v1/billing-periods/{id}/generate` (`ACCOUNTANT`): `200 OK` (`GenerateResult`); `409 PERIOD_HAS_PAYMENTS`, `PERIOD_CLOSED`.
- `POST /api/v1/billing-periods/{id}/close` (`ACCOUNTANT`): `200 OK` (`BillingPeriod`); `409 PERIOD_CLOSED`, `PERIOD_NOT_GENERATED`.
- `GET /api/v1/invoices`, `GET /api/v1/invoices/{id}` (`BQT`, `ACCOUNTANT`): `200 OK` (`InvoicePage`, `InvoiceDetail`).
- `GET /api/v1/invoices/{id}/notice` (`BQT`, `ACCOUNTANT`): `200 OK` PDF giấy báo từng Hộ.
- `GET /api/v1/billing-periods/{id}/notices` (`BQT`, `ACCOUNTANT`): Query `format` (`pdf` | `xlsx`) $\rightarrow$ `200 OK` xuất hàng loạt giấy báo cho tối đa `1.000` Hộ.

### Thiết kế giao diện
- **Màn hình Kỳ thu & Giấy báo phí (`/billing` — `BillingPage`)**: `RoleRoute(['BQT', 'ACCOUNTANT'])` — ẩn toàn bộ nút tạo kỳ, chạy tính phí và chốt kỳ đối với `BQT`; hiển thị đủ `cycle`, `due_date`, `days_overdue`/`OVERDUE`, `credit_applied`, `exemption_reason` từng dòng khoản thu, hỗ trợ tải PDF đơn lẻ (`/invoices/{id}/notice`), tải hàng loạt PDF/Excel (`/billing-periods/{id}/notices`) và in nhanh trình duyệt qua `.print-portal-root`.

### Tiêu chuẩn hoàn thành
- Đạt 100% `AC-17.1..17.5`, `AC-47.1` và `NFR-005` ($\le 10$ giây cho `1.000` Hộ) qua unit tests và integration tests PostgreSQL 15+.
- Đảm bảo không đưa thu hộ tiện ích hay quỹ tự nguyện vào kỳ thu, `InvoiceItem.credit_applied` khớp `invoices.credit_applied`, làm tròn `ROUND_HALF_UP` nhất quán và tuân thủ chặt phân quyền `ACCOUNTANT` vs `BQT`.

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Thay đổi #1 | Chưa có động cơ tính phí, quản lý kỳ thu và bảng kê giấy báo nộp phí. | Khởi tạo mô hình `BillingPeriod`, `Invoice`, `InvoiceItem` phục vụ vòng đời kỳ thu (`DRAFT` $\rightarrow$ `OPEN` $\rightarrow$ `CLOSED`) cho `US-17` và tra cứu bảng kê giấy báo nộp phí cho `US-47`. | `US-17`, `US-47` |
| Bề mặt API | — | Thiết lập động cơ tổng hợp tính phí bước đầu theo kỳ thu (tính phí gửi xe, phí dịch vụ, miễn giảm, công nợ kỳ trước) và các endpoint `/api/v1/billing-periods*`, `/api/v1/invoices*`. | Khởi tạo phiên bản |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phạm vi kiểm thử | Qua rà soát và kiểm thử động cơ tính phí (`BUG_BE_US_17_BILLING_GAPS_04`), phát hiện các khoảng trống nghiệp vụ: `credit_applied` cố định bằng `Decimal("0")` do chưa kết nối `household_credit_ledger`, chưa lọc chu kỳ khoản thu `QUARTERLY`/`YEARLY`, thiếu nhánh tính phí `PER_PERSON`, ghi đè map `parking_fee_types` khi có nhiều khoản phí cùng loại xe, chưa lọc `apartment_area > 0` cùng giới hạn `start_date <= period_end_date`, và IP `AuditLog` chưa qua `sanitize_ip_address`. | Bổ sung mô hình `HouseholdCreditLedger`, hạch toán bút toán âm `APPLIED` tương ứng `credit_applied` khi sinh hóa đơn và hoàn tác các bút toán `APPLIED` cũ khi chạy lại `generate_invoices`. | `BUG_BE_US_17_BILLING_GAPS_04` |
| Chu kỳ / Hạn nộp | — | Bổ sung `_is_fee_applicable_for_period` kiểm tra chu kỳ `MONTHLY`/`QUARTERLY`/`YEARLY`, thêm nhánh tính phí theo nhân khẩu `PER_PERSON`, và chuyển `parking_fee_types` thành `Dict[str, List[FeeType]]` tránh ghi đè. | Đồng bộ theo phiên bản |
| Nghiệp vụ hộ / cư dân | — | Lọc `ApartmentOccupancy` theo `start_date <= period_end_date`, bỏ qua hộ chưa gắn căn hộ hợp lệ (`apartment_area > 0`) và chuẩn hóa gọi `sanitize_ip_address` khi ghi `AuditLog`. | Đồng bộ theo phiên bản |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Thay đổi #1 | Giao diện phác thảo cục bộ ban đầu (`BillingPeriodsPage.tsx`) mới sử dụng bộ đếm `setTimeout` mô phỏng luồng tính phí, chưa tích hợp API thực tế và thiếu mẫu in giấy báo nộp phí. | Bổ sung lớp `.print-portal-root` và quy tắc `@media print` trong `index.css` để cô lập biểu mẫu khi in. | Đồng bộ theo phiên bản |
| Hợp đồng OpenAPI | Tài liệu `docs/openapi.yaml` chưa khai báo tham số lọc `year` trên endpoint `/billing-periods`. | Xây dựng màn hình `BillingPage.tsx` gồm 3 tab (`periods`, `utilities`, `invoices`) thay thế giao diện phác thảo cục bộ ban đầu, kèm bản in `invoicePrintSheet` qua `createPortal`. | Đồng bộ theo phiên bản |
| Hợp đồng OpenAPI | — | Đồng bộ tham số lọc `year` trên `GET /api/v1/billing-periods` vào `docs/openapi.yaml`. | Đồng bộ theo phiên bản |

### v1.3

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phạm vi kiểm thử | Giai đoạn Sprint 2 chưa kiểm chứng đồng bộ khấu trừ `credit_applied` và gạch nợ hóa đơn khi kết hợp với luồng thu tiền tại quầy thu ngân. | Trong giai đoạn Sprint 3, bổ sung nghiệp vụ thanh toán tại quầy và tái kiểm thử tương tác ACID với `invoices.credit_applied` và `household_credit_ledger`. | Đồng bộ theo phiên bản |
| Hợp đồng OpenAPI | — | Cập nhật rà soát đặc tả cuối Sprint, đối chiếu đồng bộ với `docs/openapi.yaml`, lược đồ CSDL và bộ kiểm thử tích hợp (`58` ca đạt `passed`). | Đồng bộ theo phiên bản |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Tham chiếu tài liệu | Đặc tả `v1.3` gán quyền `ADMIN`/`ACCOUNTANT` ngang nhau trên kỳ thu, cho động cơ `generate_invoices` nạp gộp `UtilityReading` vào kỳ thu bắt buộc, thiếu `BillingPeriod.cycle`, thiếu `credit_applied`/`exemption_reason` trên `InvoiceItem`, thiếu trạng thái `OVERDUE`/`days_overdue` trên `Invoice`, cho `Invoice.billing_period_id` là `nullable`, phủ nhận endpoint xuất giấy báo hàng loạt server-side (`AC-47.1`), còn `API_CONTRACT.md`, `hộ gia đình` và số liệu code/test cũ. | Đồng bộ chuẩn 4 SSOT & *Phương án A* (`CR-DB-01`, `CR-BE-01`, `CR-FE-01`): phân tách **`ACCOUNTANT`** thao tác kỳ thu / **`BQT`** chỉ xem (chặn `ADMIN` `403`), loại bỏ thu hộ tiện ích & khoản tự nguyện khỏi kỳ thu bắt buộc (`D-14`), bổ sung `BillingPeriod.cycle` & `due_date` bắt buộc, `Invoice.billing_period_id NOT NULL`, `credit_applied`/`exemption_reason` trên `InvoiceItem`, trạng thái `OVERDUE` + `days_overdue`, ghi rõ công thức nợ cũ lũy kế & tỷ lệ thu `AC-17.1`, bổ sung `GET /invoices/{id}/notice` & `GET /billing-periods/{id}/notices` (`pdf`/`xlsx` cho `1.000` Hộ), chuẩn hóa thuật ngữ `Hộ`/`Kỳ thu`/`Số dư có` và văn phong Spec-First. | `AC-47.1`, `CR-DB-01`, `CR-BE-01`, `CR-FE-01`, `AC-17.1` |
