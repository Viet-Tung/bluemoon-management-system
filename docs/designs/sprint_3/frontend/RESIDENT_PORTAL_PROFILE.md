# Thiết kế Frontend cụm Cổng Cư dân Hồ sơ

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [RESIDENT_PORTAL_PROFILE.md](../../../specs/sprint_3/RESIDENT_PORTAL_PROFILE.md) (`v2.0`)
- Thiết kế Backend tương ứng: [RESIDENT_PORTAL_PROFILE.md](../backend/RESIDENT_PORTAL_PROFILE.md) (`v2.0`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)

### Kiến trúc thành phần
Phân hệ Cổng Cư dân tách thành giao diện tự phục vụ cho `RESIDENT` (`PortalPage.tsx` tại `/portal`) và giao diện xét duyệt cho `BQT` (`ChangeRequestsReviewPage.tsx` tại `/change-requests`), dùng chung bộ nhãn hiển thị tiếng Việt trong `utils/format.ts`:

```text
frontend/src/
├── App.tsx                                        # /portal (RESIDENT) và /change-requests (RoleRoute(['BQT']))
├── utils/format.ts                                # CHANGE_REQUEST_TYPE_LABELS, PROPOSED_FIELD_LABELS, formatProposedSummary
├── types/index.ts                                 # PortalHousehold, ChangeRequestType/Status, ChangeRequest, EvidenceUploadResult
├── api/index.ts                                   # getPortalHousehold/ChangeRequests/UploadEvidence/Create, getChangeRequests/approve/reject
└── pages/
    ├── portal/PortalPage.tsx                      # Cổng cư dân xem hộ/nhân khẩu/tạm trú/tạm vắng/biến động/xe & gửi đề nghị
    └── bqt/ChangeRequestsReviewPage.tsx           # BQT xét duyệt yêu cầu chỉnh sửa hồ sơ (ẩn với ADMIN)
```

### Sơ đồ chuyển màn hình

```mermaid
flowchart LR
    A[RESIDENT dang nhap /portal] --> B[Tab Ho so ho, Nhan khau, Cu tru & Xe]
    A --> C[Tab De nghi chinh sua]
    A --> D[Tab Dot van dong quy]
    C --> E[Modal Gui de nghi + Upload minh chung]
    F[BQT mo /change-requests] --> G[Bang loc PENDING / APPROVED / REJECTED]
    G --> H[Modal Xet duyet -> Duyet hoac Tu choi co ly do]
```

### Bố cục màn hình
- **Phân quyền giao diện**: Tuyến `/portal` chỉ mở cho `RESIDENT`; tuyến xét duyệt đề nghị chỉnh sửa hồ sơ chỉ hiển thị và cấp quyền cho **`BQT`** (`ADMIN`, `ACCOUNTANT`, `TREASURER`, `RESIDENT` không truy cập được).
- **Cổng thông tin cư dân (`PortalPage.tsx`)**:
  - Tab Hồ sơ hộ (`AC-33.1`): Thẻ thông tin căn hộ & hộ (`mã hộ`, `căn hộ`, `SĐT`, `email`), bảng nhân khẩu kèm badge 4 trạng thái cư trú, bảng phương tiện (nhãn loại xe tiếng Việt), cùng các bảng/danh sách **tạm trú**, **tạm vắng** và **lịch sử biến động cư trú** của chính hộ mình.
  - Tab Đề nghị chỉnh sửa (`AC-34.1`, `AC-34.4`): Bảng đề nghị đã gửi (`page_size = 20`), modal xem chi tiết (gồm lý do từ chối nếu `REJECTED`) và modal gửi đề nghị mới (`UPDATE_RESIDENT`, `ADD_RESIDENT`, `UPDATE_HOUSEHOLD`), hỗ trợ chọn/tải tệp minh chứng qua `POST /portal/change-requests/evidence`, tự gộp đường dẫn minh chứng đang nhập, và khóa không cho sửa các trường tính phí (`area_m2`, `apartment_code`, `household_code`).
  - Tab Đợt vận động quỹ: Hiển thị tổng hợp các đợt công khai (`ACTIVE`/`CLOSED`) và phần đóng góp của riêng hộ mình (`AC-41.3`).
- **Màn hình Duyệt sửa hồ sơ cư dân (`ChangeRequestsReviewPage.tsx`)**: Bộ lọc trạng thái (`PENDING` mặc định, `APPROVED`, `REJECTED`, `ALL`), bảng `page_size = 20` hiển thị hộ, loại đề nghị, tóm tắt dữ liệu đề xuất, minh chứng đính kèm và modal xử lý cho `BQT` duyệt hoặc nhập `reject_reason` bắt buộc (hiển thị cảnh báo rõ nếu duyệt gặp `409 DUPLICATE_CCCD`).

### Thành phần giao diện
- `PortalPage`: Tích hợp tải tệp minh chứng, kiểm tra hợp lệ biểu mẫu (nhất là điều kiện CCCD / lý do chưa cấp với trẻ nhỏ `D-08` và khóa trường tính phí `AC-34.4`) trước khi gửi đề nghị.
- `ChangeRequestsReviewPage`: Kết hợp thông tin hộ/căn hộ, chuyển khóa trường kỹ thuật sang nhãn tiếng Việt dễ đọc và hiển thị lỗi xung đột CCCD (`AC-34.5`) khi xét duyệt.

### Quản lý trạng thái giao diện
- Trạng thái tab Hồ sơ hộ: dữ liệu `PortalHousehold` đầy đủ gồm căn hộ/hộ, nhân khẩu, tạm trú, tạm vắng, biến động cư trú và phương tiện; trạng thái tải và thông báo lỗi truy cập trái phép.
- Trạng thái biểu mẫu đề nghị chỉnh sửa: loại đề nghị, nhân khẩu mục tiêu, dữ liệu đề xuất hợp lệ, danh sách tệp/liên kết minh chứng đã tải lên và trạng thái gửi.
- Trạng thái màn hình xét duyệt (`BQT`): danh sách đề nghị phân trang, bộ lọc trạng thái, bản ghi đang chọn, lý do từ chối và thông báo lỗi `DUPLICATE_CCCD` / `REQUEST_ALREADY_PROCESSED`.

### Tích hợp API
- Cư dân (`/portal`, `RESIDENT`): `GET /api/v1/portal/household`, `POST /api/v1/portal/change-requests/evidence`, `GET /api/v1/portal/change-requests`, `POST /api/v1/portal/change-requests`, `GET /api/v1/portal/donation-campaigns`, `GET /api/v1/portal/donations`.
- Quản trị xét duyệt (`BQT`): `GET /api/v1/change-requests`, `PUT /api/v1/change-requests/{id}/approve`, `PUT /api/v1/change-requests/{id}/reject`.

## Truy vết Tiêu chí nghiệm thu (AC Traceability)

| US / AC | Thành phần thiết kế | Ghi chú |
| :--- | :--- | :--- |
| `US-33` / `AC-33.1` | `PortalPage.tsx` (tab Hồ sơ hộ), `getPortalHousehold`, `PortalHousehold` | Hiển thị hộ, nhân khẩu, tạm trú, tạm vắng, biến động, phương tiện |
| `US-33` / `AC-33.2` | `PortalPage.tsx` (quản lý trạng thái lỗi), `App.tsx` (`/portal`) | Hiển thị lỗi khi truy cập trái phép tài nguyên hộ khác |
| `US-34` / `AC-34.1` | `PortalPage.tsx` (tab Đề nghị chỉnh sửa), `UploadEvidence`, `Create` | Tải tệp minh chứng và gửi đề nghị mới |
| `US-34` / `AC-34.2` | `ChangeRequestsReviewPage.tsx` (modal xử lý), `approve` | `BQT` duyệt và phản ánh trạng thái `APPROVED` trên Portal |
| `US-34` / `AC-34.3` | `ChangeRequestsReviewPage.tsx` (modal xử lý), `reject` | Bắt buộc nhập `reject_reason`; hiển thị lý do khi `REJECTED` |
| `US-34` / `AC-34.4` | `PortalPage.tsx` (modal gửi đề nghị) | Khóa không cho sửa `area_m2`, `apartment_code`, `household_code` |
| `US-34` / `AC-34.5` | `ChangeRequestsReviewPage.tsx` (modal xử lý) | Hiển thị cảnh báo rõ khi gặp `409 DUPLICATE_CCCD` lúc duyệt |

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| `PortalPage.tsx` & `ChangeRequestsReviewPage.tsx` | Chỉ có bản phác thảo cục bộ chưa nối API | Khởi tạo Portal 3 tab (`household`, `requests`, `campaigns`), màn xét duyệt (`ADMIN`), `utils/format.ts`, `App.tsx` | Khởi tạo phiên bản |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Kiểm tra `CCCD >= 14` tuổi | Bắt buộc kiểm `CCCD` ngay cả khi không sửa ngày sinh/CCCD | Chỉ áp dụng khi `(dobChanged \|\| cccdChanged)` | `BUG_FE_US_34_PORTAL_EVIDENCE_02` |
| `pendingEvidence` (`evidenceInput`) | Rớt minh chứng đang gõ dở khi gửi form | Tự gộp `evidenceInput.trim()` vào `finalEvidenceFiles` | `BUG_FE_US_34_PORTAL_EVIDENCE_02` |
| Badge & nhãn xe tiếng Việt | Thiếu màu badge 4 trạng thái và nhãn `vehicle_type` | Bổ sung `RESIDENCE_STATUS_VARIANTS` và `VEHICLE_TYPE_LABELS` | `BUG_FE_US_34_PORTAL_EVIDENCE_02` |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Chốt thiết kế cuối Sprint 3 | Chưa xác nhận đồng bộ cuối kỳ | Chốt tài liệu khớp `RESIDENT_PORTAL_PROFILE.md`, thiết kế BE và `docs/openapi.yaml` | Nghiệm thu cuối Sprint 3 |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| `RoleRoute(['BQT'])` | Gắn tuyến xét duyệt cho `RoleRoute(['ADMIN'])` | Chuyển tuyến `/change-requests` sang `RoleRoute(['BQT'])` | Đồng bộ SSOT |
| Tab Hồ sơ hộ (`PortalPage.tsx`) | Chưa hiển thị tạm trú, tạm vắng, biến động cư trú | Hiển thị đủ tạm trú, tạm vắng, lịch sử biến động | `AC-33.1` |
| Upload minh chứng & khóa trường phí | Chưa tích hợp upload tệp minh chứng | Bổ sung `POST /portal/change-requests/evidence` và khóa trường tính phí | `AC-34.4` |
| Biến state & thuật ngữ cũ | Liệt kê biến state React, số dòng, `hộ gia đình`/`thành viên` | Đã gỡ biến state/số dòng code-first và chuẩn hóa `hộ`/`nhân khẩu` | Đồng bộ SSOT |
