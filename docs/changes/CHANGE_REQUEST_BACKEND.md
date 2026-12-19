# Yêu cầu Thay đổi Backend & Bộ Tài liệu Đặc tả/Thiết kế (CR-BE-01)

> **TRẠNG THÁI: ĐÃ THỰC THI & HẾT HIỆU LỰC (LƯU TRỮ BẰNG CHỨNG CR).** Nội dung dưới đây được giữ nguyên làm lịch sử thay đổi (`CR-DB-01` / `CR-BE-01` / `CR-FE-01`); không dùng làm đặc tả hiện hành. SSOT mới nhất: `docs/openapi.yaml`, `database/01_schema.sql`, `docs/specs/`, `docs/designs/`.

## Phiên bản hiện tại
`v1.3`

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

#### CR-BE-01 — Đồng bộ Bộ Đặc tả, Thiết kế Backend & ADR trước khi sửa code (`docs/`) *(Đã hoàn tất bản `v2.0`)*
- **Đồng bộ Sprint 1–4 (`docs/specs/sprint_1..4/*.md`, `docs/designs/sprint_1..4/backend/*.md`):**
  - Hoàn tất cập nhật toàn bộ 14 Spec + 14 BE Design lên phiên bản `v2.0` khớp 100% với 4 SSOT và [TECHNICAL_DEBT.md](../TECHNICAL_DEBT.md) (`TD-01..TD-07`, `PA 3`, `PA B`), gắn [Nhóm_18_Epic_User_story.md](../Nh%C3%B3m_18_Epic_User_story.md) làm cây tra cứu chuẩn.
  - Gỡ văn phong *code-first*, các thuật ngữ cũ và tham chiếu dead link khỏi thân Spec/Design; tách rạch ròi tài liệu Change Request với báo cáo lỗi lịch sử (`docs/bugs/`).
- **Cập nhật ADR & Sơ đồ điều hướng:** Đã ghi bổ sung `ADR-014` vào [DECISIONS.md](../backend_spec/DECISIONS.md) và đồng bộ [docs/backend_spec/README.md](../backend_spec/README.md) theo 5 vai trò.
- **Tối ưu `README` cấu trúc gọn nhẹ:** Đã rút gọn [backend/README.md](../../backend/README.md) và [README.md](../../README.md) về trạng thái tối giản (chỉ mô tả cây thư mục + mục đích, không liệt kê tên tệp con hay số đếm dễ lỗi thời); không viết lại README chi tiết cho tới khi hoàn tất mã nguồn toàn bộ Sprint 1–4.

#### CR-BE-02 — Chuẩn hóa 5 Vai trò RBAC & Giới hạn PII Kế toán (`NFR-011`, `US-30`, `US-31`, `US-23`)
- Cập nhật mô hình quyền trong [core/rbac_middleware.py](../../backend/app/core/rbac_middleware.py), [routers/roles.py](../../backend/app/routers/roles.py), [routers/users.py](../../backend/app/routers/users.py), [routers/audit_logs.py](../../backend/app/routers/audit_logs.py) và **`91`** điểm `require_roles(...)` trên toàn bộ router:
  - Tách quyền `ADMIN` (chỉ `/roles`, `/users*`, `/audit-logs`, `/system/*`) và **`BQT`** (căn hộ, hộ, nhân khẩu, biến động, tạm trú/vắng, phương tiện, duyệt miễn giảm, duyệt hồ sơ cư dân, báo cáo nhân khẩu, xem danh mục/kỳ thu/báo cáo).
  - Áp dụng hiệu lực đổi vai trò và khóa tài khoản ngay lập tức ở request kế tiếp (`AC-30.2`, `AC-30.4`), bổ sung kiểm tra `ROLE_TYPE_MISMATCH` và hỗ trợ `AuditLog` trả `username`, `user_full_name` ([routers/audit_logs.py](../../backend/app/routers/audit_logs.py)).
  - Thực thi `NFR-011` / `AC-23.5`: gỡ quyền `ACCOUNTANT` khỏi `GET /households/{id}/residents`, `GET /residents/{id}` và giới hạn `GET /search` ([routers/search.py](../../backend/app/routers/search.py)) khi vai trò là `ACCOUNTANT` (chỉ trả `HOUSEHOLD` theo mã căn/tên chủ hộ, `APARTMENT`, `FEE_TYPE`; **không** tra CCCD và **không** trả `RESIDENT`); mở quyền `GET /search` tìm theo `FEE_TYPE` (`AC-23.4`).

#### CR-BE-03 — Dọn kỹ thuật `main.py`, Ràng buộc ORM & Hệ thống Sao lưu (`US-45`, `US-46`)
- [app/main.py](../../backend/app/main.py): Gỡ 2 route kỹ thuật `/api/v1/test/admin-only`, `/api/v1/test/households/{household_id}` ([L191-L213](../../backend/app/main.py#L191-L213)) và gỡ mount trùng lần 2 của 14 router không tiền tố `/api/v1` ([L140-L168](../../backend/app/main.py#L140-L168)).
- [app/models/billing.py](../../backend/app/models/billing.py): Khớp `CR-DB-04` đặt `Invoice.billing_period_id` thành `nullable=False` ([L99-L102](../../backend/app/models/billing.py#L99-L102)), đồng bộ các cột mới ở `models/*.py`.
- [routers/system.py](../../backend/app/routers/system.py) & [services/backup_service.py](../../backend/app/services/backup_service.py): Triển khai **Phương án B (`PA B`)** — sao lưu ghi qua tệp tạm `.partial` + kiểm định `pg_restore --list` + tạo `.sha256` kèm scheduler cron `02:00` sáng (`retention_days >= 30`, `AC-45.1`); bổ sung `GET /system/backups/{id}`, `GET/PATCH /system/backup-policy`, `POST /system/backups/{id}/restore` thực hiện `createdb` + `pg_restore` vào CSDL đích độc lập (như `bluemoon_restored`, không `--clean` đè DB đang chạy), gọi `sync_document_counters` chống trùng số chứng từ (`AC-46.2`) và ghi `AuditLog` (`TD-07`).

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
- [routers/billing.py](../../backend/app/routers/billing.py): Bổ sung `cycle` & `due_date` bắt buộc ở `BillingPeriod`, áp dụng `PER_PERSON` đếm `THUONG_TRU`/`TAM_VANG` chưa xóa mềm, truyền `exemption_reason` & `credit_applied` cho `InvoiceItem` (giữ `fee_types.name` live-join theo `PA 3` / `TD-06`), tính `OVERDUE`/`days_overdue`, và triển khai xuất giấy báo `GET /invoices/{id}/notice` + `GET /billing-periods/{id}/notices` (`AC-47.1`).
- [routers/cashier.py](../../backend/app/routers/cashier.py) & [schemas/payment.py](../../backend/app/schemas/payment.py):
  - Cập nhật `InvoiceItem` & `DebtItem` trả đủ `credit_applied` với `outstanding = net_amount - credit_applied - paid_amount`; chuẩn hóa `Invoice.paid_amount` & `status` không cộng trùng `previous_debt`.
  - Sửa `cashier_search` kiểm tra/lọc hộ `ACTIVE`; gỡ chặn `409 PERIOD_CLOSED` tại `POST /payments/{id}/cancel` (`openapi.yaml` chỉ dùng `ALREADY_CANCELLED`, `CREDIT_ALREADY_APPLIED`; quy tắc sau chốt kỳ ghi ở `TD-03`), hỗ trợ `confirm_overpayment` (`OVERPAYMENT_CONFIRMATION_REQUIRED`, `AC-19.5`), tách kênh `ACCOUNTANT` chỉ `BANK_TRANSFER` + `note` (`D-03`, `AC-19.8`) và giữ quyền hủy riêng cho `ACCOUNTANT`.
- [routers/donations.py](../../backend/app/routers/donations.py): Chặn tạo đóng góp cho hộ không `ACTIVE`, bắt buộc `end_date` khi tạo chiến dịch (`ACTIVE`/`CLOSED`), bổ sung `reference_no` & quyền `GET /donations/{id}/receipt` (`DOC-02` phiếu đóng góp).

#### CR-BE-06 — Tách Thu hộ tiện ích (*Phương án A* — `US-38`, `US-39`)
- Cập nhật [routers/service_providers.py](../../backend/app/routers/service_providers.py) và tách mới router/service cho luồng thu hộ ngoài `billing_periods`:
  - Chuyển `utility-readings` & `provider-settlements` sang `billing_month`, hỗ trợ `tier_breakdown`, bổ sung `POST /provider-settlements`, hỗ trợ xuất báo cáo đối soát Excel/PDF (`AC-39.2`) và kiểm chuẩn `amount_remitted >= 0` (`ProviderSettlementReconcile`) khi `reconcile`.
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

### 3. Ngoài phạm vi, Dung sai Cài đặt & Tiêu chuẩn hoàn thành (`DoD`)
- **Ngoài phạm vi `v1.0`:** Không chỉnh sửa [frontend/](../../frontend/) (thuộc quyền `TV3`/`TV4`) hay tự ý sửa [01_schema.sql](../../database/01_schema.sql) (thuộc `TV5`); toàn bộ `7` hạng mục hoãn sang `v1.1` quản lý tập trung tại [TECHNICAL_DEBT.md](../TECHNICAL_DEBT.md) (`TD-01..TD-07`, bao gồm `PA 3` & `PA B`).
- **Cơ chế Dung sai & Phản hồi ngược khi Cài đặt (*Implementation Tolerance*):**
  - Tài liệu trong [docs/specs/](../specs/) và [docs/designs/](../designs/) định hướng cấu trúc logic và hành vi chuẩn theo 4 SSOT; trong quá trình lập trình **cho phép linh hoạt** đặt tên hàm/biến/file nội bộ hoặc tổ chức phân lớp service/router miễn bảo đảm đúng hành vi nghiệp vụ, ma trận RBAC 5 vai trò và hợp đồng [openapi.yaml](../openapi.yaml).
  - Nếu khi cài đặt hoặc chạy kiểm thử phát hiện điểm bất khả thi kỹ thuật, bế tắc dữ liệu hay sai lệch giữa [01_schema.sql](../../database/01_schema.sql) / [openapi.yaml](../openapi.yaml) với cây đặc tả (ví dụ khoảng trống `billing_periods.cycle` và `due_date NOT NULL` theo `CR-DB-04`), **tuyệt đối không gượng ép cài sai** — cần dừng xử lý điểm xung đột và ghi rõ phản hồi sai lệch (hoặc cập nhật bổ sung vào [TECHNICAL_DEBT.md](../TECHNICAL_DEBT.md) / ADR) để đồng bộ cây đặc tả trước khi nghiệm thu.
- **Tiêu chuẩn hoàn thành:** Mọi endpoint của [openapi.yaml](../openapi.yaml) (`132/132` operations, trừ các điểm đang chờ thống nhất phản hồi nếu phát sinh) được triển khai, `test_contract_drift.py` (2 chiều) và toàn bộ `pytest` chạy gộp pass 100% (kèm xác minh kịch bản cốt lõi trên PostgreSQL Docker), phản ánh trung thực kết quả vào `docs/tests/`, và qua Peer Review (`TV1` $\leftrightarrow$ `TV2`).

### 4. Ghi nhận sai lệch thực tế `CR-DB-01` & Quy ước Cài đặt Song song (`2026-12-15`)
Dù [CHANGE_REQUEST_DATABASE.md](./CHANGE_REQUEST_DATABASE.md) (`v1.1`, dòng 104) ghi nhận 5 điểm bổ sung nhỏ đã được xác nhận hoàn thiện, đối chiếu trực tiếp [01_schema.sql](../../database/01_schema.sql) và [002_align_ssot.sql](../../database/migrations/002_align_ssot.sql) trên nhánh `develop` (`079c054`) cho thấy **5 nhóm cột/ràng buộc sau chưa có trong SQL thực tế**:
1. `backup_jobs` ([01_schema.sql#L128-L138](../../database/01_schema.sql#L128-L138)): thiếu `job_type`, `trigger_type`, `source_backup_id`, `storage_location`, `expires_at` ([openapi.yaml#L5836-L5890](../openapi.yaml#L5836-L5890)).
2. `residents` ([01_schema.sql#L182-L205](../../database/01_schema.sql#L182-L205)): thiếu `no_cccd_reason`, `permanent_address` ([openapi.yaml#L6209-L6287](../openapi.yaml#L6209-L6287)).
3. `fee_types` ([01_schema.sql#L299-L317](../../database/01_schema.sql#L299-L317)): thiếu `is_mandatory` ([openapi.yaml#L6880-L6995](../openapi.yaml#L6880-L6995)).
4. `billing_periods` ([01_schema.sql#L381-L392](../../database/01_schema.sql#L381-L392)): thiếu `cycle`, và `due_date` vẫn đang nullable ([openapi.yaml#L7381-L7452](../openapi.yaml#L7381-L7452)).
5. `utility_subscriptions` ([01_schema.sql#L522-L533](../../database/01_schema.sql#L522-L533)) & `utility_bills` ([01_schema.sql#L535-L551](../../database/01_schema.sql#L535-L551)): thiếu `created_by`, `updated_at` trên `utility_subscriptions` và `package_name`, `consumption`, `tier_breakdown`, `updated_at` trên `utility_bills` ([openapi.yaml#L7758-L7915](../openapi.yaml#L7758-L7915)).

**Đã hợp nhất đồng bộ (`origin/develop @ fda0bf4`, PR #62):** `TV5` đã hoàn tất bổ sung đủ 5 nhóm cột/ràng buộc cùng trigger `snapshot_utility_bill()` vào [01_schema.sql](../../database/01_schema.sql) và [002_align_ssot.sql](../../database/migrations/002_align_ssot.sql); đồng thời siết `updateTemporaryStay` (`end_date > start_date`) trên [openapi.yaml](../openapi.yaml) khớp với DB `CHECK (end_date > start_date)`. Toàn bộ tầng ORM/API hiện đã đồng bộ 100% với CSDL để chạy kiểm thử cả SQLite và PostgreSQL.

---

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
Mã nguồn Backend hiện cài đặt `93/132` operations với mô hình 4 vai trò (`ADMIN` kiêm `BQT`), thu hộ gắn `billing_period_id`, `main.py` còn giữ `/api/v1/test/*` và mount trùng 14 router; các tài liệu Đặc tả/Thiết kế S1–3 theo bản cũ và cụm Sprint 4 đang trống.

#### Nội dung mới
Ban hành `CR-BE-01` làm căn cứ đồng bộ Spec/Design trước code, triển khai đầy đủ thay đổi hợp đồng và nghiệp vụ Backend theo bộ 4 SSOT cùng nâng cấp hạ tầng kiểm thử Unit/Integration.

### v1.1

#### Nội dung cũ
- `CR-BE-01 v1.0` được lập trước khi hoàn tất cập nhật toàn bộ `docs/specs/` & `docs/designs/`, trước khi tách [TECHNICAL_DEBT.md](../TECHNICAL_DEBT.md) (`TD-01..TD-07`) và chốt `PA 3`/`PA B`.

#### Nội dung mới
- Cập nhật trạng thái hoàn thành cho `CR-BE-01` docs (`v2.0` toàn bộ Sprint 1–4 + `ADR-014`), bổ sung chi tiết `PA B` (restore sang DB độc lập + `sync_document_counters`), `PA 3` (`TD-06`), `confirm_overpayment`, chỉnh điều kiện `ProviderSettlementReconcile.amount_remitted >= 0` khớp `openapi.yaml` và gắn liên kết [TECHNICAL_DEBT.md](../TECHNICAL_DEBT.md).

### v1.2

#### Nội dung cũ
- `CR-BE-01` chưa quy định cơ chế dung sai khi phát hiện sai lệch trong lúc cài đặt mã nguồn và chưa đưa quy ước rút gọn cấu trúc README vào phạm vi thay đổi.

#### Nội dung mới
- Bổ sung **Cơ chế Dung sai & Phản hồi ngược khi Cài đặt** tại Mục 3 để tránh gượng ép cài sai khi gặp mâu thuẫn giữa cây đặc tả với CSDL/nghiệp vụ thực tế; bổ sung hạng mục tối ưu [backend/README.md](../../backend/README.md) và [README.md](../../README.md) về dạng cây thư mục gọn nhẹ chống lỗi thời.

### v1.3

#### Nội dung cũ
- `CR-BE-01` mới nêu điều kiện tiên quyết theo trạng thái văn bản của `CR-DB-01 v1.1` và mới ví dụ `billing_periods.cycle`/`due_date`, chưa ghi nhận đầy đủ danh sách 5 nhóm cột/ràng buộc còn thiếu trên [01_schema.sql](../../database/01_schema.sql) tại mốc khởi công Backend.

#### Nội dung mới
- Bổ sung Mục 4 ghi nhận chi tiết 5 nhóm cột/ràng buộc chưa hiện diện trên [01_schema.sql](../../database/01_schema.sql) & [002_align_ssot.sql](../../database/migrations/002_align_ssot.sql) tại thời điểm `develop @ 079c054`, đồng thời chốt quy ước Backend triển khai song song trên ORM/API như đã có đủ 5 điểm này theo [openapi.yaml](../openapi.yaml) trong khi `TV5` hoàn tất phần SQL.
