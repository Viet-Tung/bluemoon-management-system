# Thiết kế Frontend cụm Nhật ký Thao tác

## Phiên bản hiện tại
v1.2

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [AUDIT_LOG.md](../../../specs/sprint_2/AUDIT_LOG.md) (`v1.3`)
- Thiết kế Backend tương ứng: [AUDIT_LOG.md](../backend/AUDIT_LOG.md) (`v1.3`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)

### Kiến trúc thành phần
Cụm Nhật ký Thao tác trên tầng giao diện được gắn vào tuyến đường `/admin/audit-logs`, dùng `Modal` xem chi tiết JSON và gọi API tập trung qua `ApiClient`:

```text
frontend/src/
├── App.tsx                                 # Route /admin/audit-logs trong RoleRoute(['ADMIN'])
├── components/layout/Sidebar.tsx           # Mục "Nhật ký hoạt động" (chỉ ADMIN)
├── types/index.ts                          # Interface AuditLog, Page<AuditLog>
├── api/index.ts                            # ApiClient.getAuditLogs(params)
└── pages/
    ├── admin/AuditLogsPage.tsx             # Màn hình tra cứu & lọc audit_logs (444 dòng)
    └── dashboard/DashboardPage.tsx         # Widget nhật ký gần đây & badge trạng thái sao lưu
```

### Sơ đồ chuyển màn hình

```mermaid
flowchart LR
    A[Menu Quan tri he thong] --> B[RoleRoute ADMIN]
    B -- Khong du quyen --> C[Chuyen huong dashboard]
    B -- ADMIN --> D[Man hinh AuditLogsPage]
    D --> E[Chon loc hoac chuyen trang]
    D --> F[Bam dong nhat ky -> Modal JSON]
```

### Bố cục màn hình
- **Thanh tiêu đề và lọc (`AuditLogsPage.tsx`)**: Khung lọc phía trên gồm 5 trường truy vấn máy chủ (`actionFilter` gắn `datalist#audit-actions`, `entityTypeFilter` gắn `datalist#audit-entities`, `userIdFilter`, `fromDate`, `toDate`) kèm nút đặt lại bộ lọc, và một ô tìm nhanh cục bộ (`quickFilter`) trên dữ liệu trang hiện tại.
- **Bảng dữ liệu phân trang**: Hiển thị `PAGE_SIZE = 20` bản ghi mỗi trang với thời gian, ID người thao tác, hành động, đối tượng, lý do tóm tắt, địa chỉ IP và nút xem chi tiết; thanh phân trang `Trang trước`/`Trang sau` hiển thị đúng `total`.
- **Modal Chi tiết JSON**: Tiêu đề `Chi tiết nhật ký hoạt động #id - action`, trình bày hai cột so sánh `old_value` và `new_value` định dạng JSON cùng `reason`, `ip_address` và `user_agent`.

### Thành phần giao diện
- `AuditLogsPage`: Sử dụng danh sách gợi ý đồng bộ Backend `AUDIT_ACTION_OPTIONS` (từ `CHANGE_ROLE`, `LOCK_USER` đến `CREATE_BILLING_PERIOD`, `CLOSE_BILLING_PERIOD`, `CREATE_BACKUP`) và `AUDIT_ENTITY_OPTIONS` (`USER`, `HOUSEHOLD`, `RESIDENT`, `VEHICLE`, `FEE_TYPE`, `FEE_RATE`, `FEE_EXEMPTION`, `BILLING_PERIOD`, `UTILITY_READING`, `SYSTEM`, `ENDPOINT`).
- `Modal`: Hộp thoại hiển thị chi tiết JSON `selectedLog` khi người dùng chọn một dòng.

### Quản lý trạng thái giao diện
- Dữ liệu danh sách: `logs: AuditLog[]`, `total: number`, `page: number` (`1`), `loading: boolean`, `errorMessage: string | null`.
- Bộ lọc trực tiếp và bộ lọc trễ: `actionFilter`, `entityTypeFilter`, `userIdFilter` kết hợp `debouncedAction`, `debouncedEntityType`, `debouncedUserId` qua `setTimeout(..., 300)` (tự động reset `page = 1` khi thay đổi), cùng `fromDate`, `toDate`, `quickFilter`, `selectedLog`.

### Tích hợp API
- `ApiClient.getAuditLogs({ page, page_size: PAGE_SIZE, action, entity_type, user_id, from, to })` $\rightarrow$ `GET /api/v1/audit-logs`.
- Trên `DashboardPage.tsx`, khi `isAdmin && !mustChangePassword`, gọi song song `ApiClient.getAuditLogs({ page: 1, page_size: 5 })` hiển thị hoạt động gần đây và dùng `BACKUP_STATUS_META` (`Thành công`, `Đang sao lưu`, `Chờ xử lý`, `Thất bại`) cho danh sách sao lưu.

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
- Giao diện phác thảo cục bộ ban đầu chỉ đọc danh sách đơn giản từ `ApiClient.getAuditLogs()`, chưa có bộ lọc ngày/đối tượng/người thực hiện và thiếu modal đối chiếu `old_value`/`new_value`.

#### Nội dung mới
- Thiết kế và triển khai màn hình `AuditLogsPage.tsx` (`/admin/audit-logs`) kết nối API phân trang `PAGE_SIZE = 20`, 5 bộ lọc máy chủ (`action`, `entity_type`, `user_id`, `from`, `to`), thanh tìm nhanh cục bộ và Modal xem chi tiết JSON `old_value`/`new_value`.

### v1.1

#### Nội dung cũ
- Qua kiểm thử giao diện (`BUG_FE_US_32_AUDIT_DEBOUNCE_04`), phát hiện các ô lọc văn bản gọi API ngay khi gõ không qua debounce `300ms`, danh sách gợi ý `<datalist>` chứa mã hành động chưa khớp hoàn toàn Backend (`CREATE_HOUSEHOLD`, `CLOSE_PERIOD`), và `DashboardPage.tsx` còn hiển thị trạng thái sao lưu bằng tiếng Anh.

#### Nội dung mới
- Bổ sung cặp state trễ `debouncedAction`, `debouncedEntityType`, `debouncedUserId` (`300ms`, tự động đặt `page = 1`) giúp tránh gửi yêu cầu liên tục khi người dùng đang gõ.
- Chuẩn hóa hằng số gợi ý `AUDIT_ACTION_OPTIONS` và `AUDIT_ENTITY_OPTIONS` đồng bộ với Backend, đồng thời Việt hóa bảng nhãn `BACKUP_STATUS_META` trên `DashboardPage.tsx`.

### v1.2

#### Nội dung cũ
- Chưa rà soát đối chiếu trạng thái ổn định cuối Sprint của tài liệu thiết kế giao diện sau giai đoạn tích hợp Sprint 3.

#### Nội dung mới
- Hoàn thiện rà soát tài liệu thiết kế Frontend cuối Sprint, xác nhận `AuditLogsPage.tsx` và luồng tích hợp `ApiClient.getAuditLogs` đồng bộ hoàn toàn với đặc tả `AUDIT_LOG.md` (`v1.3`), thiết kế Backend, `docs/openapi.yaml` và kiểm thử tích hợp.
