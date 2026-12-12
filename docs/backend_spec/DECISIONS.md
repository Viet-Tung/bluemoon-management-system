# Nhật ký Quyết định Kiến trúc & Nghiệp vụ Backend (ADR — Append-Only)

> **Quy tắc bất biến:** Chỉ **nối thêm** mục `ADR-xxx` mới ở cuối file; tuyệt đối không sửa nội dung các quyết định cũ đã chốt. Khi thay đổi quyết định, ghi một mục mới ghi rõ `Thay thế: ADR-xxx`.

---

## ADR-001 — Ràng buộc CCCD khi cư dân bước qua tuổi 14 (`PATCH /residents/{id}`)
- **Ngữ cảnh:** Quy định yêu cầu cư dân $\ge 14$ tuổi phải có số CCCD. DB không đặt `CHECK` động theo thời gian (`CURRENT_DATE - date_of_birth`), nên cư dân tạo lúc $\le 13$ tuổi (`cccd = NULL`) đến sinh nhật 14 tuổi sẽ trở thành "chờ bổ sung CCCD".
- **Quyết định:** Tầng ứng dụng chỉ bắt buộc CCCD khi tạo mới (`POST`) hoặc khi `PATCH /residents/{id}` có truyền trường `date_of_birth` hoặc `cccd` ([residents.py](../../backend/app/routers/residents.py)). Sửa SĐT/quan hệ không bị chặn.
- **Hệ quả:** Giữ tuân thủ quy định lúc nhập/sửa nhân thân mà không khóa thao tác vận hành thường ngày.

## ADR-002 — Mốc hiệu lực đơn giá & miễn giảm theo đầu tháng (`period_month`)
- **Ngữ cảnh:** `fee_rates` và `fee_exemptions` lưu khoảng ngày `effective_from`/`to` và `valid_from`/`to`, nhưng hóa đơn v1.0 phát hành theo kỳ tháng (`YYYY-MM-01`).
- **Quyết định:** `generate_invoices` ([billing.py](../../backend/app/routers/billing.py)) tra cứu đơn giá và miễn giảm tại đúng mốc `period.period_month` (`YYYY-MM-01`). Không hỗ trợ tách tỷ lệ giữa tháng (pro-rata) trong v1.0.
- **Quy ước vận hành:** Biểu giá và chính sách miễn giảm mới nên đặt hiệu lực từ ngày `01` của tháng áp dụng.

## ADR-003 — Hỗ trợ nhiều khoản thu `PER_VEHICLE` cùng `vehicle_type`
- **Ngữ cảnh:** `fee_types` cho phép tạo nhiều khoản phí `ACTIVE` cùng `calc_method = 'PER_VEHICLE'` và cùng `vehicle_type`.
- **Quyết định:** Đổi cấu trúc gom trong `generate_invoices` từ 1-1 sang `Dict[str, List[FeeType]]` để tính đầy đủ mọi khoản phí gửi xe `ACTIVE` có đơn giá hiệu lực, không ghi đè ngầm.

## ADR-004 — Giới hạn mô hình biểu giá phẳng của v1.0
- **Ngữ cảnh:** Bảng `fee_rates` chỉ có 1 cột scalar `unit_price` theo `(fee_type_id, effective_from, effective_to)`.
- **Quyết định:** Chấp nhận giới hạn v1.0: không hỗ trợ đơn giá bậc thang, đơn giá theo hạng căn hộ/tầng, hoặc đơn giá lũy tiến theo số lượng xe (xe thứ 1 vs xe thứ 2).

## ADR-005 — Phân tách quyền `RESIDENT` qua cụm `/portal/*`
- **Ngữ cảnh:** Toàn bộ API Sprint 1–2 (`/households`, `/apartments`, `/residents`, `/vehicles`, `/fee-types`, `/billing-periods`) thuộc phạm vi quản trị back-office (`ADMIN`, `ACCOUNTANT`, `TREASURER`) nhằm tránh lộ dữ liệu giữa các hộ (IDOR).
- **Quyết định:** Giữ back-office routes chặn `RESIDENT` (`403`). Quyền đọc của cư dân triển khai riêng ở cụm `/portal/*` (Sprint 3–4).
- **Đề xuất chờ chốt với team trước Sprint 3–4:** Bổ sung mảng `vehicles` vào `GET /portal/household` và mở quyền `RESIDENT` đọc `GET /fee-types` để lấp 2 khoảng trống trong OpenAPI v1.0.

## ADR-006 — Cơ chế tri thức 3 tầng (Code-first + ADR + Index ngắn)
- **Ngữ cảnh:** Spec `.md` chi tiết cho từng US dễ bị lệch sau mỗi vòng fix bug và tốn công bảo trì.
- **Quyết định:** Áp dụng tri thức 3 tầng: (1) *Cái gì* giữ trong FastAPI/OpenAPI + `pytest` (`test_contract_drift.py`, docstring hàm & test); (2) *Tại sao* lưu append-only tại `DECISIONS.md`; (3) Điều hướng lưu gọn tại `README.md` (`< 80` dòng). Đóng băng [sprint_1/](./sprint_1/README.md) làm tài liệu tham khảo lịch sử.

## ADR-007 — Loại bỏ thư mục spec cũ `docs/backend_spec/sprint_1/` khỏi working tree
- **Thay thế một phần:** `ADR-006` (phần giữ `sprint_1/` làm archive tại chỗ).
- **Ngữ cảnh:** 15 file spec chi tiết Sprint 1 (~194 KB) trùng lặp với [openapi.yaml](../openapi.yaml) và gây nhiễu tìm kiếm cho cả dev lẫn AI sau các đợt sửa lỗi.
- **Quyết định:** Xóa `docs/backend_spec/sprint_1/` khỏi working tree (lưu toàn vẹn trong Git history); thư mục `docs/backend_spec/` chỉ giữ lại [README.md](./README.md) và [DECISIONS.md](./DECISIONS.md).

## ADR-008 — Bổ sung `vehicles` vào `GET /portal/household` & Chính sách chống IDOR/Mass-Assignment ở `US-34`
- **Ngữ cảnh:** Đề xuất tại `ADR-005` và màn hình [PortalPage.tsx](../../frontend/src/pages/portal/PortalPage.tsx) cần hiển thị danh sách phương tiện đã đăng ký của hộ trên Cổng cư dân; đồng thời `POST /portal/change-requests` nhận `proposed_data` dạng JSONB tự do cần bảo vệ trước tấn công chỉnh sửa trái phép.
- **Quyết định:** (1) `GET /portal/household` ([portal.py](../../backend/app/routers/portal.py)) trả thêm mảng `vehicles` (chỉ gồm phương tiện `ACTIVE` của hộ, tương thích ngược với `PortalHousehold`); (2) `POST /portal/change-requests` áp dụng allowlist theo từng `request_type`, chặn mass-assignment (`is_head`, `residence_status`, `household_code`, `status`), và ghi `AuditLog(action="ACCESS_DENIED")` kèm trả `404 NOT_FOUND` đồng nhất khi cư dân thử trỏ `resident_id` của hộ khác (`AC-44.2`).
- **Hệ quả:** Khớp 100% UI Cổng cư dân Sprint 3 mà không mở lỗ hổng IDOR hay rò rỉ CCCD ở tầng `RESIDENT` (kiểm tra trùng CCCD chỉ thực hiện lúc `ADMIN` phê duyệt).

## ADR-009 — Tự động đồng bộ bảng `provider_settlements` từ các khoản thu hộ (`US-39`)
- **Ngữ cảnh:** [openapi.yaml](../openapi.yaml) chỉ cung cấp `GET /provider-settlements` và `POST /provider-settlements/{id}/reconcile` (không có endpoint tạo thủ công `POST /provider-settlements`), trong khi `provider_settlements` cần phản ánh chính xác số tiền thu hộ đã thu theo từng `(provider_id, billing_period_id)` tách biệt khỏi phí quản lý (`AC-39.1`).
- **Quyết định:** `GET /provider-settlements` và `POST /provider-settlements/{id}/reconcile` ([service_providers.py](../../backend/app/routers/service_providers.py)) tự động đồng bộ `total_collected = SUM(invoice_items.paid_amount)` của các dòng phí thuộc `fee_types` có `is_pass_through = True` và `provider_id IS NOT NULL`. Bản ghi chưa tồn tại tự khởi tạo `PENDING`; bản ghi `PENDING` luôn cập nhật số mới nhất; sau khi chốt `RECONCILED` thì khóa cứng snapshot.
- **Hệ quả:** Đảm bảo không phát sinh route ngoài OpenAPI (`test_contract_drift.py`), giữ tách biệt hoàn toàn tiền thu hộ với phí quản lý và tự động liên thông ngay khi `POST /payments` (US-19) ghi nhận `invoice_items.paid_amount`.


## ADR-010 — Chuỗi số biên lai không nhảy số, Idempotency-Key & Quy tắc tính lại trạng thái hóa đơn (`US-18`, `US-19`, `US-22`)
- **Ngữ cảnh:** `POST /payments` cần sinh số biên lai liên tục (`BL00000001`), không bị hổng số khi giao dịch thất bại/rollback, hỗ trợ retry an toàn qua `Idempotency-Key`, và đồng bộ `invoices.status` chính xác khi hóa đơn có `previous_debt` (nợ cũ nằm trên `invoice_items` kỳ trước) hoặc `credit_applied` (khấu trừ số dư có).
- **Quyết định:** (1) Sinh `receipt_no` bằng bảng `document_counters` khóa dòng `SELECT ... FOR UPDATE` trong cùng transaction ACID ([payment.py](../../backend/app/models/payment.py)) thay vì PostgreSQL `SEQUENCE`, đảm bảo rollback tự trả lại số; hủy biên lai (`POST /payments/{id}/cancel`) chỉ đổi `status = 'CANCELLED'`, giữ nguyên `receipt_no` và ghi bút toán đảo `REVERSAL` vào `household_credit_ledger`; (2) `POST /payments` kiểm tra `Idempotency-Key` trả `200 OK` khi trùng nội dung và `409 IDEMPOTENCY_KEY_REUSED` khi khác nội dung ([cashier.py](../../backend/app/routers/cashier.py)); (3) Khi gạch nợ/hoàn nợ, `invoices.paid_amount = SUM(invoice_items.paid_amount)` và hóa đơn chuyển `PAID` khi `total_due <= 0`, hoặc toàn bộ `invoice_items` của chính kỳ đó đã thu đủ (`sum_paid >= sum_net`), hoặc `sum_paid >= total_due`.
- **Hệ quả:** Tránh hoàn toàn tình trạng hóa đơn có `previous_debt` bị kẹt vĩnh viễn ở trạng thái `PARTIAL` dù đã thu đủ 100% các khoản phí của kỳ, đồng thời bảo toàn tính thuận nghịch khi hủy biên lai và tương thích cả PostgreSQL 18 lẫn SQLite in-memory test.


## ADR-011 — Kết xuất PDF tiếng Việt (`reportlab`), cơ chế `BẢN SAO` và Báo cáo công nợ đa định dạng (`US-20`, `US-21`)
- **Ngữ cảnh:** Hệ thống cần xuất biên lai điện tử `DOC-02` (`GET /payments/{id}/receipt`, `GET /portal/payments/{id}/receipt`) hỗ trợ đầy đủ Unicode tiếng Việt, tự động đóng dấu chìm `BẢN SAO` từ lần in thứ 2 trở đi (`AC-20.2`), và xuất báo cáo công nợ (`GET /reports/debt`) theo 3 định dạng `json`, `xlsx`, `pdf` mà không phụ thuộc trình duyệt headless (như WeasyPrint/Chromium).
- **Quyết định:** (1) Dùng `reportlab==5.1.3` kèm bộ nạp font TrueType Unicode tự động dò chuỗi Windows (`Arial`/`Segoe UI`/`Times`) → Linux (`DejaVuSans`/`LiberationSans`) → fallback `Helvetica` ([receipt_pdf.py](../../backend/app/services/receipt_pdf.py)); (2) Tăng `payments.print_count` nguyên tử bằng `SELECT ... FOR UPDATE` trên riêng bảng `payments` (tránh lỗi `FOR UPDATE` trên outer join ở PostgreSQL) trước khi eager-load quan hệ và render PDF, gắn dấu chìm `BẢN SAO` khi `print_count >= 2` và `ĐÃ HỦY` khi `status = 'CANCELLED'`; (3) Báo cáo công nợ ([debt_report.py](../../backend/app/services/debt_report.py), [reports.py](../../backend/app/routers/reports.py)) tổng hợp trực tiếp từ `invoice_items` (`net_amount > paid_amount`) bằng 1 truy vấn `GROUP BY` + 1 batch eager-load hộ gia đình (Zero N+1), xuất Excel bằng `openpyxl` và PDF bằng `reportlab`.
- **Hệ quả:** Sinh PDF/Excel nhanh, gọn nhẹ, chạy ổn định trên cả Windows dev và Linux container; chống race condition đếm lượt in và chống IDOR đồng nhất (`404` + `AuditLog ACCESS_DENIED`) tại cổng cư dân.


## ADR-012 — Tách biệt sổ Quỹ đóng góp tự nguyện (`AC-40.1`) & Bảo vệ riêng tư cư dân (`WL-026`) (`US-40`, `US-41`)
- **Ngữ cảnh:** Các khoản đóng góp tự nguyện (Quỹ Vì người nghèo, Khuyến học...) phải tách bạch hoàn toàn khỏi hệ thống công nợ bắt buộc và số dư có (`AC-40.1`), đồng thời cư dân trên Cổng cư dân chỉ được xem tổng hợp kết quả vận động mà không thấy danh tính hay số tiền ủng hộ của các hộ khác (`WL-026`).
- **Quyết định:** (1) Lưu riêng trên `donation_campaigns` và `donations` ([donation.py](../../backend/app/models/donation.py)), tuyệt đối không tác động `invoices`, `invoice_items`, `payments` hay `household_credit_ledger`; sinh số phiếu xác nhận liên tục `QT00000001` bằng `generate_next_document_no(db, "DONATION", "QT")` trong cùng transaction; hủy phiếu chỉ đổi `status = 'CANCELLED'` kèm `cancel_reason` (không xóa vật lý); (2) Endpoint `GET /donations` cấm tuyệt đối vai trò `RESIDENT` (`403`); `GET /portal/donation-campaigns` ([portal.py](../../backend/app/routers/portal.py)) dùng chung hàm tổng hợp Zero N+1 `load_campaigns_page(..., exclude_draft=True)` ([donations.py](../../backend/app/routers/donations.py)), chỉ trả `total_collected` & `donation_count` của phiếu `VALID` cho các đợt `ACTIVE`/`CLOSED`.
- **Hệ quả:** Đáp ứng đầy đủ cả minh bạch cộng đồng lẫn riêng tư hộ gia đình, không rò rỉ dữ liệu hộ khác và không gây sai lệch báo cáo công nợ bắt buộc.
