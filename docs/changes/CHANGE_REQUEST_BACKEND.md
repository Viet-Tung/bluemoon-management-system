# Yêu cầu Thay đổi Backend & Bộ Tài liệu Đặc tả/Thiết kế (CR-BE-01)

## Phiên bản hiện tại
`v1.0`

---

## Nội dung

### 1. Thông tin chung & Bản chất thay đổi
- **Mã hồ sơ:** `CR-BE-01` (`spec-delta` / Yêu cầu thay đổi Backend & Docs)
- **Ngày lập:** `2026-12-15` | **Baseline đối chiếu:** nhánh `develop @ ae0f753`
- **Tài liệu nguồn (4 SSOT ưu tiên cao nhất):** [Nhóm_18_Epic_User_story.xlsx](../Nh%C3%B3m_18_Epic_User_story.xlsx), [Plan.pdf](../Plan.pdf), [PRODUCT_BACKLOG.md](../PRODUCT_BACKLOG.md) (`v3.1`), [openapi.yaml](../openapi.yaml) (`103` paths / `132` operations)
- **Điều kiện tiên quyết:** Phối hợp hoàn tất `CR-DB-01` ([CHANGE_REQUEST_DATABASE.md](./CHANGE_REQUEST_DATABASE.md)) trên [01_schema.sql](../../database/01_schema.sql) trước khi cập nhật mô hình ORM chạy với PostgreSQL.
- **Phạm vi tác động:** Toàn bộ [backend/](../../backend/), [docs/specs/](../specs/), [docs/designs/sprint_*/backend/](../designs/), [docs/backend_spec/DECISIONS.md](../backend_spec/DECISIONS.md) và [docs/tests/](../tests/).
- **Người thực hiện:** Backend Developer (`TV1`, `TV2`)
- **Người review chéo:** Backend Developer (`TV1` $\leftrightarrow$ `TV2`)
- **Loại hồ sơ:** **Yêu cầu thay đổi nâng cấp đồng bộ (`Change Request`)** — không phải báo cáo lỗi (`Bug Report`), vì bộ Spec/Design/Code hiện tại được viết bám theo bản baseline cũ (FastAPI hiện có **`93`** operations `/api/v1/*` trong tổng số **`132`** operations của `openapi.yaml`, thiếu **`39`** operations và còn lệch một số quy tắc phân quyền/schema theo 4 SSOT).

---

### 2. Phạm vi thay đổi chi tiết

#### CR-BE-01 — Đồng bộ Bộ Đặc tả, Thiết kế Backend & ADR trước khi sửa code (`docs/`)
- **Đồng bộ Sprint 1–3 (`docs/specs/sprint_1..3/*.md`, `docs/designs/sprint_1..3/backend/*.md`):**
  - Cập nhật nội dung và nối mục `Danh sách chỉnh sửa` khớp 4 SSOT (5 vai trò `BQT`/`ADMIN`, đổi nhãn `US-15` = chu kỳ thu / `US-16` = miễn giảm, tách thu hộ *Phương án A*, `US-04` preview, `NFR-011` với `ACCOUNTANT`, `credit_applied` trên `InvoiceItem`/`DebtItem`, bỏ `PERIOD_CLOSED` ở `cancel_payment`).
  - Rà soát gỡ văn phong *code-first* khỏi thân Spec/Design (như tham chiếu tên biến state React, mã commit Git và phần `RatesModal` bị đặt nhầm sang Sprint 1 [FEE_CATALOG.md](../specs/sprint_1/FEE_CATALOG.md)).
  - Chuyển phân loại các đợt bug ghi nhầm Sprint ở [docs/bugs/sprint_1/](../bugs/sprint_1/) (Đợt 4–6 chứa hạng mục Sprint 2–3) về đúng thư mục Sprint 2–3.
- **Viết mới *Spec-First* Sprint 4:** Hoàn thiện 3 tài liệu đặc tả ([DONATION_SETTLEMENT.md](../specs/sprint_4/DONATION_SETTLEMENT.md), [REPORTS_DASHBOARD.md](../specs/sprint_4/REPORTS_DASHBOARD.md), [RESIDENT_PORTAL_FINANCE.md](../specs/sprint_4/RESIDENT_PORTAL_FINANCE.md)) và 3 tài liệu thiết kế BE tương ứng trong [docs/designs/sprint_4/backend/](../designs/sprint_4/backend/) trước khi lập trình các endpoint Sprint 4.
- **Cập nhật ADR & Sơ đồ điều hướng:** Ghi bổ sung `ADR-014` vào [DECISIONS.md](../backend_spec/DECISIONS.md) (ghi nhận *Phương án A*, `NFR-011`, chuyển nhượng 1 bước và 5 biên nghiệp vụ hoãn sau Sprint 4) và cập nhật [docs/backend_spec/README.md](../backend_spec/README.md).

#### CR-BE-02 — Chuẩn hóa 5 Vai trò RBAC & Giới hạn PII Kế toán (`NFR-011`, `US-30`, `US-31`, `US-23`)
- Cập nhật mô hình quyền trong [core/rbac_middleware.py](../../backend/app/core/rbac_middleware.py), [routers/roles.py](../../backend/app/routers/roles.py), [routers/users.py](../../backend/app/routers/users.py), [routers/audit_logs.py](../../backend/app/routers/audit_logs.py) và **`91`** điểm `require_roles(...)` trên toàn bộ router:
  - Tách quyền `ADMIN` (chỉ `/roles`, `/users*`, `/audit-logs`, `/system/*`) và **`BQT`** (căn hộ, hộ, nhân khẩu, biến động, tạm trú/vắng, phương tiện, duyệt miễn giảm, duyệt hồ sơ cư dân, báo cáo nhân khẩu, xem danh mục/kỳ thu/báo cáo).
  - Áp dụng hiệu lực đổi vai trò và khóa tài khoản ngay lập tức ở request kế tiếp (`AC-30.2`, `AC-30.4`), bổ sung kiểm tra `ROLE_TYPE_MISMATCH` và hỗ trợ `AuditLog` trả `username`, `user_full_name` ([routers/audit_logs.py](../../backend/app/routers/audit_logs.py)).
  - Thực thi `NFR-011` / `AC-23.5`: gỡ quyền `ACCOUNTANT` khỏi `GET /households/{id}/residents`, `GET /residents/{id}` và giới hạn `GET /search` ([routers/search.py](../../backend/app/routers/search.py)) khi vai trò là `ACCOUNTANT` (chỉ trả `HOUSEHOLD` theo mã căn/tên chủ hộ, `APARTMENT`, `FEE_TYPE`; **không** tra CCCD và **không** trả `RESIDENT`); mở quyền `GET /search` tìm theo `FEE_TYPE` (`AC-23.4`).

#### CR-BE-03 — Dọn kỹ thuật `main.py`, Ràng buộc ORM & Hệ thống Sao lưu (`US-45`, `US-46`)
- [app/main.py](../../backend/app/main.py): Gỡ 2 route kỹ thuật `/api/v1/test/admin-only`, `/api/v1/test/households/{household_id}` ([L191-L213](../../backend/app/main.py#L191-L213)) và gỡ mount trùng lần 2 của 14 router không tiền tố `/api/v1` ([L140-L168](../../backend/app/main.py#L140-L168)).
- [app/models/billing.py](../../backend/app/models/billing.py): Khớp `CR-DB-04` đặt `Invoice.billing_period_id` thành `nullable=False` ([L99-L102](../../backend/app/models/billing.py#L99-L102)), đồng bộ các cột mới ở `models/*.py`.
- [routers/system.py](../../backend/app/routers/system.py) & [services/backup_service.py](../../backend/app/services/backup_service.py): Bổ sung `GET /system/backups/{id}`, `GET/PATCH /system/backup-policy`, `POST /system/backups/{id}/restore` (kèm bước đồng bộ `document_counters` chống trùng số chứng từ), mở rộng `BackupJob` (`job_type`, `trigger_type`, `source_backup_id`, `storage_location`, `expires_at`) và lập lịch tự động `02:00` sáng (`AC-45.1`).

#### CR-BE-04 — Căn hộ, Hộ, Nhân khẩu, Biến động, Nhập Excel & Xe (`US-01..10`, `US-36`)
- [routers/apartments.py](../../backend/app/routers/apartments.py): Bắt buộc trường `address` ở `ApartmentCreate` & trả `address` trong `Apartment`.
- [routers/households.py](../../backend/app/routers/households.py):
  - `PUT /households/{id}/head`: gỡ lỗi `DEBT_NOT_SETTLED`, giữ nguyên công nợ & Số dư có, cập nhật đại diện tài khoản Cư dân (`AC-02.2`, `D-06`, `D-12`).
  - `POST /households/{id}/transfer`: chuyển sang **giao dịch nguyên tử 1 bước** nhận `HouseholdTransferRequest` (`new_household`, `effective_date`, `reason`), kiểm tra công nợ bắt buộc & số dư có bằng `0`, đóng hồ sơ cũ gồm cả **`utility_subscriptions`**, đồng thời tạo hộ/chủ hộ/tài khoản mới và trả `HouseholdCreated`.
  - `POST /households/{id}/deactivate`: bổ sung `confirm_with_balance` (`DEBT_CONFIRMATION_REQUIRED` khi còn nợ bắt buộc hoặc còn Số dư có) và đóng **`utility_subscriptions`**.
  - `GET /households/{id}/credit`: mở quyền xem cho `BQT`; bổ sung `GET /households/{id}/events` ([openapi.yaml](../openapi.yaml)).
- [routers/residents.py](../../backend/app/routers/residents.py) & [routers/temporary_stays.py](../../backend/app/routers/temporary_stays.py):
  - Chặn tạo nhân khẩu vào hộ không `ACTIVE` (`HOUSEHOLD_INACTIVE` ở `create_resident`); bổ sung `no_cccd_reason`, `permanent_address`; bắt buộc `reason` và bỏ `TRO_VE` trực tiếp ở `ResidencyEventCreate`.
  - Cho phép `cccd` nullable kèm `no_cccd_reason` ở `TemporaryStayCreate`; bổ sung `EXPIRED` cho `TemporaryAbsence.status`, `PATCH /temporary-stays/{id}`, `PATCH /temporary-absences/{id}`, và `is_overdue`/`days_overdue` cho `GET /temporary-stays/expiring`.
- [routers/import_data.py](../../backend/app/routers/import_data.py) & [services/import_service.py](../../backend/app/services/import_service.py): Bổ sung `POST /import/excel/preview` trả bảng dữ liệu hợp lệ + lỗi chi tiết trước khi import (`AC-04.1`).
- [routers/vehicles.py](../../backend/app/routers/vehicles.py): Cho phép `plate_number` không bắt buộc/nullable cho `BICYCLE`, `brand`/`color` nullable (`AC-36.3`).

#### CR-BE-05 — Khoản thu, Biểu giá, Miễn giảm, Tính phí, Quầy thu & Quỹ (`US-12..22`, `US-37`, `US-40..41`, `US-47`)
- [routers/fee_types.py](../../backend/app/routers/fee_types.py): Bổ sung `is_mandatory` (`FeeType`/`FeeTypeCreate`), hỗ trợ `tier_rates` trên `FeeRateCreate`/`FeeRate` (`unit_price` nullable khi dùng biểu giá bậc thang `AC-38.3`), chuẩn hóa thông điệp/quyền `ACCOUNTANT`/`BQT`.
- [routers/fee_exemptions.py](../../backend/app/routers/fee_exemptions.py): Chuyển sang mã `US-16` theo SSOT; bắt buộc `decision_no` ở `ExemptionCreate`; tách tạo mới (`ACCOUNTANT` tạo với `status = 'PENDING'`) và bổ sung `POST /fee-exemptions/{id}/approve` (`BQT`), còn `POST /fee-exemptions/{id}/revoke` giới hạn cho `BQT` + `INVALID_EXEMPTION_STATUS`.
- [routers/billing.py](../../backend/app/routers/billing.py): Bổ sung `cycle` & `due_date` bắt buộc ở `BillingPeriod`, áp dụng `PER_PERSON` đếm `THUONG_TRU`/`TAM_VANG` chưa xóa mềm, truyền `exemption_reason` & `credit_applied` cho `InvoiceItem`, và triển khai xuất giấy báo `GET /invoices/{id}/notice` + `GET /billing-periods/{id}/notices` (`AC-47.1`).
- [routers/cashier.py](../../backend/app/routers/cashier.py) & [schemas/payment.py](../../backend/app/schemas/payment.py):
  - Cập nhật `InvoiceItem` & `DebtItem` trả đủ `credit_applied` với `outstanding = net_amount - credit_applied - paid_amount`; chuẩn hóa `Invoice.paid_amount` & `status` không cộng trùng `previous_debt`.
  - Sửa `cashier_search` kiểm tra/lọc hộ `ACTIVE`; gỡ chặn `409 PERIOD_CLOSED` tại `POST /payments/{id}/cancel` (`AC-17.5`, `AC-22.1`) và giữ chốt `409 CREDIT_ALREADY_APPLIED`; làm rõ bắt buộc `note` khi `BANK_TRANSFER` (`D-03`).
- [routers/donations.py](../../backend/app/routers/donations.py): Chặn tạo đóng góp cho hộ không `ACTIVE`, bắt buộc `end_date` khi tạo chiến dịch (`ACTIVE`/`CLOSED`), bổ sung `reference_no` & quyền `GET /donations/{id}/receipt` (`DOC-02` phiếu đóng góp).

#### CR-BE-06 — Tách Thu hộ tiện ích (*Phương án A* — `US-38`, `US-39`)
- Cập nhật [routers/service_providers.py](../../backend/app/routers/service_providers.py) và tách mới router/service cho luồng thu hộ ngoài `billing_periods`:
  - Chuyển `utility-readings` & `provider-settlements` sang `billing_month`, hỗ trợ `tier_breakdown`, bổ sung `POST /provider-settlements` và kiểm tra biên `amount_remitted` (`> 0`, `<= total_collected`) khi `reconcile`.
  - Triển khai đầy đủ nhóm endpoint mới: `GET/POST /utility-subscriptions`, `POST /utility-subscriptions/{id}/deactivate`, `GET /utility-bills`, `POST /utility-bills/generate`, `GET /utility-bills/{id}`, `GET/POST /utility-payments` (bắt buộc `Idempotency-Key`), `POST /utility-payments/{id}/cancel` (chặn `409 ALREADY_RECONCILED`), `GET /utility-payments/{id}/receipt` (đóng dấu `BẢN SAO`).
  - Mở rộng `CashierHousehold` (`total_utility_debt`, `unpaid_utility_bills`) tách khỏi công nợ phí bắt buộc (`total_debt`).

#### CR-BE-07 — Hoàn thiện Sprint 4 & Nâng cấp Kiểm thử (`US-11`, `US-24..27`, `US-33..35`, `US-41..43`)
- [routers/reports.py](../../backend/app/routers/reports.py): Triển khai `GET /dashboard` (`US-43` tách chế độ đầy đủ cho `BQT` và chỉ tài chính cho `ACCOUNTANT`), `GET /reports/revenue` (tách 3 luồng `MANDATORY_FEE`, `UTILITY_PASS_THROUGH`, `VOLUNTARY_DONATION`), `GET /reports/demographics` (`US-27`), `GET /reports/residency` (`US-11` mẫu `DOC-03`), `GET /reports/donation-settlements` (`US-42`).
- [routers/portal.py](../../backend/app/routers/portal.py): Mở rộng `PortalHousehold` (`temporary_stays`, `temporary_absences`, `residency_events`), bỏ kiểm tra trùng CCCD lúc cư dân gửi `change-requests` (`AC-34.5`), bổ sung `POST /portal/change-requests/evidence`, `GET /portal/invoices`, `GET /portal/invoices/{id}`, `GET /portal/invoices/{id}/notice`, `GET /portal/payments`, `GET /portal/donations`, `GET /portal/donations/{id}/receipt`, `GET /portal/utility-readings`, `GET /portal/utility-bills`, `GET /portal/utility-payments`, `GET /portal/utility-payments/{id}/receipt` kèm chặn `PAYMENT_CANCELLED`/`DONATION_CANCELLED`.
- **Kiểm thử & Contract Drift:**
  - Sửa [conftest.py](../../backend/tests/conftest.py) cô lập dữ liệu/transaction theo từng test (chấm dứt xung đột `test_us05_residents.py` làm fail `test_us23_omnibox_search.py`), cập nhật seed 5 vai trò.
  - Nâng cấp [test_contract_drift.py](../../backend/tests/test_contract_drift.py) kiểm tra 2 chiều (chặn cả các endpoint trong `132` operations của `openapi.yaml` chưa có ở FastAPI).
  - Tách bộ **Unit Test** cô lập (`credit_allocation`, `debt_report`, `receipt_pdf`, helper tính phí/bậc thang, validators) và cập nhật `docs/tests/` (tách rõ Unit + White-box `CFG` với Integration [SQLite + PostgreSQL 16 `compose.yaml`] + Black-box, giữ khung trắng cho `SYSTEM_TEST.md` & `ACCEPTANCE_TEST.md`).

---

### 3. Ngoài phạm vi & Tiêu chuẩn hoàn thành (`DoD`)
- **Ngoài phạm vi `v1.0`:** Không chỉnh sửa [frontend/](../../frontend/) (thuộc quyền `TV3`/`TV4`) hay tự ý sửa [01_schema.sql](../../database/01_schema.sql) (thuộc `TV5`); giữ nguyên 5 edge case hoãn sau Sprint 4 (`v1.1`).
- **Tiêu chuẩn hoàn thành:** `100%` endpoint của `openapi.yaml` (`132/132`) được triển khai, `test_contract_drift.py` (2 chiều) và toàn bộ `pytest` chạy gộp pass 100% (kèm xác minh kịch bản cốt lõi trên PostgreSQL 16 Docker), `docs/specs/` & `docs/designs/backend/` khớp 1-1 với 4 SSOT và đã qua Peer Review (`TV1` $\leftrightarrow$ `TV2`).

---

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
Mã nguồn Backend hiện cài đặt `93/132` operations với mô hình 4 vai trò (`ADMIN` kiêm `BQT`), thu hộ gắn `billing_period_id`, `main.py` còn giữ `/api/v1/test/*` và mount trùng 14 router; các tài liệu Đặc tả/Thiết kế S1–3 theo bản cũ và cụm Sprint 4 đang trống.

#### Nội dung mới
Ban hành `CR-BE-01` làm căn cứ đồng bộ Spec/Design trước code, triển khai đầy đủ thay đổi hợp đồng và nghiệp vụ Backend theo bộ 4 SSOT cùng nâng cấp hạ tầng kiểm thử Unit/Integration.
