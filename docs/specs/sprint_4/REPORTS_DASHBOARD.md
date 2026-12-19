# Đặc tả cụm Báo cáo Điều hành

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Người viết
Backend Developer, Frontend Developer

### Phạm vi tính năng
Cụm tính năng Báo cáo Điều hành (`US-24`, `US-25`, `US-26`, `US-27`, `US-43` và liên thông `US-09`, `US-21`) thuộc Sprint 4 theo kế hoạch [Plan.pdf](../../Plan.pdf), cung cấp hệ thống báo cáo tổng hợp tài chính tách biệt 3 luồng thu, thống kê tiến độ thu theo kỳ, xuất Excel/PDF báo cáo có dấu tiếng Việt, thống kê cơ cấu nhân khẩu thường trú theo tuổi/giới tính và Trang chủ điều hành phân quyền rạch ròi giữa `BQT` và `ACCOUNTANT`.

- `US-24`: Xem báo cáo tổng thu theo tháng và theo từng khoản thu (`GET /api/v1/reports/revenue`) tách biệt hoàn toàn `MANDATORY_FEE` (phí quản lý/bắt buộc), `UTILITY_PASS_THROUGH` (thu hộ tiện ích) và `VOLUNTARY_DONATION` (quỹ tự nguyện), chỉ tính giao dịch `VALID` chưa hủy (`AC-24.1`, `D-02`, `D-14`).
- `US-25`: Xem thống kê hoàn thành thu phí theo từng kỳ thu (`billing_period_id` trên `GET /reports/revenue`): số hộ đã nộp đủ (`paid_households_count`), nộp một phần (`partial_households_count`), chưa nộp (`unpaid_households_count`), tổng tiền đã thu, tổng công nợ còn lại và tỷ lệ hoàn thành thu `%` (`collection_rate_pct`) tính đúng theo quy ước `AC-17.1` (`AC-25.1`).
- `US-26`: Xuất các báo cáo tổng thu (`GET /reports/revenue?format=xlsx|pdf`), báo cáo công nợ (`GET /reports/debt?format=xlsx|pdf`) và báo cáo nhân khẩu (`GET /reports/demographics?format=xlsx|pdf`) ra tệp Excel/PDF tiếng Việt có dấu, có đầy đủ tiêu đề, kỳ báo cáo và ngày xuất, số liệu khớp 100% màn hình (`AC-26.1`).
- `US-27`: Thống kê cơ cấu nhân khẩu thường trú hiện tại theo giới tính và 4 nhóm tuổi (`0-5`, `6-17`, `18-59`, `60+`) dành riêng cho **`BQT`** (`GET /api/v1/reports/demographics`), tuyệt đối không gộp khách tạm trú hay nhân khẩu đã chuyển đi/qua đời (`AC-27.1`).
- `US-43`: Trang chủ điều hành (`GET /api/v1/dashboard?billing_period_id=...`) tải trong `<= 2 giây` (`NFR-005`), hiển thị KPI tài chính (`receivable_current_period`, `collected_current_period`, `total_debt`, `collection_rate_pct`) và biểu đồ `monthly_revenue` cho `BQT` và `ACCOUNTANT` (`AC-43.1`), đồng thời bổ sung tổng số hộ/nhân khẩu/đề nghị chờ duyệt và cảnh báo tạm trú/tạm vắng sắp hết hạn/quá hạn riêng cho `BQT` (`AC-43.2`) trong khi ẩn hoàn toàn thông tin cư trú cá nhân đối với `ACCOUNTANT` (`AC-43.3`, `NFR-011`).

### Kiến trúc áp dụng
- **3-Stream Financial Revenue Isolation (`AC-24.1`, `D-14`)**: Tổng hợp doanh thu từ 3 bảng độc lập chỉ lấy giao dịch `status == 'VALID'`: (1) `payments` / `invoice_items` cho `MANDATORY_FEE` (`management_collected`), (2) `utility_payments` cho `UTILITY_PASS_THROUGH` (`utility_collected`) và (3) `donations` cho `VOLUNTARY_DONATION` (`donation_collected`). Không cộng chéo và không tính phiếu `CANCELLED`.
- **Single Source Formula for Collection Progress (`AC-17.1`, `AC-25.1`, `AC-43.1`)**: Tỷ lệ hoàn thành thu kỳ và tổng công nợ trên cả `/reports/revenue` và `/dashboard` dùng chung công thức quy ước tại `AC-17.1`: số phải thu kỳ tính sau miễn giảm và khấu trừ Số dư có, số đã thu kỳ chỉ tính thanh toán hợp lệ, bảo đảm khớp tuyệt đối giữa Trang chủ điều hành, Báo cáo thu phí và Báo cáo công nợ.
- **Role-Scoped PII Isolation (`NFR-011`, `Ma trận R7/R15/R18`)**:
  - **`ADMIN` bị chặn `403 FORBIDDEN`** trên `/dashboard`, `/reports/revenue`, `/reports/debt` và `/reports/demographics` (`ADMIN` chỉ vận hành quản trị hệ thống & Audit Log theo `D-11`). `TREASURER` và `RESIDENT` cũng bị chặn `403`.
  - `/reports/demographics`: chỉ **`BQT`** (`ACCOUNTANT` bị chặn `403 FORBIDDEN`).
  - `/dashboard`: mở cho `BQT` và `ACCOUNTANT`, nhưng backend gán giá trị `null` cho `total_households`, `total_residents`, `pending_change_requests`, `expiring_stays_count` và `expiring_stays` khi người gọi là `ACCOUNTANT` (`AC-43.3`).

### Công nghệ áp dụng
- **Backend**: FastAPI, SQLAlchemy ORM (`select`, `func.sum`, `func.count`, `case`), Pydantic (`RevenueReport`, `RevenueRow`, `RevenueCategory`, `DemographicsReport`, `CountBucket`, `Dashboard`), bộ kết xuất `.xlsx`/`.pdf` hỗ trợ Unicode tiếng Việt.
- **Database**: PostgreSQL 15+ (bảng `billing_periods`, `invoices`, `invoice_items`, `payments`, `utility_payments`, `donations`, `donation_campaigns`, `households`, `residents`, `temporary_residences`, `temporary_absences`, `profile_change_requests`).
- **Frontend**: React, TypeScript, Trang chủ điều hành (biểu đồ doanh thu theo tháng, KPI, thẻ cảnh báo cư trú cho `BQT`) và cụm Báo cáo tổng thu / Thống kê thu phí / Cơ cấu nhân khẩu, giao tiếp `ApiClient`.

### Danh sách User Story

#### US-24

##### Mô tả nhu cầu
Ban Quản Trị (`BQT`) và Kế toán (`ACCOUNTANT`) cần xem báo cáo tổng thu theo tháng và theo từng khoản thu tách riêng phí quản lý dịch vụ với thu hộ tiện ích và quỹ tự nguyện để nắm đúng tình hình tài chính tòa nhà.

##### Tiêu chí nghiệm thu
- `AC-24.1`: Mở Báo cáo thu phí chọn tháng/khoảng thời gian (`GET /api/v1/reports/revenue`) $\rightarrow$ hiển thị `RevenueRow` theo từng khoản và từng nhóm cùng `management_collected`, `utility_collected`, `donation_collected` tách biệt rõ ràng; chỉ tính giao dịch `VALID` chưa hủy.

#### US-25

##### Mô tả nhu cầu
Ban Quản Trị (`BQT`) và Kế toán (`ACCOUNTANT`) cần xem thống kê số hộ đã nộp đủ, nộp một phần, chưa nộp và tổng nợ từng kỳ để đánh giá mức độ hoàn thành chỉ tiêu thu phí.

##### Tiêu chí nghiệm thu
- `AC-25.1`: Chọn `billing_period_id` tại màn hình Thống kê thu phí $\rightarrow$ hiển thị `paid_households_count`, `partial_households_count`, `unpaid_households_count`, `total_collected`, `total_debt` và `collection_rate_pct` theo đúng quy ước tại `AC-17.1`.

#### US-26

##### Mô tả nhu cầu
Ban Quản Trị (`BQT`) và Kế toán (`ACCOUNTANT`) cần xuất báo cáo ra tệp Excel hoặc PDF phục vụ họp cư dân và lưu trữ theo quy định kế toán.

##### Tiêu chí nghiệm thu
- `AC-26.1`: Nhấn `Xuất Excel` hoặc `Xuất PDF` trên màn hình báo cáo (`format=xlsx` / `format=pdf`) $\rightarrow$ tệp tải về trong tối đa `3` giây (`NFR-005`) chứa số liệu khớp 100% màn hình, hiển thị tiếng Việt có dấu chính xác, có đầy đủ tiêu đề, kỳ báo cáo và ngày xuất.

#### US-27

##### Mô tả nhu cầu
Ban Quản Trị (`BQT`) cần thống kê nhân khẩu thường trú theo 4 nhóm tuổi và giới tính để nắm cơ cấu dân cư phục vụ công tác cộng đồng.

##### Tiêu chí nghiệm thu
- `AC-27.1`: `BQT` gọi `GET /api/v1/reports/demographics` $\rightarrow$ tổng hợp `total_households`, `total_residents`, `by_gender`, `by_age_group` (`0-5`, `6-17`, `18-59`, `60+`) và `by_residence_status` khớp chính xác với nhân khẩu thường trú đang cư trú hiện tại (không gộp khách tạm trú hay nhân khẩu `DA_CHUYEN_DI`/`DA_QUA_DOI`/`is_deleted = true`).

#### US-43

##### Mô tả nhu cầu
Ban Quản Trị (`BQT`) và Kế toán (`ACCOUNTANT`) cần xem Trang chủ điều hành hiển thị nhanh các chỉ số thu phí, công nợ, biểu đồ thu theo tháng và thông tin cư trú đúng thẩm quyền để nắm tình hình vận hành ngay khi đăng nhập.

##### Tiêu chí nghiệm thu
- `AC-43.1`: `BQT` hoặc `ACCOUNTANT` mở Trang chủ điều hành và chọn `billing_period_id` $\rightarrow$ trong tối đa `2` giây hiển thị `receivable_current_period`, `collected_current_period`, `collection_rate_pct`, biểu đồ `monthly_revenue` và `total_debt` khớp với báo cáo thống kê công nợ.
- `AC-43.2`: Với `BQT`, Trang chủ điều hành hiển thị thêm `total_households`, `total_residents`, `pending_change_requests` và danh sách cảnh báo tạm trú/tạm vắng (`expiring_stays_count`, `expiring_stays` sắp hết hạn `<= 15` ngày hoặc đã quá hạn `is_overdue = true` kèm `days_overdue` theo `AC-09.1`, `AC-09.2`).
- `AC-43.3`: Với `ACCOUNTANT`, Trang chủ điều hành chỉ hiển thị KPI tài chính và biểu đồ thu, tuyệt đối không trả về hay hiển thị thông tin/cảnh báo cư trú cá nhân (`null`).

### Đặc tả Use Case

#### UC-24 / UC-25 / UC-26

##### Tác nhân
Ban Quản Trị (`BQT`), Kế toán (`ACCOUNTANT`).

##### Luồng xử lý chính
1. Người dùng mở màn hình Báo cáo tài chính, chọn khoảng thời gian `from..to`, cách nhóm `group_by` hoặc chọn kỳ thu `billing_period_id`.
2. Giao diện gọi `GET /api/v1/reports/revenue` trả JSON gồm bảng chi tiết `rows`, tổng 3 luồng thu tách biệt (`management_collected`, `utility_collected`, `donation_collected`) và khối thống kê tiến độ kỳ (`paid/partial/unpaid`, `collection_rate_pct`).
3. Khi người dùng nhấn `Xuất Excel` hoặc `Xuất PDF`, giao diện gọi lại endpoint báo cáo tương ứng (`/reports/revenue`, `/reports/debt`) với `format=xlsx` hoặc `format=pdf` để tải tệp lưu trữ.

##### Ngoại lệ
- `from > to` hoặc `format` không hợp lệ $\rightarrow$ `400 VALIDATION_ERROR`; kỳ thu không tồn tại $\rightarrow$ `404 NOT_FOUND`.
- Vai trò `ADMIN`, `TREASURER`, `RESIDENT` truy cập $\rightarrow$ `403 FORBIDDEN`.

#### UC-27

##### Tác nhân
Ban Quản Trị (`BQT`).

##### Luồng xử lý chính
1. `BQT` mở tab/màn hình `Thống kê Nhân khẩu`, hệ thống gọi `GET /api/v1/reports/demographics`.
2. Backend truy vấn nhân khẩu đang thường trú hiện tại (loại trừ tạm trú, đã chuyển đi, qua đời, xóa mềm), phân loại theo giới tính (`NAM`, `NU`, `KHAC`) và 4 nhóm tuổi (`0-5`, `6-17`, `18-59`, `60+`), trả về `DemographicsReport` hoặc tải tệp `.xlsx`/`.pdf` khi chọn xuất tệp.

##### Ngoại lệ
- Vai trò không phải `BQT` (`ACCOUNTANT`, `ADMIN`, `TREASURER`, `RESIDENT`) $\rightarrow$ `403 FORBIDDEN`.

#### UC-43

##### Tác nhân
Ban Quản Trị (`BQT`), Kế toán (`ACCOUNTANT`).

##### Luồng xử lý chính
1. Sau khi đăng nhập, `BQT` hoặc `ACCOUNTANT` được đưa tới Trang chủ điều hành (`/dashboard`) và có thể chuyển đổi bộ lọc `billing_period_id`.
2. Giao diện gọi `GET /api/v1/dashboard?billing_period_id=...`.
3. Backend tổng hợp KPI kỳ thu chọn, biểu đồ doanh thu theo tháng (`monthly_revenue`) trong `<= 2` giây; riêng với `BQT` nạp thêm chỉ số hộ/nhân khẩu, `pending_change_requests` và `expiring_stays`; với `ACCOUNTANT` giữ các trường cư trú là `null`.

##### Ngoại lệ
- `ADMIN`, `TREASURER`, `RESIDENT` gọi `/dashboard` $\rightarrow$ `403 FORBIDDEN`; `billing_period_id` không tồn tại $\rightarrow$ `404 NOT_FOUND`.

### Sơ đồ hoạt động

```mermaid
flowchart TD
    A[BQT / ACCOUNTANT mo Trang chu / Bao cao] --> B{Chon chuc nang}
    B -- Dashboard --> C[GET /api/v1/dashboard?billing_period_id=...]
    C --> D{Vai tro nguoi goi?}
    D -- BQT --> E1[Tra KPI tai chinh + Ho/Nhan khau + Canh bao cu tru]
    D -- ACCOUNTANT --> E2[Chi tra KPI tai chinh, cac truong cu tru = null]
    B -- Bao cao thu / ky --> F[GET /api/v1/reports/revenue tach 3 luong thu + JSON/XLSX/PDF]
    B -- Nhan khau --> G[GET /api/v1/reports/demographics - Chi BQT]
```

### Dữ liệu xử lý
- **`billing_periods`, `invoices`, `payments`**: Nguồn tổng hợp thu phí quản lý/bắt buộc và tiến độ hoàn thành theo kỳ.
- **`utility_payments` & `donations`**: Nguồn tổng hợp tách biệt cho `UTILITY_PASS_THROUGH` và `VOLUNTARY_DONATION` (chỉ tính `VALID`).
- **`households`, `residents`, `temporary_residences`, `temporary_absences`, `profile_change_requests`**: Nguồn thống kê cơ cấu nhân khẩu (`US-27`) và cảnh báo điều hành dành riêng cho `BQT` (`AC-43.2`).

### Hợp đồng API
Tuân thủ [openapi.yaml](../../openapi.yaml):
- `GET /api/v1/reports/revenue`: **`BQT`**, **`ACCOUNTANT`** (`format=json|xlsx|pdf`, `from`, `to`, `group_by`, `billing_period_id`).
- `GET /api/v1/reports/debt`: **`BQT`**, **`ACCOUNTANT`** (`format=json|xlsx|pdf`, `billing_period_id`, `fee_type_id`, `overdue_only`, `status`).
- `GET /api/v1/reports/demographics`: **`BQT`** (`format=json|xlsx|pdf`; chặn `ACCOUNTANT` & `ADMIN` bằng `403 FORBIDDEN`).
- `GET /api/v1/dashboard`: **`BQT`**, **`ACCOUNTANT`** (`billing_period_id`; ẩn hoàn toàn trường dân cư với `ACCOUNTANT`).

### Thiết kế giao diện
- **Trang chủ điều hành (`/dashboard`)**: Mở cho `BQT` và `ACCOUNTANT` (`ADMIN` không sử dụng màn hình này); gồm bộ chọn kỳ thu, 4 thẻ KPI tài chính, biểu đồ doanh thu theo tháng (`monthly_revenue`) và khu vực riêng của `BQT` hiển thị số hộ/nhân khẩu, đề nghị chỉnh sửa chờ duyệt kèm bảng cảnh báo tạm trú/tạm vắng sắp hết hạn & quá hạn (`<= 15` ngày).
- **Màn hình Báo cáo tài chính & Nhân khẩu (`/reports`)**: Phân theo tab `Tổng hợp thu phí` (tách 3 luồng thu + thống kê tiến độ kỳ), `Công nợ quá hạn` và `Cơ cấu nhân khẩu` (chỉ hiển thị với `BQT`); mỗi báo cáo tích hợp nút `Xuất Excel` và `Xuất PDF`.

### Tiêu chuẩn hoàn thành
- Đạt 100% `AC-24.1`, `AC-25.1`, `AC-26.1`, `AC-27.1`, `AC-43.1..43.3` và đáp ứng `NFR-005` (`<= 2` giây tải Dashboard, `<= 3` giây xuất báo cáo) trên bộ dữ liệu chuẩn 1.000 hộ và 5.000 nhân khẩu; đảm bảo tách 3 luồng thu và bảo vệ quyền riêng tư `ACCOUNTANT` không thấy cảnh báo/số liệu nhân khẩu.

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| `US-24` (`GET /reports/revenue`) | Chưa có | Đặc tả báo cáo tổng thu tách 3 luồng `MANDATORY_FEE`, `UTILITY_PASS_THROUGH`, `VOLUNTARY_DONATION` (chỉ `VALID`). | `US-24`, `AC-24.1`, `D-02`, `D-14` |
| `US-25` (Tiến độ thu kỳ) | Chưa có | Bổ sung `paid/partial/unpaid_households_count`, `total_debt`, `collection_rate_pct` theo `billing_period_id`. | `US-25`, `AC-25.1`, `AC-17.1` |
| `US-26` (Xuất `.xlsx`/`.pdf`) | Chưa có | Đặc tả xuất Excel/PDF tiếng Việt có dấu cho `/reports/revenue`, `/reports/debt`, `/reports/demographics`. | `US-26`, `AC-26.1`, `NFR-005` |
| `US-27` (`GET /reports/demographics`) | Chưa có | Đặc tả thống kê nhân khẩu thường trú theo giới tính và 4 nhóm tuổi (`0-5`, `6-17`, `18-59`, `60+`) chỉ cho `BQT`. | `US-27`, `AC-27.1` |
| `US-43` (`GET /dashboard`) | Chưa có | Đặc tả KPI tài chính, `monthly_revenue` và cảnh báo tạm trú/tạm vắng (`<= 2` giây). | `US-43`, `AC-43.1`, `AC-43.2`, `NFR-005` |
| PII masking & RBAC | Chưa có | Gán `null` các trường cư trú trên `/dashboard` cho `ACCOUNTANT`; chặn `ADMIN`, `TREASURER`, `RESIDENT` (`403`). | `AC-43.3`, `NFR-011`, `D-11` |
| Use Case & sơ đồ hoạt động | Chưa có | Bổ sung `UC-24/25/26`, `UC-27`, `UC-43`, ngoại lệ HTTP và sơ đồ luồng xử lý. | `US-24`, `US-25`, `US-26`, `US-27`, `US-43` |
| Dữ liệu & hợp đồng API | Chưa có | Liệt kê bảng nguồn PostgreSQL 15+ và 4 endpoint báo cáo/điều hành. | [01_schema.sql](../../../database/01_schema.sql), [openapi.yaml](../../openapi.yaml), [Plan.pdf](../../Plan.pdf) |
| Giao diện & DoD | Chưa có | Đặc tả màn hình `/dashboard`, `/reports` và kiểm thử ngưỡng `NFR-005` trên 1.000 hộ / 5.000 nhân khẩu. | `NFR-005`, `US-24`, `US-27`, `US-43` |
