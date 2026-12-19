# Thiết kế Frontend cụm Nhật ký Thao tác

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [AUDIT_LOG.md](../../../specs/sprint_2/AUDIT_LOG.md) (`v2.0`)
- Thiết kế Backend tương ứng: [AUDIT_LOG.md](../backend/AUDIT_LOG.md) (`v2.0`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)

### Kiến trúc thành phần
Cụm Nhật ký Thao tác trên tầng giao diện được gắn vào tuyến đường `/admin/audit-logs` (`RoleRoute(['ADMIN'])`), dùng `Modal` xem chi tiết JSON và gọi API tập trung qua `ApiClient`:

```text
frontend/src/
├── App.tsx                                 # Route /admin/audit-logs trong RoleRoute(['ADMIN'])
├── components/layout/Sidebar.tsx           # Mục "Nhật ký hoạt động" (chỉ ADMIN)
├── types/index.ts                          # Interface AuditLog (kèm username, user_full_name), Page<AuditLog>
├── api/index.ts                            # ApiClient.getAuditLogs(params)
└── pages/admin/AuditLogsPage.tsx           # Màn hình tra cứu & lọc audit_logs
```

### Sơ đồ chuyển màn hình

```mermaid
flowchart LR
    A[Menu Quan tri he thong ADMIN] --> B[RoleRoute ADMIN]
    B -- Khong du quyen --> C[Dieu huong theo vai tro BQT/ACCOUNTANT:/dashboard, TREASURER:/cashier, RESIDENT:/portal]
    B -- ADMIN --> D[Man hinh AuditLogsPage]
    D --> E[Chon bo loc hoac chuyen trang]
    D --> F[Bam dong nhat ky -> Modal JSON]
```

### Bố cục màn hình
- **Thanh tiêu đề và lọc (`AuditLogsPage`)**: Khung lọc phía trên gồm 5 trường truy vấn máy chủ (`action`, `entity_type` kèm gợi ý `<datalist>`, `user_id`, `from`, `to`) kèm nút đặt lại bộ lọc, và một ô tìm nhanh cục bộ trên dữ liệu trang hiện tại.
- **Bảng dữ liệu phân trang**: Hiển thị `PAGE_SIZE = 20` bản ghi mỗi trang gồm thời gian, người thao tác (`user_id`, `username` / `user_full_name`), hành động, đối tượng, lý do tóm tắt, địa chỉ IP và nút xem chi tiết; thanh phân trang `Trang trước`/`Trang sau` hiển thị đúng `total`.
- **Modal Chi tiết JSON**: Tiêu đề `Chi tiết nhật ký hoạt động #id - action`, trình bày hai cột so sánh `old_value` và `new_value` định dạng JSON cùng `reason`, `ip_address` và `user_agent`.

### Thành phần giao diện
- `AuditLogsPage`: Danh sách gợi ý hành động & thực thể bao phủ đầy đủ nghiệp vụ 5 vai trò (từ tài khoản/vai trò/sao lưu-phục hồi `ADMIN`, cư dân/hộ/xe/duyệt miễn giảm `BQT` tới khoản thu/đơn giá/kỳ thu/thu hộ/quỹ `ACCOUNTANT` & thu ngân `TREASURER`). *(Theo `Ma trận R21/R23`, `ADMIN` chỉ sử dụng các màn hình `/admin/*` và không truy cập `/dashboard`).*
- `Modal`: Hộp thoại hiển thị chi tiết JSON của bản ghi nhật ký đang chọn.

### Quản lý trạng thái giao diện
- Danh sách bản ghi `AuditLog`, tổng bản ghi (`total`) và trang hiện tại (`PAGE_SIZE = 20`), trạng thái tải/lỗi.
- Giá trị bộ lọc trực tiếp và giá trị bộ lọc trễ với chu kỳ debounce `300ms` (tự động đưa trang về `1` khi thay đổi), bộ lọc nhanh cục bộ trên trang và đối tượng nhật ký đang mở chi tiết.

### Tích hợp API
- `ApiClient.getAuditLogs({ page, page_size: PAGE_SIZE, action, entity_type, user_id, from, to })` $\rightarrow$ `GET /api/v1/audit-logs`.

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phân trang | Giao diện phác thảo cục bộ ban đầu chỉ đọc danh sách đơn giản từ `ApiClient.getAuditLogs()`, chưa có bộ lọc ngày/đối tượng/người thực hiện và thiếu modal đối chiếu `old_value`/`new_value`. | Thiết kế và triển khai màn hình `AuditLogsPage.tsx` (`/admin/audit-logs`) kết nối API phân trang `PAGE_SIZE = 20`, 5 bộ lọc máy chủ (`action`, `entity_type`, `user_id`, `from`, `to`), thanh tìm nhanh cục bộ và Modal xem chi tiết JSON `old_value`/`new_value`. | Khởi tạo phiên bản |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Sao lưu / Phục hồi | Qua kiểm thử giao diện (`BUG_FE_US_32_AUDIT_DEBOUNCE_04`), phát hiện các ô lọc văn bản gọi API ngay khi gõ không qua debounce `300ms`, danh sách gợi ý `<datalist>` chứa mã hành động chưa khớp Backend (`CREATE_HOUSEHOLD`, `CLOSE_PERIOD`), và `DashboardPage.tsx` còn hiển thị trạng thái sao lưu bằng tiếng Anh. | Bổ sung cặp state trễ `debouncedAction`, `debouncedEntityType`, `debouncedUserId` (`300ms`, tự động đặt `page = 1`) giúp tránh gửi yêu cầu liên tục khi người dùng đang gõ. | `BUG_FE_US_32_AUDIT_DEBOUNCE_04` |
| Sao lưu / Phục hồi | — | Chuẩn hóa hằng số gợi ý `AUDIT_ACTION_OPTIONS` và `AUDIT_ENTITY_OPTIONS` đồng bộ với Backend, đồng thời Việt hóa bảng nhãn `BACKUP_STATUS_META` trên `DashboardPage.tsx`. | Đồng bộ theo phiên bản |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Nhật ký kiểm toán | Chưa rà soát đối chiếu trạng thái ổn định cuối Sprint của tài liệu thiết kế giao diện sau giai đoạn tích hợp Sprint 3. | Cập nhật rà soát tài liệu thiết kế Frontend cuối Sprint, xác nhận `AuditLogsPage.tsx` và luồng tích hợp `ApiClient.getAuditLogs` đồng bộ với đặc tả `AUDIT_LOG.md` (`v1.3`), thiết kế Backend, `docs/openapi.yaml` và kiểm thử tích hợp. | Đồng bộ theo phiên bản |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Mô hình vai trò | Thiết kế Frontend `v1.2` còn điều hướng fallback khi không đủ quyền về `/dashboard`, giả định `ADMIN` truy cập `DashboardPage.tsx`, gợi ý hành động/thực thể chưa bao phủ đầy đủ phân hệ thu hộ/miễn giảm/khôi phục và mô tả còn chứa tên biến state nội bộ. | Đồng bộ chuẩn 4 SSOT (`CR-FE-01`): sửa fallback `RoleRoute` đúng **5 vai trò**, tách `ADMIN` khỏi `DashboardPage` theo `Ma trận R21/R23`, bổ sung hiển thị `username`/`user_full_name` từ `AuditLog`, mở rộng gợi ý lọc đủ 5 vai trò/tiện ích/sao lưu và chuẩn hóa văn phong Design-Before-Code sạch khỏi biến state nội bộ. | `CR-FE-01` |
