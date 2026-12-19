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

## Truy vết Tiêu chí nghiệm thu (AC Traceability)

| US / AC | Thành phần thiết kế | Ghi chú |
| :--- | :--- | :--- |
| `AC-32.1` | `AuditLogsPage` (`/admin/audit-logs`), `ApiClient.getAuditLogs`, `Modal` | Lọc 5 tiêu chí (`action`, `entity_type`, `user_id`, `from`, `to`) debounce `300ms`; hiển thị `username`/`user_full_name`, bảng `PAGE_SIZE = 20` và Modal đối chiếu JSON `old_value`/`new_value`, `reason`, `ip_address`, `user_agent` |
| `AC-32.2` | `AuditLogsPage`, `RoleRoute(['ADMIN'])`, `Sidebar` | Giao diện chỉ đọc (không có nút tạo/sửa/xóa), ẩn khỏi các vai trò khác `ADMIN` và điều hướng fallback theo vai trò |

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| `AuditLogsPage.tsx` | Bản phác thảo cục bộ thiếu bộ lọc và modal chi tiết | Xây dựng `/admin/audit-logs` phân trang `PAGE_SIZE = 20`, 5 bộ lọc máy chủ và tìm nhanh | Khởi tạo phiên bản |
| Modal JSON chi tiết | Chưa có hộp thoại đối chiếu | Thêm Modal hiển thị `old_value`/`new_value` định dạng JSON | Khởi tạo phiên bản |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Debounce bộ lọc văn bản | Gọi API trực tiếp khi gõ | Thêm `debouncedAction`, `debouncedEntityType`, `debouncedUserId` (`300ms`, reset `page = 1`) | `BUG_FE_US_32_AUDIT_DEBOUNCE_04` |
| `AUDIT_ACTION_OPTIONS` / `AUDIT_ENTITY_OPTIONS` | `<datalist>` chứa mã cũ (`CREATE_HOUSEHOLD`, `CLOSE_PERIOD`) | Chuẩn hóa hằng số gợi ý đồng bộ với Backend | `BUG_FE_US_32_AUDIT_DEBOUNCE_04` |
| `BACKUP_STATUS_META` | `DashboardPage.tsx` hiển thị trạng thái sao lưu tiếng Anh | Việt hóa bảng nhãn trạng thái sao lưu | `BUG_FE_US_32_AUDIT_DEBOUNCE_04` |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Đối chiếu cuối Sprint | Chưa rà soát đồng bộ sau Sprint 3 | Đối chiếu `AUDIT_LOG.md` (`v1.3`), thiết kế BE, `docs/openapi.yaml` và kiểm thử | Đồng bộ theo phiên bản |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Fallback `RoleRoute` | Điều hướng fallback mặc định về `/dashboard` | Phân luồng fallback theo đủ 5 vai trò | `CR-FE-01` |
| Phân tách `ADMIN` khỏi `DashboardPage` | Giả định `ADMIN` truy cập `DashboardPage.tsx` | Tách `ADMIN` chỉ dùng `/admin/*` theo `Ma trận R21/R23` | `CR-FE-01` |
| `AuditLog.username` / `user_full_name` | Chưa hiển thị trên bảng nhật ký | Bổ sung hiển thị `username`/`user_full_name` từ `AuditLog` | `CR-FE-01` |
| Gợi ý hành động & thực thể | Chưa bao phủ thu hộ/miễn giảm/khôi phục | Mở rộng gợi ý lọc cho cả 5 vai trò và nghiệp vụ mới | `CR-FE-01` |
| Văn phong thiết kế | Còn tên biến state nội bộ | Chuẩn hóa Design-Before-Code, gỡ tên biến state nội bộ | `CR-FE-01` |
