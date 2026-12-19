# Đặc tả cụm Báo cáo Công an

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Người viết
Backend Developer, Frontend Developer

### Phạm vi tính năng
Cụm tính năng Báo cáo Công an (`US-11`) thuộc Sprint 3 theo kế hoạch [Plan.pdf](../../Plan.pdf), phục vụ `BQT` lập báo cáo tổng hợp tình hình nhân khẩu thường trú, tạm trú, tạm vắng, biến động tăng/giảm theo khoảng thời gian (`from`..`to`) và xuất tệp Excel/PDF đúng mẫu quy định (`DOC-03`) để cung cấp cho tổ dân phố và Công an khu vực.

- `US-11`: Truy vấn số liệu tổng hợp và danh sách chi tiết nhân khẩu thường trú, tạm trú, tạm vắng, biến động tăng/giảm trong kỳ báo cáo qua `GET /api/v1/reports/residency` và xuất tệp `.xlsx`/`.pdf` mẫu `DOC-03` (`AC-11.1`, `AC-11.2`), kết hợp đối chiếu dòng thời gian chi tiết của hộ (`GET /households/{id}/events`) và nhân khẩu (`GET /residents/{id}/events`).

### Kiến trúc áp dụng
- **Period-Based Residency Reporting (`DOC-03`)**: Endpoint `GET /api/v1/reports/residency` tính toán thống kê theo kỳ (`from`..`to` bắt buộc) gồm `permanent_count`, `temporary_stay_count`, `temporary_absence_count`, `increase_count`, `decrease_count` khớp chính xác với danh sách `items` (`ResidencyReportRow`) và hỗ trợ xuất `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet` (`.xlsx`) hoặc `application/pdf` (`.pdf`) chuẩn mẫu `DOC-03` (`AC-11.1`, `AC-11.2`).
- **Role-Restricted Compliance (`Ma trận R7`, `NFR-011`)**: Toàn bộ nghiệp vụ báo cáo nhân khẩu Công an (`GET /reports/residency`) và tra cứu lịch sử biến động (`GET /residents/{id}/events`, `GET /households/{id}/events`) giới hạn chỉ **`BQT`**. Các vai trò `ADMIN`, `ACCOUNTANT`, `TREASURER`, `RESIDENT` bị từ chối `403 FORBIDDEN` kèm ghi nhận nhật ký bảo mật để không lộ CCCD và dữ liệu cư trú nhạy cảm.
- **Timeline Query & Print Support**: Kết hợp truy xuất lịch sử chi tiết từng hộ/nhân khẩu để đối soát khi giải trình từng trường hợp cụ thể.

### Công nghệ áp dụng
- **Backend**: FastAPI, SQLAlchemy ORM (`select`, `ResidencyEvent`, `TemporaryResidence`, `TemporaryAbsence`, `Resident`), Pydantic (`ResidencyReport`, `ResidencyReportRow`, `ResidencyEventPage`), bộ kết xuất `.xlsx`/`.pdf` tiếng Việt có dấu chuẩn mẫu `DOC-03`.
- **Database**: PostgreSQL 15+ (bảng `residents`, `households`, `apartments`, `residency_events`, `temporary_residences`, `temporary_absences`).
- **Frontend**: React, TypeScript, màn hình Báo cáo nhân khẩu (`DOC-03`) chọn khoảng thời gian `from..to`, hiển thị số liệu tổng hợp khớp danh sách chi tiết và tải Excel/PDF.

### Danh sách User Story

#### US-11

##### Mô tả nhu cầu
Ban Quản Trị (`BQT`) cần lập báo cáo nhân khẩu thường trú, tạm trú và tạm vắng theo khoảng thời gian để cung cấp danh sách chính xác theo quy định cho tổ dân phố và Công an khu vực.

##### Tiêu chí nghiệm thu
- `AC-11.1`: `BQT` mở mục Báo cáo nhân khẩu, chọn kỳ báo cáo `from..to` và nhấn `Tạo báo cáo` $\rightarrow$ `GET /api/v1/reports/residency` hiển thị `permanent_count`, `temporary_stay_count`, `temporary_absence_count`, `increase_count`, `decrease_count` khớp chính xác với danh sách chi tiết `items` (`ResidencyReportRow`); không gộp nhân khẩu đã xóa mềm (`is_deleted = true`).
- `AC-11.2`: Sau khi tạo báo cáo, `BQT` nhấn `Xuất Excel` (hoặc `Xuất PDF`) $\rightarrow$ gọi `GET /api/v1/reports/residency?from=...&to=...&format=xlsx|pdf`, tệp tải về chứa danh sách chi tiết đầy đủ các trường bắt buộc (họ tên, ngày sinh, giới tính, CCCD, địa chỉ thường trú, mã căn hộ, hộ, quan hệ với chủ hộ, trạng thái cư trú, biến động) đúng mẫu pháp luật về cư trú (`DOC-03`).

### Đặc tả Use Case

#### UC-11

##### Tác nhân
Ban Quản Trị (`BQT`).

##### Luồng xử lý chính
1. `BQT` mở màn hình `Báo cáo Công an / Nhân khẩu`, chọn khoảng ngày báo cáo `from` và `to`, nhấn `Tạo báo cáo`.
2. Giao diện gọi `GET /api/v1/reports/residency?from=...&to=...`.
3. Backend xác thực vai trò `BQT` và tính hợp lệ `from <= to`, tổng hợp nhân khẩu thường trú hiện hữu, tạm trú hiệu lực trong kỳ, tạm vắng hiệu lực trong kỳ và biến động tăng/giảm từ `residency_events`, trả về `ResidencyReport` (`200 OK`) với các số đếm tổng khớp danh sách `items`.
4. `BQT` kiểm tra bảng đối chiếu trên màn hình và bấm `Xuất Excel` / `Xuất PDF` để tải tệp mẫu `DOC-03` (`format=xlsx` hoặc `format=pdf`), hoặc mở chi tiết biến động của hộ/nhân khẩu để đối soát thêm.

##### Ngoại lệ
- Thiếu `from`/`to` hoặc `from > to` $\rightarrow$ `400 VALIDATION_ERROR`.
- Tài khoản không phải `BQT` (`ADMIN`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`) $\rightarrow$ `403 FORBIDDEN`.

### Sơ đồ hoạt động

```mermaid
flowchart TD
    A[BQT chon khoang ngay from..to tai Bao cao Nhan khau] --> B[Goi GET /api/v1/reports/residency]
    B --> C{Khoang ngay from <= to hop le?}
    C -- Khong --> D[Tra 400 VALIDATION_ERROR]
    C -- Co --> E[Tong hop thuong tru, tam tru, tam vang, tang/giam khop items]
    E --> F[Hien thi bang tong hop & danh sach chi tiet]
    F --> G[BQT bam Xuat Excel / PDF DOC-03 -> format=xlsx/pdf]
```

### Dữ liệu xử lý
- **`residents`**: `id`, `household_id`, `full_name`, `date_of_birth`, `gender`, `cccd`, `relationship_to_head`, `residence_status`, `permanent_address`, `is_deleted`.
- **`residency_events`**: `id`, `resident_id`, `temporary_residence_id`, `event_type`, `effective_date`, `reason`, `created_by`, `created_at`.
- **`temporary_residences` & `temporary_absences`**: dữ liệu tạm trú, tạm vắng phát sinh hoặc đang hiệu lực trong khoảng `from..to`.

### Hợp đồng API
Tuân thủ [openapi.yaml](../../openapi.yaml):
- `GET /api/v1/reports/residency` (`operationId: getResidencyReport`): Vai trò **`BQT`** (`from*`, `to*`, `format` tùy chọn JSON/`xlsx`/`pdf`); trả `200 OK` (`ResidencyReport` hoặc tệp Excel/PDF mẫu `DOC-03`).
- API đối chiếu chi tiết biến động bổ trợ (`BQT`): `GET /api/v1/households/{id}/events`, `GET /api/v1/residents/{id}/events`.

### Thiết kế giao diện
- **Màn hình Báo cáo nhân khẩu / Công an (`DOC-03`)**: Bộ chọn ngày bắt đầu (`from`), ngày kết thúc (`to`), nút `Tạo báo cáo`, các thẻ thống kê (`Thường trú`, `Tạm trú`, `Tạm vắng`, `Biến động tăng`, `Biến động giảm`), bảng danh sách chi tiết khớp tổng số và hai nút xuất tệp `Xuất Excel` / `Xuất PDF` mẫu `DOC-03`.
- **Đối chiếu hồ sơ biến động cá nhân & hộ**: Xem nhanh lịch sử biến động trên hồ sơ hộ/nhân khẩu kèm chế độ in trình duyệt.

### Tiêu chuẩn hoàn thành
- Đạt 100% `AC-11.1`, `AC-11.2` và `Ma trận R7` qua unit tests và integration tests PostgreSQL 15+ (số tổng khớp danh sách chi tiết, xuất đúng tệp Excel/PDF mẫu `DOC-03` tiếng Việt có dấu, chặn `ADMIN`/`ACCOUNTANT` bằng `403 FORBIDDEN`).

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Xuất báo cáo | Chưa có đặc tả cho API truy xuất biến động cư trú `US-11` và giao diện xem/in hồ sơ biến động phục vụ đối chiếu báo cáo Công an. | Thiết lập đặc tả ban đầu cho cụm Báo cáo Công an (`US-11`), quy định endpoint `GET /api/v1/residents/{resident_id}/events` (`list_residency_events`) truy vấn lịch sử `residency_events` sắp giảm dần theo `effective_date DESC, id DESC` cho `ADMIN` và `ACCOUNTANT`. | `US-11` |
| Xuất báo cáo | — | Thiết kế khối biểu mẫu in `eventsPrintSheet` kết xuất qua `createPortal` (`.print-portal-root`) trên `ResidentsPage.tsx`, kết hợp dữ liệu tra cứu tạm trú/tạm vắng tại `TemporaryStaysPage.tsx`. | Khởi tạo phiên bản |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phạm vi kiểm thử | Qua kiểm thử tích hợp giao diện `ResidentsPage.tsx`, phát hiện nút mở modal biến động vẫn hiển thị ở các dòng nhân khẩu đã xóa mềm dù API từ chối bằng `404 NOT_FOUND` (`BUG_FE_US_07_RESIDENT_EVENTS_BTN_03`). | Bổ sung quy tắc ẩn nút `Lịch sử & ghi nhận biến động cư trú` khi `r.is_deleted = true` (`!r.is_deleted`) trên `ResidentsPage.tsx` nhằm đồng bộ với điều kiện lọc nhân khẩu hiện hữu của Backend và ngăn thao tác phát sinh lỗi `404`. | `BUG_FE_US_07_RESIDENT_EVENTS_BTN_03` |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Xuất báo cáo | Cần xác định rõ mức độ đáp ứng thực tế của `US-11` trong Sprint 3 giữa `list_residency_events` kèm in phiếu trình duyệt với hạng mục xuất tệp tổng hợp toàn khu `DOC-03` trước khi nghiệm thu. | chốt phiên bản tài liệu Đặc tả cụm Báo cáo Công an cho giai đoạn nghiệm thu cuối Sprint 3. | `US-11`, `DOC-03` |
| Xuất báo cáo | — | Giữ nguyên ghi chú phạm vi cụ thể: triển khai Sprint 3 đáp ứng `US-11` thông qua `list_residency_events` (`GET /api/v1/residents/{resident_id}/events`), các API danh sách `temporary_stays.py` và cơ chế in trình duyệt `eventsPrintSheet` trên `ResidentsPage.tsx`; chưa có endpoint máy chủ xuất tệp Excel/PDF tổng hợp `DOC-03` trong `docs/openapi.yaml` hay `routers/reports.py`. | `US-11`, `DOC-03` |
| Hợp đồng OpenAPI | — | Xác nhận đồng bộ nhất quán giữa đặc tả, hợp đồng API `docs/openapi.yaml`, lược đồ cơ sở dữ liệu `database/01_schema.sql` và bộ kiểm thử tích hợp `test_us07_11_residency_stays.py`. | Đồng bộ theo phiên bản |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Xuất báo cáo | Giao `ADMIN` và `ACCOUNTANT` xem `GET /residents/{id}/events`, khẳng định chưa có endpoint tổng hợp kỳ và xuất Excel/PDF mẫu `DOC-03` trên server, đồng thời gắn mốc git/tên file test/phiên bản thư viện. | Bổ sung đặc tả đầy đủ endpoint chuẩn `GET /api/v1/reports/residency` (`from`, `to`, `format=json\|xlsx\|pdf`, trả `ResidencyReport` và tệp Excel/PDF mẫu `DOC-03`) đáp ứng `AC-11.1` và `AC-11.2`. | `DOC-03`, `AC-11.1`, `AC-11.2` |
| Phân quyền (RBAC) | — | Khóa chặt phân quyền chỉ **`BQT`** cho cả `/reports/residency` lẫn `/residents/{id}/events` và `/households/{id}/events` (chặn `ADMIN` và `ACCOUNTANT` bằng `403 FORBIDDEN` theo `NFR-011` và `Ma trận R7`), gỡ chi tiết code-first/thuật ngữ cũ. | `NFR-011` |
