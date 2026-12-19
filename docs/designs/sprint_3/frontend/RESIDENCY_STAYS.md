# Thiết kế Frontend cụm Biến động Cư trú

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [RESIDENCY_STAYS.md](../../../specs/sprint_3/RESIDENCY_STAYS.md) (`v2.0`)
- Thiết kế Backend tương ứng: [RESIDENCY_STAYS.md](../backend/RESIDENCY_STAYS.md) (`v2.0`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)

### Kiến trúc thành phần
Cụm Biến động Cư trú ở tầng Frontend gồm màn hình quản lý tạm trú, tạm vắng, cảnh báo hết hạn (`TemporaryStaysPage.tsx`), khối cảnh báo quá hạn trên Trang chủ điều hành (`BQT`) và phần xem/ghi nhận biến động theo hộ & nhân khẩu (`HouseholdsPage.tsx`, `ResidentsPage.tsx`):

```text
frontend/src/
├── App.tsx                                    # Route /temporary-stays trong RoleRoute(['BQT'])
├── components/layout/Sidebar.tsx              # Mục "Tạm trú & Tạm vắng" (roles: ['BQT'])
├── types/index.ts                             # ResidencyEvent, ResidencyEventPage, TemporaryStay*, TemporaryAbsence*, ExpiringStay
├── api/index.ts                               # getHouseholdEvents, getResidentEvents/createResidentEvent, temporaryStays/* (gồm PATCH), temporaryAbsences/* (gồm PATCH)
└── pages/residents/
    ├── ResidentsPage.tsx                      # Modal ghi nhận biến động 4 loại (BQT, ẩn nút khi nhân khẩu đã xóa mềm)
    └── TemporaryStaysPage.tsx                 # Màn hình /temporary-stays 3 tab cảnh báo, tạm trú, tạm vắng (tạo, gia hạn, kết thúc, báo về)
```

### Sơ đồ chuyển màn hình

```mermaid
flowchart LR
    A[Menu Tam tru va Tam vang] --> B[RoleRoute BQT]
    B --> C[TemporaryStaysPage]
    C --> D[Tab Canh bao het han & qua han]
    C --> E[Tab Danh sach Tam tru]
    C --> F[Tab Danh sach Tam vang]
    D -- Xem / Gia han --> E
    D -- Xem / Gia han --> F
    G[Ho so Ho / Nhan khau] --> H[Lich su bien dong ca ho & nhan khau]
```

### Bố cục màn hình
- **Phân quyền giao diện**: Chỉ hiển thị menu và tuyến `/temporary-stays` cùng các nút ghi nhận biến động/tạm trú/tạm vắng cho vai trò **`BQT`** (`ADMIN`, `ACCOUNTANT`, `TREASURER`, `RESIDENT` bị chặn khỏi các tuyến nghiệp vụ này).
- **Màn hình Tạm trú & Tạm vắng (`TemporaryStaysPage.tsx`)**: Tổ chức thành 3 tab:
  - Tab Cảnh báo hết hạn & quá hạn (`<= 15 ngày`): Hiển thị danh sách gộp `TAM_TRU` / `TAM_VANG` gồm các trường hợp quá hạn (`is_overdue = true`, hiển thị nổi bật kèm `days_overdue` theo `AC-09.2`) và sắp hết hạn (`0 <= days_left <= 15` theo `AC-09.1`), có nút điều hướng xử lý gia hạn hoặc báo về.
  - Tab Danh sách Tạm trú: Bộ lọc trạng thái (`ACTIVE`, `EXPIRED`, `ENDED`) và hộ; bảng `page_size = 20`; nút `Đăng ký tạm trú` (hỗ trợ bỏ trống CCCD khi có lý do chưa cấp cho trẻ nhỏ theo `D-08`), `Gia hạn / Sửa` (`PATCH`) và `Kết thúc tạm trú` (`POST /end`).
  - Tab Danh sách Tạm vắng: Bộ lọc trạng thái (`ACTIVE`, `EXPIRED`, `ENDED`, `RETURNED`) và theo hộ/nhân khẩu; bảng `page_size = 20`; thao tác `Đăng ký tạm vắng`, `Gia hạn / Sửa` (`PATCH`) và `Ghi nhận báo về` (`POST /return`).
- **Biến động & Lịch sử cư trú theo hộ và nhân khẩu**:
  - Trên hồ sơ hộ: bổ sung vùng/modal `Lịch sử biến động của hộ` gọi `GET /households/{id}/events` (`AC-10.1`) hiển thị loại biến động, ngày hiệu lực, lý do và người ghi nhận.
  - Trên dòng nhân khẩu chưa xóa mềm: hiển thị form ghi nhận 4 loại biến động (`CHUYEN_DEN`, `CHUYEN_DI`, `SINH`, `QUA_DOI`) cho `BQT`, vô hiệu hóa nếu nhân khẩu đã `DA_QUA_DOI` và cảnh báo yêu cầu đổi chủ hộ trước khi `CHUYEN_DI`/`QUA_DOI` chủ hộ.

### Thành phần giao diện
- `TemporaryStaysPage`: 3 bảng theo tab kèm modal `Đăng ký/Gia hạn tạm trú`, `Đăng ký/Gia hạn tạm vắng`, và `Ghi nhận cư dân báo về`.
- `ResidentsPage` & `HouseholdsPage`: Modal lịch sử biến động nhân khẩu & toàn hộ (ẩn thao tác với nhân khẩu đã vô hiệu hóa).

### Quản lý trạng thái giao diện
- Trạng thái các tab tại `TemporaryStaysPage`: danh sách cảnh báo sắp hết hạn & quá hạn, bộ lọc trạng thái/hộ/nhân khẩu, dữ liệu phân trang và dữ liệu biểu mẫu tạo mới/gia hạn/báo về.
- Trạng thái modal biến động: danh sách sự kiện phân trang theo hộ/nhân khẩu, trạng thái tải, thông báo lỗi ràng buộc nghiệp vụ (`HEAD_CANNOT_LEAVE`, `STAY_PERIOD_OVERLAP`, `ABSENCE_PERIOD_OVERLAP`) và trạng thái gửi biểu mẫu.

### Tích hợp API
- Tạm trú & Tạm vắng (`BQT`): `GET /temporary-stays/expiring`, `GET/POST /temporary-stays`, `PATCH /temporary-stays/{id}`, `POST /temporary-stays/{id}/end`, `GET/POST /temporary-absences`, `PATCH /temporary-absences/{id}`, `POST /temporary-absences/{id}/return`.
- Biến động nhân khẩu & toàn hộ (`BQT`): `GET /households/{id}/events`, `GET/POST /residents/{id}/events`.

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Thay đổi #1 | Chưa có thiết kế giao diện Frontend quản lý biến động cư trú, tạm trú và tạm vắng. | Thiết lập thiết kế Frontend ban đầu cho cụm Biến động Cư trú gồm màn hình `TemporaryStaysPage.tsx` (3 tab `expiring`, `stays`, `absences` cùng 3 modal nghiệp vụ), phần mở rộng modal ghi nhận biến động nhân khẩu trên `ResidentsPage.tsx`, và tích hợp tuyến đường `/temporary-stays` (`ADMIN`) vào `App.tsx`, `Sidebar.tsx` và `DashboardPage.tsx`. | Khởi tạo phiên bản |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phạm vi kiểm thử | Qua kiểm thử tích hợp trên `ResidentsPage.tsx`, phát hiện nút lịch sử/biến động vẫn hiển thị đối với các bản ghi `is_deleted = true`, dẫn đến thao tác gọi API gặp lỗi `404` (`BUG_FE_US_07_RESIDENT_EVENTS_BTN_03`). | Bổ sung điều kiện hiển thị `!r.is_deleted` để ẩn nút thao tác biến động cư trú cho nhân khẩu đã xóa mềm trên `ResidentsPage.tsx`, bảo đảm nhất quán với quy tắc truy vấn của Backend. | `BUG_FE_US_07_RESIDENT_EVENTS_BTN_03` |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Nghiệp vụ hộ / cư dân | Thiết kế Frontend cần được rà soát về quản lý trạng thái 3 tab, bộ lọc hộ gia đình và tích hợp API trước khi nghiệm thu cuối Sprint 3. | chốt phiên bản tài liệu Thiết kế Frontend cụm Biến động Cư trú cho giai đoạn nghiệm thu cuối Sprint 3. | Đồng bộ theo phiên bản |
| Hợp đồng OpenAPI | — | Xác nhận đồng bộ nhất quán giữa `TemporaryStaysPage.tsx` và `ResidentsPage.tsx` với đặc tả `RESIDENCY_STAYS.md`, thiết kế Backend tương ứng và hợp đồng API `docs/openapi.yaml`. | Đồng bộ theo phiên bản |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Nghiệp vụ hộ / cư dân | Tuyến `/temporary-stays` và menu gán `RoleRoute(['ADMIN'])`, chưa có luồng gia hạn (`PATCH`), chưa hỗ trợ bỏ trống CCCD kèm `no_cccd_reason`, chưa có xem lịch sử biến động cả hộ (`GET /households/{id}/events`), cảnh báo quá hạn (`is_overdue`/`days_overdue`) và liệt kê tên biến state React cùng số dòng code-first. | Cập nhật `RoleRoute(['BQT'])` trên tuyến `/temporary-stays` và ẩn thao tác cư trú khỏi `ADMIN`/`ACCOUNTANT`. | Đồng bộ theo phiên bản |
| Nghiệp vụ hộ / cư dân | — | Bổ sung giao diện gia hạn tạm trú/tạm vắng (`PATCH`), trường `no_cccd_reason`, xem lịch sử biến động toàn hộ (`GET /households/{id}/events`), đánh dấu `is_overdue`/`days_overdue`, giới hạn form biến động còn 4 loại `CHUYEN_DEN`/`CHUYEN_DI`/`SINH`/`QUA_DOI`, chuẩn hóa thuật ngữ SSOT và gỡ bỏ tên biến state/số dòng code-first. | Đồng bộ theo phiên bản |
