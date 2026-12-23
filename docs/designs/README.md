# Tổng hợp Tài liệu Thiết kế & Biểu đồ UML — BlueMoon Management System (v1.0)

Thư mục này tổng hợp toàn bộ biểu đồ UML tổng quan và 36 tài liệu thiết kế chi tiết (Backend & Frontend) qua 4 Sprint của **Nhóm 18 — IT3180**.

---

## 1. Biểu đồ UML Tổng quan Hệ thống

| Loại biểu đồ | Tệp ảnh (PNG) | Vector (SVG) | Mã nguồn (PUML) | Tài liệu liên quan (SSOT) |
| :--- | :---: | :---: | :---: | :--- |
| **Use Case Diagram** *(Tổng quan 5 vai trò & 18 Use Case)* | [USE_CASE_DIAGRAM.png](diagrams/USE_CASE_DIAGRAM.png) | [SVG](diagrams/USE_CASE_DIAGRAM.svg) | [PUML](diagrams/USE_CASE_DIAGRAM.puml) | [PRODUCT_BACKLOG.md](../PRODUCT_BACKLOG.md) · [Đặc tả 18 cụm](../specs/) |
| **Deployment Diagram** *(Triển khai 5 nút thiết bị)* | [DEPLOYMENT_DIAGRAM.png](diagrams/DEPLOYMENT_DIAGRAM.png) | [SVG](diagrams/DEPLOYMENT_DIAGRAM.svg) | [PUML](diagrams/DEPLOYMENT_DIAGRAM.puml) | [compose.yaml](../../compose.yaml) · [backend_spec/README.md](../backend_spec/README.md) |
| **Component / Kiến trúc phân tầng** | — | — | Mermaid | [ARCHITECTURE.md](../ARCHITECTURE.md) · [openapi.yaml](../openapi.yaml) |
| **ERD Tổng thể Cơ sở dữ liệu (33 bảng)** | — | — | Mermaid | [DATABASE_DESIGN.md](../DATABASE_DESIGN.md) · [01_schema.sql](../../database/01_schema.sql) |
| **Sơ đồ cây công việc (WBS)** | — | [WBS_TREE_DIAGRAM.svg](../WBS_TREE_DIAGRAM.svg) | [PUML](../WBS_TREE_DIAGRAM.puml) | [WBS_DICTIONARY.xlsx](../WBS_DICTIONARY.xlsx) |

> **Lưu ý khi đọc biểu đồ:**
> - **Phóng to trên GitHub:** Nhấn trực tiếp vào ảnh PNG hoặc mở tệp vector **SVG** ở bảng trên để xem rõ nét mọi nhãn giao thức và cổng mạng.
> - **Quy ước phạm vi:** Biểu đồ **Use Case** thể hiện các vai trò chủ trì nghiệp vụ / ghi dữ liệu / phân tách trách nhiệm SoD (lược bớt các liên kết chỉ-đọc phụ trợ để đảm bảo rõ ràng); biểu đồ **Deployment** thể hiện cấu trúc triển khai logic 5 nút mục tiêu (trong môi trường phát triển nội bộ qua [compose.yaml](../../compose.yaml), các dịch vụ chạy đồng trú trên `localhost` và PostgreSQL lắng nghe tại `127.0.0.1:5432`).

### Biểu đồ Use Case Tổng quan
![Biểu đồ Use Case Tổng quan](diagrams/USE_CASE_DIAGRAM.png)

### Biểu đồ Triển khai Tổng thể (Deployment Diagram)
![Biểu đồ Triển khai Tổng thể](diagrams/DEPLOYMENT_DIAGRAM.png)

---

## 2. Thiết kế Chi tiết Theo 4 Sprint (18 Phân hệ: Class, Sequence, ERD con, Activity & UI)

Mỗi tài liệu Backend dưới đây bao gồm **Class Diagram**, **Sequence Diagram** và **ERD phân hệ**; mỗi tài liệu Frontend bao gồm **Sơ đồ chuyển màn hình UI**; và mỗi tài liệu Đặc tả tương ứng bao gồm **Activity Diagram** & **Đặc tả Use Case**.

### Sprint 1 — Nền tảng, Bảo mật, Căn hộ/Hộ & Danh mục phí
| Phân hệ | Thiết kế Backend *(Class · Sequence · ERD)* | Thiết kế Frontend *(UI Flow)* | Đặc tả & Activity Diagram |
| :--- | :--- | :--- | :--- |
| Xác thực & Bảo mật | [AUTH_SECURITY.md](sprint_1/backend/AUTH_SECURITY.md) | [AUTH_SECURITY.md](sprint_1/frontend/AUTH_SECURITY.md) | [AUTH_SECURITY.md](../specs/sprint_1/AUTH_SECURITY.md) |
| Tài khoản & Phân quyền RBAC | [USER_RBAC.md](sprint_1/backend/USER_RBAC.md) | [USER_RBAC.md](sprint_1/frontend/USER_RBAC.md) | [USER_RBAC.md](../specs/sprint_1/USER_RBAC.md) |
| Căn hộ & Hộ gia đình | [APARTMENTS_HOUSEHOLDS.md](sprint_1/backend/APARTMENTS_HOUSEHOLDS.md) | [APARTMENTS_HOUSEHOLDS.md](sprint_1/frontend/APARTMENTS_HOUSEHOLDS.md) | [APARTMENTS_HOUSEHOLDS.md](../specs/sprint_1/APARTMENTS_HOUSEHOLDS.md) |
| Danh mục Khoản thu | [FEE_CATALOG.md](sprint_1/backend/FEE_CATALOG.md) | [FEE_CATALOG.md](sprint_1/frontend/FEE_CATALOG.md) | [FEE_CATALOG.md](../specs/sprint_1/FEE_CATALOG.md) |

### Sprint 2 — Nhật ký, Nhân khẩu, Phương tiện, Tiện ích & Kỳ thu
| Phân hệ | Thiết kế Backend *(Class · Sequence · ERD)* | Thiết kế Frontend *(UI Flow)* | Đặc tả & Activity Diagram |
| :--- | :--- | :--- | :--- |
| Nhật ký thao tác (Audit Log) | [AUDIT_LOG.md](sprint_2/backend/AUDIT_LOG.md) | [AUDIT_LOG.md](sprint_2/frontend/AUDIT_LOG.md) | [AUDIT_LOG.md](../specs/sprint_2/AUDIT_LOG.md) |
| Nhân khẩu & Tìm kiếm | [RESIDENTS_SEARCH.md](sprint_2/backend/RESIDENTS_SEARCH.md) | [RESIDENTS_SEARCH.md](sprint_2/frontend/RESIDENTS_SEARCH.md) | [RESIDENTS_SEARCH.md](../specs/sprint_2/RESIDENTS_SEARCH.md) |
| Biểu giá & Miễn giảm | [FEE_RATES_EXEMPTIONS.md](sprint_2/backend/FEE_RATES_EXEMPTIONS.md) | [FEE_RATES_EXEMPTIONS.md](sprint_2/frontend/FEE_RATES_EXEMPTIONS.md) | [FEE_RATES_EXEMPTIONS.md](../specs/sprint_2/FEE_RATES_EXEMPTIONS.md) |
| Phương tiện & Tiện ích | [VEHICLES_UTILITIES.md](sprint_2/backend/VEHICLES_UTILITIES.md) | [VEHICLES_UTILITIES.md](sprint_2/frontend/VEHICLES_UTILITIES.md) | [VEHICLES_UTILITIES.md](../specs/sprint_2/VEHICLES_UTILITIES.md) |
| Kỳ thu & Tính phí tự động | [BILLING_ENGINE.md](sprint_2/backend/BILLING_ENGINE.md) | [BILLING_ENGINE.md](sprint_2/frontend/BILLING_ENGINE.md) | [BILLING_ENGINE.md](../specs/sprint_2/BILLING_ENGINE.md) |

### Sprint 3 — Cư trú, Thu ngân, Biên lai, Thu hộ, Quỹ & Cổng Cư dân
| Phân hệ | Thiết kế Backend *(Class · Sequence · ERD)* | Thiết kế Frontend *(UI Flow)* | Đặc tả & Activity Diagram |
| :--- | :--- | :--- | :--- |
| Biến động cư trú & Tạm trú/Vắng | [RESIDENCY_STAYS.md](sprint_3/backend/RESIDENCY_STAYS.md) | [RESIDENCY_STAYS.md](sprint_3/frontend/RESIDENCY_STAYS.md) | [RESIDENCY_STAYS.md](../specs/sprint_3/RESIDENCY_STAYS.md) |
| Báo cáo Công an | [POLICE_REPORT.md](sprint_3/backend/POLICE_REPORT.md) | [POLICE_REPORT.md](sprint_3/frontend/POLICE_REPORT.md) | [POLICE_REPORT.md](../specs/sprint_3/POLICE_REPORT.md) |
| Thu ngân, Biên lai & Công nợ | [CASHIER_RECEIPTS_DEBTS.md](sprint_3/backend/CASHIER_RECEIPTS_DEBTS.md) | [CASHIER_RECEIPTS_DEBTS.md](sprint_3/frontend/CASHIER_RECEIPTS_DEBTS.md) | [CASHIER_RECEIPTS_DEBTS.md](../specs/sprint_3/CASHIER_RECEIPTS_DEBTS.md) |
| Nhà cung cấp & Đối soát | [SERVICE_PROVIDERS.md](sprint_3/backend/SERVICE_PROVIDERS.md) | [SERVICE_PROVIDERS.md](sprint_3/frontend/SERVICE_PROVIDERS.md) | [SERVICE_PROVIDERS.md](../specs/sprint_3/SERVICE_PROVIDERS.md) |
| Đợt vận động & Quỹ tự nguyện | [DONATIONS.md](sprint_3/backend/DONATIONS.md) | [DONATIONS.md](sprint_3/frontend/DONATIONS.md) | [DONATIONS.md](../specs/sprint_3/DONATIONS.md) |
| Cổng cư dân — Hồ sơ & Đề nghị | [RESIDENT_PORTAL_PROFILE.md](sprint_3/backend/RESIDENT_PORTAL_PROFILE.md) | [RESIDENT_PORTAL_PROFILE.md](sprint_3/frontend/RESIDENT_PORTAL_PROFILE.md) | [RESIDENT_PORTAL_PROFILE.md](../specs/sprint_3/RESIDENT_PORTAL_PROFILE.md) |

### Sprint 4 — Báo cáo, Quyết toán, Trang chủ điều hành & Cổng Tài chính
| Phân hệ | Thiết kế Backend *(Class · Sequence · ERD)* | Thiết kế Frontend *(UI Flow)* | Đặc tả & Activity Diagram |
| :--- | :--- | :--- | :--- |
| Báo cáo & Trang chủ điều hành | [REPORTS_DASHBOARD.md](sprint_4/backend/REPORTS_DASHBOARD.md) | [REPORTS_DASHBOARD.md](sprint_4/frontend/REPORTS_DASHBOARD.md) | [REPORTS_DASHBOARD.md](../specs/sprint_4/REPORTS_DASHBOARD.md) |
| Quyết toán Quỹ tự nguyện | [DONATION_SETTLEMENT.md](sprint_4/backend/DONATION_SETTLEMENT.md) | [DONATION_SETTLEMENT.md](sprint_4/frontend/DONATION_SETTLEMENT.md) | [DONATION_SETTLEMENT.md](../specs/sprint_4/DONATION_SETTLEMENT.md) |
| Cổng cư dân — Tài chính & Biên lai | [RESIDENT_PORTAL_FINANCE.md](sprint_4/backend/RESIDENT_PORTAL_FINANCE.md) | [RESIDENT_PORTAL_FINANCE.md](sprint_4/frontend/RESIDENT_PORTAL_FINANCE.md) | [RESIDENT_PORTAL_FINANCE.md](../specs/sprint_4/RESIDENT_PORTAL_FINANCE.md) |
