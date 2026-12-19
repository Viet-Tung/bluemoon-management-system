# Đặc tả cụm Quyết toán Quỹ

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Người viết
Backend Developer, Frontend Developer

### Phạm vi tính năng
Cụm tính năng Quyết toán Quỹ (`US-42`) thuộc Sprint 4 theo kế hoạch [Plan.pdf](../../Plan.pdf), cho phép tổng hợp số liệu các đợt vận động quỹ tự nguyện (`donation_campaigns`, `donations`) và xuất báo cáo quyết toán Excel/PDF đúng biểu mẫu của Phường/Mặt trận Tổ quốc (`AC-42.1`), đảm bảo chỉ tính các phiếu đóng góp hợp lệ (`VALID`) và giữ tách biệt hoàn toàn khỏi công nợ phí dịch vụ bắt buộc (`D-02`, `D-05`).

- `US-42`: Tổng hợp từng đợt vận động (mã đợt, tên đợt, thời gian, trạng thái, số hộ đóng góp, số phiếu hợp lệ, tổng tiền quyên góp) cùng tổng cộng toàn bộ danh sách (`grand_total_collected`), hỗ trợ lọc theo đợt vận động hoặc khoảng thời gian (`campaign_id`, `from`, `to`) và xuất tệp `.xlsx`/`.pdf` theo mẫu của Phường.

### Kiến trúc áp dụng
- **Valid-Only Settlement Aggregation (`AC-42.1`)**: Tính tổng tiền (`total_collected`), số lượt đóng góp hợp lệ (`valid_voucher_count`) và số hộ tham gia (`contributing_households = COUNT(DISTINCT household_id)`) duy nhất trên các bản ghi `donations.status == 'VALID'`, loại trừ toàn bộ phiếu đã hủy (`CANCELLED`).
- **Role Access Control (`Ma trận R16/R17`)**: Endpoint `GET /api/v1/reports/donation-settlements` mở cho **`ACCOUNTANT`** (lập và xuất báo cáo quyết toán) và **`BQT`** (giám sát đối soát); các vai trò **`ADMIN`**, **`TREASURER`** và **`RESIDENT`** bị chặn `403 FORBIDDEN` kèm ghi nhật ký bảo mật.
- **Standalone Multi-Format Report Export**: Dùng chung một nguồn tổng hợp dữ liệu cho cả kết xuất JSON (hiển thị bảng tổng hợp) và tệp nhị phân Excel (`.xlsx`) / PDF (`.pdf`) chuẩn mẫu Phường, bảo đảm số liệu tải về khớp 100% với màn hình (`D-02`, `AC-26.1`).

### Công nghệ áp dụng
- **Backend**: FastAPI, SQLAlchemy ORM (`select`, `func.sum`, `func.count`, `distinct`), Pydantic (`DonationSettlementReport`, `DonationSettlementRow`, `ReportFormat`), bộ kết xuất `.xlsx`/`.pdf` tiếng Việt có dấu chuẩn biểu mẫu Phường.
- **Database**: PostgreSQL 15+ (bảng `donation_campaigns`, `donations`, `households`).
- **Frontend**: React, TypeScript, màn hình Quyết toán Quỹ Tự nguyện, giao tiếp qua `ApiClient`.

### Danh sách User Story

#### US-42

##### Mô tả nhu cầu
Kế toán (`ACCOUNTANT`) cần tổng hợp và xuất báo cáo quyết toán đợt vận động theo mẫu của phường (và `BQT` kiểm tra giám sát) để nộp về phường nhanh và khớp số liệu, không phải cộng tay.

##### Tiêu chí nghiệm thu
- `AC-42.1`: Khi đợt vận động đã kết thúc (`CLOSED`, hoặc đang theo dõi tổng hợp theo bộ lọc `campaign_id`, `from`, `to`), `ACCOUNTANT` (hoặc `BQT`) truy vấn và xuất báo cáo quyết toán (`GET /api/v1/reports/donation-settlements`) $\rightarrow$ báo cáo hiển thị `total_collected`, `valid_voucher_count`, `contributing_households` của từng quỹ cùng `grand_total_collected`, khớp chính xác tổng các giao dịch `VALID` chưa bị hủy và xuất được tệp Excel hoặc PDF tiếng Việt có dấu theo mẫu của phường.

### Đặc tả Use Case

#### UC-42

##### Tác nhân
Kế toán (`ACCOUNTANT`), Ban Quản Trị (`BQT`, giám sát).

##### Luồng xử lý chính
1. `ACCOUNTANT` mở màn hình `Quyết toán Quỹ tự nguyện`, chọn bộ lọc theo đợt vận động (`campaign_id`) hoặc khoảng thời gian (`from..to`, mặc định ưu tiên các đợt đã `CLOSED` hoặc xem tất cả).
2. Giao diện gọi `GET /api/v1/reports/donation-settlements?format=json&...`.
3. Backend xác thực quyền `ACCOUNTANT`/`BQT`, truy vấn `donation_campaigns` kết hợp tổng hợp các phiếu `donations` có `status = 'VALID'`, tính `contributing_households`, `valid_voucher_count`, `total_collected` và `grand_total_collected`, trả về `DonationSettlementReport` (`200 OK`).
4. `ACCOUNTANT` đối chiếu số liệu trên màn hình rồi nhấn `Xuất Excel` hoặc `Xuất PDF` (`format=xlsx` / `format=pdf`) để tải tệp biểu mẫu Phường có đầy đủ tiêu đề, ngày xuất và tổng cộng khớp màn hình.

##### Ngoại lệ
- Khoảng ngày `from > to` hoặc `format` ngoài `json`/`xlsx`/`pdf` $\rightarrow$ `400 VALIDATION_ERROR`.
- `campaign_id` không tồn tại $\rightarrow$ `404 NOT_FOUND`.
- Vai trò `ADMIN`, `TREASURER`, `RESIDENT` gọi endpoint quyết toán $\rightarrow$ `403 FORBIDDEN`.

### Sơ đồ hoạt động

```mermaid
flowchart TD
    A[ACCOUNTANT / BQT mo Bao cao Quyet toan Quy] --> B[Goi GET /api/v1/reports/donation-settlements]
    B --> C{Quyen & tham so hop le?}
    C -- Sai quyen --> D1[Tra 403 FORBIDDEN]
    C -- Sai tham so --> D2[Tra 400 VALIDATION_ERROR / 404 NOT_FOUND]
    C -- Hop le --> E[Tong hop donations WHERE status = VALID theo campaign]
    E --> F[Tinh contributing_households, valid_voucher_count, total_collected & grand_total]
    F --> G[Tra JSON hoac Xuat Excel / PDF mau Phuong]
```

### Dữ liệu xử lý
- **`donation_campaigns`**: `id`, `code`, `name`, `start_date`, `end_date`, `status` (`ACTIVE` | `CLOSED`).
- **`donations`**: `id`, `campaign_id`, `household_id`, `amount`, `donated_at`, `status` (`VALID` | `CANCELLED`).

### Hợp đồng API
Tuân thủ [openapi.yaml](../../openapi.yaml):
- `GET /api/v1/reports/donation-settlements`: Quyền **`ACCOUNTANT`**, **`BQT`** (chặn `ADMIN`, `TREASURER`, `RESIDENT` bằng `403 FORBIDDEN`); query `format` (`json` | `xlsx` | `pdf`), `campaign_id`, `from`, `to`; trả `200 OK` (`DonationSettlementReport` hoặc tệp nhị phân `.xlsx`/`.pdf` mẫu Phường).

### Thiết kế giao diện
- **Màn hình Quyết toán Quỹ tự nguyện**: Mở cho `ACCOUNTANT` và `BQT`, gồm thanh lọc theo đợt vận động (`campaign_id`), khoảng ngày (`from`, `to`), thẻ tổng hợp tổng tiền quyên góp toàn bộ các đợt (`grand_total_collected`), bảng chi tiết từng đợt (`mã đợt`, `tên quỹ`, `thời gian`, `trạng thái`, `số hộ đóng góp`, `số phiếu hợp lệ`, `tổng thu hợp lệ`) và hai nút tải tệp `Xuất Excel` / `Xuất PDF` theo mẫu của Phường.

### Tiêu chuẩn hoàn thành
- Đạt 100% `AC-42.1` và `Ma trận R16/R17` qua unit tests và integration tests PostgreSQL 15+ (số liệu chỉ tính phiếu `VALID`, `contributing_households` và `valid_voucher_count` khớp dữ liệu gốc, xuất được Excel/PDF tiếng Việt có dấu đúng mẫu Phường, chặn `ADMIN`/`TREASURER`/`RESIDENT` bằng `403`).

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phạm vi `US-42` | Chưa có | Bổ sung đặc tả phạm vi `US-42` và tiêu chí `AC-42.1` tổng hợp đợt vận động quỹ tự nguyện. | `US-42`, `AC-42.1`, [Plan.pdf](../../Plan.pdf) |
| Tổng hợp phiếu `VALID` | Chưa có | Chỉ tính `donations.status = 'VALID'` cho `total_collected`, `valid_voucher_count`, `contributing_households`. | `AC-42.1`, `D-02`, `D-05` |
| Phân quyền RBAC | Chưa có | Mở cho `ACCOUNTANT`, `BQT`; chặn `ADMIN`, `TREASURER`, `RESIDENT` bằng `403 FORBIDDEN`. | `Ma trận R16/R17` |
| `GET /api/v1/reports/donation-settlements` | Chưa có | Đặc tả query `format` (`json`/`xlsx`/`pdf`), `campaign_id`, `from`, `to` và `DonationSettlementReport`. | [openapi.yaml](../../openapi.yaml), `AC-42.1` |
| Xuất biểu mẫu Phường | Chưa có | Xuất `.xlsx`/`.pdf` tiếng Việt có dấu dùng chung nguồn dữ liệu với kết quả JSON. | `AC-42.1`, `AC-26.1`, `D-02` |
| Use Case `UC-42` & sơ đồ | Chưa có | Bổ sung luồng chính, ngoại lệ (`400`, `404`, `403`) và sơ đồ hoạt động quyết toán quỹ. | `US-42` |
| Dữ liệu & giao diện | Chưa có | Liệt kê `donation_campaigns`, `donations` và màn hình Quyết toán Quỹ tự nguyện. | [01_schema.sql](../../../database/01_schema.sql), `US-42` |
| Tiêu chuẩn hoàn thành | Chưa có | Định nghĩa kiểm thử unit/integration PostgreSQL 15+ cho `AC-42.1` và `Ma trận R16/R17`. | `AC-42.1`, `Ma trận R16/R17` |
