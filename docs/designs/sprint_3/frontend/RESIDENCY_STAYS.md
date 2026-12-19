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

## Truy vết Tiêu chí nghiệm thu (AC Traceability)

| US / AC | Thành phần thiết kế | Ghi chú |
| :--- | :--- | :--- |
| `US-07` / `AC-07.1` | `ResidentsPage.tsx` (modal biến động), `createResidentEvent` | Form ghi `CHUYEN_DEN` kèm ngày hiệu lực và lý do |
| `US-07` / `AC-07.2` | `ResidentsPage.tsx` (modal biến động), `createResidentEvent` | Form ghi `CHUYEN_DI`/`QUA_DOI`; ẩn nút khi đã xóa mềm |
| `US-07` / `AC-07.3` | `ResidentsPage.tsx` (modal biến động) | Form ghi `SINH` cho trẻ chưa có CCCD |
| `US-07` / `AC-07.4` | `ResidentsPage.tsx` (modal biến động) | Cảnh báo đổi chủ hộ và vô hiệu hóa khi `DA_QUA_DOI` |
| `US-08` / `AC-08.1` | `TemporaryStaysPage.tsx` (tab Tạm trú, modal đăng ký) | Hỗ trợ bỏ trống CCCD kèm `no_cccd_reason` |
| `US-08` / `AC-08.2` | `TemporaryStaysPage.tsx` (modal đăng ký/gia hạn) | Hiển thị lỗi khi ngày kết thúc không hợp lệ |
| `US-08` / `AC-08.3` | `TemporaryStaysPage.tsx` (tab Tạm vắng, modal đăng ký) | Đăng ký tạm vắng cho nhân khẩu `THUONG_TRU` |
| `US-08` / `AC-08.4` | `TemporaryStaysPage.tsx` (nút `Kết thúc tạm trú`, `Ghi nhận báo về`) | Gọi `POST /end` và `POST /return` |
| `US-08` / `AC-08.5` | `TemporaryStaysPage.tsx` (quản lý trạng thái lỗi) | Hiển thị lỗi `STAY_PERIOD_OVERLAP` / `ABSENCE_PERIOD_OVERLAP` |
| `US-09` / `AC-09.1` | `TemporaryStaysPage.tsx` (tab Cảnh báo hết hạn), Trang chủ `BQT` | Hiển thị hồ sơ còn hạn `0 <= days_left <= 15` |
| `US-09` / `AC-09.2` | `TemporaryStaysPage.tsx` (tab Cảnh báo hết hạn), `ExpiringStay` | Đánh dấu nổi bật `is_overdue = true` kèm `days_overdue` |
| `US-10` / `AC-10.1` | `HouseholdsPage.tsx`, `ResidentsPage.tsx`, `getHouseholdEvents`, `getResidentEvents` | Modal lịch sử biến động toàn hộ và từng nhân khẩu |

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| `TemporaryStaysPage.tsx` | Chưa có thiết kế giao diện tạm trú/tạm vắng | Khởi tạo 3 tab `expiring`, `stays`, `absences` và 3 modal nghiệp vụ | Khởi tạo phiên bản |
| Tích hợp `ResidentsPage.tsx` & route | Chưa có route `/temporary-stays` và modal biến động | Bổ sung modal biến động và cấu hình `App.tsx`, `Sidebar.tsx`, `DashboardPage.tsx` | Khởi tạo phiên bản |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Điều kiện `!r.is_deleted` | Hiển thị nút biến động cho bản ghi `is_deleted = true` (gây `404`) | Ẩn nút thao tác biến động khi `r.is_deleted = true` trên `ResidentsPage.tsx` | `BUG_FE_US_07_RESIDENT_EVENTS_BTN_03` |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Chốt thiết kế cuối Sprint 3 | Chưa xác nhận đồng bộ cuối kỳ | Chốt tài liệu khớp `RESIDENCY_STAYS.md`, thiết kế BE và `docs/openapi.yaml` | Nghiệm thu cuối Sprint 3 |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| `RoleRoute(['BQT'])` | Gán `RoleRoute(['ADMIN'])` trên `/temporary-stays` | Chuyển sang `RoleRoute(['BQT'])`, ẩn khỏi `ADMIN`/`ACCOUNTANT` | Đồng bộ SSOT |
| Luồng gia hạn `PATCH` | Chưa có giao diện gia hạn tạm trú/tạm vắng | Bổ sung thao tác `Gia hạn / Sửa` gọi `PATCH` | Đồng bộ SSOT |
| Trường `no_cccd_reason` | Chưa hỗ trợ bỏ trống CCCD cho trẻ nhỏ | Bổ sung ô `no_cccd_reason` trên form tạm trú | `D-08` |
| `GET /households/{id}/events` | Chưa có modal lịch sử biến động cả hộ | Bổ sung modal lịch sử toàn hộ trên `HouseholdsPage.tsx` | `AC-10.1` |
| `is_overdue` / `days_overdue` | Chưa hiển thị cảnh báo quá hạn | Đánh dấu `is_overdue` kèm `days_overdue` ở tab Cảnh báo | `AC-09.2` |
| Form 4 loại biến động | Chưa khóa danh sách 4 loại thủ công | Giới hạn form còn `CHUYEN_DEN`, `CHUYEN_DI`, `SINH`, `QUA_DOI` | Đồng bộ SSOT |
| Biến state & thuật ngữ cũ | Liệt kê biến state React, số dòng code-first | Đã gỡ biến state/số dòng code-first và chuẩn hóa thuật ngữ SSOT | Đồng bộ SSOT |
