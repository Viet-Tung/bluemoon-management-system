# Thiết kế Frontend cụm Cổng Cư dân Hồ sơ

## Phiên bản hiện tại
v1.2

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [RESIDENT_PORTAL_PROFILE.md](../../../specs/sprint_3/RESIDENT_PORTAL_PROFILE.md) (`v1.3`)
- Thiết kế Backend tương ứng: [RESIDENT_PORTAL_PROFILE.md](../backend/RESIDENT_PORTAL_PROFILE.md) (`v1.2`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)

### Kiến trúc thành phần
Phân hệ Cổng Cư dân tách thành giao diện tự phục vụ cho `RESIDENT` (`PortalPage.tsx` tại `/portal`) và giao diện xét duyệt cho `ADMIN` (`ChangeRequestsReviewPage.tsx` tại `/admin/change-requests`), dùng chung hàm chuẩn hóa hiển thị đề nghị từ `utils/format.ts`:

```text
frontend/src/
├── App.tsx                                        # /portal (RESIDENT) và /admin/change-requests (ADMIN)
├── utils/format.ts                                # CHANGE_REQUEST_TYPE_LABELS, PROPOSED_FIELD_LABELS, formatProposedSummary
├── types/index.ts                                 # PortalHousehold, ChangeRequestType/Status, ChangeRequest
├── api/index.ts                                   # getPortalHousehold/ChangeRequests/Create, getChangeRequests/approve/reject
└── pages/
    ├── portal/PortalPage.tsx                      # Cổng cư dân 3 tab: household | requests | campaigns (1.269 dòng)
    └── admin/ChangeRequestsReviewPage.tsx         # BQT xét duyệt yêu cầu chỉnh sửa hồ sơ (480 dòng)
```

### Sơ đồ chuyển màn hình

```mermaid
flowchart LR
    A[RESIDENT dang nhap /portal] --> B[Tab Ho so ho & Nhan khau]
    A --> C[Tab De nghi chinh sua]
    A --> D[Tab Dot van dong quy]
    C --> E[Modal Gui de nghi chinh sua]
    F[ADMIN mo /admin/change-requests] --> G[Bang loc PENDING / APPROVED / REJECTED]
    G --> H[Modal Xet duyet -> Phe duyet hoac Tu choi co ly do]
```

### Bố cục màn hình
- **Cổng thông tin cư dân (`PortalPage.tsx`)**:
  - Tab `household`: Thẻ thông tin căn hộ & hộ gia đình (mã hộ, căn hộ, SĐT, email), bảng thành viên hiển thị 4 trạng thái qua `RESIDENCE_STATUS_VARIANTS`, và bảng phương tiện hiển thị tên loại xe tiếng Việt qua `VEHICLE_TYPE_LABELS`.
  - Tab `requests`: Bảng đề nghị đã gửi phân trang `PAGE_SIZE = 20`, modal xem chi tiết (`Chi tiết đề nghị #id`) và modal gửi mới `Gửi đề nghị chỉnh sửa thông tin` (chọn `UPDATE_RESIDENT`, `ADD_RESIDENT`, `UPDATE_HOUSEHOLD` + quản lý danh sách `evidenceFiles`).
  - Tab `campaigns` (`Đợt vận động quỹ`): Lưới thẻ 2 cột tổng hợp các đợt vận động quỹ tự nguyện (`total_collected` và `donation_count`, bảo mật thông tin từng hộ khác).
- **Màn hình Duyệt sửa hồ sơ cư dân (`ChangeRequestsReviewPage.tsx`)**: Bộ lọc trạng thái (`PENDING` mặc định, `APPROVED`, `REJECTED`, `ALL`), bảng `PAGE_SIZE = 20` hiển thị hộ, loại đề nghị, tóm tắt dữ liệu đề xuất (`formatProposedSummary`), trạng thái và modal `Xử lý đề nghị chỉnh sửa #id` cho phép duyệt hoặc nhập lý do từ chối bắt buộc.

### Thành phần giao diện
- `PortalPage`: Tích hợp kiểm tra `(dobChanged || cccdChanged)` cho điều kiện `CCCD >= 14` tuổi trước khi gửi và tự động gộp chuỗi đang nhập dở trong `evidenceInput` vào `finalEvidenceFiles` khi bấm gửi.
- `ChangeRequestsReviewPage`: Kết hợp bảng hộ tham chiếu `households` để hiển thị rõ căn hộ, dùng `PROPOSED_FIELD_LABELS` chuyển khóa kỹ thuật sang tên trường tiếng Việt dễ đọc.

### Quản lý trạng thái giao diện
- **`PortalPage`**: `activeTab` (`'household' | 'requests' | 'campaigns'`), `portalData: PortalHousehold | null`, `requests: ChangeRequest[]`, `requestsTotal`, `requestsPage`, `campaigns: DonationCampaign[]`, cùng state biểu mẫu (`reqType`, `selectedResidentId`, `resFullName`, `resDob`, `resGender`, `resCccd`, `resPhone`, `resEmail`, `resRelationship`, `hhPhone`, `hhEmail`, `hhNote`, `evidenceInput`, `evidenceFiles`).
- **`ChangeRequestsReviewPage`**: `requests`, `total`, `page`, `statusFilter` (`'PENDING'`), `selectedRequest`, `rejectReason`, `submittingAction`.

### Tích hợp API
- Cư dân (`/portal`): `ApiClient.getPortalHousehold()`, `getPortalChangeRequests({ page, page_size: 20 })`, `createPortalChangeRequest(...)`, `getPortalDonationCampaigns({ page, page_size: 20 })`.
- Quản trị (`/admin/change-requests`): `ApiClient.getChangeRequests({ page, page_size: 20, status })`, `approveChangeRequest(id)`, `rejectChangeRequest(id, rejectReason)`.

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
- Chưa có thiết kế giao diện chính thức cho Portal Cư dân và màn hình Xét duyệt hồ sơ; trước đó chỉ có giao diện phác thảo cục bộ ban đầu chưa kết nối API.

#### Nội dung mới
- Thiết lập thiết kế Frontend ban đầu cho cụm Cổng Cư dân và Hồ sơ gồm màn hình `PortalPage.tsx` (3 tab `household`, `requests`, `campaigns` cho `RESIDENT`), màn hình xét duyệt `ChangeRequestsReviewPage.tsx` (cho `ADMIN`), các hàm chuẩn hóa hiển thị tại `utils/format.ts` và cấu hình phân quyền route trong `App.tsx`.

### v1.1

#### Nội dung cũ
- Qua kiểm thử tích hợp Frontend trên `PortalPage.tsx`, phát hiện lỗi kiểm tra `CCCD` theo tuổi `14` ngay cả khi không sửa ngày sinh/CCCD, rớt tệp minh chứng đang gõ dở trong `evidenceInput`, thiếu màu badge 4 trạng thái cư trú và thiếu tên loại xe tiếng Việt (`BUG_FE_US_34_PORTAL_EVIDENCE_02`).

#### Nội dung mới
- Bổ sung điều kiện kiểm tra `(dobChanged || cccdChanged)` trước khi áp dụng quy tắc `CCCD >= 14` tuổi để không chặn nhầm các yêu cầu chỉnh sửa trường thông tin khác.
- Tự động gộp `pendingEvidence` (`evidenceInput.trim()`) vào `finalEvidenceFiles` lúc gửi biểu mẫu để không mất minh chứng đang nhập dở, đồng thời bổ sung `RESIDENCE_STATUS_VARIANTS` và `VEHICLE_TYPE_LABELS`.

### v1.2

#### Nội dung cũ
- Thiết kế Frontend cần được rà soát đối chiếu đầy đủ quản lý trạng thái, phân quyền `RESIDENT`/`ADMIN` và ranh giới phạm vi Sprint 3 trước khi nghiệm thu.

#### Nội dung mới
- Hoàn thiện và đóng băng tài liệu Thiết kế Frontend cụm Cổng Cư dân Hồ sơ cho giai đoạn nghiệm thu cuối Sprint 3.
- Xác nhận đồng bộ nhất quán giữa `PortalPage.tsx` và `ChangeRequestsReviewPage.tsx` với đặc tả `RESIDENT_PORTAL_PROFILE.md`, thiết kế Backend tương ứng và hợp đồng API `docs/openapi.yaml`.
