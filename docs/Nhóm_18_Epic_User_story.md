# CÂY NGHIỆP VỤ SPRINT → FEATURE → USER STORY → ACCEPTANCE CRITERIA

## Phiên bản hiện tại
- **Phiên bản:** v1.0
- **Ngày cập nhật:** 2026-12-15
- **Người viết:** Backend Developer
- **Nguồn SSOT gốc:** [Nhóm_18_Epic_User_story.xlsx](Nhóm_18_Epic_User_story.xlsx), [PRODUCT_BACKLOG.md](PRODUCT_BACKLOG.md), [Plan.pdf](Plan.pdf)

## Nội dung

> Tài liệu này chuyển thể nguyên văn các sheet nghiệp vụ của [Nhóm_18_Epic_User_story.xlsx](Nhóm_18_Epic_User_story.xlsx) (`Epic`, `Feature`, `User story`, `Acceptance Criteria`, `NFR`, `Quyết định & Thuật ngữ`, `Ma trận phân quyền`) sang cấu trúc cây phân nhánh **Sprint → Feature → User Story → Acceptance Criteria** kết hợp bảng phân bổ `4 Sprints / 150 SP` từ [Plan.pdf](Plan.pdf) và [PRODUCT_BACKLOG.md](PRODUCT_BACKLOG.md).
>
> **Lưu ý cấu trúc nhánh:** Feature `F-01.1` (*Quản lý thông tin hộ*) trải dài 2 Sprint (`US-01..03` thuộc Sprint 1, `US-04` thuộc Sprint 2). Toàn bộ `30` Feature còn lại nằm trọn trong từng Sprint riêng biệt.

### Thống kê tổng quan
- **Tổng quy mô:** `4` Sprints — `10` Epics — `31` Features — `47` User Stories (`150` Story Points) — `150` Acceptance Criteria.
- **Ràng buộc bổ sung:** `11` NFR (`NFR-001..NFR-011`) — `17` Quyết định (`D-01..D-17`) — `10` Thuật ngữ chuẩn (`T-01..T-10`) — `19` dòng Ma trận phân quyền (`5` vai trò độc lập).

## 1. Sơ đồ cây toàn cảnh (`Sprint → Feature → US`)

```text
BlueMoon v1.0 (4 Sprints | 10 Epics | 31 Features | 47 US | 150 SP | 150 ACs)
├── Sprint 1 (12 US | 40 SP | 42 ACs | Tuần 3 – Tuần 5 (13/10 – 30/10/2026 | 14 ngày))
│   ├── [EP-08] F-08.1: Bảo mật & tuân thủ (1 US | 5 SP)
│   │    └── US-44 (5 SP, M, 3 ACs)
│   ├── [EP-08] F-08.2: Hiệu năng, sao lưu, toàn vẹn (2 US | 8 SP)
│   │    ├── US-45 (3 SP, M, 3 ACs)
│   │    └── US-46 (5 SP, M, 2 ACs)
│   ├── [EP-05] F-05.1: Đăng nhập/đăng xuất (1 US | 3 SP)
│   │    └── US-28 (3 SP, M, 5 ACs)
│   ├── [EP-05] F-05.2: Đổi mật khẩu (1 US | 2 SP)
│   │    └── US-29 (2 SP, M, 3 ACs)
│   ├── [EP-05] F-05.3: Quản lý tài khoản & phân quyền (2 US | 6 SP)
│   │    ├── US-30 (3 SP, M, 5 ACs)
│   │    └── US-31 (3 SP, M, 3 ACs)
│   ├── [EP-01] F-01.1: Quản lý thông tin hộ (3 US | 11 SP)
│   │    ├── US-01 (5 SP, M, 3 ACs)
│   │    ├── US-02 (3 SP, M, 4 ACs)
│   │    └── US-03 (3 SP, M, 3 ACs)
│   └── [EP-02] F-02.1: Quản lý khoản thu (2 US | 5 SP)
│        ├── US-12 (3 SP, M, 3 ACs)
│        └── US-13 (2 SP, M, 5 ACs)
├── Sprint 2 (13 US | 42 SP | 46 ACs | Tuần 6 – Tuần 7 (02/11 – 13/11/2026 | 10 ngày))
│   ├── [EP-02] F-02.2: Cấu hình cách tính, đơn giá, chu kỳ (2 US | 5 SP)
│   │    ├── US-14 (3 SP, M, 6 ACs)
│   │    └── US-15 (2 SP, M, 2 ACs)
│   ├── [EP-02] F-02.3: Miễn giảm (1 US | 2 SP)
│   │    └── US-16 (2 SP, C, 5 ACs)
│   ├── [EP-05] F-05.4: Nhật ký thao tác (1 US | 3 SP)
│   │    └── US-32 (3 SP, S, 2 ACs)
│   ├── [EP-01] F-01.2: Quản lý nhân khẩu trong hộ (2 US | 7 SP)
│   │    ├── US-05 (5 SP, M, 3 ACs)
│   │    └── US-06 (2 SP, M, 3 ACs)
│   ├── [EP-01] F-01.1: Quản lý thông tin hộ (1 US | 5 SP)
│   │    └── US-04 (5 SP, M, 4 ACs)
│   ├── [EP-06] F-06.1: Quản lý phương tiện (1 US | 2 SP)
│   │    └── US-36 (2 SP, S, 4 ACs)
│   ├── [EP-06] F-06.2: Tính phí gửi xe (1 US | 2 SP)
│   │    └── US-37 (2 SP, S, 2 ACs)
│   ├── [EP-07] F-07.1: Biểu giá & chỉ số tiện ích (1 US | 2 SP)
│   │    └── US-38 (2 SP, S, 4 ACs)
│   ├── [EP-03] F-03.1: Tạo kỳ thu & tính phí tự động (2 US | 11 SP)
│   │    ├── US-17 (8 SP, M, 5 ACs)
│   │    └── US-47 (3 SP, S, 1 AC)
│   └── [EP-04] F-04.1: Tìm kiếm đa tiêu chí (1 US | 3 SP)
│        └── US-23 (3 SP, M, 5 ACs)
├── Sprint 3 (15 US | 49 SP | 49 ACs | Tuần 8 – Tuần 9 (16/11 – 27/11/2026 | 10 ngày))
│   ├── [EP-01] F-01.3: Quản lý biến động nhân khẩu (4 US | 12 SP)
│   │    ├── US-07 (3 SP, M, 4 ACs)
│   │    ├── US-08 (5 SP, M, 5 ACs)
│   │    ├── US-09 (2 SP, S, 2 ACs)
│   │    └── US-10 (2 SP, S, 1 AC)
│   ├── [EP-01] F-01.4: Báo cáo nhân khẩu (1 US | 3 SP)
│   │    └── US-11 (3 SP, M, 2 ACs)
│   ├── [EP-09] F-09.1: Cổng cư dân xem/đề nghị sửa nhân khẩu (2 US | 6 SP)
│   │    ├── US-33 (3 SP, S, 2 ACs)
│   │    └── US-34 (3 SP, C, 5 ACs)
│   ├── [EP-03] F-03.2: Ghi nhận nộp tiền (2 US | 10 SP)
│   │    ├── US-18 (2 SP, M, 2 ACs)
│   │    └── US-19 (8 SP, M, 8 ACs)
│   ├── [EP-07] F-07.2: Thu hộ & đối soát (1 US | 2 SP)
│   │    └── US-39 (2 SP, S, 2 ACs)
│   ├── [EP-03] F-03.3: Biên lai điện tử (1 US | 5 SP)
│   │    └── US-20 (5 SP, M, 2 ACs)
│   ├── [EP-03] F-03.4: Theo dõi công nợ (1 US | 3 SP)
│   │    └── US-21 (3 SP, M, 2 ACs)
│   ├── [EP-03] F-03.5: Hủy giao dịch thu nhầm (1 US | 3 SP)
│   │    └── US-22 (3 SP, S, 3 ACs)
│   └── [EP-10] F-10.1: Đợt vận động & ghi nhận đóng góp (2 US | 5 SP)
│        ├── US-40 (2 SP, S, 3 ACs)
│        └── US-41 (3 SP, S, 6 ACs)
└── Sprint 4 (7 US | 19 SP | 13 ACs | Tuần 10 (30/11 – 04/12/2026 | 5 ngày phát triển) & Kiểm thử/Triển khai (đến 25/12/2026))
    ├── [EP-04] F-04.2: Báo cáo & thống kê thu phí (2 US | 5 SP)
    │    ├── US-24 (3 SP, M, 1 AC)
    │    └── US-25 (2 SP, S, 1 AC)
    ├── [EP-04] F-04.3: Xuất báo cáo (1 US | 3 SP)
    │    └── US-26 (3 SP, S, 1 AC)
    ├── [EP-10] F-10.2: Quyết toán quỹ (1 US | 2 SP)
    │    └── US-42 (2 SP, C, 1 AC)
    ├── [EP-04] F-04.4: Thống kê nhân khẩu (1 US | 3 SP)
    │    └── US-27 (3 SP, C, 1 AC)
    ├── [EP-04] F-04.5: Trang chủ điều hành (1 US | 3 SP)
    │    └── US-43 (3 SP, S, 3 ACs)
    └── [EP-09] F-09.2: Cổng cư dân xem công nợ (1 US | 3 SP)
         └── US-35 (3 SP, S, 5 ACs)
```

## 2. Cây chi tiết `Sprint → Feature → US → AC`

### Sprint 1 — Kiến trúc CSDL, Bảo mật, Đăng nhập, 5 Vai trò RBAC & Hồ sơ Căn hộ/Hộ/Khoản thu
- **Thời gian:** Tuần 3 – Tuần 5 (13/10 – 30/10/2026 | 14 ngày) | **WBS:** `2.1.1, 2.1.2, 2.1.3, 2.2.1, 2.3.1` | **Tổng tải:** `12 US — 40 SP — 42 ACs`

#### `F-08.1` — Bảo mật & tuân thủ (`EP-08`: Bảo mật, sao lưu, hiệu năng & toàn vẹn vận hành)
- **Mô tả Feature:** Bảo vệ mật khẩu người dùng, bảo mật dữ liệu cá nhân khi truyền tải và từ chối mọi truy cập trái thẩm quyền *(Ưu tiên Feature: `M`, Tổng US thuộc Feature: `1`)*

##### `US-44` [Technical Story | `5 SP` | MoSCoW: `M` | Nguồn: `RAW-044, RAW-045, RAW-049` | `3 AC`]
- **User Story:** As a Đội phát triển, I want bảo vệ mật khẩu bằng cơ chế băm một chiều kèm giá trị muối bảo mật, mã hóa dữ liệu cá nhân trên đường truyền và chặn mọi truy cập trái thẩm quyền kèm ghi nhật ký bảo mật, so that dữ liệu cư dân và tài chính luôn an toàn theo quy định.
- **Ghi chú & Quyết định áp dụng:** Hiện thực hóa NFR-001, NFR-002, NFR-011.
- **Acceptance Criteria:**
  - **`AC-44.1`:** Given người dùng tạo mới tài khoản, đăng nhập hoặc đổi mật khẩu, When hệ thống lưu trữ thông tin tài khoản và ghi nhận nhật ký thao tác, Then mật khẩu chỉ được lưu dưới dạng băm một chiều kèm giá trị muối bảo mật, tuyệt đối không lưu hoặc ghi nhật ký ở dạng văn bản rõ.
  - **`AC-44.2`:** Given người dùng đã đăng nhập với một vai trò xác định, When người dùng cố gắng truy cập chức năng không thuộc thẩm quyền của vai trò được gán, Then hệ thống từ chối truy cập do không có thẩm quyền và ghi nhận sự việc vào nhật ký bảo mật.
  - **`AC-44.3`:** Given người dùng đã đăng nhập hoặc đang ở màn hình đăng nhập, When người dùng thực hiện thao tác tra cứu hoặc cập nhật thông tin tài khoản và dữ liệu cá nhân của cư dân, Then toàn bộ dữ liệu được truyền qua kênh truyền mã hóa an toàn.

#### `F-08.2` — Hiệu năng, sao lưu, toàn vẹn (`EP-08`: Bảo mật, sao lưu, hiệu năng & toàn vẹn vận hành)
- **Mô tả Feature:** Khả năng đáp ứng truy cập đồng thời, sao lưu và phục hồi dữ liệu định kỳ, bảo đảm tính toàn vẹn giao dịch tài chính *(Ưu tiên Feature: `M`, Tổng US thuộc Feature: `2`)*

##### `US-45` [User Story | `3 SP` | MoSCoW: `M` | Nguồn: `RAW-048` | `3 AC`]
- **User Story:** As an Admin, I want thiết lập lịch sao lưu dữ liệu hệ thống định kỳ, thực hiện sao lưu chủ động khi cần và phục hồi dữ liệu từ bản sao, so that bảo đảm an toàn, không thất thoát dữ liệu tài chính và cư dân.
- **Ghi chú & Quyết định áp dụng:** Hiện thực hóa NFR-003.
- **Acceptance Criteria:**
  - **`AC-45.1`:** Given hệ thống vận hành bình thường theo lịch sao lưu do Admin thiết lập, When đến thời điểm 02 giờ sáng hằng ngày, Then toàn bộ dữ liệu hệ thống được sao lưu tự động và lưu trữ tối thiểu 30 ngày tại vị trí độc lập.
  - **`AC-45.2`:** Given đã có bản sao lưu dữ liệu hợp lệ, When Admin thực hiện phục hồi dữ liệu từ bản sao lưu, Then hệ thống hoạt động trở lại với dữ liệu khớp hoàn toàn bản sao trong vòng 2 giờ.
  - **`AC-45.3`:** Given người dùng đăng nhập với vai trò Admin, When Admin kích hoạt sao lưu chủ động, Then hệ thống tạo bản sao lưu đầy đủ và lưu trữ an toàn kèm thông báo hoàn tất.

##### `US-46` [Technical Story | `5 SP` | MoSCoW: `M` | Nguồn: `RAW-046, RAW-051, RAW-054` | `2 AC`]
- **User Story:** As a Đội phát triển, I want bảo đảm hiệu năng ổn định khi nhiều người truy cập đồng thời vào giờ cao điểm và tính toàn vẹn trọn vẹn của giao dịch thu tiền khi gián đoạn kết nối, so that người dùng không phải chờ đợi và không phát sinh dữ liệu dở dang hay sai lệch số biên lai.
- **Ghi chú & Quyết định áp dụng:** Hiện thực hóa NFR-005, NFR-008, NFR-010.
- **Acceptance Criteria:**
  - **`AC-46.1`:** Given có tối thiểu 20 người dùng thuộc các vai trò đang thao tác đồng thời vào giờ cao điểm, When người dùng thực hiện tra cứu và thu tiền, Then thời gian tải trang không quá 3 giây và hệ thống không bị treo.
  - **`AC-46.2`:** Given xảy ra mất kết nối giữa lúc Thủ quỹ hoặc Kế toán ghi nhận giao dịch, When kết nối phục hồi, Then giao dịch hoặc được lưu đầy đủ hoặc hủy bỏ hoàn toàn để không để lại dữ liệu dở dang, và số biên lai không bị trùng hay nhảy số.

#### `F-05.1` — Đăng nhập/đăng xuất (`EP-05`: Xác thực & phân quyền tài khoản)
- **Mô tả Feature:** Xác thực người dùng, kiểm soát phiên làm việc *(Ưu tiên Feature: `M`, Tổng US thuộc Feature: `1`)*

##### `US-28` [User Story | `3 SP` | MoSCoW: `M` | Nguồn: `RAW-034, RAW-035` | `5 AC`]
- **User Story:** As a Người dùng, I want đăng nhập và đăng xuất bằng tài khoản của mình, so that chỉ người có thẩm quyền mới truy cập được dữ liệu tòa nhà và bảo vệ phiên làm việc khi rời khỏi thiết bị.
- **Ghi chú & Quyết định áp dụng:** Đã chốt phiên bản v1.0: Khóa tạm thời 15 phút sau 5 lần đăng nhập sai liên tiếp theo D-13.
- **Acceptance Criteria:**
  - **`AC-28.1`:** Given tài khoản hợp lệ đang hoạt động, When người dùng nhập đúng tên đăng nhập và mật khẩu, Then hệ thống đăng nhập thành công và chuyển vào trang chủ phù hợp với vai trò của tài khoản.
  - **`AC-28.2`:** Given người dùng đang ở màn hình đăng nhập, When người dùng nhập sai tên đăng nhập hoặc mật khẩu và nhấn Đăng nhập, Then hệ thống thông báo Tên đăng nhập hoặc mật khẩu không đúng mà không nêu rõ mục nào sai.
  - **`AC-28.3`:** Given người dùng đã nhập sai mật khẩu 5 lần liên tiếp, When người dùng thử đăng nhập lần tiếp theo, Then tài khoản bị khóa tạm thời trong 15 phút.
  - **`AC-28.4`:** Given tài khoản đã bị Admin khóa, When người dùng thực hiện đăng nhập, Then hệ thống từ chối đăng nhập và thông báo tài khoản đã bị khóa.
  - **`AC-28.5`:** Given người dùng đã đăng nhập vào hệ thống với bất kỳ vai trò nào, When người dùng chọn Đăng xuất, Then phiên làm việc chấm dứt ngay lập tức và mọi thao tác mở lại các màn hình chức năng đều yêu cầu đăng nhập lại.

#### `F-05.2` — Đổi mật khẩu (`EP-05`: Xác thực & phân quyền tài khoản)
- **Mô tả Feature:** Đổi mật khẩu cá nhân, yêu cầu độ phức tạp *(Ưu tiên Feature: `M`, Tổng US thuộc Feature: `1`)*

##### `US-29` [User Story | `2 SP` | MoSCoW: `M` | Nguồn: `RAW-035` | `3 AC`]
- **User Story:** As a Người dùng, I want đổi mật khẩu của mình, so that giữ an toàn cho tài khoản cá nhân.
- **Ghi chú & Quyết định áp dụng:** Đã chốt phiên bản v1.0: Mật khẩu mới có độ dài tối thiểu 8 ký tự theo D-13 và bao gồm cả chữ và số theo AC-29.1; quy định bắt buộc đổi mật khẩu ở lần đăng nhập đầu tiên áp dụng khi tạo tài khoản mới tại US-30.
- **Acceptance Criteria:**
  - **`AC-29.1`:** Given người dùng đã đăng nhập vào hệ thống, When người dùng nhập đúng mật khẩu cũ, nhập mật khẩu mới có ít nhất 8 ký tự gồm cả chữ và số cùng xác nhận khớp rồi nhấn Lưu, Then mật khẩu được đổi thành công và lần đăng nhập kế tiếp sử dụng mật khẩu mới.
  - **`AC-29.2`:** Given người dùng đã đăng nhập, When người dùng nhập sai mật khẩu cũ và nhấn Lưu, Then hệ thống từ chối đổi mật khẩu và thông báo mật khẩu cũ không đúng.
  - **`AC-29.3`:** Given người dùng đã đăng nhập, When người dùng nhập mật khẩu mới trùng với mật khẩu cũ và nhấn Lưu, Then hệ thống từ chối và yêu cầu chọn mật khẩu mới khác mật khẩu cũ.

#### `F-05.3` — Quản lý tài khoản & phân quyền (`EP-05`: Xác thực & phân quyền tài khoản)
- **Mô tả Feature:** Quản lý tài khoản người dùng và phân quyền theo năm vai trò độc lập *(Ưu tiên Feature: `M`, Tổng US thuộc Feature: `2`)*

##### `US-30` [User Story | `3 SP` | MoSCoW: `M` | Nguồn: `RAW-036` | `5 AC`]
- **User Story:** As an Admin, I want tạo, khóa, mở khóa tài khoản nhân sự và gán hoặc thay đổi vai trò trong bốn vai trò nhân sự, so that kiểm soát người được truy cập hệ thống khi có thay đổi nhân sự.
- **Ghi chú & Quyết định áp dụng:** Đã chốt phiên bản v1.0: Admin là vai trò quản trị kỹ thuật độc lập, tách khỏi vai trò nghiệp vụ BQT theo D-11.
- **Acceptance Criteria:**
  - **`AC-30.1`:** Given người dùng đăng nhập với vai trò Admin, When Admin tạo mới tài khoản nhân sự và gán vai trò tương ứng, Then tài khoản được khởi tạo với mật khẩu tạm và người dùng bắt buộc phải đổi mật khẩu ở lần đăng nhập đầu tiên.
  - **`AC-30.2`:** Given tài khoản người dùng đang ở trạng thái hoạt động, When Admin chọn Khóa tài khoản, Then tài khoản bị chấm dứt hiệu lực đăng nhập ngay lập tức nhưng toàn bộ dữ liệu lịch sử liên quan vẫn được giữ nguyên.
  - **`AC-30.3`:** Given tài khoản người dùng đang bị Admin khóa, When Admin chọn Mở khóa tài khoản, Then tài khoản được khôi phục quyền đăng nhập ngay lập tức.
  - **`AC-30.4`:** Given người dùng đăng nhập với vai trò Admin và một tài khoản nhân sự đang tồn tại, When Admin đổi vai trò của tài khoản đó sang một vai trò khác trong 4 vai trò nhân sự gồm Admin, BQT, Kế toán hoặc Thủ quỹ, Then quyền hạn mới có hiệu lực ngay ở thao tác kế tiếp của tài khoản đó và thay đổi được ghi vào nhật ký thao tác.
  - **`AC-30.5`:** Given người dùng đăng nhập với vai trò Admin đang tạo mới hoặc cập nhật vai trò cho một tài khoản nhân sự, When Admin chọn gán vai trò Cư dân cho tài khoản nhân sự đó, Then hệ thống từ chối để bảo đảm tách biệt tài khoản nhân sự và tài khoản hộ cư dân.

##### `US-31` [User Story | `3 SP` | MoSCoW: `M` | Nguồn: `RAW-034, RAW-045` | `3 AC`]
- **User Story:** As an Admin, I want phân quyền chức năng theo năm vai trò độc lập gồm Admin, BQT, Kế toán, Thủ quỹ và Cư dân, so that mỗi người chỉ thấy và thực hiện đúng nhiệm vụ được giao.
- **Acceptance Criteria:**
  - **`AC-31.1`:** Given người dùng đăng nhập bằng bất kỳ vai trò nào trong 5 vai trò độc lập, When người dùng cố truy cập chức năng nằm ngoài thẩm quyền của vai trò đó theo Ma trận phân quyền, Then chức năng đó không hiển thị trên giao diện và mọi nỗ lực truy cập trực tiếp đều bị từ chối kèm ghi nhận vào nhật ký bảo mật.
  - **`AC-31.2`:** Given người dùng đăng nhập với vai trò Kế toán, When Kế toán truy cập chức năng tạo kỳ thu, Then hệ thống cho phép thực hiện đầy đủ theo Ma trận phân quyền.
  - **`AC-31.3`:** Given người dùng đăng nhập với vai trò Kế toán, When Kế toán truy cập chức năng hủy giao dịch thu sai, Then hệ thống cho phép thực hiện đầy đủ theo Ma trận phân quyền.

#### `F-01.1` — Quản lý thông tin hộ (`EP-01`: Quản lý hộ & nhân khẩu) — *Nhánh Sprint 1 (`US-01..03`)*
- **Mô tả Feature:** Thêm/sửa/ngừng quản lý hộ, đổi chủ hộ, nhập từ Excel *(Ưu tiên Feature: `M`, Tổng US thuộc Feature: `4`)*

##### `US-01` [User Story | `5 SP` | MoSCoW: `M` | Nguồn: `RAW-001, RAW-002` | `3 AC`]
- **User Story:** As a BQT, I want tạo mới hồ sơ căn hộ và hộ gồm mã căn hộ, địa chỉ, diện tích, thông tin chủ hộ, số điện thoại và tự động cấp tài khoản Cư dân đại diện cho hộ, so that mỗi căn hộ có một hồ sơ tập trung duy nhất thay cho nhiều tệp Excel.
- **Acceptance Criteria:**
  - **`AC-01.1`:** Given người dùng đăng nhập với vai trò BQT, When BQT nhập đầy đủ mã căn hộ chưa tồn tại, địa chỉ căn hộ, thông tin chủ hộ, diện tích lớn hơn 0, số điện thoại và nhấn Lưu, Then hệ thống tạo hồ sơ căn hộ và hộ, tự động cấp tài khoản Cư dân đại diện kèm mật khẩu tạm bắt buộc đổi ở lần đăng nhập đầu tiên và thông báo thành công.
  - **`AC-01.2`:** Given mã căn hộ đã tồn tại trên hệ thống, When BQT nhấn Lưu khi thêm mới hồ sơ hộ, Then hệ thống từ chối và thông báo Căn hộ đã tồn tại.
  - **`AC-01.3`:** Given BQT đang thêm mới hồ sơ hộ và bỏ trống một trường thông tin bắt buộc, When BQT nhấn Lưu, Then hệ thống báo lỗi ngay tại trường bị thiếu và không lưu dữ liệu.

##### `US-02` [User Story | `3 SP` | MoSCoW: `M` | Nguồn: `RAW-003, RAW-013` | `4 AC`]
- **User Story:** As a BQT, I want cập nhật thông tin hộ, đổi chủ hộ nội bộ trong khi giữ nguyên công nợ của hộ, hoặc chuyển nhượng căn hộ sang hộ mới sau khi tất toán công nợ và số dư có, so that hồ sơ luôn phản ánh đúng thực tế mà vẫn bảo toàn lịch sử thu phí của căn hộ.
- **Acceptance Criteria:**
  - **`AC-02.1`:** Given hộ đang tồn tại, When BQT chỉnh sửa thông tin liên hệ hợp lệ và nhấn Lưu, Then dữ liệu hộ được cập nhật và ghi nhận vào nhật ký thao tác.
  - **`AC-02.2`:** Given hộ đang hoạt động có từ 2 nhân khẩu thường trú trở lên, When BQT chọn một nhân khẩu khác đang cư trú trong hộ làm chủ hộ mới, Then chủ hộ mới được cập nhật kèm ngày hiệu lực, công nợ và số dư có giữ nguyên, tài khoản Cư dân cập nhật đại diện, hệ thống nhắc rà soát quan hệ các nhân khẩu còn lại và ghi nhật ký thao tác.
  - **`AC-02.3`:** Given căn hộ được chuyển nhượng cho chủ mới và hộ cũ đã tất toán hết công nợ và số dư có, When BQT thực hiện Chuyển nhượng căn hộ kèm thông tin chủ hộ mới và ngày hiệu lực, Then căn hộ giữ nguyên mã, diện tích và lịch sử thu phí; hồ sơ hộ cũ cùng nhân khẩu, tài khoản Cư dân, phương tiện, miễn giảm và đề nghị đang mở được đóng lại, đồng thời tạo hộ và tài khoản Cư dân mới.
  - **`AC-02.4`:** Given căn hộ cần chuyển nhượng nhưng hộ cũ vẫn còn công nợ chưa thanh toán hoặc còn số dư có chưa tất toán, When BQT thực hiện Chuyển nhượng căn hộ, Then hệ thống từ chối thao tác và yêu cầu tất toán công nợ và số dư có trước khi chuyển nhượng.

##### `US-03` [User Story | `3 SP` | MoSCoW: `M` | Nguồn: `RAW-003, RAW-013` | `3 AC`]
- **User Story:** As a BQT, I want ngừng quản lý một hộ mà không xóa dữ liệu, so that giữ lại lịch sử đóng phí và cư trú của căn hộ.
- **Acceptance Criteria:**
  - **`AC-03.1`:** Given căn hộ đã từng có giao dịch thu phí, không còn công nợ hay số dư có và không còn thuộc diện thu phí, When BQT chọn Ngừng quản lý, Then hộ chuyển trạng thái Ngừng và không đưa vào kỳ thu mới; tài khoản Cư dân, phương tiện, miễn giảm và đề nghị đang mở được đóng lại trong khi lịch sử thu phí và cư trú vẫn tra cứu được.
  - **`AC-03.2`:** Given hộ còn công nợ chưa thanh toán hoặc còn số dư có chưa tất toán, When BQT chọn Ngừng quản lý, Then hệ thống hiển thị cảnh báo số tiền công nợ hoặc số dư có còn lại và yêu cầu xác nhận trước khi quyết định.
  - **`AC-03.3`:** Given hộ còn công nợ hoặc số dư có và hệ thống đang hiển thị cảnh báo xác nhận ngừng quản lý, When BQT xác nhận tiếp tục ngừng quản lý, Then hộ chuyển sang trạng thái Ngừng, tài khoản Cư dân, phương tiện, miễn giảm và đề nghị đang mở được đóng lại trong khi số dư công nợ lịch sử vẫn được lưu giữ để đối chiếu.

#### `F-02.1` — Quản lý khoản thu (`EP-02`: Quản lý danh mục khoản thu phí)
- **Mô tả Feature:** Tạo, sửa, ngừng áp dụng khoản thu bắt buộc và tự nguyện *(Ưu tiên Feature: `M`, Tổng US thuộc Feature: `2`)*

##### `US-12` [User Story | `3 SP` | MoSCoW: `M` | Nguồn: `RAW-014, RAW-016` | `3 AC`]
- **User Story:** As a Kế toán, I want tạo khoản thu kèm tên duy nhất, loại bắt buộc hoặc tự nguyện và mô tả, so that phân biệt rõ các loại phí chung cư bắt buộc với các quỹ vận động tự nguyện.
- **Ghi chú & Quyết định áp dụng:** Khoản tự nguyện được ghi nhận qua đợt vận động thuộc EP-10, không đưa vào kỳ thu bắt buộc.
- **Acceptance Criteria:**
  - **`AC-12.1`:** Given người dùng đăng nhập với vai trò Kế toán, When Kế toán tạo khoản thu có tên duy nhất, loại bắt buộc hoặc tự nguyện và mô tả rồi nhấn Lưu, Then khoản thu được lưu và hiển thị trong danh mục khoản thu.
  - **`AC-12.2`:** Given tên khoản thu đã tồn tại trong danh mục, When Kế toán nhấn Lưu khi tạo mới khoản thu, Then hệ thống từ chối và thông báo tên khoản thu đã tồn tại.
  - **`AC-12.3`:** Given khoản thu có loại là tự nguyện, When Kế toán tạo kỳ thu bắt buộc, Then khoản thu này không bị tính vào số tiền phải nộp của hộ; các khoản đóng góp tự nguyện được quản lý và ghi nhận thông qua Đợt vận động.

##### `US-13` [User Story | `2 SP` | MoSCoW: `M` | Nguồn: `RAW-017, RAW-020` | `5 AC`]
- **User Story:** As a Kế toán, I want chỉnh sửa hoặc ngừng áp dụng khoản thu mà vẫn bảo toàn dữ liệu đã phát sinh, so that cập nhật danh mục phí mà không làm sai lệch số liệu của các kỳ trước.
- **Acceptance Criteria:**
  - **`AC-13.1`:** Given khoản thu đang hoạt động, When Kế toán chỉnh sửa thông tin hợp lệ và nhấn Lưu, Then thông tin khoản thu được cập nhật cho các kỳ thu chưa phát hành và ghi nhận vào nhật ký thao tác.
  - **`AC-13.2`:** Given khoản thu đã có hóa đơn hoặc giao dịch thu tiền phát sinh, When Kế toán cố gắng xóa khoản thu, Then hệ thống không cho phép xóa và hướng dẫn chuyển sang Ngừng áp dụng.
  - **`AC-13.3`:** Given khoản thu đã ngừng áp dụng, When Kế toán tạo kỳ thu mới, Then khoản thu này không được đưa vào bảng tính phí của kỳ mới.
  - **`AC-13.4`:** Given khoản thu đang hoạt động, When Kế toán chọn Ngừng áp dụng, Then khoản thu chuyển sang trạng thái Ngừng áp dụng mà vẫn được lưu giữ lịch sử để đối chiếu và ghi vào nhật ký thao tác.
  - **`AC-13.5`:** Given khoản thu đã ngừng áp dụng nhưng từng phát sinh hóa đơn hoặc biên lai trước đó, When BQT hoặc Kế toán tra cứu lịch sử, Then toàn bộ thông tin, đơn giá và số tiền đã chốt trên các hóa đơn và biên lai cũ vẫn được giữ nguyên vẹn.

### Sprint 2 — Nhật ký, Nhân khẩu, Import Excel, Phương tiện, Tiện ích & Động cơ tính phí
- **Thời gian:** Tuần 6 – Tuần 7 (02/11 – 13/11/2026 | 10 ngày) | **WBS:** `2.1.4, 2.2.2, 2.2.3, 2.3.1, 2.3.2, 2.3.7, 2.3.8, 2.4.1` | **Tổng tải:** `13 US — 42 SP — 46 ACs`

#### `F-02.2` — Cấu hình cách tính, đơn giá, chu kỳ (`EP-02`: Quản lý danh mục khoản thu phí)
- **Mô tả Feature:** Cấu hình đơn giá theo hiệu lực, năm cách tính theo m², đầu người, cố định theo hộ, phương tiện, chỉ số cùng chu kỳ và hạn nộp *(Ưu tiên Feature: `M`, Tổng US thuộc Feature: `2`)*

##### `US-14` [User Story | `3 SP` | MoSCoW: `M` | Nguồn: `RAW-015, RAW-017` | `6 AC`]
- **User Story:** As a Kế toán, I want cấu hình năm phương thức tính gồm theo diện tích m², theo đầu người, cố định theo hộ, theo phương tiện cho phí gửi xe trong kỳ thu định kỳ và theo chỉ số tiêu thụ cho khoản thu hộ điện nước tách biệt kỳ thu cùng đơn giá theo ngày hiệu lực, so that hệ thống tự tính đúng công thức và phạm vi cho từng loại khoản thu.
- **Ghi chú & Quyết định áp dụng:** Đã chốt phiên bản v1.0: Hỗ trợ cấu hình năm phương thức tính gồm theo diện tích m², theo đầu người, cố định theo hộ, theo phương tiện và theo chỉ số tiêu thụ theo D-14. Cách tính theo phương tiện áp dụng cho phí gửi xe gộp vào kỳ thu định kỳ, còn cách tính theo chỉ số tiêu thụ áp dụng cho thu hộ điện, nước tách biệt hoàn toàn ngoài kỳ thu phí quản lý theo AC-39.1.
- **Acceptance Criteria:**
  - **`AC-14.1`:** Given khoản Phí quản lý cấu hình tính theo diện tích m² với đơn giá 7.000 đồng mỗi m² và hộ có diện tích 70 m², When Kế toán tạo kỳ thu để tính phí, Then số tiền phải nộp của khoản này là 490.000 đồng.
  - **`AC-14.2`:** Given đơn giá mới có ngày hiệu lực từ 01/01, When Kế toán tạo kỳ thu cho tháng trước ngày 01/01, Then hệ thống áp dụng đơn giá cũ.
  - **`AC-14.3`:** Given căn hộ có diện tích 85 m² và đơn giá phí dịch vụ là 5.000 đồng mỗi m², When Kế toán tạo kỳ thu để tính phí, Then hệ thống tính ra chính xác 425.000 đồng.
  - **`AC-14.4`:** Given đơn giá mới có ngày hiệu lực từ 01/01, When Kế toán tạo kỳ thu cho tháng từ ngày 01/01 trở đi, Then hệ thống áp dụng đơn giá mới.
  - **`AC-14.5`:** Given khoản thu được cấu hình tính cố định theo hộ, When Kế toán tạo kỳ thu cho một hộ đang hoạt động, Then số phải nộp của khoản này bằng đúng 1 lần đơn giá bất kể số lượng nhân khẩu trong hộ.
  - **`AC-14.6`:** Given khoản thu được cấu hình tính theo đầu người và hộ hiện có 4 nhân khẩu thường trú đang cư trú hợp lệ sau khi loại trừ người đã chuyển đi, qua đời và không gộp khách tạm trú, When Kế toán tạo kỳ thu cho hộ đó, Then số phải nộp của khoản này bằng 4 nhân đơn giá.

##### `US-15` [User Story | `2 SP` | MoSCoW: `M` | Nguồn: `RAW-018` | `2 AC`]
- **User Story:** As a Kế toán, I want đặt chu kỳ thu theo tháng, quý hoặc năm và hạn nộp cho từng khoản thu, so that lập kỳ thu đúng hạn và đánh dấu quá hạn chính xác.
- **Acceptance Criteria:**
  - **`AC-15.1`:** Given Kế toán đang cấu hình khoản thu, When Kế toán chọn chu kỳ thu theo tháng, quý hoặc năm kèm ngày hạn nộp xác định như ngày 10 hằng tháng và nhấn Lưu, Then khoản thu lưu đúng chu kỳ và hạn nộp tương ứng.
  - **`AC-15.2`:** Given khoản thu hoặc hóa đơn đã quá hạn nộp nhưng vẫn còn số tiền chưa thanh toán, When BQT hoặc Kế toán xem danh sách công nợ hoặc hóa đơn, Then khoản hoặc hóa đơn đó được đánh dấu trạng thái Quá hạn kèm số ngày quá hạn.

#### `F-02.3` — Miễn giảm (`EP-02`: Quản lý danh mục khoản thu phí)
- **Mô tả Feature:** Thiết lập, phê duyệt và thu hồi chính sách miễn giảm cho từng hộ *(Ưu tiên Feature: `C`, Tổng US thuộc Feature: `1`)*

##### `US-16` [User Story | `2 SP` | MoSCoW: `C` | Nguồn: `RAW-019` | `5 AC`]
- **User Story:** As a Kế toán và BQT, I want lập đề xuất, phê duyệt và thu hồi chính sách miễn giảm phí cho từng hộ kèm lý do bắt buộc, so that áp dụng ưu đãi đúng đối tượng và bảo đảm kiểm soát chéo minh bạch.
- **Acceptance Criteria:**
  - **`AC-16.1`:** Given chính sách giảm 50% phí quản lý kèm lý do của hộ đã được BQT phê duyệt và đang còn hiệu lực, When Kế toán tạo kỳ thu, Then số tiền phải nộp của khoản này giảm 50%, hiển thị rõ lý do và tổng số tiền miễn giảm trong kỳ.
  - **`AC-16.2`:** Given hộ đang hoạt động và khoản thu đang áp dụng, When Kế toán lập đề xuất miễn giảm theo tỷ lệ phần trăm hợp lệ hoặc số tiền cố định không vượt quá mức phí gốc kèm thời hạn hiệu lực, lý do và số quyết định, Then chính sách được lưu ở trạng thái Chờ duyệt.
  - **`AC-16.3`:** Given chính sách miễn giảm của hộ đang ở trạng thái Chờ duyệt, When BQT nhấn Phê duyệt, Then chính sách chuyển sang trạng thái Đang hiệu lực và thao tác được ghi vào nhật ký thao tác.
  - **`AC-16.4`:** Given chính sách miễn giảm của hộ đang ở trạng thái Đang hiệu lực, When BQT chọn Thu hồi kèm lý do bắt buộc, Then chính sách chuyển sang trạng thái Đã thu hồi để không áp dụng cho các kỳ thu sau và ghi vào nhật ký thao tác.
  - **`AC-16.5`:** Given hộ và khoản thu đã có chính sách miễn giảm còn hiệu lực hoặc đang chờ duyệt trong cùng khoảng thời gian, When Kế toán lập thêm đề xuất miễn giảm trùng thời gian đó, Then hệ thống từ chối và thông báo chính sách bị trùng thời hạn hiệu lực.

#### `F-05.4` — Nhật ký thao tác (`EP-05`: Xác thực & phân quyền tài khoản)
- **Mô tả Feature:** Lưu trữ và tra cứu lịch sử tác động dữ liệu hệ thống *(Ưu tiên Feature: `S`, Tổng US thuộc Feature: `1`)*

##### `US-32` [User Story | `3 SP` | MoSCoW: `S` | Nguồn: `RAW-010, RAW-047` | `2 AC`]
- **User Story:** As an Admin, I want xem và lọc nhật ký thao tác, so that điều tra được khi có sai lệch dữ liệu hoặc tranh chấp tài chính.
- **Acceptance Criteria:**
  - **`AC-32.1`:** Given người dùng đăng nhập với vai trò Admin, When Admin mở mục Nhật ký thao tác, Then hệ thống hiển thị thời gian, người dùng, hành động, đối tượng, giá trị cũ và mới, lý do và cho phép lọc theo khoảng ngày, người dùng, hành động và đối tượng.
  - **`AC-32.2`:** Given dữ liệu nhật ký thao tác đã được ghi nhận, When bất kỳ người dùng nào kể cả Admin cố gắng chỉnh sửa hoặc xóa nhật ký, Then hệ thống không cung cấp chức năng này và từ chối mọi thao tác tác động trái phép.

#### `F-01.2` — Quản lý nhân khẩu trong hộ (`EP-01`: Quản lý hộ & nhân khẩu)
- **Mô tả Feature:** Thêm, chỉnh sửa hoặc ngừng theo dõi nhân khẩu mà vẫn giữ lịch sử và quan hệ với chủ hộ *(Ưu tiên Feature: `M`, Tổng US thuộc Feature: `2`)*

##### `US-05` [User Story | `5 SP` | MoSCoW: `M` | Nguồn: `RAW-004, RAW-008` | `3 AC`]
- **User Story:** As a BQT, I want thêm nhân khẩu vào hộ với đầy đủ thông tin bắt buộc gồm họ tên, ngày sinh, giới tính, quan hệ với chủ hộ, nơi thường trú và số định danh hoặc lý do chưa cấp với trẻ nhỏ, so that quản lý chính xác từng cá nhân trong tòa nhà.
- **Acceptance Criteria:**
  - **`AC-05.1`:** Given hộ đang hoạt động, When BQT thêm nhân khẩu có đầy đủ họ tên, ngày sinh, giới tính, quan hệ với chủ hộ, nơi thường trú và số định danh hoặc CCCD chưa trùng với hộ đang hoạt động khác, Then nhân khẩu được lưu và hiển thị trong danh sách nhân khẩu của hộ.
  - **`AC-05.2`:** Given số định danh hoặc CCCD đã thuộc về một nhân khẩu đang cư trú ở hộ khác, When BQT nhấn Lưu, Then hệ thống từ chối lưu và hiển thị thông báo trùng kèm mã căn hộ đang giữ hồ sơ để BQT đối chiếu.
  - **`AC-05.3`:** Given nhân khẩu là trẻ nhỏ chưa được cấp số định danh, When BQT để trống trường số định danh và chọn lý do chưa cấp hợp lệ, Then hệ thống vẫn cho phép lưu nhân khẩu kèm lý do đã chọn.

##### `US-06` [User Story | `2 SP` | MoSCoW: `M` | Nguồn: `RAW-004` | `3 AC`]
- **User Story:** As a BQT, I want chỉnh sửa thông tin hoặc ngừng theo dõi nhân khẩu không còn thuộc hộ nhưng vẫn giữ lại lịch sử dữ liệu, so that hồ sơ nhân khẩu luôn chính xác khi có sai sót hoặc thay đổi thực tế.
- **Acceptance Criteria:**
  - **`AC-06.1`:** Given nhân khẩu đang tồn tại trong hộ, When BQT chỉnh sửa thông tin cá nhân hợp lệ của bất kỳ nhân khẩu nào kể cả chủ hộ và nhấn Lưu, Then thông tin nhân khẩu được cập nhật và ghi vào nhật ký thao tác.
  - **`AC-06.2`:** Given nhân khẩu đang giữ vai trò chủ hộ, When BQT chọn ngừng theo dõi nhân khẩu này, Then hệ thống từ chối và yêu cầu thực hiện đổi chủ hộ trước.
  - **`AC-06.3`:** Given nhân khẩu đang hoạt động và không phải là chủ hộ, When BQT chọn ngừng theo dõi hồ sơ nhân khẩu, Then nhân khẩu chuyển sang trạng thái ngừng theo dõi mà vẫn giữ nguyên toàn bộ dữ liệu lịch sử và ghi vào nhật ký thao tác.

#### `F-01.1` — Quản lý thông tin hộ (`EP-01`: Quản lý hộ & nhân khẩu) — *Nhánh Sprint 2 (`US-04`)*
- **Mô tả Feature:** Thêm/sửa/ngừng quản lý hộ, đổi chủ hộ, nhập từ Excel *(Ưu tiên Feature: `M`, Tổng US thuộc Feature: `4`)*

##### `US-04` [User Story | `5 SP` | MoSCoW: `M` | Nguồn: `RAW-001, RAW-002, RAW-003, RAW-043` | `4 AC`]
- **User Story:** As a BQT, I want nhập danh sách hộ và nhân khẩu từ tệp Excel hiện có, so that đưa hệ thống vào sử dụng nhanh chóng mà không phải gõ lại từ đầu.
- **Ghi chú & Quyết định áp dụng:** Đã chốt phiên bản v1.0: Hệ thống cung cấp bước xem trước kết quả kiểm tra dữ liệu trước khi nhập chính thức; nếu có bất kỳ dòng nào sai hoặc gặp sự cố trong quá trình xử lý, toàn bộ lượt nhập sẽ bị hủy bỏ để bảo đảm không lưu dữ liệu dở dang.
- **Acceptance Criteria:**
  - **`AC-04.1`:** Given tệp Excel đúng biểu mẫu chuẩn của hệ thống, When BQT tải tệp lên ở bước Xem trước, Then hệ thống kiểm tra định dạng, diện tích lớn hơn 0, trùng mã căn hộ hoặc CCCD và miễn trừ cho trẻ nhỏ, rồi hiển thị số dòng hợp lệ cùng báo cáo chi tiết dòng và cột lỗi mà chưa lưu.
  - **`AC-04.2`:** Given tệp Excel tải lên còn dòng lỗi như thiếu số định danh không kèm lý do hoặc trùng mã căn hộ, When BQT xác nhận nhập dữ liệu, Then hệ thống từ chối lưu toàn bộ tệp và xuất báo cáo chi tiết từng dòng và cột bị lỗi.
  - **`AC-04.3`:** Given tệp Excel đã vượt qua bước Xem trước và không còn dòng lỗi, When BQT xác nhận nhập dữ liệu, Then toàn bộ căn hộ, hộ, nhân khẩu và tài khoản Cư dân tương ứng được lưu trọn vẹn cùng lúc.
  - **`AC-04.4`:** Given BQT đã xác nhận nhập tệp Excel hợp lệ không có lỗi, When quá trình lưu dữ liệu hàng loạt bị gián đoạn kết nối giữa chừng, Then hệ thống hủy bỏ toàn bộ lượt nhập để bảo đảm không lưu dữ liệu dở dang và thông báo để BQT thực hiện lại.

#### `F-06.1` — Quản lý phương tiện (`EP-06`: Quản lý phí gửi xe)
- **Mô tả Feature:** Đăng ký và ngừng đăng ký phương tiện gồm xe máy, ô tô và xe đạp theo từng hộ *(Ưu tiên Feature: `S`, Tổng US thuộc Feature: `1`)*

##### `US-36` [User Story | `2 SP` | MoSCoW: `S` | Nguồn: `RAW-038` | `4 AC`]
- **User Story:** As a BQT, I want đăng ký phương tiện của từng hộ, so that có danh sách xe máy, ô tô, xe đạp đang để tại bãi gửi xe của chung cư.
- **Acceptance Criteria:**
  - **`AC-36.1`:** Given hộ đang hoạt động, When BQT đăng ký phương tiện loại xe máy hoặc ô tô kèm biển số xe chưa trùng với phương tiện đang đăng ký khác, Then phương tiện được lưu và hiển thị trong danh sách phương tiện của hộ.
  - **`AC-36.2`:** Given phương tiện của hộ đã đăng ký, When BQT chọn Ngừng đăng ký, Then phương tiện không còn tính phí gửi xe từ kỳ thu tiếp theo nhưng lịch sử đăng ký vẫn được lưu giữ.
  - **`AC-36.3`:** Given hộ đang hoạt động, When BQT đăng ký phương tiện loại xe đạp mà không cần nhập biển số xe, Then phương tiện vẫn được lưu và hiển thị trong danh sách phương tiện của hộ.
  - **`AC-36.4`:** Given biển số xe máy hoặc ô tô đang thuộc một phương tiện còn hiệu lực đăng ký, When BQT nhập trùng biển số này để đăng ký mới, Then hệ thống từ chối và thông báo biển số đã tồn tại.

#### `F-06.2` — Tính phí gửi xe (`EP-06`: Quản lý phí gửi xe)
- **Mô tả Feature:** Tính phí gửi xe hàng tháng theo biểu giá phương tiện *(Ưu tiên Feature: `S`, Tổng US thuộc Feature: `1`)*

##### `US-37` [User Story | `2 SP` | MoSCoW: `S` | Nguồn: `RAW-038` | `2 AC`]
- **User Story:** As a Kế toán, I want tính phí gửi xe theo loại xe và tháng, so that thu phí gửi xe gộp cùng kỳ thu phí quản lý định kỳ.
- **Acceptance Criteria:**
  - **`AC-37.1`:** Given hộ có các phương tiện đang ở trạng thái đăng ký, When Kế toán tạo kỳ thu phí định kỳ có bao gồm phí gửi xe tháng đó, Then hệ thống tính tiền bằng đơn giá theo loại xe nhân số lượng xe đang đăng ký của hộ và ghi vào bảng phải nộp.
  - **`AC-37.2`:** Given hộ đang đăng ký một xe máy có đơn giá 100.000 đồng và một ô tô có đơn giá 500.000 đồng, When Kế toán tạo kỳ thu, Then tổng phí gửi xe của hộ trong kỳ là 600.000 đồng.

#### `F-07.1` — Biểu giá & chỉ số tiện ích (`EP-07`: Quản lý thu hộ & dịch vụ tiện ích)
- **Mô tả Feature:** Cấu hình biểu giá điện, nước, gói cước cố định internet theo nhà cung cấp và nhập chỉ số tiêu thụ điện, nước từng hộ *(Ưu tiên Feature: `S`, Tổng US thuộc Feature: `1`)*

##### `US-38` [User Story | `2 SP` | MoSCoW: `S` | Nguồn: `RAW-040` | `4 AC`]
- **User Story:** As a Kế toán, I want cấu hình biểu giá đồng giá hoặc bậc thang cho điện, nước, gói cước cố định internet theo nhà cung cấp và nhập chỉ số tiêu thụ hằng tháng, so that có đầy đủ căn cứ tính tiền thu hộ chính xác.
- **Ghi chú & Quyết định áp dụng:** Đã chốt phiên bản v1.0: Kế toán cấu hình biểu giá nhà cung cấp và nhập chỉ số tiêu thụ theo D-15.
- **Acceptance Criteria:**
  - **`AC-38.1`:** Given biểu giá của nhà cung cấp điện hoặc nước đã được cấu hình, When Kế toán chọn kỳ tháng và nhập chỉ số đầu kỳ và cuối kỳ hợp lệ cho từng hộ rồi nhấn Lưu, Then hệ thống tính sản lượng tiêu thụ bằng hiệu số cuối kỳ trừ đầu kỳ và tính ra số tiền thu hộ tương ứng.
  - **`AC-38.2`:** Given Kế toán đang nhập chỉ số tiêu thụ cho hộ, When Kế toán nhập chỉ số cuối kỳ nhỏ hơn chỉ số đầu kỳ và nhấn Lưu, Then hệ thống báo lỗi chỉ số không hợp lệ và không ghi nhận dữ liệu.
  - **`AC-38.3`:** Given người dùng đăng nhập với vai trò Kế toán, When Kế toán thiết lập biểu giá đồng giá hoặc biểu giá bậc thang cho từng nhà cung cấp điện hoặc nước, Then biểu giá được lưu làm căn cứ tính tiền thu hộ.
  - **`AC-38.4`:** Given người dùng đăng nhập với vai trò Kế toán, When Kế toán thiết lập mức cước gói cố định cho từng nhà cung cấp internet, Then mức cước gói được lưu làm căn cứ tính tiền thu hộ internet hằng tháng.

#### `F-03.1` — Tạo kỳ thu & tính phí tự động (`EP-03`: Ghi nhận & theo dõi việc thu phí)
- **Mô tả Feature:** Khởi tạo kỳ thu, hệ thống tự động tính số tiền từng hộ, in giấy báo nộp phí *(Ưu tiên Feature: `M`, Tổng US thuộc Feature: `2`)*

##### `US-17` [User Story | `8 SP` | MoSCoW: `M` | Nguồn: `RAW-021` | `5 AC`]
- **User Story:** As a Kế toán, I want tạo và đóng kỳ thu để tự động tính số tiền phải nộp của từng hộ theo đơn giá, miễn giảm, nợ cũ và số dư có, so that loại bỏ tính toán thủ công và khóa số liệu kỳ đã chốt.
- **Acceptance Criteria:**
  - **`AC-17.1`:** Given có các khoản thu đang áp dụng và các hộ đang được quản lý, When Kế toán tạo kỳ thu, Then hệ thống lập bảng phải nộp cho từng hộ với Tổng phải nộp bằng tổng phí phát sinh trong kỳ trừ phần miễn giảm, cộng nợ cũ lũy kế và trừ Số dư có từ kỳ trước. Quy ước tính thống nhất: Nợ cũ lũy kế là tổng phần phí bắt buộc còn thiếu chưa thanh toán của tất cả các kỳ thu trước đó của hộ, tính bằng tổng phí sau miễn giảm trừ phần đã gạch nợ hợp lệ cho các kỳ đó, không cộng trùng khoản nợ đã chuyển tiếp qua nhiều bảng kê và không bao gồm tiền thu hộ tiện ích hay quỹ tự nguyện; Tỷ lệ hoàn thành thu của một kỳ tính bằng tổng số tiền đã thu gạch nợ hợp lệ cho kỳ đó chia cho tổng số tiền phải thu của kỳ nhân 100%, không tính giao dịch đã hủy hay phần thu vượt đưa vào Số dư có chưa bù trừ, giới hạn tối đa 100% và bằng 0% khi tổng phải thu bằng 0.
  - **`AC-17.2`:** Given kỳ thu cho cùng chu kỳ và tháng đã được tạo trước đó, When Kế toán tạo lại kỳ thu trùng lặp, Then hệ thống từ chối và thông báo kỳ thu đã tồn tại.
  - **`AC-17.3`:** Given danh sách có 1.000 hộ đang được quản lý, When Kế toán thực hiện tạo kỳ thu, Then quá trình tính toán và lưu hoàn tất trong tối đa 10 giây.
  - **`AC-17.4`:** Given hộ có Số dư có lớn hơn tổng phí phát sinh sau miễn giảm cộng nợ cũ, When Kế toán tạo kỳ thu, Then Tổng phải nộp của hộ trong kỳ bằng 0 đồng và phần Số dư có còn dư tiếp tục được bảo lưu sang kỳ sau.
  - **`AC-17.5`:** Given kỳ thu đang mở, When Kế toán chọn Đóng kỳ thu, Then kỳ thu chuyển sang trạng thái Đã đóng và khóa mọi thao tác tính lại phí hoặc sửa chỉ số tiện ích của kỳ đó.

##### `US-47` [User Story | `3 SP` | MoSCoW: `S` | Nguồn: `RAW-021, RAW-055` | `1 AC`]
- **User Story:** As a Kế toán, I want in giấy báo nộp phí cho từng hộ hiển thị rõ căn cứ tính, đơn giá, số tiền từng khoản, miễn giảm, nợ cũ, số dư có và tổng phải nộp, so that cư dân dễ dàng đối chiếu và không thắc mắc.
- **Ghi chú & Quyết định áp dụng:** Đã chốt phiên bản v1.0: Truy vết RAW-021, RAW-055, WL-030, As-Is B2 theo D-04.
- **Acceptance Criteria:**
  - **`AC-47.1`:** Given kỳ thu đã được tạo, When Kế toán chọn In giấy báo nộp phí cho một hộ hoặc hàng loạt hộ, Then mỗi giấy báo hiển thị rõ căn cứ tính, đơn giá, số tiền từng khoản, khoản miễn giảm, nợ cũ, số dư có, tổng phải nộp và hạn nộp.

#### `F-04.1` — Tìm kiếm đa tiêu chí (`EP-04`: Tra cứu & thống kê)
- **Mô tả Feature:** Tìm kiếm hộ, nhân khẩu theo tên, CCCD, mã căn hộ đối với BQT; giới hạn tìm hộ theo mã căn hộ hoặc tên chủ hộ đối với Kế toán theo NFR-011; tìm khoản thu theo tên *(Ưu tiên Feature: `M`, Tổng US thuộc Feature: `1`)*

##### `US-23` [User Story | `3 SP` | MoSCoW: `M` | Nguồn: `RAW-009, RAW-032` | `5 AC`]
- **User Story:** As a BQT và Kế toán, I want tìm kiếm hộ và nhân khẩu theo tên, CCCD hoặc mã căn hộ đối với BQT, giới hạn tìm hộ theo mã căn hộ hoặc tên chủ hộ đối với Kế toán, và tìm khoản thu theo tên, so that tra cứu thông tin nhanh chóng đúng phạm vi dữ liệu được phân quyền.
- **Ghi chú & Quyết định áp dụng:** Đã chốt phiên bản v1.0: Nguồn RAW-009, RAW-032; Kế toán chỉ tìm hộ theo mã căn hộ hoặc tên chủ hộ, không tra cứu CCCD hay nhân khẩu cá nhân theo NFR-011.
- **Acceptance Criteria:**
  - **`AC-23.1`:** Given người dùng đăng nhập với vai trò BQT hoặc Kế toán tại màn hình tìm kiếm tổng hợp, When người dùng nhập từ khóa không dấu nguyen, Then kết quả hiển thị các hồ sơ có chữ Nguyễn thuộc phạm vi dữ liệu được phép của vai trò mà không phân biệt dấu tiếng Việt và chữ hoa chữ thường.
  - **`AC-23.2`:** Given dữ liệu có 1.000 hộ và 5.000 nhân khẩu, When BQT hoặc Kế toán thực hiện tìm kiếm, Then kết quả trả về trong tối đa 1 giây.
  - **`AC-23.3`:** Given không có hồ sơ nào khớp từ khóa tìm kiếm, When BQT hoặc Kế toán thực hiện tìm kiếm, Then hệ thống hiển thị thông báo Không tìm thấy kết quả.
  - **`AC-23.4`:** Given người dùng đăng nhập với vai trò BQT hoặc Kế toán, When BQT hoặc Kế toán nhập một phần tên khoản thu vào ô tìm kiếm tổng hợp, Then hệ thống hiển thị các khoản thu khớp mà không phân biệt dấu tiếng Việt và chữ hoa chữ thường.
  - **`AC-23.5`:** Given người dùng đăng nhập với vai trò Kế toán tại màn hình tìm kiếm tổng hợp, When Kế toán tìm kiếm theo số CCCD hoặc truy vấn nhân khẩu cá nhân không phải chủ hộ, Then hệ thống giới hạn phạm vi tìm kiếm của Kế toán ở mã căn hộ, tên chủ hộ và tên khoản thu, không trả về kết quả tra cứu theo CCCD hoặc danh sách nhân khẩu cá nhân theo quy định bảo mật dữ liệu NFR-011.

### Sprint 3 — Biến động cư trú, Quầy thu ngân, Thu hộ NCC, Quỹ tự nguyện, Biên lai & Cổng cư dân đợt 1
- **Thời gian:** Tuần 8 – Tuần 9 (16/11 – 27/11/2026 | 10 ngày) | **WBS:** `2.2.4, 2.2.5, 2.2.6, 2.3.3, 2.3.4, 2.3.5, 2.3.6, 2.3.8 (+ First UAT 3.3)` | **Tổng tải:** `15 US — 49 SP — 49 ACs`

#### `F-01.3` — Quản lý biến động nhân khẩu (`EP-01`: Quản lý hộ & nhân khẩu)
- **Mô tả Feature:** Ghi nhận chuyển đến/đi, sinh/mất, tạm trú, tạm vắng, cảnh báo và lịch sử biến động *(Ưu tiên Feature: `M`, Tổng US thuộc Feature: `4`)*

##### `US-07` [User Story | `3 SP` | MoSCoW: `M` | Nguồn: `RAW-005` | `4 AC`]
- **User Story:** As a BQT, I want ghi nhận các biến động nhân khẩu thường trú gồm chuyển đến, sinh mới, chuyển đi và qua đời kèm ngày hiệu lực và lý do, so that theo dõi được lịch sử cư dân chính xác theo thời gian.
- **Acceptance Criteria:**
  - **`AC-07.1`:** Given hộ đang hoạt động, When BQT ghi nhận biến động chuyển đến cho nhân khẩu thường trú kèm ngày hiệu lực, lý do và thông tin bắt buộc, Then nhân khẩu được thêm hoặc cập nhật vào hộ với trạng thái Thường trú và hệ thống lưu lại lịch sử biến động tương ứng.
  - **`AC-07.2`:** Given nhân khẩu đang ở trong hộ và không phải là chủ hộ, When BQT ghi nhận biến động chuyển đi hoặc qua đời kèm ngày hiệu lực và lý do, Then trạng thái nhân khẩu được cập nhật, không còn tính vào số nhân khẩu hiện tại từ ngày hiệu lực nhưng lịch sử vẫn được giữ nguyên.
  - **`AC-07.3`:** Given hộ đang hoạt động và có trẻ sơ sinh mới sinh chưa có số định danh, When BQT ghi nhận biến động sinh mới kèm ngày hiệu lực và lý do chưa cấp số định danh, Then trẻ được thêm vào hộ với trạng thái Thường trú và hệ thống lưu lại lịch sử biến động tương ứng.
  - **`AC-07.4`:** Given nhân khẩu đang giữ vai trò chủ hộ, When BQT ghi nhận biến động chuyển đi hoặc qua đời trực tiếp cho nhân khẩu này, Then hệ thống từ chối và yêu cầu thực hiện đổi chủ hộ trước.

##### `US-08` [User Story | `5 SP` | MoSCoW: `M` | Nguồn: `RAW-006` | `5 AC`]
- **User Story:** As a BQT, I want quản lý riêng hồ sơ tạm trú theo căn hộ cho khách hoặc người thuê và hồ sơ tạm vắng kèm ghi nhận báo về cho nhân khẩu thường trú theo thời hạn cụ thể, so that nắm đúng thực tế cư trú và phục vụ khai báo công an.
- **Ghi chú & Quyết định áp dụng:** Đã chốt phiên bản v1.0: Nghiệp vụ này gồm hai luồng tách biệt là đăng ký tạm trú gắn với căn hộ cho khách hoặc người thuê đến ở, và đăng ký tạm vắng gắn với nhân khẩu thường trú đi vắng.
- **Acceptance Criteria:**
  - **`AC-08.1`:** Given căn hộ và hộ đang hoạt động có khách hoặc người thuê đến ở tạm trú, When BQT đăng ký hồ sơ tạm trú gắn với căn hộ và hộ gồm họ tên, ngày sinh, giới tính, nơi thường trú, số định danh hoặc lý do chưa cấp với trẻ nhỏ và thời hạn từ ngày đến ngày hợp lệ, Then hệ thống lưu hồ sơ tạm trú tách biệt và hiển thị trong hồ sơ hộ.
  - **`AC-08.2`:** Given BQT đang đăng ký tạm trú hoặc tạm vắng, When BQT nhập ngày kết thúc nhỏ hơn ngày bắt đầu và nhấn Lưu, Then hệ thống báo lỗi thời hạn không hợp lệ và không lưu hồ sơ.
  - **`AC-08.3`:** Given nhân khẩu thường trú đang cư trú tại hộ, When BQT đăng ký tạm vắng kèm nơi đến, lý do và thời hạn từ ngày đến ngày hợp lệ, Then nhân khẩu chuyển sang trạng thái Tạm vắng trong thời hạn đã đăng ký.
  - **`AC-08.4`:** Given nhân khẩu đang ở trạng thái Tạm vắng, When BQT ghi nhận báo về cho nhân khẩu đó, Then trạng thái nhân khẩu được khôi phục về Thường trú và hệ thống lưu lịch sử biến động.
  - **`AC-08.5`:** Given nhân khẩu hoặc số CCCD đã có hồ sơ tạm trú hoặc tạm vắng đang hiệu lực trong cùng khoảng thời gian, When BQT tạo hồ sơ mới trùng thời hạn và nhấn Lưu, Then hệ thống từ chối và thông báo bị trùng khoảng thời gian hiệu lực.

##### `US-09` [User Story | `2 SP` | MoSCoW: `S` | Nguồn: `RAW-006` | `2 AC`]
- **User Story:** As a BQT, I want nhận cảnh báo các hồ sơ tạm trú và tạm vắng sắp hết hạn hoặc đã quá hạn, so that nhắc cư dân gia hạn hoặc làm thủ tục tiếp theo kịp thời.
- **Ghi chú & Quyết định áp dụng:** Đã chốt phiên bản v1.0: Ngưỡng cảnh báo mặc định là từ 15 ngày trở xuống trước khi hết hạn theo D-13, đồng thời hiển thị cả các trường hợp đã quá hạn.
- **Acceptance Criteria:**
  - **`AC-09.1`:** Given có hồ sơ tạm trú hoặc tạm vắng sắp hết hạn trong vòng 15 ngày tới, When BQT mở Trang chủ điều hành, Then hệ thống liệt kê đầy đủ các trường hợp đó kèm số ngày còn lại.
  - **`AC-09.2`:** Given có hồ sơ tạm trú hoặc tạm vắng đã quá hạn nhưng chưa được gia hạn hoặc báo về, When BQT mở Trang chủ điều hành, Then hệ thống đánh dấu nổi bật các trường hợp quá hạn kèm số ngày đã quá hạn.

##### `US-10` [User Story | `2 SP` | MoSCoW: `S` | Nguồn: `RAW-010` | `1 AC`]
- **User Story:** As a BQT, I want xem lịch sử biến động của hộ và nhân khẩu, so that giải trình được với cơ quan chức năng khi có yêu cầu.
- **Acceptance Criteria:**
  - **`AC-10.1`:** Given nhân khẩu hoặc hộ có biến động cư trú, When BQT mở mục Lịch sử biến động trên hồ sơ hộ hoặc nhân khẩu, Then màn hình hiển thị danh sách theo thứ tự thời gian gồm loại biến động, ngày hiệu lực, lý do và người ghi nhận.

#### `F-01.4` — Báo cáo nhân khẩu (`EP-01`: Quản lý hộ & nhân khẩu)
- **Mô tả Feature:** Báo cáo danh sách và biến động nhân khẩu theo mẫu *(Ưu tiên Feature: `M`, Tổng US thuộc Feature: `1`)*

##### `US-11` [User Story | `3 SP` | MoSCoW: `M` | Nguồn: `RAW-007, RAW-008, RAW-049` | `2 AC`]
- **User Story:** As a BQT, I want lập báo cáo nhân khẩu thường trú, tạm trú và tạm vắng theo khoảng thời gian, so that cung cấp danh sách chính xác cho tổ dân phố và công an khu vực.
- **Acceptance Criteria:**
  - **`AC-11.1`:** Given BQT mở mục Báo cáo nhân khẩu, When BQT chọn kỳ báo cáo từ ngày đến ngày và nhấn Tạo báo cáo, Then hệ thống hiển thị số nhân khẩu thường trú, số người tạm trú, số người tạm vắng, biến động tăng giảm và số tổng khớp với danh sách chi tiết.
  - **`AC-11.2`:** Given báo cáo nhân khẩu đã được tạo, When BQT nhấn Xuất Excel, Then tệp tải về chứa danh sách chi tiết đầy đủ các trường bắt buộc theo quy định pháp luật về cư trú.

#### `F-09.1` — Cổng cư dân xem/đề nghị sửa nhân khẩu (`EP-09`: Cổng thông tin & Dịch vụ cư dân)
- **Mô tả Feature:** Cư dân xem thông tin hộ, nhân khẩu, tạm trú, tạm vắng của hộ mình và gửi đề nghị chỉnh sửa hoặc bổ sung nhân khẩu *(Ưu tiên Feature: `S`, Tổng US thuộc Feature: `2`)*

##### `US-33` [User Story | `3 SP` | MoSCoW: `S` | Nguồn: `RAW-011, RAW-037, RAW-039` | `2 AC`]
- **User Story:** As a Cư dân, I want xem thông tin căn hộ, hộ, danh sách nhân khẩu, tạm trú, tạm vắng, lịch sử biến động và phương tiện của chính hộ mình, so that kiểm tra dữ liệu BQT quản lý đã chính xác chưa.
- **Ghi chú & Quyết định áp dụng:** Đã chốt phiên bản v1.0: Mỗi hộ có một tài khoản cư dân đại diện chủ hộ theo D-12.
- **Acceptance Criteria:**
  - **`AC-33.1`:** Given cư dân đã đăng nhập, When Cư dân mở mục Hộ của tôi, Then cư dân chỉ xem được thông tin căn hộ, hộ, danh sách nhân khẩu, thông tin tạm trú và tạm vắng, lịch sử biến động cư trú và danh sách phương tiện của chính hộ mình.
  - **`AC-33.2`:** Given cư dân đã đăng nhập, When Cư dân cố gắng truy cập hồ sơ hộ, căn hộ, hóa đơn hoặc biên lai thuộc về một hộ khác, Then hệ thống từ chối truy cập do không có thẩm quyền và ghi nhận vào nhật ký bảo mật.

##### `US-34` [User Story | `3 SP` | MoSCoW: `C` | Nguồn: `RAW-012` | `5 AC`]
- **User Story:** As a Cư dân, I want gửi đề nghị chỉnh sửa thông tin hộ hoặc bổ sung nhân khẩu cho BQT xét duyệt, so that không phải trực tiếp lên văn phòng BQT khi có thay đổi.
- **Acceptance Criteria:**
  - **`AC-34.1`:** Given cư dân đang xem thông tin hộ mình và phát hiện sai sót hoặc cần bổ sung nhân khẩu, When Cư dân gửi đề nghị chỉnh sửa hoặc bổ sung kèm nội dung và minh chứng đính kèm nếu có, Then đề nghị được lưu ở trạng thái Chờ duyệt và hiển thị trong danh sách tiếp nhận của BQT.
  - **`AC-34.2`:** Given đề nghị chỉnh sửa hoặc bổ sung của cư dân đang ở trạng thái Chờ duyệt và dữ liệu đề xuất không trùng số định danh hoặc vi phạm ràng buộc hộ, When BQT nhấn Duyệt, Then dữ liệu hộ hoặc nhân khẩu được cập nhật, hệ thống ghi nhật ký thao tác và trạng thái đề nghị chuyển thành Đã duyệt hiển thị cho cư dân.
  - **`AC-34.3`:** Given đề nghị chỉnh sửa hoặc bổ sung đang ở trạng thái Chờ duyệt, When BQT chọn Từ chối và nhập lý do từ chối bắt buộc, Then dữ liệu hộ giữ nguyên và đề nghị chuyển sang trạng thái Từ chối kèm lý do hiển thị cho cư dân.
  - **`AC-34.4`:** Given cư dân đang tạo đề nghị chỉnh sửa thông tin hộ, When Cư dân thực hiện thao tác trên các trường liên quan đến tính phí như diện tích hoặc mã căn hộ, Then hệ thống không cho phép chỉnh sửa các trường này.
  - **`AC-34.5`:** Given đề nghị ở trạng thái Chờ duyệt có số định danh hoặc CCCD bị trùng với nhân khẩu đang cư trú ở hộ khác, When BQT nhấn Duyệt, Then hệ thống từ chối cập nhật và hiển thị thông báo trùng để BQT xử lý.

#### `F-03.2` — Ghi nhận nộp tiền (`EP-03`: Ghi nhận & theo dõi việc thu phí)
- **Mô tả Feature:** Thu tiền mặt, chuyển khoản, gạch nợ tự động/thủ công *(Ưu tiên Feature: `M`, Tổng US thuộc Feature: `2`)*

##### `US-18` [User Story | `2 SP` | MoSCoW: `M` | Nguồn: `RAW-022, RAW-009` | `2 AC`]
- **User Story:** As a Thủ quỹ và Kế toán, I want tìm nhanh hộ theo mã căn hộ hoặc tên chủ hộ ngay tại màn hình ghi nhận nộp tiền, so that thao tác tra cứu tức thì khi thu tiền hoặc nhập giao dịch.
- **Acceptance Criteria:**
  - **`AC-18.1`:** Given Thủ quỹ hoặc Kế toán đang ở màn hình ghi nhận nộp tiền theo kênh được phân quyền, When người thu nhập một phần mã căn hộ hoặc tên chủ hộ, Then danh sách gợi ý hộ hiển thị trong tối đa 1 giây.
  - **`AC-18.2`:** Given danh sách gợi ý hộ đã hiển thị tại màn hình ghi nhận nộp tiền, When Thủ quỹ hoặc Kế toán chọn một hộ từ danh sách gợi ý, Then toàn bộ các khoản còn phải nộp của hộ hiển thị ngay trên cùng màn hình.

##### `US-19` [User Story | `8 SP` | MoSCoW: `M` | Nguồn: `RAW-023, RAW-024` | `8 AC`]
- **User Story:** As a Thủ quỹ và Kế toán, I want ghi nhận giao dịch nộp tiền mặt tại quầy hoặc chuyển khoản kèm ngày nộp, số tiền, hình thức và người thu đúng theo kênh được phân quyền, so that công nợ của hộ được gạch nợ chính xác ngay lập tức.
- **Ghi chú & Quyết định áp dụng:** Đã chốt phiên bản v1.0: Kênh tiền mặt chỉ dành cho Thủ quỹ tại quầy, Kế toán ghi nhận chuyển khoản; AC-19.5 xử lý số tiền nộp vượt quá phần phải nộp thành Số dư có theo WL-022 và D-10.
- **Acceptance Criteria:**
  - **`AC-19.1`:** Given khoản còn phải nộp của hộ là 490.000 đồng, When Thủ quỹ ghi nhận hộ nộp đủ 490.000 đồng tại quầy bằng tiền mặt hoặc chuyển khoản, Then khoản chuyển sang trạng thái Đã nộp đủ và hệ thống lưu ngày nộp, hình thức thanh toán và người thu.
  - **`AC-19.2`:** Given hộ có khoản còn phải nộp 490.000 đồng hoặc đang nợ nhiều khoản, When Thủ quỹ ghi nhận nộp một phần 200.000 đồng và có thể chủ động chọn khoản cụ thể để gạch nợ không vượt quá số nợ của khoản đó, Then khoản chuyển sang trạng thái Nộp một phần với số còn nợ 290.000 đồng và biên lai ghi rõ khoản đã gạch nợ.
  - **`AC-19.3`:** Given số tiền nhập nhỏ hơn hoặc bằng 0, When Thủ quỹ hoặc Kế toán nhấn Lưu, Then hệ thống hiển thị thông báo số tiền không hợp lệ và không ghi nhận giao dịch.
  - **`AC-19.4`:** Given thao tác thu tiền tại quầy, When Thủ quỹ thực hiện từ lúc chọn hộ đến lúc lưu giao dịch, Then quy trình không quá 3 bước và hoàn tất trong tối đa 30 giây.
  - **`AC-19.5`:** Given khoản còn phải nộp của hộ là 490.000 đồng, When Thủ quỹ hoặc Kế toán nhập số tiền 500.000 đồng vượt quá phần phải nộp, Then hệ thống yêu cầu xác nhận phần tiền dư trước khi lưu; sau khi xác nhận, khoản chuyển trạng thái Đã nộp đủ và 10.000 đồng dư được ghi vào Số dư có để bù trừ kỳ thu sau.
  - **`AC-19.6`:** Given hộ đang còn nhiều khoản nợ khác nhau và người thu không chọn khoản cụ thể, When Thủ quỹ hoặc Kế toán hoàn tất ghi nhận nộp tiền, Then hệ thống tự động phân bổ trừ dần từ khoản nợ cũ nhất trước không vượt quá số còn nợ từng khoản và ghi rõ từng khoản được gạch nợ trên biên lai.
  - **`AC-19.7`:** Given khoản còn phải nộp của hộ là 490.000 đồng, When Kế toán ghi nhận giao dịch chuyển khoản đủ hoặc một phần kèm ghi chú nội dung chuyển khoản, Then hệ thống cập nhật trạng thái tương ứng là Đã nộp đủ hoặc Nộp một phần cùng ngày nộp, hình thức chuyển khoản, ghi chú và người ghi nhận.
  - **`AC-19.8`:** Given người dùng có vai trò Kế toán đang ở màn hình ghi nhận nộp tiền, When Kế toán chọn hình thức thanh toán là Tiền mặt, Then hệ thống không cho phép chọn hoặc từ chối thao tác do vượt thẩm quyền.

#### `F-07.2` — Thu hộ & đối soát (`EP-07`: Quản lý thu hộ & dịch vụ tiện ích)
- **Mô tả Feature:** Ghi nhận tiền thu hộ và lập báo cáo đối soát đối tác *(Ưu tiên Feature: `S`, Tổng US thuộc Feature: `1`)*

##### `US-39` [User Story | `2 SP` | MoSCoW: `S` | Nguồn: `RAW-041, RAW-042` | `2 AC`]
- **User Story:** As a Thủ quỹ và Kế toán, I want ghi nhận tiền thu hộ điện, nước, internet tách biệt với công nợ phí quản lý và lập báo cáo đối soát định kỳ theo từng nhà cung cấp, so that cư dân thanh toán thuận tiện tại một đầu mối và số liệu chuyển giao luôn minh bạch.
- **Acceptance Criteria:**
  - **`AC-39.1`:** Given khoản thu hộ điện, nước hoặc internet của hộ đã được tính theo từng nhà cung cấp, When Thủ quỹ ghi nhận nộp tiền tại quầy hoặc Kế toán ghi nhận giao dịch chuyển khoản kèm ghi chú nội dung, Then số tiền thu hộ được phân loại theo đúng nhà cung cấp và hạch toán tách biệt hoàn toàn ngoài kỳ thu bắt buộc và công nợ phí quản lý chung cư.
  - **`AC-39.2`:** Given cuối tháng đã có các giao dịch thu hộ tiện ích hợp lệ trong kỳ, When Kế toán lập và xuất báo cáo đối soát ra tệp Excel hoặc PDF, Then báo cáo liệt kê từng nhà cung cấp kèm tổng số tiền đã thu và số tiền cần chuyển khớp chính xác với các giao dịch chưa bị hủy.

#### `F-03.3` — Biên lai điện tử (`EP-03`: Ghi nhận & theo dõi việc thu phí)
- **Mô tả Feature:** Xuất và in biên lai thu tiền với mã định danh duy nhất *(Ưu tiên Feature: `M`, Tổng US thuộc Feature: `1`)*

##### `US-20` [User Story | `5 SP` | MoSCoW: `M` | Nguồn: `RAW-025, RAW-051` | `2 AC`]
- **User Story:** As a Thủ quỹ hoặc Kế toán, I want xuất và in biên lai điện tử có số duy nhất tăng dần sau khi ghi nhận nộp tiền, so that cung cấp chứng từ hợp lệ cho cư dân và đối chiếu sau này.
- **Acceptance Criteria:**
  - **`AC-20.1`:** Given giao dịch nộp tiền hợp lệ đã được ghi nhận, When Thủ quỹ hoặc Kế toán chọn In biên lai, Then hệ thống xuất biên lai điện tử định dạng PDF có số biên lai duy nhất tăng dần, hiển thị tên hộ, các khoản đã gạch nợ, số tiền, ngày nộp và người thu.
  - **`AC-20.2`:** Given biên lai điện tử đã được in trước đó, When Thủ quỹ hoặc Kế toán chọn in lại biên lai, Then biên lai được đánh dấu BẢN SAO và giữ nguyên số biên lai gốc.

#### `F-03.4` — Theo dõi công nợ (`EP-03`: Ghi nhận & theo dõi việc thu phí)
- **Mô tả Feature:** Danh sách hộ nợ, cảnh báo nợ đọng theo kỳ *(Ưu tiên Feature: `M`, Tổng US thuộc Feature: `1`)*

##### `US-21` [User Story | `3 SP` | MoSCoW: `M` | Nguồn: `RAW-024, RAW-026` | `2 AC`]
- **User Story:** As a BQT và Kế toán, I want xem danh sách hộ chưa nộp hoặc còn nợ theo từng kỳ và từng khoản thu, so that nắm chính xác tình hình thu và có kế hoạch đôn đốc.
- **Ghi chú & Quyết định áp dụng:** Đã chốt phiên bản v1.0: Lọc danh sách công nợ theo kỳ thu, khoản thu và trạng thái quá hạn.
- **Acceptance Criteria:**
  - **`AC-21.1`:** Given BQT hoặc Kế toán mở danh sách công nợ, When BQT hoặc Kế toán lọc theo kỳ thu, khoản thu hoặc trạng thái nợ, Then hệ thống hiển thị chính xác các hộ chưa nộp hoặc nộp một phần kèm số tiền đã nộp, số còn thiếu và tổng nợ.
  - **`AC-21.2`:** Given khoản đã qua hạn nộp mà còn nợ, When BQT hoặc Kế toán xem danh sách công nợ, Then hộ hoặc khoản nợ đó được đánh dấu Quá hạn kèm số ngày quá hạn.

#### `F-03.5` — Hủy giao dịch thu nhầm (`EP-03`: Ghi nhận & theo dõi việc thu phí)
- **Mô tả Feature:** Hủy giao dịch thu sai sót kèm lý do bắt buộc mà không chỉnh sửa hay xóa giao dịch đã lập, đồng thời khôi phục công nợ và lưu nhật ký thao tác *(Ưu tiên Feature: `S`, Tổng US thuộc Feature: `1`)*

##### `US-22` [User Story | `3 SP` | MoSCoW: `S` | Nguồn: `RAW-028` | `3 AC`]
- **User Story:** As a Kế toán, I want hủy giao dịch thu tiền ghi nhầm kèm lý do bắt buộc mà không chỉnh sửa hay xóa chứng từ đã lập, so that khắc phục sai sót khi thu tiền, bảo đảm minh bạch sổ sách và lưu đầy đủ nhật ký thao tác.
- **Acceptance Criteria:**
  - **`AC-22.1`:** Given giao dịch thu tiền đã ghi nhận, When Kế toán hủy giao dịch kèm lý do bắt buộc, Then giao dịch chuyển trạng thái Đã hủy trong khi chứng từ gốc giữ nguyên, biên lai bị vô hiệu, công nợ và Số dư có liên quan được hoàn tác đồng bộ kèm nhật ký thao tác.
  - **`AC-22.2`:** Given người dùng có vai trò Thủ quỹ hoặc BQT, When người dùng cố gắng truy cập chức năng hủy giao dịch thu tiền, Then hệ thống từ chối do không có thẩm quyền và ghi nhận sự việc vào nhật ký bảo mật.
  - **`AC-22.3`:** Given Kế toán đang thực hiện hủy giao dịch thu tiền nhưng bỏ trống lý do hủy, When Kế toán nhấn Xác nhận hủy, Then hệ thống từ chối thao tác và yêu cầu nhập lý do bắt buộc.

#### `F-10.1` — Đợt vận động & ghi nhận đóng góp (`EP-10`: Quản lý quỹ vận động tự nguyện)
- **Mô tả Feature:** Tạo đợt vận động, ghi nhận đóng góp từng hộ, in phiếu xác nhận *(Ưu tiên Feature: `S`, Tổng US thuộc Feature: `2`)*

##### `US-40` [User Story | `2 SP` | MoSCoW: `S` | Nguồn: `RAW-016` | `3 AC`]
- **User Story:** As a Kế toán, I want tạo và đóng đợt vận động quỹ tự nguyện kèm tên quỹ và thời hạn thực hiện, so that quản lý tập trung nhiều quỹ ở các thời điểm khác nhau.
- **Ghi chú & Quyết định áp dụng:** Đã chốt phiên bản v1.0: Truy vết RAW-016, WL-015, As-Is C1, Vision D1; tách thành EP-10 theo D-05.
- **Acceptance Criteria:**
  - **`AC-40.1`:** Given người dùng đăng nhập với vai trò Kế toán, When Kế toán tạo đợt vận động mới với tên quỹ, ngày bắt đầu và ngày kết thúc hợp lệ, Then đợt vận động được lưu ở trạng thái Đang mở, hiển thị trong danh sách đợt vận động và không cộng vào công nợ bắt buộc của hộ.
  - **`AC-40.2`:** Given đợt vận động đã quá ngày kết thúc hoặc đang ở trạng thái Đã đóng, When Thủ quỹ hoặc Kế toán cố gắng ghi nhận đóng góp mới cho đợt này, Then hệ thống từ chối thao tác.
  - **`AC-40.3`:** Given đợt vận động đang ở trạng thái Đang mở, When Kế toán chọn Đóng đợt vận động, Then đợt chuyển sang trạng thái Đã đóng và không tiếp nhận thêm giao dịch đóng góp mới.

##### `US-41` [User Story | `3 SP` | MoSCoW: `S` | Nguồn: `RAW-016, RAW-057` | `6 AC`]
- **User Story:** As a Thủ quỹ và Kế toán, I want ghi nhận đóng góp quỹ tự nguyện của từng hộ theo đợt, in phiếu xác nhận và hủy phiếu sai kèm lý do bắt buộc trong khi giữ riêng tư mức đóng giữa các hộ, so that cư dân đóng góp tùy tâm và chứng từ luôn chính xác.
- **Ghi chú & Quyết định áp dụng:** Đã chốt phiên bản v1.0: Truy vết RAW-016, RAW-057, WL-026, WL-034, Vision D2.
- **Acceptance Criteria:**
  - **`AC-41.1`:** Given đợt vận động Quỹ vì người nghèo đang mở, When Thủ quỹ ghi nhận đóng góp 200.000 đồng tại quầy hoặc Kế toán ghi nhận giao dịch chuyển khoản 200.000 đồng kèm ghi chú nội dung, Then giao dịch được lưu vào đợt quỹ tương ứng và tách biệt hoàn toàn khỏi công nợ dịch vụ bắt buộc.
  - **`AC-41.2`:** Given giao dịch đóng góp tự nguyện của hộ đã được ghi nhận, When Thủ quỹ hoặc Kế toán chọn In phiếu xác nhận, Then hệ thống xuất phiếu xác nhận đóng góp quỹ tự nguyện hợp lệ của hộ đó.
  - **`AC-41.3`:** Given cư dân đã đăng nhập, When Cư dân xem thông tin các đợt vận động đang mở hoặc đã kết thúc, Then cư dân chỉ xem được tổng số tiền chung của đợt và khoản đóng góp của chính hộ mình mà không nhìn thấy số tiền đóng góp của hộ khác.
  - **`AC-41.4`:** Given phiếu đóng góp quỹ tự nguyện đã ghi nhận nhưng bị sai sót, When Kế toán thực hiện hủy phiếu kèm lý do bắt buộc, Then phiếu chuyển sang trạng thái Đã hủy trong khi chứng từ gốc vẫn được giữ nguyên.
  - **`AC-41.5`:** Given phiếu đóng góp quỹ tự nguyện đã được ghi nhận, When Thủ quỹ cố gắng hủy phiếu xác nhận đóng góp, Then hệ thống từ chối thao tác do không có thẩm quyền.
  - **`AC-41.6`:** Given hộ đã có giao dịch đóng góp tự nguyện được ghi nhận, When Cư dân chọn Tải phiếu xác nhận trên cổng thông tin cư dân, Then hệ thống xuất bản phiếu xác nhận đóng góp của chính hộ mình.

### Sprint 4 — Báo cáo, Quyết toán quỹ, Trang chủ điều hành & Cổng công nợ cư dân
- **Thời gian:** Tuần 10 (30/11 – 04/12/2026 | 5 ngày phát triển) & Kiểm thử/Triển khai (đến 25/12/2026) | **WBS:** `2.3.6 (quyết toán), 2.4.2, 2.4.3, 2.4.4 (+ 3.1–3.4, 4.1–4.4, 1.3.1–1.3.2)` | **Tổng tải:** `7 US — 19 SP — 13 ACs`

#### `F-04.2` — Báo cáo & thống kê thu phí (`EP-04`: Tra cứu & thống kê)
- **Mô tả Feature:** Tổng hợp thu theo tháng, theo khoản, tỷ lệ thu *(Ưu tiên Feature: `M`, Tổng US thuộc Feature: `2`)*

##### `US-24` [User Story | `3 SP` | MoSCoW: `M` | Nguồn: `RAW-029, RAW-058` | `1 AC`]
- **User Story:** As a BQT và Kế toán, I want xem báo cáo tổng thu theo tháng và theo từng khoản thu tách riêng phí quản lý dịch vụ với thu hộ tiện ích và quỹ tự nguyện, so that nắm đúng tình hình tài chính và báo cáo cư dân tại hội nghị.
- **Acceptance Criteria:**
  - **`AC-24.1`:** Given người dùng đăng nhập với vai trò BQT hoặc Kế toán tại mục Báo cáo thu phí, When BQT hoặc Kế toán chọn một tháng cần xem và mở báo cáo tổng thu, Then hệ thống hiển thị tổng thu từng khoản và tổng chung chỉ tính giao dịch chưa hủy, tách biệt phí quản lý dịch vụ với tiền thu hộ tiện ích và quỹ tự nguyện.

##### `US-25` [User Story | `2 SP` | MoSCoW: `S` | Nguồn: `RAW-030` | `1 AC`]
- **User Story:** As a BQT và Kế toán, I want xem thống kê số hộ đã nộp đủ, nộp một phần, chưa nộp và tổng nợ từng kỳ, so that đánh giá mức độ hoàn thành chỉ tiêu thu phí.
- **Acceptance Criteria:**
  - **`AC-25.1`:** Given người dùng đăng nhập với vai trò BQT hoặc Kế toán tại mục Thống kê thu phí, When BQT hoặc Kế toán chọn kỳ thu cần xem, Then hệ thống hiển thị số hộ đã nộp đủ, số hộ nộp một phần, số hộ chưa nộp, tổng tiền đã thu, tổng tiền còn nợ và tỷ lệ hoàn thành thu theo phần trăm, trong đó tỷ lệ hoàn thành thu được xác định theo đúng quy ước tại AC-17.1.

#### `F-04.3` — Xuất báo cáo (`EP-04`: Tra cứu & thống kê)
- **Mô tả Feature:** Xuất dữ liệu báo cáo ra tệp Excel, PDF *(Ưu tiên Feature: `S`, Tổng US thuộc Feature: `1`)*

##### `US-26` [User Story | `3 SP` | MoSCoW: `S` | Nguồn: `RAW-031, RAW-058` | `1 AC`]
- **User Story:** As a BQT và Kế toán, I want xuất báo cáo ra tệp Excel hoặc PDF, so that dùng trong các cuộc họp và lưu trữ theo quy định kế toán.
- **Acceptance Criteria:**
  - **`AC-26.1`:** Given báo cáo đang hiển thị trên màn hình, When BQT hoặc Kế toán nhấn Xuất Excel hoặc Xuất PDF, Then tệp tải về có số liệu khớp màn hình, hiển thị tiếng Việt có dấu chính xác, có đầy đủ tiêu đề, kỳ báo cáo và ngày xuất.

#### `F-10.2` — Quyết toán quỹ (`EP-10`: Quản lý quỹ vận động tự nguyện)
- **Mô tả Feature:** Tổng hợp và xuất báo cáo quyết toán đợt vận động theo mẫu phường *(Ưu tiên Feature: `C`, Tổng US thuộc Feature: `1`)*

##### `US-42` [User Story | `2 SP` | MoSCoW: `C` | Nguồn: `RAW-031, RAW-058` | `1 AC`]
- **User Story:** As a Kế toán, I want tổng hợp và xuất báo cáo quyết toán đợt vận động theo mẫu của phường, so that nộp về phường nhanh và khớp số liệu, không phải cộng tay.
- **Ghi chú & Quyết định áp dụng:** Đã chốt phiên bản v1.0: Truy vết RAW-031, RAW-058, WL-027, Vision D3, As-Is C3.
- **Acceptance Criteria:**
  - **`AC-42.1`:** Given đợt vận động đã kết thúc, When Kế toán xuất báo cáo quyết toán, Then báo cáo hiển thị tổng tiền từng quỹ và số hộ đóng góp, khớp tổng các giao dịch chưa bị hủy và xuất được tệp Excel hoặc PDF theo mẫu của phường.

#### `F-04.4` — Thống kê nhân khẩu (`EP-04`: Tra cứu & thống kê)
- **Mô tả Feature:** Thống kê cơ cấu dân cư theo độ tuổi, giới tính *(Ưu tiên Feature: `C`, Tổng US thuộc Feature: `1`)*

##### `US-27` [User Story | `3 SP` | MoSCoW: `C` | Nguồn: `RAW-033` | `1 AC`]
- **User Story:** As a BQT, I want thống kê nhân khẩu theo độ tuổi và giới tính, so that nắm cơ cấu dân số phục vụ các hoạt động cộng đồng và tặng quà dịp lễ.
- **Acceptance Criteria:**
  - **`AC-27.1`:** Given dữ liệu nhân khẩu thường trú đang cư trú hiện tại, When BQT chọn thống kê theo nhóm tuổi 0 đến 5, 6 đến 17, 18 đến 59, từ 60 trở lên và giới tính, Then bảng tổng hợp khớp chính xác với số nhân khẩu thường trú hiện tại và không gộp khách tạm trú.

#### `F-04.5` — Trang chủ điều hành (`EP-04`: Tra cứu & thống kê)
- **Mô tả Feature:** Trang chủ BQT và Kế toán theo phân quyền: tổng thu, tỷ lệ hoàn thành thu phí, tổng nợ và cảnh báo tạm trú, tạm vắng đối với BQT *(Ưu tiên Feature: `S`, Tổng US thuộc Feature: `1`)*

##### `US-43` [User Story | `3 SP` | MoSCoW: `S` | Nguồn: `RAW-006, RAW-030` | `3 AC`]
- **User Story:** As a BQT và Kế toán, I want xem Trang chủ điều hành hiển thị các chỉ số thu phí, công nợ và thông tin tổng quan cư trú theo đúng phạm vi thẩm quyền của vai trò, so that nắm nhanh tình hình vận hành tòa nhà mà không phải mở từng báo cáo.
- **Ghi chú & Quyết định áp dụng:** Đã chốt phiên bản v1.0: Nguồn WL-035, Vision A4 và B6.
- **Acceptance Criteria:**
  - **`AC-43.1`:** Given người dùng đăng nhập với vai trò BQT hoặc Kế toán, When BQT hoặc Kế toán mở Trang chủ điều hành và chọn kỳ thu cần theo dõi, Then trong tối đa 2 giây trang hiển thị tổng thu, tỷ lệ hoàn thành thu phí, biểu đồ thu theo tháng và tổng nợ khớp với số liệu thống kê công nợ.
  - **`AC-43.2`:** Given người dùng đăng nhập với vai trò BQT, When BQT mở Trang chủ điều hành, Then trang hiển thị thêm tổng số hộ, tổng số nhân khẩu, số đề nghị chỉnh sửa chờ duyệt và danh sách cảnh báo tạm trú và tạm vắng sắp hết hạn hoặc quá hạn.
  - **`AC-43.3`:** Given người dùng đăng nhập với vai trò Kế toán, When Kế toán mở Trang chủ điều hành, Then trang chỉ hiển thị các chỉ số tài chính và hoàn toàn không hiển thị thông tin hay cảnh báo cư trú cá nhân.

#### `F-09.2` — Cổng cư dân xem công nợ (`EP-09`: Cổng thông tin & Dịch vụ cư dân)
- **Mô tả Feature:** Cư dân tra cứu công nợ, chi tiết thông báo phí, lịch sử đóng phí, tải biên lai và theo dõi tiện ích của hộ *(Ưu tiên Feature: `S`, Tổng US thuộc Feature: `1`)*

##### `US-35` [User Story | `3 SP` | MoSCoW: `S` | Nguồn: `RAW-025, RAW-027, RAW-040, RAW-055, RAW-056` | `5 AC`]
- **User Story:** As a Cư dân, I want xem công nợ, chi tiết giấy báo nộp phí, lịch sử thanh toán, tải biên lai và tra cứu chỉ số thu hộ tiện ích của hộ mình, so that chủ động nộp đúng hạn và đối chiếu rõ từng khoản.
- **Ghi chú & Quyết định áp dụng:** Đã chốt phiên bản v1.0: Bao gồm tra cứu giấy báo phí, công nợ, tải biên lai của hộ và theo dõi chỉ số thu hộ tiện ích; truy vết RAW-025, RAW-027, RAW-040, RAW-055, RAW-056 và WL-030 đến WL-032.
- **Acceptance Criteria:**
  - **`AC-35.1`:** Given cư dân đã đăng nhập và có thông báo phí, When Cư dân mở mục Chi tiết thông báo phí, Then màn hình hiển thị rõ căn cứ tính, đơn giá, số tiền từng khoản, phần miễn giảm, nợ cũ, số dư có và tổng tiền phải nộp.
  - **`AC-35.2`:** Given giao dịch nộp đủ toàn bộ công nợ của hộ vừa được ghi nhận thành công, When Cư dân mở màn hình công nợ trên cổng thông tin cư dân, Then trạng thái công nợ cập nhật ngay thành Đã nộp đủ trong tối đa 2 giây.
  - **`AC-35.3`:** Given giao dịch nộp một phần công nợ của hộ vừa được ghi nhận thành công, When Cư dân mở màn hình công nợ trên cổng thông tin cư dân, Then trạng thái công nợ cập nhật ngay thành Nộp một phần kèm số tiền còn thiếu trong tối đa 2 giây.
  - **`AC-35.4`:** Given hộ của cư dân có giao dịch nộp tiền hợp lệ đã được ghi nhận, When Cư dân chọn Tải biên lai trên cổng thông tin cư dân, Then hệ thống xuất đúng biên lai PDF của chính hộ mình.
  - **`AC-35.5`:** Given hộ đã có chỉ số tiêu thụ hoặc giao dịch thu hộ tiện ích, When Cư dân mở mục theo dõi tiện ích trên cổng thông tin cư dân, Then hệ thống hiển thị đầy đủ chỉ số tiêu thụ và lịch sử nộp tiền thu hộ của chính hộ mình.

## 3. Yêu cầu phi chức năng (`NFR-001..NFR-011`)

| ID | Loại NFR | Mô tả yêu cầu phi chức năng (đo được) | Nguồn (RAW) | Ghi chú |
| :--- | :--- | :--- | :--- | :--- |
| `NFR-001` | Bảo mật | Mật khẩu người dùng phải được băm một chiều kèm giá trị muối bảo mật, tuyệt đối không lưu hoặc ghi nhật ký ở dạng văn bản rõ; dữ liệu cá nhân chỉ truyền qua kênh truyền mã hóa an toàn. | `RAW-044` | Kiểm tra dữ liệu lưu trữ và kiểm thử an toàn thông tin cơ bản |
| `NFR-002` | Phân quyền | Phân quyền chặt chẽ theo 5 vai trò độc lập gồm Admin, BQT, Kế toán, Thủ quỹ và Cư dân; mọi nỗ lực truy cập trái thẩm quyền đều bị từ chối rõ ràng và được ghi vào nhật ký bảo mật. | `RAW-045` | Xem sheet Ma trận phân quyền, đã chốt cho phiên bản v1.0 |
| `NFR-003` | Sao lưu & phục hồi | Tự động sao lưu dữ liệu hệ thống hằng ngày lúc 02 giờ sáng, hỗ trợ Admin sao lưu chủ động và phục hồi; bản sao lưu lưu giữ tối thiểu 30 ngày tại vị trí độc lập; thời gian phục hồi tối đa 2 giờ. | `RAW-048` | Kiểm tra kịch bản khôi phục định kỳ |
| `NFR-004` | Nhật ký hệ thống | Mọi thao tác thêm, sửa, ngừng quản lý, phê duyệt, thu hồi hoặc hủy đối với hộ, nhân khẩu, phương tiện, khoản thu, miễn giảm, giao dịch, đề nghị chỉnh sửa và phân quyền tài khoản đều phải ghi nhật ký gồm thời gian, người dùng, hành động, dữ liệu trước và sau, cùng lý do nếu có; nhật ký không thể sửa hoặc xóa. | `RAW-047` | Bắt buộc cho tính minh bạch thu nộp |
| `NFR-005` | Hiệu năng | Thời gian phản hồi với quy mô thiết kế tối đa 1.000 hộ và 5.000 nhân khẩu: tìm kiếm hộ và nhân khẩu trong tối đa 1 giây; tải Trang chủ điều hành và cập nhật trạng thái công nợ sau thu tiền trong tối đa 2 giây; xuất báo cáo trong tối đa 3 giây; tạo kỳ thu cho 1.000 hộ trong tối đa 10 giây. | `RAW-046` | Thử tải trước khi nghiệm thu theo quy mô đã chốt tại D-01 |
| `NFR-006` | Tương thích | Chạy ổn định trên trình duyệt Chrome và Edge phiên bản mới nhất trên máy văn phòng, hỗ trợ ở mức cố gắng với Firefox và Safari, và hiển thị tương thích cơ bản trên máy tính bảng. | `RAW-052` | Kiểm thử trên Chrome, Edge và máy tính bảng trước khi nghiệm thu |
| `NFR-007` | Khả dụng | Giao diện tiếng Việt rõ ràng, cỡ chữ và độ tương phản phù hợp người lớn tuổi; biểu mẫu nhập liệu có kiểm tra hợp lệ rõ ràng kèm thông báo lỗi cụ thể. | `RAW-050` | Khảo sát người dùng nội bộ trước và sau khi bàn giao |
| `NFR-008` | Độ tin cậy & Toàn vẹn | Dữ liệu giao dịch tài chính phải bảo đảm tính toàn vẹn tuyệt đối, hoàn tất trọn vẹn hoặc hủy bỏ toàn bộ khi gặp sự cố mất kết nối để không lưu dữ liệu dở dang, không làm trùng hoặc nhảy số biên lai; tỷ lệ sẵn sàng hệ thống đạt tối thiểu 99%. | `RAW-051` | Kiểm thử toàn vẹn giao dịch khi gián đoạn kết nối |
| `NFR-009` | Khả năng mở rộng | Hệ thống được cấu trúc tách biệt rõ từng phân hệ nghiệp vụ, bảo đảm dễ bảo trì và có thể bổ sung phân hệ dịch vụ hoặc loại phí mới trong tương lai mà không làm gián đoạn hoặc phải sửa đổi các nghiệp vụ cốt lõi hiện có. | `RAW-053` | Đánh giá tính tách biệt nghiệp vụ và khả năng mở rộng trước khi nghiệm thu |
| `NFR-010` | Hiệu năng & Tải | Hệ thống đáp ứng tải tối thiểu 20 người dùng đồng thời vào giờ cao điểm đầu tháng với thời gian tải trang không quá 3 giây. | `RAW-054` | Kiểm thử tải bằng công cụ mô phỏng đồng thời |
| `NFR-011` | Tuân thủ | Báo cáo và dữ liệu cư trú tuân thủ quy định pháp luật về cư trú và bảo vệ dữ liệu cá nhân: báo cáo xuất theo mẫu hiện hành của công an khu vực và phường; dữ liệu cá nhân nhạy cảm như số định danh CCCD, ngày sinh và cảnh báo cư trú cá nhân chỉ hiển thị cho vai trò được phân quyền trực tiếp quản lý hoặc tra cứu phục vụ nghiệp vụ quy định, và mọi truy cập trái thẩm quyền đều bị từ chối kèm ghi nhận vào nhật ký bảo mật. | `RAW-049` | Đối chiếu mẫu báo cáo của phường và quy định hiện hành theo INT-04 và DOC-03 |

## 4. Quyết định đã chốt (`D-01..D-17`) & Thuật ngữ chuẩn (`T-01..T-10`)

### 4.1. Bảng quyết định thiết kế đã chốt cho v1.0

| ID | Chủ đề | Quyết định / giả định đang áp dụng | Tham chiếu | Trạng thái |
| :--- | :--- | :--- | :--- | :--- |
| `D-01` | Quy mô tòa nhà | Thiết kế cho quy mô tối đa 1.000 hộ và 5.000 nhân khẩu. Ngưỡng chung: tìm kiếm trong tối đa 1 giây; tải Trang chủ điều hành và cập nhật trạng thái trong tối đa 2 giây; xuất báo cáo trong tối đa 3 giây; tạo kỳ thu cho 1.000 hộ trong tối đa 10 giây. | NFR-005, AC-17.3, AC-18.1, AC-23.2, AC-35.2, AC-35.3, AC-43.1, Vision B3 | Đã chốt v1.0 |
| `D-02` | Phạm vi 'chi' | v1.0 chỉ quản lý THU. Không quản lý chi; báo cáo 'thu chi' chỉ gồm phần thu và quỹ tự nguyện. | RAW-031, WL-027, WL-033 | Đã chốt v1.0 |
| `D-03` | Đối chiếu sao kê ngân hàng | Nằm ngoài phạm vi phiên bản v1.0. Kế toán nhập tay giao dịch chuyển khoản với hình thức thanh toán là chuyển khoản kèm ghi chú nội dung chuyển khoản. | As-Is B5, US-19, AC-19.7, AC-39.1, AC-41.1 | Đã chốt v1.0 |
| `D-04` | Giấy báo nộp phí | Có in giấy báo nộp phí ghi rõ căn cứ tính, đơn giá và số tiền từng khoản cho từng hộ, đồng thời cho phép cư dân xem trực tuyến trên cổng thông tin cư dân. | WL-030, As-Is B2, US-35, US-47, AC-35.1, AC-47.1 | Đã chốt v1.0 |
| `D-05` | Quỹ tự nguyện | Tách thành Epic EP-10 gồm tạo và đóng đợt vận động, ghi nhận đóng góp, in phiếu xác nhận và lập báo cáo quyết toán. Khoản tự nguyện không đưa vào kỳ thu bắt buộc. | WL-015, WL-026, WL-027, WL-034, Vision D, As-Is C, US-40..42 | Đã chốt v1.0 |
| `D-06` | Căn hộ và hộ | Căn hộ là thực thể gốc gắn với mã căn hộ, diện tích và lịch sử thu phí; hộ gồm chủ hộ và các nhân khẩu đang cư trú tại căn hộ. Khi bán căn hộ hay chuyển nhượng sang chủ mới, lịch sử tài chính của căn hộ được giữ nguyên và căn hộ tiếp tục được tính phí, nhưng hộ cũ phải tất toán hết công nợ và số dư có trước khi chuyển nhượng. Việc đổi chủ hộ trong nội bộ cùng một hộ vẫn giữ nguyên công nợ và số dư có của hộ. Ngừng quản lý chỉ áp dụng khi căn hộ không còn thuộc diện thu phí. | RAW-013, US-02, US-03, AC-02.2, AC-02.3, AC-02.4, AC-03.1, AC-03.2, AC-03.3 | Đã chốt v1.0 |
| `D-07` | Phí vệ sinh | Phí vệ sinh nằm trong phí dịch vụ, không tạo khoản riêng; vẫn cấu hình được khoản riêng nếu có chủ trương của BQT và do Kế toán thực hiện cấu hình. | RAW-014, RAW-015, US-12 | Đã chốt v1.0 |
| `D-08` | Quy tắc CCCD | Số định danh hoặc CCCD là thông tin bắt buộc, trừ người chưa được cấp như trẻ nhỏ thì cho phép để trống kèm lý do hợp lệ. Chức năng nhập từ Excel áp dụng cùng quy tắc. | US-05, AC-04.1, AC-04.2, AC-05.3, AC-07.3, AC-08.1 | Đã chốt v1.0 |
| `D-09` | Trạng thái thanh toán | Dùng thống nhất các trạng thái là Chưa nộp, Nộp một phần, Đã nộp đủ và Quá hạn. Không dùng cách gọi Đã thanh toán. | AC-15.2, AC-19.1, AC-19.2, AC-19.5, AC-19.7, AC-21.2, AC-35.2, AC-35.3, WL-032 | Đã chốt v1.0 |
| `D-10` | Thu vượt phải nộp và Số dư có | Cho phép ghi nhận khi hộ thanh toán vượt quá số tiền phải nộp; phần chênh lệch dư được hạch toán thành Số dư có của hộ và tự động bù trừ vào kỳ thu tiếp theo. | WL-022, AC-17.1, AC-17.4, AC-19.5, AC-22.1 | Đã chốt v1.0 |
| `D-11` | Vai trò Admin | Tách bạch hoàn toàn năm vai trò hệ thống gồm Admin, BQT, Kế toán, Thủ quỹ và Cư dân nhằm bảo đảm nguyên tắc phân tách nhiệm vụ. Admin chỉ thực hiện quản trị tài khoản, phân quyền theo vai trò, theo dõi nhật ký thao tác và sao lưu, phục hồi dữ liệu hệ thống; BQT đảm nhiệm nghiệp vụ dân cư, duyệt đề nghị của cư dân, phê duyệt miễn giảm và giám sát báo cáo, trang chủ điều hành mà không trực tiếp thao tác kế toán hay thu tiền. | RAW-036, US-30..32, US-45, AC-30.4, AC-30.5, Ma trận phân quyền | Đã chốt v1.0 |
| `D-12` | Tài khoản cư dân | Mỗi hộ có một tài khoản Cư dân đại diện gắn với hộ, được tự động sinh khi tạo hộ mới; nhân viên nội bộ mỗi người có một tài khoản riêng do Admin cấp trong bốn vai trò Admin, BQT, Kế toán hoặc Thủ quỹ, tách biệt hoàn toàn với tài khoản hộ Cư dân. Khi đổi chủ hộ trong nội bộ hộ, tài khoản Cư dân đại diện được giữ nguyên và cập nhật thông tin liên hệ theo chủ hộ mới; khi chuyển nhượng căn hộ hoặc ngừng quản lý hộ, tài khoản Cư dân cũ được đóng lại. | RAW-035, RAW-037, Vision C1, AC-01.1, AC-02.2, AC-02.3, AC-03.1, AC-30.1, AC-30.4, AC-30.5 | Đã chốt v1.0 |
| `D-13` | Giá trị mặc định chưa có trong RAW | Cảnh báo tạm trú, tạm vắng 15 ngày; khóa tài khoản 15 phút sau 5 lần đăng nhập sai; mật khẩu tối thiểu 8 ký tự gồm chữ và số; tải Trang chủ điều hành và cập nhật trạng thái công nợ tối đa 2 giây; sao lưu lúc 02 giờ sáng, lưu giữ 30 ngày, phục hồi tối đa 2 giờ; đáp ứng 20 người dùng đồng thời, tải trang tối đa 3 giây; sẵn sàng tối thiểu 99%. | AC-09.1, AC-09.2, AC-28.3, AC-29.1, AC-35.2, AC-35.3, AC-43.1, AC-45.1, AC-45.2, NFR-003, NFR-005, NFR-008, NFR-010 | Đã chốt v1.0 |
| `D-14` | Tính phí theo đầu người | Đã chốt giữ tùy chọn tính phí theo đầu người trong danh mục cấu hình bên cạnh các cách tính theo diện tích mét vuông, cố định theo hộ, theo phương tiện và theo chỉ số tiêu thụ. Trong đó cách tính theo phương tiện áp dụng cho phí gửi xe bắt buộc gộp vào kỳ thu định kỳ theo US-37, còn cách tính theo chỉ số tiêu thụ áp dụng cho thu hộ điện, nước theo biểu giá nhà cung cấp tại US-38 và được quản lý, thu hộ tách biệt hoàn toàn ngoài kỳ thu phí quản lý định kỳ theo AC-39.1. | US-14, F-02.2, AC-14.1, AC-14.5, AC-14.6 | Đã chốt v1.0 |
| `D-15` | Biểu giá điện nước | Đã chốt áp dụng trong phiên bản v1.0: Kế toán cấu hình đơn giá đồng giá hoặc biểu giá bậc thang theo từng nhà cung cấp điện, nước và nhập chỉ số đầu kỳ, cuối kỳ hằng tháng để tính tiền thu hộ; riêng dịch vụ internet áp dụng mức cước gói cố định theo nhà cung cấp. | US-38, US-39, AC-38.1, AC-38.3, AC-38.4, RAW-040 | Đã chốt v1.0 |
| `D-16` | Mục tiêu định lượng ở Vision | Bỏ các con số 90%, 100% và 2 ngày vì chưa có căn cứ; mục tiêu sẽ đo thực tế sau vận hành. Báo cáo cư trú hiện tại mất cả buổi theo hiện trạng As-Is A4. | Vision A2, A5 | Đã chốt v1.0 |
| `D-17` | Truy vết WL – RAW | RAW là nguồn gốc yêu cầu; các mục WL-015, WL-026, WL-027, WL-030, WL-032, WL-033 và WL-034 đã được đối chiếu và truy vết đầy đủ sang RAW-016, RAW-031 và RAW-055 đến RAW-058; các mức chi tiết như đơn giá 7.000 đ/m² ở WL-014 và bù trừ Số dư có ở WL-022 được làm rõ từ phỏng vấn bổ sung Kế toán theo hiện trạng As-Is B1. | sheet client wish list, WL-014, WL-022, WL-027, RAW-055..058 | Đã chốt v1.0 |

### 4.2. Bảng thuật ngữ chuẩn từ sheet `Epic` trở đi

> **Ghi chú:** Các sheet điều tra hiện trạng (`Raw-data`, `client wish list`, `As is scenario`) giữ nguyên cách gọi thô của người được phỏng vấn. Từ `Epic`, `Feature`, `User story`, `Acceptance Criteria` và toàn bộ tài liệu Spec/Design trở đi dùng đúng thuật ngữ chuẩn dưới đây.

| ID | Thuật ngữ chuẩn | Định nghĩa | Cách gọi cũ không dùng |
| :--- | :--- | :--- | :--- |
| `T-01` | **Mã căn hộ** | Mã duy nhất của một căn hộ trong tòa nhà, dùng để tìm kiếm và thu phí. | mã hộ, mã phòng, số phòng |
| `T-02` | **Căn hộ** | Đơn vị tài sản gắn với diện tích và lịch sử thu phí; không đổi khi đổi chủ. | phòng |
| `T-03` | **Hộ** | Nhóm cư trú gồm chủ hộ và các nhân khẩu đang ở một căn hộ. | hộ gia đình |
| `T-04` | **Chủ hộ** | Nhân khẩu đại diện hộ, là người liên hệ và chịu trách nhiệm nộp phí. | — |
| `T-05` | **Nhân khẩu** | Từng cá nhân thường trú trong hộ gồm các trạng thái đang ở, tạm vắng, chuyển đi hoặc qua đời; khách và người thuê tạm trú được theo dõi tách biệt bằng hồ sơ tạm trú gắn với hộ. | thành viên |
| `T-06` | **Kỳ thu** | Một lần tính phí cho tất cả hộ theo chu kỳ tháng, quý hoặc năm với hạn nộp xác định. | đợt thu định kỳ |
| `T-07` | **Khoản thu bắt buộc / tự nguyện** | Bắt buộc: tính theo kỳ thu. Tự nguyện: đóng tùy tâm qua đợt vận động. | — |
| `T-08` | **Đợt vận động** | Chương trình thu quỹ tự nguyện có tên quỹ và thời hạn. | — |
| `T-09` | **Số dư có** | Khoản tiền còn dư của hộ khi thanh toán vượt quá số phải nộp, được tự động bù trừ vào kỳ thu sau. | tiền nộp thừa, nộp thừa |
| `T-10` | **BQT / Admin** | Hai vai trò độc lập theo D-11: BQT quản lý nghiệp vụ cư dân và giám sát điều hành; Admin quản trị tài khoản, phân quyền, nhật ký thao tác và sao lưu, phục hồi dữ liệu hệ thống. | — |

## 5. Ma trận phân quyền chuẩn v1.0 (5 vai trò độc lập)

| Chức năng | Admin | BQT | Kế toán | Thủ quỹ | Cư dân | Tham chiếu US |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Đăng nhập, đăng xuất và đổi mật khẩu cá nhân | Có | Có | Có | Có | Có | `US-28, US-29` |
| Hồ sơ căn hộ, hộ và nhân khẩu: thêm, sửa, ngừng quản lý, chuyển nhượng và nhập từ Excel | Không có quyền | Có | Chỉ xem thông tin phục vụ tính phí | Không có quyền | Xem của hộ mình | `US-01..06, US-33` |
| Biến động nhân khẩu, tạm trú, tạm vắng, cảnh báo, lịch sử và báo cáo Công an | Không có quyền | Có | Không có quyền | Không có quyền | Xem biến động và tạm trú, tạm vắng của hộ mình | `US-07..11, US-33` |
| Danh mục khoản thu, đơn giá và chu kỳ thu | Không có quyền | Chỉ xem | Có | Không có quyền | Không có quyền | `US-12..15` |
| Chính sách miễn giảm phí: lập đề xuất, phê duyệt và thu hồi | Không có quyền | Phê duyệt, thu hồi và xem | Lập đề xuất và xem | Không có quyền | Không có quyền | `US-16` |
| Tạo và đóng kỳ thu, tính phí tự động, in giấy báo nộp phí | Không có quyền | Chỉ xem | Có | Không có quyền | Xem giấy báo của hộ mình | `US-17, US-35, US-37, US-47` |
| Quản lý phương tiện theo hộ | Không có quyền | Có | Chỉ xem | Không có quyền | Xem của hộ mình | `US-36, US-33` |
| Cấu hình biểu giá, nhập chỉ số tiện ích và đối soát nhà cung cấp | Không có quyền | Chỉ xem báo cáo | Có | Không có quyền | Xem chỉ số của hộ mình | `US-38, US-39, US-35` |
| Tra cứu nhanh hộ theo mã căn hộ hoặc tên chủ hộ tại màn hình ghi nhận nộp tiền | Không có quyền | Không có quyền | Có khi nhập giao dịch chuyển khoản | Có | Không có quyền | `US-18` |
| Tìm kiếm tổng hợp đa tiêu chí theo hộ, nhân khẩu và khoản thu | Không có quyền | Tìm hộ, nhân khẩu theo tên, CCCD, mã căn hộ và tìm khoản thu | Tìm hộ theo mã căn hộ hoặc tên chủ hộ và tìm khoản thu; không tra cứu CCCD theo NFR-011 | Không có quyền | Không có quyền | `US-23` |
| Ghi nhận nộp tiền gồm thu hộ, in và tải biên lai điện tử | Không có quyền | Không có quyền | Ghi nhận chuyển khoản, xem và in biên lai | Ghi nhận tiền mặt, chuyển khoản tại quầy và in biên lai | Xem và tải biên lai của hộ mình | `US-19, US-20, US-35, US-39` |
| Hủy giao dịch thu tiền sai | Không có quyền | Không có quyền | Có | Không có quyền | Không có quyền | `US-22` |
| Đợt vận động quỹ tự nguyện: tạo đợt, đóng đợt và báo cáo quyết toán | Không có quyền | Chỉ xem tổng hợp | Có | Chỉ xem đợt mở | Xem thông tin đợt mở và tổng hợp công khai kết quả đợt | `US-40, US-42` |
| Đợt vận động quỹ tự nguyện: ghi nhận đóng góp, in phiếu và hủy phiếu sai | Không có quyền | Không có quyền | Ghi nhận chuyển khoản, xem, in và hủy phiếu sai | Thu tại quầy và in phiếu xác nhận, không được hủy | Xem và tải phiếu đóng góp của hộ mình | `US-41` |
| Danh sách công nợ, báo cáo tổng thu và xuất tệp Excel hoặc PDF | Không có quyền | Có | Có | Không có quyền | Xem công nợ của hộ mình | `US-21, US-24..26, US-35` |
| Thống kê cơ cấu nhân khẩu theo độ tuổi và giới tính | Không có quyền | Có | Không có quyền | Không có quyền | Không có quyền | `US-27` |
| Trang chủ điều hành tổng quan | Không có quyền | Xem toàn bộ chỉ số và cảnh báo cư trú | Xem chỉ số tài chính | Không có quyền | Không có quyền | `US-43, US-09` |
| Duyệt đề nghị chỉnh sửa hoặc bổ sung thông tin của cư dân | Không có quyền | Duyệt hoặc từ chối đề nghị | Không có quyền | Không có quyền | Gửi và xem đề nghị của hộ mình | `US-34` |
| Quản lý tài khoản, phân quyền theo vai trò, nhật ký thao tác, sao lưu và phục hồi | Có | Không có quyền | Không có quyền | Không có quyền | Không có quyền | `US-30..32, US-45` |

## 6. Danh mục Epic gốc (`EP-01..EP-10`)

| Epic ID | Tên Epic | Mô tả theo góc nhìn khách hàng | Ưu tiên | Release | Số Feature | Số Story |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: |
| `EP-01` | Quản lý hộ & nhân khẩu | As a BQT, I can nắm rõ số lượng và tình trạng cư dân, dễ dàng cung cấp thông tin cho cơ quan chức năng và quản lý tạm trú/tạm vắng, so that quản lý chính xác, đúng quy định và tiết kiệm thời gian. | M | `v1.0` | 4 | 11 |
| `EP-02` | Quản lý danh mục khoản thu phí | As a Kế toán, I can định nghĩa các khoản thu, cách tính và đơn giá, so that thu đúng, đủ và thay đổi đơn giá không phải sửa tay từng hộ. | M | `v1.0` | 3 | 5 |
| `EP-03` | Ghi nhận & theo dõi việc thu phí | As a Kế toán và Thủ quỹ, I can tính phí theo kỳ, phát hành giấy báo, ghi nhận nộp tiền, xuất biên lai, hủy giao dịch sai và theo dõi công nợ từng hộ, so that công tác thu phí diễn ra nhanh chóng, chính xác và không thất thoát. | M | `v1.0` | 5 | 7 |
| `EP-04` | Tra cứu & thống kê | As a BQT và Kế toán, I can tìm kiếm nhanh thông tin, xem và xuất báo cáo thu phí, thống kê nhân khẩu và theo dõi Trang chủ điều hành, so that nắm bắt kịp thời tình hình tòa nhà và công khai minh bạch với cư dân. | M | `v1.0` | 5 | 6 |
| `EP-05` | Xác thực & phân quyền tài khoản | As an Admin và Người dùng, I can đăng nhập an toàn, đổi mật khẩu cá nhân, quản lý tài khoản theo phân quyền vai trò và tra cứu nhật ký thao tác, so that dữ liệu cư dân và tài chính chỉ được truy cập bởi người có thẩm quyền. | M | `v1.0` | 4 | 5 |
| `EP-06` | Quản lý phí gửi xe | As a BQT và Kế toán, I can quản lý danh sách phương tiện gồm xe máy, ô tô và xe đạp của từng hộ và tự động tính phí gửi xe hằng tháng, so that kiểm soát bãi xe chặt chẽ, tránh thất thu và minh bạch chi phí. | S | `v1.0` | 2 | 2 |
| `EP-07` | Quản lý thu hộ & dịch vụ tiện ích | As a Kế toán và Thủ quỹ, I can cấu hình biểu giá, nhập chỉ số tiêu thụ, ghi nhận tiền thu hộ điện, nước, internet tách biệt với phí quản lý và đối soát với nhà cung cấp, so that cư dân nộp tiền thuận tiện tại một đầu mối và số liệu luôn minh bạch. | S | `v1.0` | 2 | 2 |
| `EP-08` | Bảo mật, sao lưu, hiệu năng & toàn vẹn vận hành | As a Đội phát triển và Admin, I can bảo đảm an toàn dữ liệu và kiểm soát truy cập, sao lưu và phục hồi dữ liệu định kỳ, duy trì hiệu năng ổn định và bảo toàn tính toàn vẹn giao dịch vào giờ cao điểm, so that hệ thống vận hành an toàn, tin cậy và không thất thoát dữ liệu. | M | `v1.0` | 2 | 3 |
| `EP-09` | Cổng thông tin & Dịch vụ cư dân | As a Cư dân, I can tra cứu hồ sơ hộ, theo dõi công nợ, lịch sử thanh toán và gửi đề nghị chỉnh sửa trực tuyến, so that nắm bắt thông tin minh bạch, chủ động thực hiện nghĩa vụ tài chính và giảm thiểu việc phải đến văn phòng BQT. | S | `v1.0` | 2 | 3 |
| `EP-10` | Quản lý quỹ vận động tự nguyện | As a Kế toán và Thủ quỹ, I can tạo và đóng đợt vận động, ghi nhận đóng góp tùy tâm của từng hộ, in phiếu xác nhận và lập báo cáo quyết toán theo mẫu phường, so that thu quỹ minh bạch, giữ riêng tư mức đóng của từng hộ và không phải cộng tay. | S | `v1.0` | 2 | 3 |

## Danh sách chỉnh sửa

### v1.0
#### Nội dung cũ
- Dữ liệu gốc lưu ở định dạng bảng tính nhiều sheet trong [Nhóm_18_Epic_User_story.xlsx](Nhóm_18_Epic_User_story.xlsx).
#### Nội dung mới
- Chuyển thể nguyên văn toàn bộ `10` Epics, `31` Features, `47` User Stories (`150` SP theo [Plan.pdf](Plan.pdf) / [PRODUCT_BACKLOG.md](PRODUCT_BACKLOG.md)), `150` Acceptance Criteria, `11` NFR, `17` Quyết định, `10` Thuật ngữ chuẩn và `19` dòng Ma trận phân quyền sang dạng cây Markdown phân nhánh `Sprint → Feature → US → AC` để đọc, tìm kiếm và đối chiếu trực tiếp.
