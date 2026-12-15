# Thiết kế Frontend cụm Biến động Cư trú

## Phiên bản hiện tại
v1.2

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [RESIDENCY_STAYS.md](../../../specs/sprint_3/RESIDENCY_STAYS.md) (`v1.3`)
- Thiết kế Backend tương ứng: [RESIDENCY_STAYS.md](../backend/RESIDENCY_STAYS.md) (`v1.2`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)

### Kiến trúc thành phần
Cụm Biến động Cư trú ở tầng Frontend gồm màn hình chuyên trách quản lý tạm trú, tạm vắng, cảnh báo hết hạn (`TemporaryStaysPage.tsx`) và phần mở rộng modal ghi nhận biến động nhân khẩu ngay trong `ResidentsPage.tsx`:

```text
frontend/src/
├── App.tsx                                    # Route /temporary-stays trong RoleRoute(['ADMIN'])
├── components/layout/Sidebar.tsx              # Mục "Tạm trú & Tạm vắng" (roles: ['ADMIN'])
├── types/index.ts                             # ResidencyEvent, TemporaryStay, TemporaryAbsence, ExpiringStay
├── api/index.ts                               # getResidentEvents/createResidentEvent, temporaryStays/*, temporaryAbsences/*
└── pages/residents/
    ├── ResidentsPage.tsx                      # Mở rộng modal ghi nhận biến động & nút chỉ hiện khi !r.is_deleted
    └── TemporaryStaysPage.tsx                 # Màn hình /temporary-stays 3 tab cảnh báo, tạm trú, tạm vắng (1.431 dòng)
```

### Sơ đồ chuyển màn hình

```mermaid
flowchart LR
    A[Menu Tam tru va Tam vang] --> B[RoleRoute ADMIN]
    B --> C[TemporaryStaysPage]
    C --> D[Tab Canh bao het han <= 15 ngay]
    C --> E[Tab Danh sach Tam tru stays]
    C --> F[Tab Danh sach Tam vang absences]
    D -- Xem danh sach --> E
    D -- Xem danh sach --> F
    G[ResidentsPage] --> H[Bam dong chua xoa mem -> Modal Bien dong nhan khau]
```

### Bố cục màn hình
- **Màn hình Tạm trú & Tạm vắng (`TemporaryStaysPage.tsx`)**: Tổ chức thành 3 tab:
  - `expiring` (`Cảnh báo hết hạn (≤ 15 ngày)`): Hiển thị danh sách gộp `TAM_TRU` / `TAM_VANG` kèm số ngày còn lại (`days_left`, badge đỏ `danger` khi `days_left <= 7` gồm quá hạn/hôm nay, vàng `warning` khi `8 <= days_left <= 15`) và nút `Xem danh sách` điều hướng sang tab tương ứng.
  - `stays` (`Danh sách Tạm trú`): Bộ lọc trạng thái (`ACTIVE`, `EXPIRED`, `ENDED`) và hộ gia đình; bảng `PAGE_SIZE = 20`; nút `Đăng ký tạm trú` và nút `Kết thúc tạm trú`.
  - `absences` (`Danh sách Tạm vắng`): Bộ lọc trạng thái (`ACTIVE`, `ENDED`, `RETURNED`), chọn hộ để nạp danh sách nhân khẩu thuộc hộ rồi lọc theo `resident_id`; bảng `PAGE_SIZE = 20`; modal `Đăng ký tạm vắng` và modal `Ghi nhận cư dân báo về`.
- **Phần biến động trên `ResidentsPage.tsx`**: Hiển thị form `Ghi nhận biến động mới` cho `ADMIN` khi `!eventsTarget.is_deleted` và `residence_status !== 'DA_QUA_DOI'` (kèm cảnh báo khóa nếu đã qua đời).

### Thành phần giao diện
- `TemporaryStaysPage`: 3 bảng theo tab và 3 `Modal` (`Đăng ký tạm trú mới`, `Đăng ký tạm vắng`, `Ghi nhận cư dân báo về`).
- `ResidentsPage`: Mở rộng nút `History` ở cột thao tác (ẩn khi `r.is_deleted = true`) để mở modal biến động cư trú.

### Quản lý trạng thái giao diện
- **`TemporaryStaysPage`**: `activeTab` (`'expiring' | 'stays' | 'absences'`), `expiringList: ExpiringStay[]`, `stays: TemporaryStay[]` (`staysTotal`, `staysPage`, `staysStatusFilter`, `staysHhFilter`), `absences: TemporaryAbsence[]`, `mergedHhAbsences` (khi lọc tạm vắng theo toàn hộ sẽ gộp các trang và cắt phân trang phía client ở `PAGE_SIZE = 20`), state lọc modal nhân khẩu (`absModalHhId`, `absModalResidents`, `absResidentId`), và state `returnTarget`/`returnedDate`.
- **`ResidentsPage` (mở rộng)**: `eventsTarget`, `eventsList`, `loadingEvents`, `eventsError`, `newEventType`, `newEventDate`, `newEventReason`, `submittingEvent`.

### Tích hợp API
- `ApiClient.getExpiringStays()`, `getTemporaryStays`, `createTemporaryStay`, `endTemporaryStay`.
- `ApiClient.getTemporaryAbsences`, `createTemporaryAbsence`, `returnTemporaryAbsence(id, returnedDate)`.
- `ApiClient.createResidentEvent(residentId, { event_type, effective_date, reason })` kèm làm mới đồng thời danh sách sự kiện và bản ghi `Resident`.

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
- Chưa có thiết kế giao diện Frontend quản lý biến động cư trú, tạm trú và tạm vắng.

#### Nội dung mới
- Thiết lập thiết kế Frontend ban đầu cho cụm Biến động Cư trú gồm màn hình `TemporaryStaysPage.tsx` (3 tab `expiring`, `stays`, `absences` cùng 3 modal nghiệp vụ), phần mở rộng modal ghi nhận biến động nhân khẩu trên `ResidentsPage.tsx`, và tích hợp tuyến đường `/temporary-stays` (`ADMIN`) vào `App.tsx`, `Sidebar.tsx` và `DashboardPage.tsx`.

### v1.1

#### Nội dung cũ
- Qua kiểm thử tích hợp trên `ResidentsPage.tsx`, phát hiện nút lịch sử/biến động vẫn hiển thị đối với các bản ghi `is_deleted = true`, dẫn đến thao tác gọi API gặp lỗi `404` (`BUG_FE_US_07_RESIDENT_EVENTS_BTN_03`).

#### Nội dung mới
- Bổ sung điều kiện hiển thị `!r.is_deleted` để ẩn nút thao tác biến động cư trú cho nhân khẩu đã xóa mềm trên `ResidentsPage.tsx`, bảo đảm nhất quán với quy tắc truy vấn của Backend.

### v1.2

#### Nội dung cũ
- Thiết kế Frontend cần được rà soát toàn diện về quản lý trạng thái 3 tab, bộ lọc hộ gia đình và tích hợp API trước khi nghiệm thu cuối Sprint 3.

#### Nội dung mới
- Hoàn thiện và đóng băng tài liệu Thiết kế Frontend cụm Biến động Cư trú cho giai đoạn nghiệm thu cuối Sprint 3.
- Xác nhận đồng bộ nhất quán giữa `TemporaryStaysPage.tsx` và `ResidentsPage.tsx` với đặc tả `RESIDENCY_STAYS.md`, thiết kế Backend tương ứng và hợp đồng API `docs/openapi.yaml`.
