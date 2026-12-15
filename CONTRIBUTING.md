# HƯỚNG DẪN ĐÓNG GÓP CODE & QUY TRÌNH LÀM VIỆC NHÓM (NHÓM 18)

## Phiên bản hiện tại
`v2.1`

---

## Nội dung

Tài liệu này quy định cách 5 thành viên Nhóm 18 phối hợp làm việc trên GitHub (kế thừa từ `DOCUMENT_TEMPLATE.md`) để đảm bảo code sạch, minh bạch quy trình và bám sát 100% Acceptance Criteria trong Product Backlog.

### 1. Quy tắc phân nhánh & Thẻ phiên bản (Git Branching & Release Tags)

Chúng ta sử dụng mô hình **Git Flow rút gọn** gồm 3 loại nhánh:

1. **`main`**: Nhánh chứa mã nguồn & hồ sơ ổn định dùng để phát hành tại các mốc nghiệm thu chính (`First UAT`, `Second UAT`, `Final Release`). **TUYỆT ĐỐI KHÔNG** push trực tiếp hay `force-push` lên `main`.
2. **`develop`**: Nhánh tích hợp chung của cả 5 thành viên trong suốt các Sprint. **KHÔNG** `force-push` lên `develop`.
3. **Nhánh làm việc cá nhân:** Tạo từ `develop` và xóa nhánh sau khi PR đã merge thành công:
   - Làm User Story Backend: `feat/US-<mã-số>-backend-<tên-ngắn-gọn>`
     - *Ví dụ:* `feat/US-01-backend-apartment-crud`, `feat/US-44-backend-auth-security-architecture`
   - Làm User Story Frontend: `feat/US-<mã-số>-frontend-<tên-ngắn-gọn>`
     - *Ví dụ:* `feat/US-01-frontend-apartment-table`, `feat/US-28-frontend-login-view`
   - Sửa lỗi (Bug): `fix/US-<mã-số>-backend-<mô-tả-lỗi>` hoặc `fix/US-<mã-số>-frontend-<mô-tả-lỗi>`
     - *Ví dụ:* `fix/US-19-backend-overpayment-balance`
   - Cập nhật tài liệu & quy chuẩn: `docs/<tên-ngắn-gọn>`
     - *Ví dụ:* `docs/update-wbs-gantt`, `docs/update-docs-workflow`
   - **NGUYÊN TẮC BẤT BIẾN:** Tuyệt đối không dùng chung nhánh giữa Backend và Frontend (Cross-stack prohibition). Không ai được can thiệp vào stack của người khác.
4. **Thẻ phiên bản (Release Tags) theo Sprint:**
   - Đánh dấu mốc hoàn thành từng chặng: `v0.1-sprint1`, `v0.2-sprint2`, `v0.3-sprint3`, `v0.4-sprint4`, `v1.0-final`.

---

### 2. Quy chuẩn Commit Message & Nhãn Issue

Mỗi commit cần ghi rõ mã User Story hoặc phạm vi tài liệu/kiểm thử để dễ truy vết:

```text
<loại>(<phạm-vi>): <mô tả ngắn gọn việc đã làm>
```

- **`feat`**: Thêm tính năng mới (`feat(US-20): thêm chức năng đóng dấu BẢN SAO khi in lại biên lai`)
- **`fix`**: Sửa lỗi (`fix(US-05): cho phép để trống CCCD với trẻ dưới 14 tuổi`)
- **`docs`**: Thêm/sửa tài liệu (`docs(convenience): cập nhật khung đặc tả chức năng`)
- **`refactor`**: Tối ưu code nhưng không đổi logic nghiệp vụ
- **`test`**: Thêm dữ liệu mẫu hoặc viết kiểm thử (`test(sprint-4): bổ sung kiểm thử tích hợp`)
- **Nhãn GitHub Issue (`Labels`):** Phân loại bằng các nhãn chính `sprint-1`, `sprint-2`, `sprint-3`, `sprint-4`, `bug`, `user-story`, `docs`.

---

### 3. Quy trình 5 bước hoàn thành 1 Nhiệm vụ (Spec-First)

#### Bước 1: Kiểm tra cổng Đặc tả & Nhận task trên GitHub Projects
- Đảm bảo **Đặc tả chức năng (`FEATURE_SPEC_TEMPLATE.md`)** và **Thiết kế chi tiết (`DETAIL_DESIGN_BE_TEMPLATE.md`, `DETAIL_DESIGN_FE_TEMPLATE.md`)** liên quan trong `docs/convenience/` / `docs/` đã được chốt trước khi code tính năng mới.
- Mở bảng **GitHub Projects** (hoặc Issue tương ứng), chuyển thẻ User Story từ cột `Sprint Todo` sang `In Progress`.

#### Bước 2: Tạo nhánh làm việc trên máy cá nhân

```sh
git checkout develop
git pull origin develop
git checkout -b feat/US-xx-backend-ten-tinh-nang
```

#### Bước 3: Lập trình & Tự kiểm thử (Self-Test)
- Viết code trong đúng thư mục module được phân công (`backend/**` hoặc `frontend/**`).
- Đối chiếu toàn bộ mã **`AC-xx.y`** trong `docs/PRODUCT_BACKLOG.md` và đặc tả đã duyệt.
- **Với Backend:** Chạy `pytest -c backend/pytest.ini backend/tests -v` và kiểm tra contract drift đảm bảo pass 100% trước khi commit.
- **Với Frontend:** Chạy `tsc --noEmit` / lint đảm bảo không lỗi biên dịch.

#### Bước 4: Đẩy code và Tạo Pull Request (PR)

```sh
git add <danh-sach-file>
git commit -m "feat(US-xx): hoàn thành chức năng ..."
git push origin feat/US-xx-backend-ten-tinh-nang
```

- Tạo **Pull Request** từ nhánh làm việc vào `develop`, điền đủ mẫu `.github/pull_request_template.md` (US/Issue liên quan, thay đổi Spec/DB/OpenAPI nếu có, kết quả test, người review).
- Áp dụng **Peer Review (Đánh giá ngang hàng)**:
  - **Nhánh Backend:** Review chéo bởi thành viên Backend (Lê Trường Giang / Nguyễn Việt Tùng).
  - **Nhánh Frontend:** Review chéo bởi thành viên Frontend (Nguyễn Thanh Hải / Lê Nguyễn Nhật Huy).
  - **Nhánh Database / Hợp đồng:** Review chéo cùng Database & API Contract Specialist (Vũ Trung Kiên) và thành viên Backend.

#### Bước 5: Code Review, Merge & Dọn nhánh
- Reviewer kiểm tra trong vòng **12 giờ**, chạy thử edge cases. Đạt yêu cầu thì **Approve & Merge** vào `develop`, xóa nhánh cá nhân đã merge và chuyển thẻ công việc sang `Done`.

---

### 4. Định nghĩa Hoàn thành (Definition of Done - DoD) & Bộ mẫu Tài liệu

Một User Story chỉ được coi là **Done** khi thỏa mãn tất cả các điều kiện sau:

1. Thỏa mãn 100% tiêu chí nghiệm thu (`Acceptance Criteria`) đã viết trong Backlog & Đặc tả.
2. Đáp ứng các yêu cầu phi chức năng chung (`NFR`):
   - Phân quyền RBAC đúng theo **Ma trận phân quyền** (`US-31`).
   - Giao diện tiếng Việt rõ ràng, cỡ chữ tối thiểu `14px`, nút bấm lớn dễ thao tác (`NFR-007`).
   - Các thao tác nhạy cảm (sửa đơn giá, hủy biên lai, duyệt sửa nhân khẩu) đều gọi hàm ghi `Audit Log` (`US-32`).
3. Với Backend: 100% automated test suite (`pytest`) pass, không lệch `docs/openapi.yaml`.
4. Đã cập nhật đồng bộ tài liệu liên quan theo bộ mẫu chuẩn tại [docs/convenience/](docs/convenience/) (`DOCUMENT_TEMPLATE.md`, `FEATURE_SPEC_TEMPLATE.md`, `DETAIL_DESIGN_BE_TEMPLATE.md`, `DETAIL_DESIGN_FE_TEMPLATE.md`, `BUG_REPORT_TEMPLATE.md`, `TEST_REPORT_TEMPLATE.md`, `SPRINT_BACKLOG_TEMPLATE.md`).
5. Đã được ít nhất 1 thành viên ngang hàng Review và Merge vào `develop` không lỗi biên dịch.

---

## Danh sách chỉnh sửa

### v1.0
#### Nội dung cũ
Chưa có (bản phát hành đầu tiên).
#### Nội dung mới
Thiết lập 3 nhánh Git Flow rút gọn, cú pháp commit, quy trình 5 bước PR Peer Review và DoD chung.

### v2.0
#### Nội dung cũ
- Mục 1 chốt mốc ngày UAT cứng cũ (`30/11`, `15/12`, `30/12`).
- Mục 4 ghi nhầm mã Audit Log là `US-31`.
- Thiếu quy ước Release Tags, Labels, cấm `force-push`, xóa nhánh sau merge, cổng Spec-First và cấu trúc theo `DOCUMENT_TEMPLATE.md`.
#### Nội dung mới
- Bám cấu trúc `DOCUMENT_TEMPLATE.md` (`Phiên bản hiện tại`, `Nội dung`, `Danh sách chỉnh sửa`).
- Cập nhật nhánh `main` phát hành theo các mốc nghiệm thu (`First UAT`, `Second UAT`, `Final Release`) và đổi bảng tag sang `v0.1-sprint1`..`v0.4-sprint4`, `v1.0-final`.
- Sửa mã Audit Log thành `US-32`.

### v2.1
#### Nội dung cũ
- Mục 3 và Mục 4 tham chiếu tới tên mẫu gộp `DETAIL_DESIGN_TEMPLATE.md`.
- Chưa tách rõ bộ quy ước Tag Sprint, Labels, cấm `force-push` nhánh chung, cổng `Spec-First` và danh mục mẫu chuẩn `docs/convenience/` ở phiên bản hoàn thiện quy trình.
#### Nội dung mới
- Cập nhật tham chiếu sang hai mẫu tách biệt Backend/Frontend là `DETAIL_DESIGN_BE_TEMPLATE.md` và `DETAIL_DESIGN_FE_TEMPLATE.md`.
- Bổ sung quy ước Tag Sprint, Labels, cấm `force-push` nhánh chung, cổng `Spec-First` và tham chiếu đầy đủ bộ mẫu `docs/convenience/`.
