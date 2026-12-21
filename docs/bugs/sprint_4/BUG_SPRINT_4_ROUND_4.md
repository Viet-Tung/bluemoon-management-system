# Báo cáo lỗi Sprint 4 Đợt 4

## Tester
QA Agent (Kiểm định rà soát tàn dư vai trò `ADMIN` / `BQT` trên Frontend & Backend)

## Người nhận
Frontend Developer (`BUG_FE_*_01..04`), Backend Developer (`BUG_BE_*_05..06`)

*(Lưu ý: Các đề xuất cải thiện dữ liệu thử nghiệm trong `backend/sql/seed_demo_data.sql` không xếp vào lỗi phần mềm — đã được hoàn tất bởi Database Specialist tại PR #85 `eb33306`, phiếu giao việc tạm đã lưu trữ vào `archived/`. Hai ràng buộc `UNIQUE` phía DB cũng đã được đóng tại [BUG_SPRINT_4_ROUND_2.md](BUG_SPRINT_4_ROUND_2.md).)*

## Danh sách lỗi

### BUG_FE_US_31_BQT_CASHIER_SIDEBAR_MISLEADING_01

#### Khái quát lỗi
- **Phân loại:** Lệch nhãn điều hướng theo vai trò (`P2`).
- **Nguồn gốc:** `US-31`, `AC-31.1` ([Sidebar.tsx](../../../frontend/src/components/layout/Sidebar.tsx#L104-L149)).
- **Trạng thái:** **`Closed`** (PR #86, commit `051503d` — đã bổ sung `titleByRole`/`nameByRole` cho `BQT` kèm unit test `Sidebar.test.tsx`).
- **Mô tả:** Thanh điều hướng hiển thị mục `/cashier` với nhãn *"Quầy thu ngân & Công nợ"* và tiêu đề nhóm *"Quản lý Khoản thu & Hóa đơn"* cho cả vai trò `BQT`, trong khi `BQT` không có quyền thu ngân hay xem biên lai (chỉ có tab *Theo dõi Công nợ & Nợ quá hạn*, và `6/7` mục tài chính chỉ xem giám sát). Tại [DashboardPage.tsx](../../../frontend/src/pages/dashboard/DashboardPage.tsx#L195) đã phân biệt nhãn *"Theo dõi công nợ"* cho `BQT`, nhưng `Sidebar.tsx` chưa đồng bộ.

#### Cách tái hiện
1. Đăng nhập tài khoản vai trò `BQT` (`bqt_01`).
2. Quan sát nhóm menu tài chính bên trái và bấm vào *"Quầy thu ngân & Công nợ"*.
3. **Mong đợi:** Nhãn menu khớp thẩm quyền (`Theo dõi Công nợ` và nhóm `Giám sát Thu phí & Phê duyệt` cho `BQT`).
4. **Thực tế:** Hiển thị *"Quầy thu ngân & Công nợ"* dưới nhóm *"Quản lý Khoản thu & Hóa đơn"*.

---

### BUG_FE_US_30_USERS_ROLE_BADGE_UNIFORM_02

#### Khái quát lỗi
- **Phân loại:** Trải nghiệm phân biệt vai trò trên giao diện (`P2`).
- **Nguồn gốc:** `US-30`, `US-31` ([UsersManagementPage.tsx](../../../frontend/src/pages/admin/UsersManagementPage.tsx#L386-L389)).
- **Trạng thái:** **`Closed`** (PR #86, commit `051503d` — đã ánh xạ màu badge riêng theo `u.role.code` kèm unit test `UsersManagementPage.test.tsx`).
- **Mô tả:** Bảng danh sách tài khoản hệ thống dùng chung một màu `Badge variant="info"` cho cả `5` vai trò (`ADMIN`, `BQT`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`), khiến `ADMIN` khó phân biệt trực quan giữa tài khoản quản trị kỹ thuật, nhân sự nghiệp vụ và cư dân.

#### Cách tái hiện
1. Đăng nhập tài khoản `ADMIN` → mở `/admin/users`.
2. **Mong đợi:** Mỗi vai trò có màu badge phân biệt rõ ràng theo `u.role.code`.
3. **Thực tế:** Toàn bộ `5` vai trò hiển thị cùng một màu xanh dương (`info`).

---

### BUG_FE_US_34_LEGACY_ADMIN_CHANGE_REQUESTS_03

#### Khái quát lỗi
- **Phân loại:** Tàn dư cấu trúc thư mục & route vai trò cũ (`P2`).
- **Nguồn gốc:** `US-34` ([ChangeRequestsReviewPage.tsx](../../../frontend/src/pages/residents/ChangeRequestsReviewPage.tsx), [App.tsx](../../../frontend/src/App.tsx#L23), [App.tsx](../../../frontend/src/App.tsx#L206-L215)).
- **Trạng thái:** **`Closed`** (PR #86, commit `051503d` — đã chuyển sang `frontend/src/pages/residents/ChangeRequestsReviewPage.tsx` và gỡ route legacy `/admin/change-requests`).
- **Mô tả:** Màn hình duyệt đề nghị chỉnh sửa hồ sơ cư dân chỉ thuộc thẩm quyền `BQT` (`ADMIN` bị chặn `403`), nhưng tệp nguồn vẫn nằm trong thư mục `frontend/src/pages/admin/` và `App.tsx:215` còn giữ route legacy `/admin/change-requests`.

#### Cách tái hiện
1. Kiểm tra đường dẫn tệp `frontend/src/pages/admin/ChangeRequestsReviewPage.tsx` và `frontend/src/App.tsx:215`.
2. **Mong đợi:** Đặt tệp tại `frontend/src/pages/residents/` và gỡ route legacy `/admin/change-requests`.
3. **Thực tế:** Tệp nằm trong `pages/admin/` và còn alias `/admin/change-requests`.

---

### BUG_FE_US_16_STALE_BQL_LABELS_04

#### Khái quát lỗi
- **Phân loại:** Tàn dư nhãn vai trò cũ `BQL` (`P2`).
- **Nguồn gốc:** `US-16`, `US-47` ([BillingPage.tsx](../../../frontend/src/pages/billing/BillingPage.tsx#L1131), [FeeExemptionsPage.tsx](../../../frontend/src/pages/billing/FeeExemptionsPage.tsx#L694)).
- **Trạng thái:** **`Closed`** (PR #86, commit `051503d` — đã chuẩn hóa thành `"Ban Quản Trị Chung Cư BlueMoon"` và `"Ví dụ: QĐ-01/2026-BQT"`).
- **Mô tả:** Mẫu giấy báo phí in trên trình duyệt vẫn ghi `"Ban Quản Lý Chung Cư BlueMoon"` và ô nhập số quyết định miễn giảm dùng placeholder `"Ví dụ: QĐ-01/2026-BQL"` thay vì thống nhất `"Ban Quản Trị Chung Cư BlueMoon"` / `BQT`.

#### Cách tái hiện
1. Mở [BillingPage.tsx](../../../frontend/src/pages/billing/BillingPage.tsx#L1131) và [FeeExemptionsPage.tsx](../../../frontend/src/pages/billing/FeeExemptionsPage.tsx#L694).
2. **Mong đợi:** Thống nhất thuật ngữ `"Ban Quản Trị"` / `BQT`.
3. **Thực tế:** Còn dùng `"Ban Quản Lý"` / `BQL`.

---

### BUG_BE_US_05_STALE_ADMIN_DELETE_REASON_05

#### Khái quát lỗi
- **Phân loại:** Tàn dư nhãn vai trò cũ trong Audit Log (`P2`).
- **Nguồn gốc:** `US-05` ([residents.py](../../../backend/app/routers/residents.py#L511)).
- **Trạng thái:** **`Closed`** (commit `bce728f`, nhánh `fix/cleanup-admin-bqt-role-remnants`).
- **Mô tả:** Endpoint `DELETE /api/v1/residents/{id}` chỉ thuộc quyền `BQT`, nhưng lý do xóa mềm mặc định khi client không truyền `reason` lại ghi `"Xóa logic bởi quản trị viên"`. Đã sửa thành `"Xóa logic bởi Ban Quản Trị"` và kiểm chứng `test_us05_residents.py` PASS.

---

### BUG_BE_ALL_STALE_BQL_PDF_AUTHOR_06

#### Khái quát lỗi
- **Phân loại:** Tàn dư nhãn vai trò cũ `BQL` trong metadata xuất PDF (`P2`).
- **Nguồn gốc:** `US-20`, `US-21`, `US-26` ([debt_report.py](../../../backend/app/services/debt_report.py#L332), [receipt_pdf.py](../../../backend/app/services/receipt_pdf.py#L232), [report_export.py](../../../backend/app/services/report_export.py#L193)).
- **Trạng thái:** **`Closed`** (commit `9d0b788`, nhánh `fix/cleanup-admin-bqt-role-remnants`).
- **Mô tả:** Thuộc tính metadata `author` của các tệp PDF xuất ra vẫn ghi `"Ban Quản Lý Chung Cư BlueMoon"` (`6` vị trí). Đã chuẩn hóa thành `"Ban Quản Trị Chung Cư BlueMoon"` và kiểm chứng `test_us20_21_receipt_debt.py` PASS.
