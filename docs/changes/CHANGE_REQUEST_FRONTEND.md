# Yêu cầu Thay đổi Frontend & Thiết kế Giao diện (CR-FE-01)

> **TRẠNG THÁI: ĐÃ THỰC THI & HẾT HIỆU LỰC (LƯU TRỮ BẰNG CHỨNG CR).** Nội dung dưới đây được giữ nguyên làm lịch sử thay đổi (`CR-DB-01` / `CR-BE-01` / `CR-FE-01`); không dùng làm đặc tả hiện hành. SSOT mới nhất: `docs/openapi.yaml`, `database/01_schema.sql`, `docs/specs/`, `docs/designs/`.

## Phiên bản hiện tại
`v1.2`

---

## Nội dung

### 1. Thông tin chung & Bản chất thay đổi
- **Mã hồ sơ:** `CR-FE-01` (`spec-delta` / Yêu cầu thay đổi Frontend)
- **Ngày lập:** `2026-12-15` | **Baseline đối chiếu:** nhánh `develop @ ae0f753`
- **Tài liệu nguồn (4 SSOT ưu tiên cao nhất):** [Nhóm_18_Epic_User_story.xlsx](../Nh%C3%B3m_18_Epic_User_story.xlsx), [Plan.pdf](../Plan.pdf), [PRODUCT_BACKLOG.md](../PRODUCT_BACKLOG.md) (`v3.1`), [openapi.yaml](../openapi.yaml) (`103` paths / `132` operations)
- **Phạm vi tác động:** [frontend/src/](../../frontend/src/) (từ `App.tsx`, `types/index.ts`, `api/index.ts`, `Sidebar.tsx`, `Header.tsx` đến các màn hình trong `pages/` & `components/`) và [docs/designs/sprint_*/frontend/](../designs/).
- **Người đề xuất:** Backend Developer (`TV1`)
- **Người thực hiện:** Frontend Developer (`TV3`, `TV4`) — thực hiện trên nhánh `feat/US-xx-frontend-...` hoặc `fix/US-xx-frontend-...` độc lập với nhánh Backend theo [AGENTS.md](../../AGENTS.md) / [CONTRIBUTING.md](../../CONTRIBUTING.md).
- **Người review chéo:** Frontend Developer (`TV3` $\leftrightarrow$ `TV4`)
- **Loại hồ sơ:** **Yêu cầu thay đổi nâng cấp đồng bộ (`Change Request`)** — không phải báo cáo lỗi (`Bug Report`), do giao diện hiện tại được xây dựng theo hợp đồng cũ (4 vai trò gộp `ADMIN`/`BQT`, chưa tách thu hộ tiện ích *Phương án A*, chưa có giao diện cho các API Sprint 4 và phần bổ sung của `openapi.yaml`).

---

### 2. Phạm vi thay đổi chi tiết trên `frontend/` & `docs/designs/*/frontend/`

#### CR-FE-01 — Cập nhật Tài liệu Thiết kế Giao diện (*Design-Before-Code*) *(Đã hoàn tất bản `v2.0`)*
- **Sprint 1–4 (`docs/designs/sprint_1..4/frontend/*.md`):** Đã cập nhật hoàn chỉnh toàn bộ 14 tài liệu thiết kế Frontend lên phiên bản `v2.0` đồng bộ 100% với 4 SSOT (5 vai trò `BQT`/`ADMIN`, chỉ giữ thao tác *Ngừng áp dụng* theo `No Hard Delete` cho `US-13`, chuyển nhượng 1 bước, Import Preview 2 bước, ẩn PII với `ACCOUNTANT`, luồng duyệt miễn giảm `US-16`, tách thu hộ tiện ích *Phương án A*, hướng dẫn vận hành phục hồi `PA B` và bộ màn hình Sprint 4).
- Đã gỡ toàn bộ chi tiết *code-first* (tên biến state React, số dòng code, mốc commit) và chuẩn hóa thuật ngữ SSOT.
- **Tối ưu [frontend/README.md](../../frontend/README.md) gọn nhẹ chống lỗi thời:** Hiện tệp đang ở trạng thái lỗi thời nặng (ghi `4` vai trò, gán sai tuyến/quyền và bảng màn hình cũ). Yêu cầu `Frontend Developer (TV3, TV4)` chuyển [frontend/README.md](../../frontend/README.md) về bản tối giản (**chỉ giữ cây thư mục theo mục đích, lệnh chạy & liên kết SSOT** — bỏ bảng chi tiết màn hình/route cho tới khi hoàn tất cài đặt toàn bộ Frontend Sprint 1–4).

#### CR-FE-02 — Áp dụng Ma trận Phân quyền 5 Vai trò & Quy tắc Riêng tư `NFR-011` (`US-31`, `US-23`)
- [frontend/src/types/index.ts](../../frontend/src/types/index.ts): Mở rộng `RoleCode` từ `ADMIN | ACCOUNTANT | TREASURER | RESIDENT` sang **`ADMIN | BQT | ACCOUNTANT | TREASURER | RESIDENT`**.
- [frontend/src/App.tsx](../../frontend/src/App.tsx), [Sidebar.tsx](../../frontend/src/components/layout/Sidebar.tsx), [Header.tsx](../../frontend/src/components/layout/Header.tsx), [AuthContext.tsx](../../frontend/src/context/AuthContext.tsx) & [UsersManagementPage.tsx](../../frontend/src/pages/admin/UsersManagementPage.tsx):
  - Rà soát **`43`** vị trí kiểm tra `'ADMIN'` để phân tách đúng thẩm quyền giữa `ADMIN` và `BQT`:
    - `ADMIN`: chỉ truy cập `/admin/users`, `/admin/audit-logs`, `/admin/backups` (ẩn khỏi menu nghiệp vụ căn hộ/nhân khẩu/tạm trú/duyệt hồ sơ/tài chính).
    - `BQT`: giữ toàn quyền tuyến `/apartments`, `/residents`, `/temporary-stays`, `/vehicles`, `/admin/change-requests` (cân nhắc giữ route alias hoặc route `/change-requests` phù hợp `RoleRoute(['BQT'])`), `/dashboard`, đồng thời xem được `/fee-catalog`, `/fee-exemptions` (và nút **Phê duyệt / Thu hồi** miễn giảm), `/billing`, `/service-providers`, `/donations`, `/reports/*`.
    - `ACCOUNTANT`: giữ xem `/apartments`, `/vehicles`, thao tác phí/miễn giảm (chỉ lập đề xuất, **ẩn** nút Phê duyệt/Thu hồi), kỳ thu, đối soát, quầy thu ngân (chỉ tab chuyển khoản, xem/hủy biên lai, in biên lai CK — **ẩn/chặn** thao tác thu tiền mặt), quỹ đóng góp, `/dashboard` (chế độ chỉ số tài chính).
  - Thực thi `NFR-011` trên UI cho `ACCOUNTANT`: ẩn/không gọi endpoint chi tiết nhân khẩu chứa CCCD (xem mục hộ tại `/apartments` không mở modal danh sách nhân khẩu chi tiết; không mở `/residents`; trên `Header.tsx` thanh tìm kiếm Omnibox của `ACCOUNTANT` chỉ hiển thị `HOUSEHOLD`, `APARTMENT`, `FEE_TYPE`, không hiển thị `RESIDENT`).

#### CR-FE-03 — Cập nhật TypeScript Models & `ApiClient` ([types/index.ts](../../frontend/src/types/index.ts), [api/index.ts](../../frontend/src/api/index.ts))
- Cập nhật các interface/payload đổi theo `openapi.yaml`:
  - `Apartment` / `ApartmentCreate`: thêm `address`.
  - `HouseholdTransferRequest` (`new_household`, `effective_date`, `reason`), `HouseholdDeactivate` (`confirm_with_debt`, `confirm_with_balance`).
  - `Resident` (`no_cccd_reason`, `permanent_address`), `ResidencyEventCreate` (`reason` bắt buộc, bỏ `TRO_VE`), `TemporaryStayCreate` (`cccd` nullable, `no_cccd_reason`), `TemporaryAbsence` (`status` thêm `'EXPIRED'`).
  - `VehicleCreate` / `VehicleUpdate`: `plate_number` tùy chọn/nullable cho `BICYCLE`, `brand`/`color` nullable.
  - `FeeType` (`is_mandatory`), `FeeRateCreate` / `FeeRate` (`unit_price` nullable + `tier_rates`), `ExemptionCreate` (`decision_no` bắt buộc, `valid_to` nullable), `FeeExemption` (`status` thêm `'PENDING'`/`'EXPIRED'`, `approved_at`, `revoked_*`).
  - `InvoiceItem` & `DebtItem` (bổ sung `credit_applied`, `exemption_reason`; `outstanding = net_amount - credit_applied - paid_amount`).
  - `CashierHousehold` (bổ sung `total_utility_debt`, `unpaid_utility_bills` tách khỏi `total_debt`).
  - `DonationCampaign` (`end_date` bắt buộc, `status`: `ACTIVE`/`CLOSED`), `Donation` (`reference_no`, `print_count`).
- Bổ sung phương thức gọi API mới trong `ApiClient`: `previewImportExcel`, `approveExemption`, `listHouseholdEvents`, `updateTemporaryStay`, `updateTemporaryAbsence`, cụm `/utility-subscriptions*`, `/utility-bills*`, `/utility-payments*`, `/provider-settlements` (`billing_month`), `getInvoiceNoticePdf`, `exportBillingPeriodNotices`, `getDonationReceipt`, `/portal/invoices*`, `/portal/payments`, `/portal/donations*`, `/portal/utility-*`, `/portal/change-requests/evidence`, `/dashboard`, `/reports/{revenue,demographics,residency,donation-settlements}`, `/system/backup-policy`, `/system/backups/{id}`, `/system/backups/{id}/restore`.

#### CR-FE-04 — Cập nhật Màn hình Căn hộ, Hộ, Nhân khẩu, Nhập Excel, Tạm trú & Xe
- [ApartmentsPage.tsx](../../frontend/src/pages/apartments/ApartmentsPage.tsx): Bổ sung ô `address` khi tạo/sửa căn hộ; cập nhật modal **Chuyển nhượng căn hộ** sang luồng 1 bước (`HouseholdTransferNewHousehold` nhập luôn thông tin hộ mới + chủ hộ + ngày hiệu lực, hiển thị `resident_account` trả về); cập nhật luồng **Ngừng quản lý hộ** xử lý cảnh báo xác nhận `confirm_with_balance` bên cạnh `confirm_with_debt`.
- [ResidentsPage.tsx](../../frontend/src/pages/residents/ResidentsPage.tsx): Bổ sung `no_cccd_reason` (trẻ nhỏ), `permanent_address`; bắt buộc nhập `reason` khi ghi nhận biến động và không hiển thị tùy chọn `TRO_VE` trực tiếp trong modal biến động thường trú; bổ sung xem lịch sử biến động cấp hộ (`GET /households/{id}/events`) và nút xuất báo cáo Công an `DOC-03` (`/reports/residency`).
- [ExcelImportModal.tsx](../../frontend/src/components/common/ExcelImportModal.tsx): Nâng cấp thành **quy trình 2 bước** (`Tải lên & Xem trước` qua `POST /import/excel/preview` hiển thị bảng dữ liệu hợp lệ + lỗi từng dòng $\rightarrow$ `Xác nhận nhập` qua `POST /import/excel` theo `AC-04.1`).
- [TemporaryStaysPage.tsx](../../frontend/src/pages/residents/TemporaryStaysPage.tsx): Cho phép để trống `cccd` kèm nhập `no_cccd_reason` (`D-08`), thêm thao tác gia hạn/chỉnh sửa (`PATCH /temporary-stays/{id}` và `PATCH /temporary-absences/{id}`), hiển thị trạng thái `EXPIRED` và badge `is_overdue` / `days_overdue`.
- [VehiclesPage.tsx](../../frontend/src/pages/vehicles/VehiclesPage.tsx): Khi chọn loại xe `BICYCLE`, không bắt buộc nhập `plate_number` (`AC-36.3`).

#### CR-FE-05 — Cập nhật Danh mục Phí, Miễn giảm & Kỳ thu
- [FeeCatalogPage.tsx](../../frontend/src/pages/billing/FeeCatalogPage.tsx): Bổ sung trường `is_mandatory` khi tạo/hiển thị khoản thu; nâng cấp `RatesModal` cho phép chuyển giữa đơn giá cố định (`unit_price`) và **biểu giá bậc thang (`tier_rates`)** cho khoản thu tiện ích (`AC-38.3`).
- [FeeExemptionsPage.tsx](../../frontend/src/pages/billing/FeeExemptionsPage.tsx): Bắt buộc `decision_no` khi tạo đề xuất miễn giảm; hiển thị trạng thái `PENDING`, `ACTIVE`, `EXPIRED`, `REVOKED`; phân tách quyền hành động (`ACCOUNTANT` tạo đề xuất `PENDING`, `BQT` bấm **Phê duyệt** hoặc **Thu hồi** kèm `reason`).
- [BillingPage.tsx](../../frontend/src/pages/billing/BillingPage.tsx): Bổ sung `cycle` kỳ thu; cập nhật chi tiết hóa đơn hiển thị `credit_applied` và `exemption_reason` từng dòng; tách tab/luồng chỉ số tiện ích `utility-readings` sang chọn `billing_month` (không phụ thuộc `billing_period_id`); bổ sung nút tải PDF giấy báo `GET /invoices/{id}/notice` và xuất hàng loạt `GET /billing-periods/{id}/notices` (`US-47`).

#### CR-FE-06 — Tách Thu hộ tiện ích (*Phương án A*), Quầy thu ngân & Quỹ tự nguyện
- [ServiceProvidersPage.tsx](../../frontend/src/pages/billing/ServiceProvidersPage.tsx): Quản lý kỳ đối soát theo `billing_month` (bổ sung nút tạo bản ghi đối soát `POST /provider-settlements`), bổ sung giao diện quản lý gói cước cố định `/utility-subscriptions` và tạo/theo dõi hóa đơn thu hộ `/utility-bills` tách khỏi kỳ thu bắt buộc.
- [CashierPage.tsx](../../frontend/src/pages/cashier/CashierPage.tsx):
  - Hiển thị công nợ bắt buộc từng khoản có trừ `credit_applied` (`DebtItem.credit_applied`) và tách riêng khối/tab **Thu hộ tiện ích** (`total_utility_debt`, `unpaid_utility_bills`, ghi nhận `/utility-payments` kèm `Idempotency-Key`, hủy và in biên lai thu hộ `BẢN SAO`).
  - Cho phép `ACCOUNTANT` sử dụng nút in biên lai (`US-20`), gỡ nút hủy khỏi `TREASURER` (`AC-22.2`), bổ sung hộp thoại xác nhận thanh toán vượt phải nộp (`confirm_overpayment` khi `409 OVERPAYMENT_CONFIRMATION_REQUIRED`, `AC-19.5`), bỏ chặn `PERIOD_CLOSED` cũ (`TD-03`) và xử lý thông báo `409 CREDIT_ALREADY_APPLIED` / `409 ALREADY_RECONCILED`.
- [DonationsPage.tsx](../../frontend/src/pages/donations/DonationsPage.tsx): Bắt buộc nhập `end_date` khi tạo đợt vận động (`ACTIVE`/`CLOSED`), thêm trường `reference_no` khi ghi nhận đóng góp, và bổ sung nút tải/in phiếu xác nhận PDF `DOC-02` (`GET /donations/{id}/receipt`).

#### CR-FE-07 — Hoàn thiện Giao diện Sprint 4 (`DashboardPage`, `PortalPage`, `SystemBackupPage`, Báo cáo)
- [DashboardPage.tsx](../../frontend/src/pages/dashboard/DashboardPage.tsx): Chuyển từ gọi rời 7 API thống kê hiện tại sang dùng `GET /dashboard` (tự thích ứng giao diện theo `BQT` đầy đủ chỉ số/biểu đồ/cảnh báo hết hạn vs `ACCOUNTANT` chỉ xem chỉ số tài chính theo `AC-43.3`); bổ sung luồng/màn hình xem & xuất Excel/PDF cho các báo cáo `/reports/revenue` (3 luồng thu), `/reports/demographics` (`BQT`), `/reports/residency` (`DOC-03`), và `/reports/donation-settlements` (`US-42`).
- [PortalPage.tsx](../../frontend/src/pages/portal/PortalPage.tsx):
  - Hiển thị thêm `temporary_stays`, `temporary_absences`, `residency_events` từ `GET /portal/household` (`AC-33.1`); hỗ trợ tải tệp minh chứng lên `/portal/change-requests/evidence` khi gửi đề nghị sửa hồ sơ (`US-34`).
  - Bổ sung các tab/khối tài chính cư dân (`US-35`, `US-41`, `US-47`): danh sách/chi tiết giấy báo & tải notice PDF (`/portal/invoices*`), lịch sử thanh toán (`/portal/payments`), chỉ số/hóa đơn/thanh toán/biên lai thu hộ tiện ích (`/portal/utility-*`), lịch sử & phiếu xác nhận đóng góp tự nguyện (`/portal/donations*`).
- [SystemBackupPage.tsx](../../frontend/src/pages/admin/SystemBackupPage.tsx): Bổ sung form cấu hình chính sách sao lưu định kỳ (`GET/PATCH /system/backup-policy`), xem chi tiết job (`GET /system/backups/{id}`) và thao tác khôi phục bản sao lưu (`POST /system/backups/{id}/restore` theo `PA B` — hiển thị rõ vị trí CSDL phục hồi độc lập để quản trị viên chuyển kết nối `DATABASE_URL`, `TD-07`).

---

### 3. Ngoài phạm vi, Dung sai Cài đặt & Tiêu chuẩn hoàn thành (`DoD`)
- **Ngoài phạm vi `v1.0`:** Không tự ý thay đổi [docs/openapi.yaml](../openapi.yaml); toàn bộ `7` hạng mục nợ kỹ thuật hậu Sprint 4 (`v1.1`) tham chiếu tập trung tại [TECHNICAL_DEBT.md](../TECHNICAL_DEBT.md) (`TD-01..TD-07`, bao gồm `PA 3` & `PA B`).
- **Cơ chế Dung sai & Phản hồi ngược khi Cài đặt (*Implementation Tolerance*):**
  - Tài liệu trong [docs/designs/sprint_1..4/frontend/](../designs/) định hướng cấu trúc màn hình và luồng người dùng theo 4 SSOT; trong lúc lập trình **cho phép linh hoạt** đặt tên file component/page/hook và tách thành phần UI nội bộ miễn bảo đảm đúng luồng nghiệp vụ, ẩn/hiện theo đúng RBAC 5 vai trò và khớp payload/response tại [openapi.yaml](../openapi.yaml).
  - Nếu trong quá trình tích hợp API thực tế phát hiện bất hợp lý ở cây đặc tả/thiết kế UI hoặc sai lệch hợp đồng, **không xử lý đối phó/gượng ép** mà ghi nhận phản hồi ngược lại cho nhóm để cập nhật đồng bộ tài liệu trước khi chốt.
- **Tiêu chuẩn hoàn thành:** `npx tsc --noEmit` đạt `0` lỗi, `npm run lint` (`oxlint`) đạt `0` errors, không còn route/nút bấm sai thẩm quyền theo Ma trận phân quyền 5 vai trò trong `openapi.yaml`, giữ vững `No Hard Delete` trên UI (`US-13` chỉ có thao tác Ngừng áp dụng), giữ [frontend/README.md](../../frontend/README.md) ở mức gọn nhẹ, và qua Peer Review (`TV3` $\leftrightarrow$ `TV4`).

---

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
Chưa có hồ sơ yêu cầu thay đổi tách riêng; giao diện Frontend hiện cài đặt `16` màn hình nghiệp vụ theo mô hình 4 vai trò (`ADMIN` kiêm `BQT`), chưa tách thu hộ *Phương án A*, chưa có UI xem trước Import Excel và các luồng báo cáo/Cổng cư dân Sprint 4.

#### Nội dung mới
Ban hành `CR-FE-01` làm căn cứ trung gian để `Frontend Developer (TV3, TV4)` cập nhật đồng bộ tài liệu thiết kế FE và mã nguồn React/TypeScript theo bộ 4 SSOT.

### v1.1

#### Nội dung cũ
- `CR-FE-01 v1.0` được lập trước khi hoàn thành bộ thiết kế Frontend `v2.0` và tách [TECHNICAL_DEBT.md](../TECHNICAL_DEBT.md) (`TD-01..TD-07`).

#### Nội dung mới
- Cập nhật trạng thái hoàn tất thiết kế giao diện Sprint 1–4 (`v2.0`), bổ sung xác nhận `PA B` trên màn hình sao lưu (`TD-07`), hộp thoại xác nhận `confirm_overpayment`, giữ nguyên quy tắc `No Hard Delete` (`US-13`) và gắn liên kết [TECHNICAL_DEBT.md](../TECHNICAL_DEBT.md).

### v1.2

#### Nội dung cũ
- `CR-FE-01` chưa có cơ chế dung sai/phản hồi ngược khi lập trình giao diện và chưa đưa nhiệm vụ tối ưu [frontend/README.md](../../frontend/README.md) về dạng gọn nhẹ chống lỗi thời.

#### Nội dung mới
- Bổ sung nhiệm vụ chuyển [frontend/README.md](../../frontend/README.md) về dạng cây thư mục gọn nhẹ cho `TV3/TV4` và quy định **Cơ chế Dung sai & Phản hồi ngược khi Cài đặt** tại Mục 3.
