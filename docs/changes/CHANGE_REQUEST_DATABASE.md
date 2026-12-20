# Yêu cầu Thay đổi Cơ sở dữ liệu (CR-DB-01)

> **TRẠNG THÁI: ĐÃ THỰC THI & HẾT HIỆU LỰC (LƯU TRỮ BẰNG CHỨNG CR).** Nội dung dưới đây được giữ nguyên làm lịch sử thay đổi (`CR-DB-01` / `CR-BE-01` / `CR-FE-01`); không dùng làm đặc tả hiện hành. SSOT mới nhất: `docs/openapi.yaml`, `database/01_schema.sql`, `docs/specs/`, `docs/designs/`.

## Phiên bản hiện tại
`v1.1`

---

## Nội dung

### 1. Thông tin chung & Bản chất thay đổi
- **Mã hồ sơ:** `CR-DB-01` (`spec-delta` / Yêu cầu thay đổi CSDL)
- **Ngày lập:** `2026-12-15` | **Baseline đối chiếu:** nhánh `develop @ ae0f753`
- **Tài liệu nguồn (4 SSOT ưu tiên cao nhất):** [Nhóm_18_Epic_User_story.xlsx](../Nh%C3%B3m_18_Epic_User_story.xlsx), [Plan.pdf](../Plan.pdf), [PRODUCT_BACKLOG.md](../PRODUCT_BACKLOG.md) (`v3.1`), [openapi.yaml](../openapi.yaml) (`103` paths / `132` operations)
- **Tài liệu đích chịu tác động:** [01_schema.sql](../../database/01_schema.sql), [DATABASE_DESIGN.md](../DATABASE_DESIGN.md), [ARCHITECTURE.md](../ARCHITECTURE.md) (mục 3.1), [database/README.md](../../database/README.md) và phần thiết kế DB trong [docs/designs/](../designs/)
- **Người lập:** Backend Developer (`TV1`)
- **Người thực hiện:** Database & API Contract Specialist (`TV5`)
- **Người review chéo:** Backend Developer (`TV1`, `TV2`)
- **Loại hồ sơ:** **Yêu cầu thay đổi nâng cấp đồng bộ (`Change Request`)** — không phải báo cáo lỗi (`Bug Report`), do [01_schema.sql](../../database/01_schema.sql) và [DATABASE_DESIGN.md](../DATABASE_DESIGN.md) trước đó được thiết kế theo phiên bản cũ (28 bảng, 4 vai trò, thu hộ gắn `billing_period_id`), cần nâng cấp đồng bộ theo bộ 4 SSOT mới chốt.

---

### 2. Phạm vi thay đổi chi tiết trên `database/01_schema.sql`

#### CR-DB-01 — Tách 5 vai trò RBAC (`US-30`, `US-31`, Ma trận phân quyền)
- **Hiện trạng (`01_schema.sql`):** Bảng `roles` ([L43-L48](../../database/01_schema.sql#L43-L48)) và dữ liệu seed ([L646-L651](../../database/01_schema.sql#L646-L651)) chỉ có 4 vai trò (`ADMIN`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`), gộp `ADMIN` với `Ban Quản Trị`.
- **Yêu cầu thay đổi:**
  - Bổ sung vai trò **`BQT`** (*Ban Quản Trị tòa nhà*) thành **5 vai trò độc lập**: `ADMIN`, `BQT`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`.
  - Cập nhật lại mô tả vai trò `ADMIN` (chỉ quản trị kỹ thuật, tài khoản nhân sự, phân quyền, nhật ký, sao lưu/phục hồi) và `BQT` (quản trị căn hộ, hộ, nhân khẩu, cư trú, phương tiện, duyệt đề nghị, duyệt/thu hồi miễn giảm, thống kê & điều hành) trong seed `roles`.

#### CR-DB-02 — Mở rộng Sao lưu / Phục hồi & Bảo vệ bộ đếm (`US-45`, `AC-46.2`)
- **Hiện trạng (`01_schema.sql`):** `backup_jobs` ([L118-L130](../../database/01_schema.sql#L118-L130)) chỉ lưu `status`, `requested_by`, `requested_at`, `finished_at`, `size_bytes`, `file_path`, `error_message`; `document_counters` ([L133-L136](../../database/01_schema.sql#L133-L136)) mới có `RECEIPT` và `DONATION`.
- **Yêu cầu thay đổi:**
  - Mở rộng bảng `backup_jobs`: bổ sung `job_type` (`text NOT NULL DEFAULT 'BACKUP' CHECK (job_type IN ('BACKUP','RESTORE'))`), `trigger_type` (`text NOT NULL DEFAULT 'MANUAL' CHECK (trigger_type IN ('MANUAL','SCHEDULED'))`), `source_backup_id` (`bigint REFERENCES backup_jobs(id)`), `storage_location` (`text`), `expires_at` (`timestamptz`).
  - Tạo bảng mới **`backup_policies`** phục vụ `GET/PATCH /system/backup-policy`: lưu `cron_schedule`, `retention_days` (`CHECK >= 30`), `storage_target`, `enabled`, `updated_at`.
  - Cập nhật `document_counters` / quy trình `next_document_no`: bổ sung counter cho biên lai thu hộ (nếu tách đầu số riêng với `BL`) và bổ sung cơ chế/hàm đồng bộ lại `document_counters.last_no` tối thiểu bằng số chứng từ lớn nhất đã phát hành sau thao tác `restore` (tránh cấp trùng `receipt_no` / `voucher_no` sau khi phục hồi bản sao lưu cũ).

#### CR-DB-03 — Bổ sung trường Căn hộ, Cư trú & Xe đạp không biển số (`US-01`, `US-05`, `US-08`, `US-36`)
- **Hiện trạng (`01_schema.sql`):** `apartments` thiếu `address`; `residents` thiếu `no_cccd_reason`, `permanent_address`; `temporary_residences.cccd` đặt `NOT NULL`; `temporary_absences.status` thiếu `'EXPIRED'`; `vehicles.plate_number` đặt `NOT NULL` và unique index `ux_vehicles_plate_active` không loại trừ `NULL`.
- **Yêu cầu thay đổi:**
  - `apartments` ([L50-L59](../../database/01_schema.sql#L50-L59)): bổ sung cột `address text NOT NULL` (`AC-01.1`, `AC-01.3`; cung cấp giá trị mặc định hợp lệ trong script migration cho dữ liệu đang có).
  - `residents` ([L171-L202](../../database/01_schema.sql#L171-L202)): bổ sung `no_cccd_reason text` (`D-08` trẻ nhỏ) và `permanent_address text` (`DOC-03` / `US-05`).
  - `temporary_residences` ([L204-L223](../../database/01_schema.sql#L204-L223)): đổi `cccd` sang **nullable** (`text`) và bổ sung `no_cccd_reason text`.
  - `temporary_absences` ([L225-L239](../../database/01_schema.sql#L225-L239)): mở rộng ràng buộc `CHECK (status IN ('ACTIVE','EXPIRED','ENDED','RETURNED'))`.
  - `vehicles` ([L338-L352](../../database/01_schema.sql#L338-L352)): bỏ `NOT NULL` trên `plate_number` (đáp ứng `vehicle_type = 'BICYCLE'` theo `AC-36.3`), bổ sung `CHECK (vehicle_type = 'BICYCLE' OR plate_number IS NOT NULL)`, và sửa partial unique index `ux_vehicles_plate_active` thành `WHERE status = 'ACTIVE' AND plate_number IS NOT NULL`.

#### CR-DB-04 — Khoản thu bắt buộc, Biểu giá bậc thang, Miễn giảm & Công nợ từng khoản (`US-12`, `US-16`, `US-17`, `US-19`, `US-38`)
- **Hiện trạng (`01_schema.sql`):** `fee_types` thiếu `is_mandatory`; `fee_rates.unit_price` đặt `NOT NULL` và chưa có `tier_rates`; `fee_exemptions` chỉ có `ACTIVE/REVOKED` và chưa có dấu vết duyệt/thu hồi; `billing_periods` thiếu `cycle` và `due_date` nullable; `invoice_items` và `v_household_debt` chưa phản ánh `credit_applied` ở mức khoản.
- **Yêu cầu thay đổi:**
  - `fee_types` ([L286-L304](../../database/01_schema.sql#L286-L304)): bổ sung `is_mandatory boolean NOT NULL DEFAULT true` (`AC-12.1`).
  - `fee_rates` ([L306-L317](../../database/01_schema.sql#L306-L317)): cho phép `unit_price` **nullable** khi dùng biểu giá bậc thang; bổ sung lưu `tier_rates` (bảng con `fee_rate_tiers(id, fee_rate_id, tier_order, from_qty, to_qty, unit_price)` hoặc cột `jsonb`) kèm ràng buộc có ít nhất `unit_price` hoặc `tier_rates` (`AC-38.3`, `D-15`).
  - `fee_exemptions` ([L319-L336](../../database/01_schema.sql#L319-L336)): đổi `status CHECK` sang `('PENDING','ACTIVE','EXPIRED','REVOKED')`, bổ sung `created_by bigint REFERENCES users(id)`, `approved_at timestamptz`, `revoked_by bigint REFERENCES users(id)`, `revoked_at timestamptz`, `revoke_reason text`, đặt `decision_no` hỗ trợ quy trình đề xuất – BQT phê duyệt/thu hồi (`US-16`).
  - `billing_periods` ([L358-L369](../../database/01_schema.sql#L358-L369)): bổ sung `cycle text NOT NULL DEFAULT 'MONTHLY' CHECK (cycle IN ('MONTHLY','QUARTERLY','YEARLY'))` và đặt `due_date date NOT NULL`.
  - `invoice_items` ([L413-L428](../../database/01_schema.sql#L413-L428)): bổ sung `credit_applied numeric(14,2) NOT NULL DEFAULT 0 CHECK (credit_applied >= 0)` và `exemption_reason text`; cập nhật `CHECK (paid_amount + credit_applied <= net_amount)`.
  - `invoices` ([L388-L411](../../database/01_schema.sql#L388-L411)): giữ công thức `total_due = fee_amount - discount_amount + previous_debt - credit_applied`, làm rõ ràng buộc/comment `paid_amount` phản ánh phần thực thu gạch vào các `invoice_items` của chính kỳ đó (`<= fee_amount - discount_amount - credit_applied` hoặc đối chiếu theo `DebtItem`).
  - View `v_household_debt` ([L595-L602](../../database/01_schema.sql#L595-L602)): sửa công thức thành `SUM(ii.net_amount - ii.credit_applied - ii.paid_amount)` và điều kiện nợ `ii.net_amount - ii.credit_applied > ii.paid_amount` để khớp định nghĩa `DebtItem.outstanding` trong [openapi.yaml](../openapi.yaml).

#### CR-DB-05 — Tách luồng Thu hộ tiện ích (*Phương án A* — `D-14`, `US-35`, `US-38`, `US-39`)
- **Hiện trạng (`01_schema.sql`):** `utility_readings` ([L371-L386](../../database/01_schema.sql#L371-L386)) và `provider_settlements` ([L491-L504](../../database/01_schema.sql#L491-L504)) gắn khóa ngoại bắt buộc vào `billing_period_id`; chưa có bảng cho gói cước cố định Internet, hóa đơn thu hộ riêng và biên lai thu hộ riêng.
- **Yêu cầu thay đổi:**
  - `utility_readings`: gỡ `billing_period_id`, thay bằng `billing_month date NOT NULL CHECK (EXTRACT(day FROM billing_month) = 1)`, bổ sung `provider_id bigint REFERENCES service_providers(id)`, cho phép `unit_price` **nullable**, bổ sung `tier_breakdown jsonb`, đổi khóa duy nhất thành `UNIQUE (household_id, fee_type_id, billing_month)`.
  - `provider_settlements`: thay `billing_period_id` bằng `billing_month date NOT NULL CHECK (EXTRACT(day FROM billing_month) = 1)`, đổi khóa duy nhất thành `UNIQUE (provider_id, billing_month)`.
  - **Tạo mới 4 bảng thu hộ tách biệt hoàn toàn khỏi `invoices`/`billing_periods`:**
    1. `utility_subscriptions`: `id`, `household_id`, `provider_id`, `fee_type_id`, `package_name`, `monthly_fee`, `effective_from`, `status` (`ACTIVE`/`INACTIVE`), `created_by`, `created_at`, `updated_at`.
    2. `utility_bills`: `id`, `household_id`, `provider_id`, `fee_type_id`, `service_type`, `billing_month`, `reading_id` (`REFERENCES utility_readings(id)` nullable), `subscription_id` (`REFERENCES utility_subscriptions(id)` nullable), `package_name`, `consumption`, `tier_breakdown jsonb`, `amount`, `paid_amount`, `status` (`UNPAID`/`PARTIAL`/`PAID`), `due_date`, `created_at`, `updated_at` (kèm CHECK `paid_amount <= amount` và ràng buộc tránh phát hành trùng theo tháng).
    3. `utility_payments`: `id`, `receipt_no` (`UNIQUE`), `household_id`, `provider_id`, `billing_month`, `paid_at`, `amount` (`> 0`), `method` (`CASH`/`BANK_TRANSFER`), `reference_no`, `collected_by`, `status` (`VALID`/`CANCELLED`), `cancel_reason`, `cancelled_by`, `cancelled_at`, `print_count` (`DEFAULT 0`), `idempotency_key` (`UNIQUE`), `note`, `created_at` + trigger không xóa vật lý `forbid_delete()`.
    4. `utility_payment_allocations`: `id`, `utility_payment_id` (`REFERENCES utility_payments(id)`), `utility_bill_id` (`REFERENCES utility_bills(id)`), `amount` (`> 0`), `UNIQUE (utility_payment_id, utility_bill_id)`.

#### CR-DB-06 — Bổ sung thông tin Quỹ vận động tự nguyện (`US-40`, `US-41`, `US-42`)
- **Hiện trạng (`01_schema.sql`):** `donation_campaigns` ([L510-L522](../../database/01_schema.sql#L510-L522)) để `end_date` nullable và cho phép `'DRAFT'`; `donations` ([L524-L538](../../database/01_schema.sql#L524-L538)) thiếu `reference_no`, `cancelled_by`, `cancelled_at`, `print_count`.
- **Yêu cầu thay đổi:**
  - `donation_campaigns`: đặt `end_date date NOT NULL`, cập nhật `status` theo `DonationCampaign` (`CHECK (status IN ('ACTIVE','CLOSED'))`, cập nhật CHECK ngày `end_date >= start_date`).
  - `donations`: bổ sung `reference_no text`, `cancelled_by bigint REFERENCES users(id)`, `cancelled_at timestamptz`, `print_count integer NOT NULL DEFAULT 0`, và cập nhật ràng buộc hủy phiếu (`status = 'VALID' OR (cancel_reason IS NOT NULL AND cancelled_by IS NOT NULL AND cancelled_at IS NOT NULL)`).

---

### 3. Yêu cầu đồng bộ Tài liệu Thiết kế CSDL & Ngoài phạm vi

1. **Cập nhật [DATABASE_DESIGN.md](../DATABASE_DESIGN.md) & [ARCHITECTURE.md](../ARCHITECTURE.md) (Mục 3.1):**
   - Cập nhật tổng số bảng (từ 28 bảng lên **33 bảng** nếu `tier_rates` dùng `jsonb`, hoặc **34 bảng** nếu tách thêm `fee_rate_tiers`), sơ đồ ERD, nội dung 5 vai trò RBAC (`ADMIN` và `BQT` tách bạch), các cột/ràng buộc/view mới (`v_household_debt` trừ `credit_applied`, cụm bảng `utility_*`, `backup_policies`).
   - Gỡ các tham chiếu cũ tới `docs/API_CONTRACT.md` (tệp đã loại bỏ khi chốt `docs/openapi.yaml` làm SSOT duy nhất).
2. **Ngoài phạm vi `v1.0` (Hoãn sang sau Sprint 4 / `v1.1`):**
   - Không tạo bảng/quy trình chi hoàn trả số dư có (`ADJUSTMENT`), không thêm ràng buộc chặn nợ `utility_bills` vào luồng chuyển nhượng hộ cũ, và giữ nguyên 5 biên nghiệp vụ hoãn sau Sprint 4 đã ghi nhận.
3. **Tiêu chuẩn hoàn thành (`DoD` cho `CR-DB-01`):**
   - Chạy thử sạch [01_schema.sql](../../database/01_schema.sql) trên PostgreSQL 16 (`compose.yaml`) không lỗi cú pháp/trigger/view; có kèm file migration SQL tương thích nếu áp lên DB đang có dữ liệu; được thành viên Backend (`TV1`/`TV2`) review chéo trước khi merge vào `develop`.

---

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
Chưa có hồ sơ yêu cầu thay đổi tách riêng; [01_schema.sql](../../database/01_schema.sql) và [DATABASE_DESIGN.md](../DATABASE_DESIGN.md) đang phản ánh thiết kế ban đầu gồm 28 bảng, 4 vai trò (`ADMIN` kiêm `BQT`) và luồng thu hộ gắn `billing_period_id`.

#### Nội dung mới
Ban hành `CR-DB-01` làm bằng chứng trung gian cho `Database & API Contract Specialist (TV5)` nâng cấp đồng bộ lược đồ PostgreSQL và tài liệu Thiết kế CSDL theo 4 tài liệu SSOT (`Nhóm_18_Epic_User_story.xlsx`, `Plan.pdf`, `PRODUCT_BACKLOG.md` `v3.1`, `openapi.yaml`).

### v1.1

#### Nội dung cũ
Lược đồ [01_schema.sql](../../database/01_schema.sql) và [DATABASE_DESIGN.md](../DATABASE_DESIGN.md) ở baseline `ae0f753` chưa phản ánh mô hình 5 vai trò, tách thu hộ tiện ích và các trường/ràng buộc mới.

#### Nội dung mới
`Database & API Contract Specialist (TV5)` đã cập nhật và hợp nhất vào `develop` (`PR #60`, `d0c36db`): hoàn thiện 33 bảng, 5 vai trò RBAC (`ADMIN`, `BQT`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`), `backup_policies`, `UTILITY_RECEIPT`, các trường mới trên `apartments`, `temporary_residences`, `temporary_absences`, `vehicles`, `fee_rates`, `fee_exemptions`, `invoice_items`, `v_household_debt`, 4 bảng thu hộ tách kỳ (`utility_*`) và `donation_campaigns`/`donations`; 5 điểm bổ sung nhỏ (`backup_jobs.*`, `residents.no_cccd_reason/permanent_address`, `fee_types.is_mandatory`, `billing_periods.cycle/due_date`, các trường snapshot tùy chọn trên `utility_subscriptions/bills`) được xác nhận thống nhất hoàn thiện theo đúng `openapi.yaml` để làm căn cứ đồng bộ Sprint 1–4.
