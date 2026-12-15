# Sprint 3 Backlog

## Phiên bản hiện tại
v1.1

## Nội dung

### Phân đoạn Sprint
- **Giai đoạn theo kế hoạch tổng thể**: Sprint 3 (`16/11/2026 - 27/11/2026`, `2 tuần`, gắn mốc `First UAT 30/11–02/12`) theo đúng phân bổ 4 Sprint trong [Plan.pdf](../Plan.pdf) và [PRODUCT_BACKLOG.md](../PRODUCT_BACKLOG.md).
- **Quy mô cam kết**: `15 User Story – 46 SP` (`US-07`, `US-08`, `US-09`, `US-10`, `US-11`, `US-33`, `US-34`, `US-18`, `US-19`, `US-39`, `US-20`, `US-21`, `US-22`, `US-40`, `US-41`; bảng tổng hợp trong `Plan.pdf` / `PRODUCT_BACKLOG.md` ghi `46 SP`, tổng cộng từng US trong backlog là `47 SP`).
- **Quy trình thực thi lai Waterfall–Agile**: Xây dựng giao diện Frontend Sprint 3 (`07/12/2026`: `0855047`..`2ce5c37`), triển khai Backend và bộ test (AuthorDate `12/12/2026`: `23ea199`..`85a0352`), khắc phục lỗi tích hợp liên tiếp 4 đợt (2 đợt BE AuthorDate `12/12`, 1 đợt QA FE `12/12`, 1 đợt gỡ `provider_id: null` + làm mới công nợ `13/12`, merge PR #57 `d7600c2` ngày `14/12/2026`), và hoàn tất Đặc tả, Thiết kế Backend/Frontend, Báo cáo lỗi (4 đợt) cùng Báo cáo kiểm thử Sprint 3.

### Mục tiêu Sprint
Hoàn thiện toàn bộ các nghiệp vụ vận hành dân cư nâng cao và chuỗi thu tiền thực tế tại chung cư: ghi nhận biến động cư trú, tạm trú/tạm vắng kèm cảnh báo hết hạn `<= 15` ngày, cổng thông tin cư dân tự phục vụ và quy trình xét duyệt chỉnh sửa hồ sơ, quản lý đối soát nhà cung cấp thu hộ, quầy thu ngân gạch nợ ACID chống trùng `Idempotency-Key`, sinh biên lai PDF `DOC-02` có dấu chìm `BẢN SAO`, báo cáo công nợ `JSON`/`XLSX`/`PDF`, hủy biên lai sai có kiểm toán, và quỹ vận động đóng góp tự nguyện bảo mật riêng tư.

### Cổng nghiệm thu
- Hoàn thành tiêu chí nghiệm thu thực tế của 15 User Story thuộc 6 cụm tính năng Sprint 3 (`RESIDENCY_STAYS`, `POLICE_REPORT`, `RESIDENT_PORTAL_PROFILE`, `SERVICE_PROVIDERS`, `CASHIER_RECEIPTS_DEBTS`, `DONATIONS`), trong đó ghi nhận trung thực hiện trạng `US-11` đã đáp ứng truy xuất biến động `GET /residents/{id}/events` kèm mẫu in trình duyệt nhưng chưa tách endpoint máy chủ xuất gộp `DOC-03` Excel/PDF.
- Toàn bộ 6 bộ kiểm thử tự động Backend Sprint 3 (`90` ca kiểm thử trên SQLite `:memory:`) đạt `90 passed, 1 warning`; kiểm tra `test_contract_drift.py` (`2 passed`), `npx tsc --noEmit` (`0` lỗi) và `oxlint` (`0` lỗi, `43` cảnh báo) đạt yêu cầu.
- Khắc phục triệt để 4 đợt báo cáo lỗi (`BUG_SPRINT_3_ROUND_1..4.md`), đảm bảo khóa dòng PostgreSQL đúng chuẩn (`with_for_update(of=...)`), đồng bộ bù trừ `Invoice.credit_applied` qua `compute_item_credit_breakdowns`, giữ snapshot `print_count` khi xuất PDF và bảo mật IDOR `404` cho mọi endpoint `/portal/*`.

### Danh sách hạng mục

#### S3-TSK-01

##### User Story liên quan
`US-07`, `US-08`, `US-09`, `US-10`, `US-11`

##### Vai trò thực hiện
Backend Developer, Frontend Developer

##### Đầu ra cần đạt
Hoàn thiện mô hình `TemporaryResidence`, `TemporaryAbsence`, `ResidencyEvent`; endpoint biến động cư trú `/residents/{id}/events` (với chốt chặn hộ `INACTIVE`, nhân khẩu `DA_QUA_DOI`, chuyển trạng thái `TRO_VE` và Chủ hộ `CANNOT_DELETE_HEAD`); router `/temporary-stays*` (`expiring <= 15 ngày`, `end`, kiểm tra occupancy hộ khác) và `/temporary-absences*` (`return` khôi phục `THUONG_TRU`); tách `with_for_update()` khỏi `joinedload`; giao diện `/temporary-stays` (`TemporaryStaysPage.tsx`), mở rộng modal + in lịch sử biến động trên `ResidentsPage.tsx` (ẩn nút với dòng đã xóa mềm `is_deleted = true`).

##### Trạng thái thực hiện
Hoàn thành theo phạm vi triển khai đến `HEAD` (`84eb6d0`, `23ea199`, `28c1d4a`, `3b951db`; ghi nhận `US-11` chưa có endpoint xuất tệp gộp `DOC-03`).

#### S3-TSK-02

##### User Story liên quan
`US-33`, `US-34`

##### Vai trò thực hiện
Backend Developer, Frontend Developer

##### Đầu ra cần đạt
Hoàn thiện mô hình `ProfileChangeRequest`, router `portal.py` xác định hộ trực tiếp từ JWT token (chống IDOR `404`), whitelist trường được đề xuất, chặn tự gán/gỡ `'CHỦ HỘ'` qua `_is_head_relationship`, chặn hộ `INACTIVE` và nhân khẩu ngoài `THUONG_TRU`/`TAM_VANG`, phê duyệt cập nhật dữ liệu gốc ACID kèm `AuditLog` hoặc từ chối có `reject_reason`; giao diện `/portal` (`PortalPage.tsx`) và `/admin/change-requests` (`ChangeRequestsReviewPage.tsx`).

##### Trạng thái thực hiện
Hoàn thành (`140d0b3`, `2ce5c37`, `38e171b`, `28c1d4a`, `3b951db`).

#### S3-TSK-03

##### User Story liên quan
`US-39`

##### Vai trò thực hiện
Backend Developer, Frontend Developer

##### Đầu ra cần đạt
Hoàn thiện `ServiceProvider`, `ProviderSettlement`, router `service_providers.py` tự động đồng bộ `total_collected` từ `InvoiceItem` thu hộ tính cả tiền mặt lẫn `credit_applied` FIFO qua `compute_pass_through_collections`, xác nhận đối soát `RECONCILED` (chống `ALREADY_RECONCILED`), cập nhật kiểm tra `provider.is_active` và cho phép gỡ `provider_id: null` trên `PATCH /fee-types/{id}` + `openapi.yaml`; hoàn thiện `/service-providers` (`ServiceProvidersPage.tsx`) và liên kết `activeProviders` trên `FeeCatalogPage.tsx`.

##### Trạng thái thực hiện
Hoàn thành (`1f5b297`, `1b5328e`, `eaf7ddd`, `3b951db`, `ad9f935`).

#### S3-TSK-04

##### User Story liên quan
`US-18`, `US-19`, `US-20`, `US-21`, `US-22`

##### Vai trò thực hiện
Backend Developer, Frontend Developer

##### Đầu ra cần đạt
Hoàn thiện `DocumentCounter` (`BL00000001`), `Payment`, `PaymentAllocation`, `credit_allocation.py` (`compute_item_credit_breakdowns`), quầy thu `cashier.py` (tìm kiếm hộ FIFO, bắt buộc `Idempotency-Key` `8..100` ký tự, khóa dòng `with_for_update(of=...)`, gạch nợ tự động/thủ công, `OVERPAYMENT` ledger, hủy biên lai `ADMIN`/`ACCOUNTANT` kiểm tra `CREDIT_ALREADY_APPLIED` và `PERIOD_CLOSED`, xuất PDF `DOC-02` `receipt_pdf.py` giữ khóa tăng `print_count` và đóng dấu `BẢN SAO`), báo cáo nợ đọng `reports.py`/`debt_report.py` (`json`/`xlsx`/`pdf`), mở `expose_headers` CORS, và giao diện `/cashier` (`CashierPage.tsx`) ưu tiên đồng bộ mã căn/mã hộ sau hủy.

##### Trạng thái thực hiện
Hoàn thành (`0855047`, `7f0ba96`, `d87f8ca`, `34bddd7`, `b99d0e5`, `eaf7ddd`, `28c1d4a`, `05e1ba3`, `3b951db`, `33ac191`).

#### S3-TSK-05

##### User Story liên quan
`US-40`, `US-41`

##### Vai trò thực hiện
Backend Developer, Frontend Developer

##### Đầu ra cần đạt
Hoàn thiện `DonationCampaign`, `Donation`, router `donations.py` tách biệt hoàn toàn quỹ tự nguyện khỏi công nợ bắt buộc, sinh mã phiếu `QT00000001` có bọc `IntegrityError`, hủy phiếu không xóa cứng, thêm `GET /portal/donation-campaigns` chỉ trả tổng hợp bảo mật riêng tư hộ (`WL-026`); hoàn thiện `/donations` (`DonationsPage.tsx`, in phiếu `QT...` qua `createPortal`) và tab `campaigns` trên `PortalPage.tsx`.

##### Trạng thái thực hiện
Hoàn thành (`b57e9d4`, `85a0352`, `05e1ba3`).

#### S3-TSK-06

##### User Story liên quan
`US-07`, `US-08`, `US-09`, `US-10`, `US-11`, `US-33`, `US-34`, `US-18`, `US-19`, `US-39`, `US-20`, `US-21`, `US-22`, `US-40`, `US-41`

##### Vai trò thực hiện
QA Agent, Backend Developer, Frontend Developer

##### Đầu ra cần đạt
Thực thi 6 bộ kiểm thử Backend Sprint 3 (`90` ca kiểm thử đạt `passed`), đối chiếu `test_contract_drift.py` (`2 passed`), kiểm tra tĩnh Frontend (`tsc`, `oxlint`), rà soát 4 đợt lỗi tích hợp BE/FE/OpenAPI (`BUG_SPRINT_3_ROUND_1..4.md`) và tổng hợp báo cáo kiểm thử `TEST_SPRINT_3.md`.

##### Trạng thái thực hiện
Hoàn thành.

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
Chưa có Sprint 3 Backlog chi tiết tách riêng theo cấu trúc 4 Sprint của `Plan.pdf`.

#### Nội dung mới
Khởi tạo Sprint 3 Backlog cho `15 User Story – 46 SP` (`16/11/2026 - 27/11/2026`, mốc `First UAT 30/11–02/12`) theo [Plan.pdf](../Plan.pdf) và [PRODUCT_BACKLOG.md](../PRODUCT_BACKLOG.md).

### v1.1

#### Nội dung cũ
Chưa ghi nhận các bản sửa lỗi đồng bộ `credit_applied`, khóa PostgreSQL `with_for_update`, giữ snapshot PDF, bảo vệ trạng thái cư trú/Portal, gỡ `provider_id: null` và các đợt sửa QA Frontend (`12–13/12/2026`).

#### Nội dung mới
Cập nhật đầy đủ lịch sử commit từ `0855047` đến `33ac191`, ghi chú mốc AuthorDate/CommitterDate, tổng SP chi tiết (`47 SP` so với bảng `46 SP`), phạm vi đáp ứng thực tế `US-11`, danh sách 4 đợt lỗi (`BUG_SPRINT_3_ROUND_1..4.md`), kết quả `90/90` ca kiểm thử Sprint 3 và kiểm tra tĩnh Frontend + `test_contract_drift.py`.
