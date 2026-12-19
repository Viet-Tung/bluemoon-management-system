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

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phân quyền (RBAC) | Chưa có thiết kế giao diện chính thức cho Portal Cư dân và màn hình Xét duyệt hồ sơ; trước đó chỉ có giao diện phác thảo cục bộ ban đầu chưa kết nối API. | Thiết lập thiết kế Frontend ban đầu cho cụm Cổng Cư dân và Hồ sơ gồm màn hình `PortalPage.tsx` (3 tab `household`, `requests`, `campaigns` cho `RESIDENT`), màn hình xét duyệt `ChangeRequestsReviewPage.tsx` (cho `ADMIN`), các hàm chuẩn hóa hiển thị tại `utils/format.ts` và cấu hình phân quyền route trong `App.tsx`. | Khởi tạo phiên bản |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phạm vi kiểm thử | Qua kiểm thử tích hợp Frontend trên `PortalPage.tsx`, phát hiện lỗi kiểm tra `CCCD` theo tuổi `14` ngay cả khi không sửa ngày sinh/CCCD, rớt tệp minh chứng đang gõ dở trong `evidenceInput`, thiếu màu badge 4 trạng thái cư trú và thiếu tên loại xe tiếng Việt (`BUG_FE_US_34_PORTAL_EVIDENCE_02`). | Bổ sung điều kiện kiểm tra `(dobChanged \|\| cccdChanged)` trước khi áp dụng quy tắc `CCCD >= 14` tuổi để không chặn nhầm các yêu cầu chỉnh sửa trường thông tin khác. | `BUG_FE_US_34_PORTAL_EVIDENCE_02` |
| Thay đổi #2 | — | Tự động gộp `pendingEvidence` (`evidenceInput.trim()`) vào `finalEvidenceFiles` lúc gửi biểu mẫu để không mất minh chứng đang nhập dở, đồng thời bổ sung `RESIDENCE_STATUS_VARIANTS` và `VEHICLE_TYPE_LABELS`. | Đồng bộ theo phiên bản |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phân quyền (RBAC) | Thiết kế Frontend cần được rà soát đối chiếu đầy đủ quản lý trạng thái, phân quyền `RESIDENT`/`ADMIN` và ranh giới phạm vi Sprint 3 trước khi nghiệm thu. | chốt phiên bản tài liệu Thiết kế Frontend cụm Cổng Cư dân Hồ sơ cho giai đoạn nghiệm thu cuối Sprint 3. | Đồng bộ theo phiên bản |
| Hợp đồng OpenAPI | — | Xác nhận đồng bộ nhất quán giữa `PortalPage.tsx` và `ChangeRequestsReviewPage.tsx` với đặc tả `RESIDENT_PORTAL_PROFILE.md`, thiết kế Backend tương ứng và hợp đồng API `docs/openapi.yaml`. | Đồng bộ theo phiên bản |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Nghiệp vụ hộ / cư dân | Tuyến xét duyệt gắn cho `RoleRoute(['ADMIN'])`, tab hồ sơ chưa hiển thị tạm trú/tạm vắng/biến động cư trú, chưa có upload tệp minh chứng và liệt kê tên biến state React cùng số dòng code-first, dùng cụm `hộ gia đình`/`thành viên`. | Cập nhật `RoleRoute(['BQT'])` cho màn hình xét duyệt, mở rộng giao diện Portal hiển thị đầy đủ tạm trú/tạm vắng/biến động cư trú (`AC-33.1`), bổ sung upload tệp minh chứng (`POST /portal/change-requests/evidence`) và khóa trường tính phí (`AC-34.4`). | `AC-33.1`, `AC-34.4` |
| Nghiệp vụ hộ / cư dân | — | Chuẩn hóa thuật ngữ SSOT (`hộ`, `nhân khẩu`) và gỡ bỏ tên biến state/số dòng code-first. | Đồng bộ theo phiên bản |
