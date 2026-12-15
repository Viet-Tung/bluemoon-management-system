# Thiết kế Frontend cụm Báo cáo Công an

## Phiên bản hiện tại
v1.1

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [POLICE_REPORT.md](../../../specs/sprint_3/POLICE_REPORT.md) (`v1.2`)
- Thiết kế Backend tương ứng: [POLICE_REPORT.md](../backend/POLICE_REPORT.md) (`v1.1`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)

### Kiến trúc thành phần
Thành phần giao diện phục vụ trích xuất và in hồ sơ biến động cư trú cho Công an ở phiên bản hiện tại đặt trong `ResidentsPage.tsx` (khối `eventsPrintSheet` in qua `createPortal`), kết hợp dữ liệu lọc tạm trú/tạm vắng tại `TemporaryStaysPage.tsx` và stylesheet `@media print` trong `index.css`:

```text
frontend/src/
├── index.css                                  # .print-portal-root và @media print ẩn .no-print khi in
├── api/index.ts                               # ApiClient.getResidentEvents(residentId)
└── pages/residents/
    ├── ResidentsPage.tsx                      # Modal biến động & khối eventsPrintSheet in qua createPortal
    └── TemporaryStaysPage.tsx                 # Bảng tổng hợp tạm trú, tạm vắng & sắp hết hạn theo bộ lọc
```

### Sơ đồ chuyển màn hình

```mermaid
flowchart LR
    A[ResidentsPage /residents] --> B[Bam bieu tuong lich su nhan khau]
    B --> C[Mo Modal Bien dong nhan khau]
    C --> D[Tai GET residents id events]
    D --> E[Render eventsPrintSheet trong Modal va Portal]
    E --> F[Bam In lich su bien dong -> window.print]
```

### Bố cục màn hình
- **Khối Biến động & In phiếu (`eventsPrintSheet` trong `ResidentsPage.tsx`)**: Trình bày dạng phiếu báo cáo dọc sẵn sàng in khổ giấy (`Chung cư BlueMoon • Hồ sơ biến động cư trú`), gồm họ tên, mã hộ, căn hộ, số CCCD và bảng chi tiết 3 cột (`Ngày hiệu lực`, `Loại biến động` có `Badge` phân màu qua `EVENT_TYPE_META`, `Lý do / Ghi chú`).
- **Thanh nút tác vụ modal**: Nút `Đóng` và nút `In lịch sử biến động` (kích hoạt `window.print()`, tự ẩn cùng toàn bộ vỏ giao diện bằng lớp `.no-print`).

### Thành phần giao diện
- `eventsPrintSheet` kết xuất kép vào trong `Modal` (xem trước) và vào `document.body` qua `createPortal(<div className="print-portal-root" aria-hidden="true">...</div>, document.body)`.
- **Ghi chú phạm vi**: Giao diện hiện tại chưa có nút tải tệp Excel/PDF tổng hợp toàn chung cư theo mẫu `DOC-03` do Backend chưa có endpoint báo cáo gộp tương ứng.

### Quản lý trạng thái giao diện
- `eventsTarget: Resident | null`, `eventsList: ResidencyEvent[]`, `loadingEvents: boolean`, `eventsError: string | null`.
- Tái tải đồng bộ lịch sử qua `handleReloadEvents(residentId)` gọi song song `ApiClient.getResidentEvents` và `ApiClient.getResident`.

### Tích hợp API
- `ApiClient.getResidentEvents(residentId)` $\rightarrow$ `GET /api/v1/residents/{resident_id}/events` (`ADMIN`, `ACCOUNTANT`).

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
- Chưa có thiết kế khối giao diện xem và in lịch sử biến động cư trú phục vụ `US-11`.

#### Nội dung mới
- Thiết lập thiết kế Frontend cho cụm Báo cáo Công an gồm khối biểu mẫu `eventsPrintSheet` kết xuất kép trong `Modal` và `createPortal` (`.print-portal-root`), nút `In lịch sử biến động` (`window.print()`) trên `ResidentsPage.tsx` kèm quy tắc chỉ hiển thị thao tác cho nhân khẩu chưa xóa mềm (`!r.is_deleted`), phối hợp cùng trang lọc tạm trú/tạm vắng `TemporaryStaysPage.tsx`.

### v1.1

#### Nội dung cũ
- Cần rà soát và ghi nhận rõ phạm vi thiết kế giao diện `US-11` trong Sprint 3, phân tách cơ chế in hồ sơ biến động trên trình duyệt với việc xuất tệp tổng hợp `DOC-03` trước khi nghiệm thu.

#### Nội dung mới
- Hoàn thiện và đóng băng tài liệu Thiết kế Frontend cụm Báo cáo Công an cho giai đoạn nghiệm thu cuối Sprint 3.
- Giữ nguyên ghi chú phạm vi cụ thể: giao diện triển khai cơ chế in hồ sơ biến động cá nhân `eventsPrintSheet` trên `ResidentsPage.tsx` kết hợp bộ lọc `TemporaryStaysPage.tsx`, chưa bổ sung nút tải tệp Excel/PDF tổng hợp toàn khu `DOC-03` do Backend chưa có endpoint báo cáo gộp tương ứng.
- Xác nhận đồng bộ nhất quán với đặc tả `POLICE_REPORT.md`, thiết kế Backend tương ứng và hợp đồng API `docs/openapi.yaml`.
