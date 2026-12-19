# Thiết kế Frontend cụm Căn hộ & Hộ

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [APARTMENTS_HOUSEHOLDS.md](../../../specs/sprint_1/APARTMENTS_HOUSEHOLDS.md) (`v2.0`)
- Thiết kế Backend tương ứng: [APARTMENTS_HOUSEHOLDS.md](../backend/APARTMENTS_HOUSEHOLDS.md) (`v2.0`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)

### Kiến trúc thành phần
Cụm Căn hộ & Hộ trên Frontend đặt tại `ApartmentsPage` (tuyến `/apartments`, phân quyền `RoleRoute(['BQT', 'ACCOUNTANT'])`) kết nối tới `ApiClient` và hệ thống modal nghiệp vụ:

```text
frontend/src/
├── App.tsx                                   # Route /apartments với RoleRoute(['BQT', 'ACCOUNTANT'])
├── types/index.ts                            # Apartment (có address), Household, HouseholdCreated, HouseholdTransferRequest, HouseholdDeactivate
├── api/index.ts                              # CRUD apartments/households, deactivateHousehold, transferHousehold, changeHead
└── pages/apartments/ApartmentsPage.tsx       # Hai tab Căn hộ & Hộ; BQT đọc/ghi, ACCOUNTANT chỉ xem
```

### Sơ đồ chuyển màn hình

```mermaid
flowchart TD
    A[Sidebar / Dieu huong] --> B[ApartmentsPage /apartments]
    B --> C[Tab Danh sach Can ho]
    B --> D[Tab Danh sach Ho]
    C --> E[Modal Them / Sua Can ho kem dia chi]
    D --> F[Modal Khai bao Ho moi + Hien thi tai khoan RESIDENT]
    D --> G[Modal Sua lien he ho]
    D --> H[Modal Doi chu ho + Cap nhat quan he nhan khau]
    D --> I[Modal Chuyen nhuong 1 buoc + Hien thi tai khoan moi]
    D --> J[Modal Ngung quan ly ho + Xac nhan no / so du co]
```

### Bố cục màn hình
- **Thanh tiêu đề & chuyển Tab**: Chuyển qua lại giữa *Danh sách Căn hộ* và *Danh sách Hộ*, đồng bộ tham số truy vấn URL (`?tab=&q=`), hiển thị nút tạo mới chỉ khi người dùng có vai trò `BQT`.
- **Tab Danh sách Căn hộ (`PAGE_SIZE = 20`)**: Tìm theo Mã căn hộ, lọc tầng, lọc trạng thái; bảng hiển thị Mã căn hộ, địa chỉ (`address`), tầng, diện tích ($\text{m}^2$), trạng thái và nút Sửa (`BQT`).
- **Tab Danh sách Hộ (`PAGE_SIZE = 20`)**: Tìm kiếm và lọc trạng thái; bảng hiển thị mã hộ, căn hộ hiện tại, chủ hộ, số nhân khẩu, trạng thái và các thao tác Sửa liên hệ, Đổi chủ hộ, Chuyển nhượng, Ngừng quản lý (`BQT`). (Lưu ý `NFR-011`: với `ACCOUNTANT`, màn hình không mở dữ liệu nhân khẩu nhạy cảm/CCCD).
- **Nhóm Modal nghiệp vụ (`BQT`)**:
  - **Thêm / Sửa Căn hộ**: Trường Mã căn hộ (`code` chỉ đọc khi sửa theo `ApartmentUpdate`), **địa chỉ (`address` bắt buộc)**, tầng ($\ge 0$), diện tích ($> 0$, nhập chuỗi hỗ trợ số thập phân), ghi chú/trạng thái; kiểm tra bắt buộc và báo lỗi ngay tại trường thiếu (`AC-01.3`), hiển thị thông báo `"Căn hộ đã tồn tại"` khi server trả `409 DUPLICATE_APARTMENT_CODE` (`AC-01.2`).
  - **Khai báo Hộ**: Chọn căn hộ đang trống, ngày bắt đầu cư trú, liên hệ, thông tin chủ hộ bắt buộc (`full_name`, `date_of_birth`, `gender`, `permanent_address`, `cccd` hoặc `no_cccd_reason` theo `D-08`); báo lỗi ngay tại trường thiếu (`AC-01.3`), hiển thị Mã căn hộ đang giữ hồ sơ khi `409 DUPLICATE_CCCD` và hộp thoại hiển thị một lần thông tin tài khoản Cư dân vừa cấp.
  - **Đổi chủ hộ**: Danh sách ứng viên thuộc hộ ($\ge 2$ nhân khẩu; khóa/cảnh báo nếu hộ chỉ còn 1 nhân khẩu), ngày hiệu lực, lý do, phần cập nhật quan hệ các nhân khẩu còn lại với chủ hộ mới (`member_relationship_updates`) và **thông báo nhắc `BQT` rà soát quan hệ các nhân khẩu còn lại** (`AC-02.2`).
  - **Chuyển nhượng căn hộ 1 bước**: Nhập ngày hiệu lực, lý do (tùy chọn) và toàn bộ thông tin **hộ mới + chủ hộ mới** (`HouseholdTransferNewHousehold`, kèm `permanent_address` và `cccd`/`no_cccd_reason`), hiển thị rõ thông báo yêu cầu tất toán công nợ và Số dư có nếu API trả `409 DEBT_NOT_SETTLED` (`AC-02.4`), và hiển thị tài khoản Cư dân của hộ mới sau khi thành công.
  - **Ngừng quản lý hộ**: Nhập lý do bắt buộc; nếu API trả `409 DEBT_CONFIRMATION_REQUIRED` kèm số nợ/Số dư có trong `details`, hiển thị cảnh báo rõ ràng cùng tùy chọn xác nhận (`confirm_with_debt`, `confirm_with_balance`) trước khi gửi lại.

### Thành phần giao diện
- `ApartmentsPage`: Điều phối 2 tab và nhóm modal theo thẩm quyền đọc/ghi của `BQT` (với `ACCOUNTANT` chỉ cho xem).
- Biểu mẫu Căn hộ & Hộ: Bảo đảm dữ liệu diện tích thập phân chính xác, kiểm tra hợp lệ từng trường, làm sạch form sau khi đóng/lưu thành công.

### Quản lý trạng thái giao diện
- State điều hướng tab, dữ liệu phân trang (`PAGE_SIZE = 20`), danh sách tham chiếu tầng/căn hộ cho bộ lọc, dữ liệu biểu mẫu từng modal, trạng thái chờ API và hộp thoại kết quả tài khoản cấp mới / hộp thoại xác nhận cảnh báo công nợ & Số dư có.

### Tích hợp API
- `ApiClient.getApartments`, `createApartment`, `updateApartment` $\rightarrow$ `/api/v1/apartments*`.
- `ApiClient.getHouseholds`, `createHousehold`, `updateHousehold`, `deactivateHousehold`, `transferHousehold`, `changeHead` $\rightarrow$ `/api/v1/households*`.

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0..v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Nghiệp vụ hộ / cư dân | Giao diện ban đầu gán quyền `ADMIN` cho thao tác ghi, thiếu trường `address` trên căn hộ, modal chuyển nhượng dùng ID hộ có sẵn (2 bước) và mô tả còn chứa tên biến nội bộ. | Cập nhật nhập diện tích thập phân, mở rộng tải bộ lọc tầng cho `ACCOUNTANT` và tích hợp điều hướng tìm kiếm. | Khởi tạo phiên bản |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Nghiệp vụ hộ / cư dân | Giao diện cũ cấp quyền ghi cho `ADMIN`, thiếu `address`, modal chuyển nhượng chọn hộ có sẵn, modal ngừng hộ chưa xử lý `confirm_with_balance` và modal đổi chủ hộ thiếu `member_relationship_updates`. | Đồng bộ theo 4 SSOT (`CR-FE-01`): chuyển `RoleRoute` và quyền ghi sang **`BQT`** (`ACCOUNTANT` chỉ xem, tuân thủ `NFR-011`), chuẩn hóa thuật ngữ `Hộ`/`Nhân khẩu`/`Mã căn hộ` (`T-01..T-05`), bổ sung `address`, trường bắt buộc của chủ hộ (`D-08`) và thông báo lỗi theo trường/trùng mã căn/trùng CCCD, nâng cấp modal **Chuyển nhượng 1 bước** tạo hộ mới tại chỗ kèm xử lý `DEBT_NOT_SETTLED`, thống nhất tên hàm `transferHousehold`, bổ sung cảnh báo/xác nhận `DEBT_CONFIRMATION_REQUIRED` (`confirm_with_debt`, `confirm_with_balance`) khi ngừng hộ, thêm cập nhật & nhắc rà soát quan hệ nhân khẩu khi đổi chủ hộ và gỡ biểu thức code/tên biến state nội bộ khỏi tài liệu thiết kế. | `CR-FE-01`, `NFR-011` |
