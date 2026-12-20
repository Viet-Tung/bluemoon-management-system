# Yêu cầu rà soát & dọn tàn dư vai trò `ADMIN` / `BQT` phía Frontend (`frontend/`)

> **Lưu tạm thời (giao việc FE):** tài liệu trung chuyển gửi thành viên Frontend triển khai; lưu trữ vào `archived/` sau khi PR hoàn tất.

- **Phạm vi:** `frontend/**` (người thực hiện: Frontend Developers).
- **Liên kết lỗi liên quan:** [BUG_SPRINT_4_ROUND_4.md](../bugs/sprint_4/BUG_SPRINT_4_ROUND_4.md) (`BUG_FE_*_01..04`).
- **Mục tiêu:** Loại bỏ các tàn dư giao diện/thư mục của mô hình vai trò cũ (`ADMIN/BQT` gộp, `BQL`), giúp phân tách trực quan giữa **`ADMIN` (Quản trị hệ thống)** và **`BQT` (Ban Quản Trị)** theo đúng ma trận 5 vai trò trong [USER_RBAC.md](../specs/sprint_1/USER_RBAC.md) và [openapi.yaml](../openapi.yaml).
- **Đồng bộ phía Backend (đã xử lý trên nhánh `fix/cleanup-admin-bqt-role-remnants`):**
  - Đổi lý do xóa mềm mặc định trong `DELETE /residents/{id}` ([residents.py](../../backend/app/routers/residents.py#L511)) → `"Xóa logic bởi Ban Quản Trị"`.
  - Đổi metadata PDF `author` từ `"Ban Quản Lý Chung Cư BlueMoon"` → `"Ban Quản Trị Chung Cư BlueMoon"` tại `debt_report.py`, `receipt_pdf.py`, `report_export.py`.
- **Phiếu đề nghị phía Database (TV5):** xem riêng tại [DATABASE_SEED_AND_SCHEMA_CLEANUP.md](DATABASE_SEED_AND_SCHEMA_CLEANUP.md).

---

## Danh sách hạng mục cần xử lý phía Frontend

| STT | Tệp nguồn | Hiện trạng (tàn dư cũ / bất hợp lý UX) | Yêu cầu chỉnh sửa |
| :-: | :--- | :--- | :--- |
| **1** | `frontend/src/components/layout/Sidebar.tsx` (`L104-L149`) | - Mục `/cashier` hiện tên **"Quầy thu ngân & Công nợ"** cho cả `BQT`, dù `BQT` không có quầy thu ngân/biên lai (chỉ có tab *Theo dõi công nợ*; trong khi `DashboardPage.tsx:195` đã phân biệt nhãn `"Theo dõi công nợ"`).<br>- Nhóm tài chính đặt chung tiêu đề *"Quản lý Khoản thu & Hóa đơn"* (`7` mục) cho cả `BQT` dù `6/7` mục `BQT` chỉ xem giám sát (chỉ duyệt/thu hồi ở *Chính sách miễn giảm*). | - Hiển thị tên mục `/cashier` động theo vai trò: `BQT` → **"Theo dõi Công nợ"**, `ACCOUNTANT` / `TREASURER` → **"Quầy thu ngân & Công nợ"**.<br>- Đổi tiêu đề nhóm tài chính cho `BQT` thành **"Giám sát Thu phí & Phê duyệt"** (giữ nguyên *"Quản lý Khoản thu & Hóa đơn"* cho `ACCOUNTANT` / `TREASURER`). |
| **2** | `frontend/src/pages/admin/UsersManagementPage.tsx` (`L386-L415`) | Cả `5` vai trò trong bảng tài khoản đều dùng chung `Badge variant="info"` (cùng màu xanh dương), khó phân biệt trực quan `ADMIN` / `BQT` / `ACCOUNTANT` / `TREASURER` / `RESIDENT`. | Ánh xạ màu `Badge` riêng theo `u.role.code` (ví dụ: `ADMIN` → `danger`/`purple`, `BQT` → `info`, `ACCOUNTANT` → `success`, `TREASURER` → `warning`, `RESIDENT` → `neutral`). |
| **3** | `frontend/src/pages/admin/ChangeRequestsReviewPage.tsx` & `frontend/src/App.tsx` (`L23, L206-L215`) | Trang duyệt sửa hồ sơ cư dân (chỉ thuộc thẩm quyền `BQT`, `ADMIN` bị chặn) vẫn nằm trong thư mục `pages/admin/` và giữ legacy route `/admin/change-requests`. | Chuyển `ChangeRequestsReviewPage.tsx` sang `frontend/src/pages/residents/ChangeRequestsReviewPage.tsx`, cập nhật import trong `App.tsx` và gỡ route legacy `/admin/change-requests`. |
| **4** | `frontend/src/pages/billing/BillingPage.tsx` (`L1131`) & `frontend/src/pages/billing/FeeExemptionsPage.tsx` (`L694`) | Còn chuỗi nhãn cũ `"Ban Quản Lý Chung Cư BlueMoon"` trên mẫu giấy báo phí và placeholder `"Ví dụ: QĐ-01/2026-BQL"`. | Đổi thống nhất thành `"Ban Quản Trị Chung Cư BlueMoon"` và `"Ví dụ: QĐ-01/2026-BQT"`. |

---

## Ràng buộc chất lượng (Definition of Done)
- Không thay đổi ma trận quyền API (`docs/openapi.yaml`) hay logic `RoleRoute` đã chốt.
- Đạt xanh đồng thời `4` lệnh trong `frontend/`:
  ```powershell
  npx tsc -b --noEmit
  npm run lint
  npm test
  npm run build
  ```
- Mở PR riêng trên nhánh `fix/frontend-admin-bqt-ux-cleanup` (base `develop`, không dùng chung nhánh với Backend).
