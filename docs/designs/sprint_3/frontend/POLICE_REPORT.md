# Thiết kế Frontend cụm Báo cáo Công an

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [POLICE_REPORT.md](../../../specs/sprint_3/POLICE_REPORT.md) (`v2.0`)
- Thiết kế Backend tương ứng: [POLICE_REPORT.md](../backend/POLICE_REPORT.md) (`v2.0`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)

### Kiến trúc thành phần
Thành phần giao diện phục vụ lập và xuất báo cáo nhân khẩu Công an mẫu `DOC-03` (`US-11`) cho `BQT` gồm trang/khối Báo cáo nhân khẩu theo kỳ kết hợp chức năng xem & in chi tiết lịch sử biến động theo hộ và nhân khẩu:

```text
frontend/src/
├── App.tsx                                    # Tuyến báo cáo Công an (RoleRoute(['BQT']))
├── index.css                                  # .print-portal-root và @media print ẩn .no-print khi in
├── types/index.ts                             # ResidencyReport, ResidencyReportRow, ResidencyEvent
├── api/index.ts                               # getResidencyReport(from, to, format), getHouseholdEvents, getResidentEvents
└── pages/residents/
    ├── PoliceReportPage.tsx                   # Báo cáo nhân khẩu DOC-03 theo kỳ from..to & xuất Excel/PDF
    ├── ResidentsPage.tsx                      # Modal lịch sử biến động cá nhân & in phiếu trình duyệt
    └── TemporaryStaysPage.tsx                 # Đối chiếu danh sách tạm trú, tạm vắng & cảnh báo quá hạn
```

### Sơ đồ chuyển màn hình

```mermaid
flowchart LR
    A[Menu Bao cao Nhan khau BQT] --> B[Chon ky from..to & bam Tao bao cao]
    B --> C[Goi GET /api/v1/reports/residency]
    C --> D[Hien thi the tong hop & bang chi tiet]
    D --> E[Bam Xuat Excel / PDF DOC-03]
    A2[ResidentsPage / HouseholdsPage] --> B2[Xem & In lich su bien dong chi tiet]
```

### Bố cục màn hình
- **Phân quyền giao diện**: Chỉ hiển thị tuyến và nút lập/xuất Báo cáo nhân khẩu Công an (`US-11`) cho vai trò **`BQT`** (`ADMIN`, `ACCOUNTANT`, `TREASURER`, `RESIDENT` không được truy cập).
- **Màn hình Báo cáo nhân khẩu (`DOC-03`)**:
  - Thanh tham số kỳ báo cáo: bộ chọn ngày `Từ ngày` (`from`) và `Đến ngày` (`to`), nút `Tạo báo cáo`, cùng 2 nút `Xuất Excel` và `Xuất PDF` (chỉ kích hoạt sau khi có kỳ hợp lệ).
  - Hàng thẻ tổng hợp: `Thường trú`, `Tạm trú`, `Tạm vắng`, `Biến động tăng`, `Biến động giảm` khớp số lượng chi tiết.
  - Bảng chi tiết `ResidencyReportRow`: `Mã căn hộ`, `Mã hộ`, `Họ tên`, `Ngày sinh`, `Giới tính`, `CCCD`, `Địa chỉ thường trú`, `Quan hệ chủ hộ`, `Trạng thái cư trú`, `Biến động`, `Ngày hiệu lực`.
- **Khối Biến động & In phiếu trên `ResidentsPage.tsx`**: Cho phép `BQT` xem dòng thời gian biến động và in phiếu chi tiết qua trình duyệt.

### Thành phần giao diện
- `PoliceReportPage` (hoặc tab chuyên trách Báo cáo Công an): biểu mẫu lọc khoảng thời gian, thẻ thống kê tổng hợp, bảng chi tiết phân trang/cuộn và nút tải tệp Excel/PDF mẫu `DOC-03`.
- Phiếu in lịch sử biến động qua `createPortal` (`.print-portal-root`) trên `ResidentsPage.tsx`.

### Quản lý trạng thái giao diện
- Trạng thái kỳ báo cáo `from..to`, kết quả tổng hợp `ResidencyReport` từ API, trạng thái tải dữ liệu và trạng thái đang xuất tệp nhị phân `.xlsx`/`.pdf` (hiển thị thông báo lỗi cụ thể nếu `from > to` hoặc mất kết nối).
- Trạng thái xem lịch sử biến động hộ/nhân khẩu đang chọn để đối chiếu và in.

### Tích hợp API
- Báo cáo nhân khẩu tổng hợp & xuất mẫu `DOC-03` (`BQT`): `GET /api/v1/reports/residency?from=...&to=...` (JSON) và `GET /api/v1/reports/residency?from=...&to=...&format=xlsx|pdf`.
- Chi tiết lịch sử biến động bổ trợ (`BQT`): `GET /api/v1/households/{id}/events`, `GET /api/v1/residents/{id}/events`.

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Xuất báo cáo | Chưa có thiết kế khối giao diện xem và in lịch sử biến động cư trú phục vụ `US-11`. | Thiết lập thiết kế Frontend cho cụm Báo cáo Công an gồm khối biểu mẫu `eventsPrintSheet` kết xuất kép trong `Modal` và `createPortal` (`.print-portal-root`), nút `In lịch sử biến động` (`window.print()`) trên `ResidentsPage.tsx` kèm quy tắc chỉ hiển thị thao tác cho nhân khẩu chưa xóa mềm (`!r.is_deleted`), phối hợp cùng trang lọc tạm trú/tạm vắng `TemporaryStaysPage.tsx`. | `US-11` |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Xuất báo cáo | Cần rà soát và ghi nhận rõ phạm vi thiết kế giao diện `US-11` trong Sprint 3, phân tách cơ chế in hồ sơ biến động trên trình duyệt với việc xuất tệp tổng hợp `DOC-03` trước khi nghiệm thu. | chốt phiên bản tài liệu Thiết kế Frontend cụm Báo cáo Công an cho giai đoạn nghiệm thu cuối Sprint 3. | `US-11`, `DOC-03` |
| Bề mặt API | — | Giữ nguyên ghi chú phạm vi cụ thể: giao diện triển khai cơ chế in hồ sơ biến động cá nhân `eventsPrintSheet` trên `ResidentsPage.tsx` kết hợp bộ lọc `TemporaryStaysPage.tsx`, chưa bổ sung nút tải tệp Excel/PDF tổng hợp toàn khu `DOC-03` do Backend chưa có endpoint báo cáo gộp tương ứng. | `DOC-03` |
| Hợp đồng OpenAPI | — | Xác nhận đồng bộ nhất quán với đặc tả `POLICE_REPORT.md`, thiết kế Backend tương ứng và hợp đồng API `docs/openapi.yaml`. | Đồng bộ theo phiên bản |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Xuất báo cáo | Giao diện chỉ mô tả in lịch sử biến động cá nhân qua `ResidentsPage.tsx`, chưa có màn hình lập Báo cáo nhân khẩu theo kỳ `from..to` và xuất Excel/PDF mẫu `DOC-03`, cấp quyền cho `ADMIN`/`ACCOUNTANT` và liệt kê tên biến state React. | Bổ sung giao diện lập & xuất Báo cáo nhân khẩu mẫu `DOC-03` kết nối `GET /api/v1/reports/residency` (`AC-11.1`, `AC-11.2`), giới hạn riêng cho `RoleRoute(['BQT'])`, gỡ bỏ tên biến state code-first. | `DOC-03`, `AC-11.1`, `AC-11.2` |
