# Đặc tả cụm Báo cáo Công an

## Phiên bản hiện tại
v1.2

## Nội dung

### Người viết
Backend Developer, Frontend Developer

### Phạm vi tính năng
Cụm tính năng Báo cáo Công an (`US-11`) thuộc Sprint 3 (`16/11/2026 - 27/11/2026` theo kế hoạch `Plan.pdf`; xây dựng trên Git trong hai đợt `07/12/2026` và `12/12/2026`), phục vụ tra cứu tập trung dữ liệu biến động cư trú và tạm trú/tạm vắng phục vụ lập hồ sơ báo cáo Công an khu vực.

- `US-11` (Phạm vi thực tế đã triển khai đến `HEAD`): Cung cấp API truy xuất dòng thời gian biến động cư trú theo từng nhân khẩu (`GET /api/v1/residents/{resident_id}/events`, được gắn `x-user-stories: ["US-11"]` trong `docs/openapi.yaml`), kết hợp các API danh sách tạm trú/tạm vắng/cảnh báo hết hạn (`temporary_stays.py`), và trang in trình duyệt biểu mẫu `Hồ sơ biến động cư trú` trong `ResidentsPage.tsx` (`window.print()`, `.print-portal-root`).
- **Ghi chú đối chiếu hợp đồng (`AC-11.1`)**: Tại thời điểm `HEAD`, hệ thống chưa tách endpoint máy chủ xuất gộp biểu mẫu tổng hợp `DOC-03` dạng tệp nhị phân Excel/PDF toàn chung cư (như `/reports/police` hay `/reports/demographics`); việc kết xuất hồ sơ biến động được thực hiện qua API lịch sử `GET /residents/{resident_id}/events` kèm chế độ in trình duyệt trên `ResidentsPage` và lọc danh sách trên `TemporaryStaysPage`.

### Kiến trúc áp dụng
- **Timeline Query Endpoint**: `list_residency_events` tại `backend/app/routers/residents.py` truy vấn bảng `residency_events` của nhân khẩu chưa xóa mềm, sắp xếp giảm dần theo `effective_date DESC, id DESC`, giới hạn cho vai trò `ADMIN` và `ACCOUNTANT`.
- **Cross-Module Operational Views**: Kết hợp danh mục nhân khẩu (`ResidentsPage`), danh sách biến động cá nhân (`GET /residents/{id}/events`), danh sách tạm trú (`GET /temporary-stays`), tạm vắng (`GET /temporary-absences`) và cảnh báo sắp hết hạn (`GET /temporary-stays/expiring`).
- **Browser Print Portal (`createPortal`)**: `ResidentsPage.tsx` tái sử dụng `.print-portal-root` và `@media print` trong `index.css` để xuất bảng lịch sử biến động sạch qua trình duyệt (`In lịch sử biến động`).

### Công nghệ áp dụng
- **Backend**: Python 3.14.2, FastAPI 0.162.0, SQLAlchemy 2.1.6 (`select`, `ResidencyEvent`), Pydantic 2.14.2 (`ResidencyEvent` schema).
- **Database**: PostgreSQL 16 (bảng `residency_events`, `residents`, `temporary_residences`, `temporary_absences`).
- **Frontend**: React 19.3.1, TypeScript ~7.0.2, `ResidentsPage.tsx` (`eventsPrintSheet`, `createPortal`, `window.print()`), `TemporaryStaysPage.tsx`.

### Danh sách User Story

#### US-11

##### Mô tả nhu cầu
Ban Quản Trị (`ADMIN`) và Kế toán (`ACCOUNTANT`) cần tra cứu đầy đủ lịch sử biến động nhân khẩu và tình hình tạm trú, tạm vắng để lập và in hồ sơ báo cáo định kỳ nộp Công an khu vực.

##### Tiêu chí nghiệm thu
- `AC-11.1` (Mức đáp ứng thực tế trong Sprint 3):
  - `GET /api/v1/residents/{resident_id}/events` trả về đúng trình tự thời gian mọi biến động của nhân khẩu chưa xóa mềm (`CHUYEN_DEN`, `CHUYEN_DI`, `SINH`, `QUA_DOI`, `TAM_VANG`, `TRO_VE`); từ chối nhân khẩu đã xóa mềm hoặc không tồn tại bằng `404 NOT_FOUND`.
  - Giao diện `ResidentsPage` hỗ trợ xem bảng lịch sử biến động và in phiếu `Hồ sơ biến động cư trú` qua `In lịch sử biến động` (`window.print()`); màn hình `TemporaryStaysPage` tổng hợp đầy đủ danh sách tạm trú/tạm vắng theo trạng thái.
  - Phần xuất tệp Excel/PDF gộp toàn khu theo mẫu `DOC-03` ở backend hiện chưa có endpoint riêng trong `openapi.yaml` và được ghi nhận để chuyển tiếp hoàn thiện nếu mở rộng báo cáo Sprint 4.

### Đặc tả Use Case

#### UC-11

##### Tác nhân
Ban Quản Trị (`ADMIN`), Kế toán (`ACCOUNTANT`).

##### Luồng xử lý chính
1. Nhân sự mở màn hình `/residents`, chọn hộ gia đình và bấm biểu tượng lịch sử trên một nhân khẩu chưa bị xóa mềm.
2. Giao diện gọi song song `GET /api/v1/residents/{id}/events` và `GET /api/v1/residents/{id}`.
3. Backend xác nhận nhân khẩu tồn tại với `is_deleted = False`, truy vấn toàn bộ `ResidencyEvent` của nhân khẩu theo thứ tự mới nhất trước và trả về danh sách.
4. Giao diện hiển thị bảng `eventsPrintSheet` kèm nút `In lịch sử biến động`; khi bấm in, `createPortal` đưa phiếu vào `.print-portal-root` và gọi `window.print()` để xuất bản in sạch hoặc lưu PDF từ trình duyệt.
5. Song song đó, `ADMIN` có thể mở `/temporary-stays` để lọc và rà soát toàn bộ khách tạm trú (`GET /temporary-stays`), cư dân tạm vắng (`GET /temporary-absences`) và các trường hợp sắp hết hạn (`GET /temporary-stays/expiring`).

##### Ngoại lệ
- Nhân khẩu không tồn tại hoặc đã xóa mềm (`is_deleted = True`) $\rightarrow$ `404 NOT_FOUND`.
- Tài khoản thuộc vai trò `TREASURER` hoặc `RESIDENT` gọi `GET /residents/{id}/events` $\rightarrow$ `403 FORBIDDEN`.

### Sơ đồ hoạt động

```mermaid
flowchart TD
    A[ADMIN / ACCOUNTANT chon nhan khau tai ResidentsPage] --> B[Goi GET residents id events]
    B --> C{Nhan khau ton tai va chua xoa mem}
    C -- Khong --> D[Tra 404 NOT_FOUND]
    C -- Co --> E[Truy van residency_events DESC va tra JSON]
    E --> F[Render bang eventsPrintSheet trong Modal + Portal]
    F --> G[Bam In lich su bien dong -> window.print]
```

### Dữ liệu xử lý
- **`residency_events`**: `id`, `resident_id`, `temporary_residence_id`, `event_type`, `effective_date`, `reason`, `created_by`, `created_at`.
- Nguồn bổ trợ đối chiếu tạm trú/tạm vắng: `temporary_residences` và `temporary_absences`.

### Hợp đồng API
Tuân thủ [openapi.yaml](../../openapi.yaml) và [API_CONTRACT.md](../../API_CONTRACT.md):
- `GET /api/v1/residents/{resident_id}/events` (`operationId: listResidencyEvents`): Vai trò `ADMIN`, `ACCOUNTANT`; trả `200 OK` (`List[ResidencyEvent]`) hoặc `404 NOT_FOUND`.
- Các API bổ trợ tra cứu danh sách báo cáo: `GET /api/v1/temporary-stays`, `GET /api/v1/temporary-stays/expiring`, `GET /api/v1/temporary-absences` (`ADMIN`).
- **Trạng thái hợp đồng xuất tệp**: Chưa tồn tại endpoint backend riêng xuất file `.xlsx`/`.pdf` tổng hợp `DOC-03` trong `docs/openapi.yaml` hay `routers/reports.py` ở bản hiện hành.

### Thiết kế giao diện
- **Khối Biến động nhân khẩu trên `ResidentsPage.tsx`**: Hiển thị tiêu đề `Chung cư BlueMoon • Hồ sơ biến động cư trú`, tên nhân khẩu, mã hộ, mã căn, CCCD, bảng 3 cột (`Ngày hiệu lực`, `Loại biến động`, `Lý do / Ghi chú`) và nút `In lịch sử biến động` (bị vô hiệu khi đang tải `loadingEvents`).

### Tiêu chuẩn hoàn thành
- Các kịch bản kiểm thử `GET /residents/{id}/events` trong `test_us07_11_residency_stays.py` (`26` ca chung cụm cư trú) đạt 100% `passed`.
- Đặc tả phản ánh chính xác ranh giới giữa tính năng đã triển khai (`listResidencyEvents` + in phiếu trình duyệt) và hạng mục chưa có endpoint xuất tệp `DOC-03` tổng hợp trên server.

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
- Chưa có đặc tả cho API truy xuất biến động cư trú `US-11` và giao diện xem/in hồ sơ biến động phục vụ đối chiếu báo cáo Công an.

#### Nội dung mới
- Thiết lập đặc tả ban đầu cho cụm Báo cáo Công an (`US-11`), quy định endpoint `GET /api/v1/residents/{resident_id}/events` (`list_residency_events`) truy vấn lịch sử `residency_events` sắp giảm dần theo `effective_date DESC, id DESC` cho `ADMIN` và `ACCOUNTANT`.
- Thiết kế khối biểu mẫu in `eventsPrintSheet` kết xuất qua `createPortal` (`.print-portal-root`) trên `ResidentsPage.tsx`, kết hợp dữ liệu tra cứu tạm trú/tạm vắng tại `TemporaryStaysPage.tsx`.

### v1.1

#### Nội dung cũ
- Qua kiểm thử tích hợp giao diện `ResidentsPage.tsx`, phát hiện nút mở modal biến động vẫn hiển thị ở các dòng nhân khẩu đã xóa mềm dù API từ chối bằng `404 NOT_FOUND` (`BUG_FE_US_07_RESIDENT_EVENTS_BTN_03`).

#### Nội dung mới
- Bổ sung quy tắc ẩn nút `Lịch sử & ghi nhận biến động cư trú` khi `r.is_deleted = true` (`!r.is_deleted`) trên `ResidentsPage.tsx` nhằm đồng bộ với điều kiện lọc nhân khẩu hiện hữu của Backend và ngăn thao tác phát sinh lỗi `404`.

### v1.2

#### Nội dung cũ
- Cần xác định rõ mức độ đáp ứng thực tế của `US-11` trong Sprint 3 giữa `list_residency_events` kèm in phiếu trình duyệt với hạng mục xuất tệp tổng hợp toàn khu `DOC-03` trước khi nghiệm thu.

#### Nội dung mới
- Hoàn thiện và đóng băng tài liệu Đặc tả cụm Báo cáo Công an cho giai đoạn nghiệm thu cuối Sprint 3.
- Giữ nguyên ghi chú phạm vi cụ thể: triển khai Sprint 3 đáp ứng `US-11` thông qua `list_residency_events` (`GET /api/v1/residents/{resident_id}/events`), các API danh sách `temporary_stays.py` và cơ chế in trình duyệt `eventsPrintSheet` trên `ResidentsPage.tsx`; chưa có endpoint máy chủ xuất tệp Excel/PDF tổng hợp `DOC-03` trong `docs/openapi.yaml` hay `routers/reports.py`.
- Xác nhận đồng bộ nhất quán giữa đặc tả, hợp đồng API `docs/openapi.yaml`, lược đồ cơ sở dữ liệu `database/01_schema.sql` và bộ kiểm thử tích hợp `test_us07_11_residency_stays.py`.
