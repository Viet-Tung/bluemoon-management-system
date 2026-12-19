# SỔ ĐĂNG KÝ NỢ KỸ THUẬT & BIÊN NGHIỆP VỤ (`POST-SPRINT 4 / v1.1`)

## Phiên bản hiện tại
`v1.0`

## Nội dung

### Người viết
Backend Developer, Frontend Developer, Database & API Contract Specialist

### Mục tiêu & Nguyên tắc Agile
Tài liệu này gom tập trung toàn bộ các biên nghiệp vụ nâng cao và giới hạn kiến trúc đã thống nhất **để lại sau Sprint 4 (`v1.1`)** của hệ thống BlueMoon. Việc tách riêng sang Sổ nợ kỹ thuật giúp các tài liệu đặc tả và thiết kế từng Sprint (`docs/specs/sprint_*`, `docs/designs/sprint_*`) giữ đúng nguyên tắc tinh gọn, tránh hiện tượng siêu đặc tả (*over-specification*) hoặc mở rộng phạm vi ngoài baseline `47 US / 150 SP` trong [Nhóm_18_Epic_User_story.md](Nh%C3%B3m_18_Epic_User_story.md), [Plan.pdf](Plan.pdf), [PRODUCT_BACKLOG.md](PRODUCT_BACKLOG.md) và [openapi.yaml](openapi.yaml).

### Danh sách Nợ kỹ thuật & Biên nghiệp vụ hoãn sang `v1.1`

| Mã TD | Hạng mục tồn đọng | Phạm vi / Cụm liên quan | Giới hạn & Lý do đóng băng ở `v1.0` | Cách vận hành ở `v1.0` & Hướng nâng cấp `v1.1` |
| :---: | :--- | :--- | :--- | :--- |
| **`TD-01`** | Hoàn trả / điều chỉnh Số dư có (`credit_balance > 0`) về `0` trước khi chuyển nhượng | `APARTMENTS_HOUSEHOLDS` (`US-02`), `PAYMENTS_RECEIPTS` (`US-19`) | `D-02` chốt `v1.0` chỉ quản lý **THU** (không quản lý chi/hoàn trả); `AC-02.4` yêu cầu công nợ và Số dư có $= 0$ (`409 DEBT_NOT_SETTLED`) trước chuyển nhượng. *(Schema `CreditEntry` có enum `ADJUSTMENT` nhưng `v1.0` chưa mở API tạo).* | - **`v1.0`:** Bù trừ hết Số dư có qua các kỳ thu tiếp theo hoặc xử lý ngừng hộ xác nhận `confirm_with_balance = true` (`POST /deactivate`).<br>- **`v1.1`:** Mở rộng `D-02` & `AC-02.4`, bổ sung API hoàn trả/điều chỉnh giảm Số dư có kèm Audit Log & phê duyệt chặt chẽ. |
| **`TD-02`** | Xử lý chuyển đi / qua đời trực tiếp với hộ chỉ có `1` nhân khẩu (chủ hộ độc thân) | `APARTMENTS_HOUSEHOLDS` (`US-02`), `RESIDENTS_PORTAL` (`US-06`, `US-07`) | `AC-02.2`, `AC-06.2`, `AC-07.4` khóa cứng không cho chủ hộ rời/ngừng trực tiếp (`HEAD_CANNOT_LEAVE`), trong khi `PUT /head` yêu cầu tối thiểu `2` nhân khẩu đang hoạt động. | - **`v1.0`:** Đóng hộ qua luồng ngừng quản lý (`POST /households/{id}/deactivate`) hoặc chuyển nhượng căn hộ (`POST /households/{id}/transfer`).<br>- **`v1.1`:** Bổ sung ngoại lệ trong `AC-02.2`, `AC-06.2`, `AC-07.4` cho phép đóng hộ đồng thời khi nhân khẩu cuối cùng chuyển đi/qua đời. |
| **`TD-03`** | Chặn hủy đóng góp sau khi đợt `CLOSED`/quyết toán & hoàn tác dây chuyền `credit` đã cấn trừ sang kỳ sau | `DONATIONS` (`US-40..42`), `PAYMENTS_RECEIPTS` (`US-22`) | - `AC-40.3`, `AC-41.4`, `AC-42.1` chưa đặt điều kiện chặn hủy phiếu đóng góp khi đợt đã `CLOSED` hoặc quyết toán.<br>- `AC-22.1` và `AC-17.5` quy định kỳ `CLOSED` vẫn không chặn hủy biên lai; `v1.0` chặn `409 CREDIT_ALREADY_APPLIED` khi Số dư có sinh từ biên lai đã bù trừ sang kỳ sau. | - **`v1.0`:** Giữ chốt `409 CREDIT_ALREADY_APPLIED` để bảo toàn `credit_balance >= 0`, mọi thao tác hủy đều ghi `AuditLog`.<br>- **`v1.1`:** Chốt quy tắc khóa hủy sau quyết toán quỹ (`US-40..42`) và thiết kế cơ chế điều chỉnh/hoàn tác dây chuyền qua nhiều kỳ đã đóng (`US-22`). |
| **`TD-04`** | Gộp nợ `UtilityBill` thu hộ vào điều kiện chặn chuyển nhượng / ngừng quản lý hộ | `APARTMENTS_HOUSEHOLDS` (`US-02`, `US-03`), `UTILITIES` (`US-39`) | `D-06`, `AC-02.4`, `AC-03.2` và `AC-39.1` tách biệt hoàn toàn công nợ phí bắt buộc với khoản thu hộ điện/nước/internet cho nhà cung cấp. | - **`v1.0`:** `/deactivate` và `/transfer` tự động đóng `utility_subscriptions` để dừng sinh cước mới; `UtilityBill` còn lại được theo dõi & thu hộ tách biệt.<br>- **`v1.1`:** Nếu BQT cần khóa chuyển nhượng khi còn `UtilityBill` chưa nộp, cập nhật `D-06`, `AC-02.4` để gộp `total_utility_debt == 0`. |
| **`TD-05`** | Định lượng chỉ tiêu `RPO` cho sao lưu & phục hồi dữ liệu | `AUTH_SECURITY` (`US-45`, `NFR-003`) | `US-45` và `NFR-003` hiện chỉ định lượng lịch `02:00/ngày`, lưu giữ $\ge 30$ ngày và `RTO <= 2 giờ`, chưa chốt ngưỡng mất mát dữ liệu tối đa `RPO`. | - **`v1.0`:** Vận hành sao lưu định kỳ `02:00` hằng ngày (`RPO` thực tế tối đa $\approx 24$ giờ khi chưa bật WAL archiving).<br>- **`v1.1`:** Bổ sung cam kết `RPO` chính thức vào `NFR-003` (và cấu hình PITR/WAL nếu cần `RPO` tính bằng phút). |
| **`TD-06`** | Snapshot `fee_name` và `unit_label` trên `invoice_items` & `utility_bills` | `FEE_CATALOG` (`US-13`, `AC-13.5`), `BILLING_ENGINE`, `UTILITIES` | [01_schema.sql](../database/01_schema.sql) chỉ snapshot `quantity`, `unit_price`, `gross_amount`, `net_amount`, `description` mà JOIN trực tiếp `fee_types.name`/`unit_label`; [openapi.yaml](openapi.yaml) mới chặn sửa `code` & `calc_method` (`FEE_TYPE_IN_USE`), vẫn cho sửa `name`. *(Đã chốt `PA 3` cho `v1.0`).* | - **`v1.0`:** Chấp nhận giới hạn snapshot tiền/đơn giá/diện tích; hạn chế đổi tên khoản thu đã phát sinh giao dịch ở quy trình vận hành Kế toán.<br>- **`v1.1`:** Bổ sung cột `fee_name_snapshot`, `unit_label_snapshot` vào `invoice_items`/`utility_bills` (hoặc mở rộng `FEE_TYPE_IN_USE` chặn sửa `name`). |
| **`TD-07`** | Tự động hóa bước cắt chuyển kết nối (`cutover`) khi phục hồi CSDL từ Web | `AUTH_SECURITY` (`US-45`, `AC-45.2`) | Do không thể chạy `pg_restore --clean` ghi đè DB sống đang mở connection pool, `v1.0` chốt **PA B (Bán tự động)**: Web kiểm checksum, xuất `prior` và phục hồi ra DB mới (`bluemoon_restored`), còn kỹ thuật viên chuyển `DATABASE_URL` & khởi động lại dịch vụ. | - **`v1.0`:** Dùng mô hình bán tự động `bluemoon_restored` + `sync_document_counters(prior)` để bảo vệ DB sống (`RTO <= 2 giờ`).<br>- **`v1.1`:** Nâng cấp sang Staging DB + ngắt pool + `ALTER DATABASE RENAME` tự động nếu triển khai môi trường đa node/CI-CD. |
| **`TD-08`** | Chuyển lưu trữ JWT từ `localStorage` sang `HttpOnly` cookie | `AUTH_SECURITY` (`US-44`, `frontend/src/api/index.ts`) | `v1.0` lưu Bearer token trong `localStorage` (`bluemoon_token`) để đơn giản hóa luồng proxy dev/SPA và triển khai cục bộ; chấp nhận đánh đổi rủi ro XSS trong phạm vi bài tập lớn. | - **`v1.0`:** Giữ JWT Bearer + CORS strict + `DEBUG=False`, không lưu dữ liệu nhạy cảm khác trong `localStorage`.<br>- **`v1.1`:** Chuyển sang `HttpOnly; Secure; SameSite` cookie kèm bảo vệ CSRF và cấu hình `Content-Security-Policy` (CSP). |

## Danh sách chỉnh sửa

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Sổ đăng ký nợ kỹ thuật | Nợ kỹ thuật hậu Sprint 4 nằm rải rác trong báo cáo đối chiếu và ghi chú từng Sprint | Gom thành `TD-01..TD-07` tại `docs/TECHNICAL_DEBT.md` | Giữ đặc tả từng Sprint gọn theo phạm vi `v1.0` |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| `TD-08` | Chưa ghi nhận rủi ro lưu trữ JWT trong `localStorage` | Bổ sung `TD-08` (lộ trình `HttpOnly` cookie + CSP) | `BUG_FE_US_44_JWT_LOCALSTORAGE_RISK_07` |
| Văn phong `TD-07` | Còn cụm *"an toàn tuyệt đối"* | Đổi sang mô tả trung tính *"bảo vệ DB sống"* | Quy chuẩn tài liệu không thổi phồng |
