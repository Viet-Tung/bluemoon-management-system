# 🗄️ Cơ Sở Dữ Liệu (Database) - Chung Cư BlueMoon

Thư mục này quản lý toàn bộ tài nguyên Cơ sở dữ liệu của dự án Chung Cư BlueMoon: kịch bản tạo bảng (`01_schema.sql`), dữ liệu mẫu (`backend/sql`), và tài liệu hướng dẫn vận hành CSDL.

---

## 📖 1. Tài liệu đặc tả kỹ thuật chi tiết

Toàn bộ tài liệu giải thích chi tiết cấu trúc 33 bảng, quy tắc nghiệp vụ, ràng buộc toàn vẹn, hướng dẫn cho Frontend & Backend được lưu trữ tại:
👉 **[Tài liệu Đặc tả Cơ sở Dữ liệu BlueMoon (DATABASE_DESIGN.md)](../docs/DATABASE_DESIGN.md)**

---

## 🛠️ 2. Công nghệ & Yêu cầu môi trường

* **Hệ quản trị CSDL (DBMS):** **PostgreSQL 15+** (Khuyến nghị phiên bản 16).
* **Extensions bắt buộc:**
  * `btree_gist`: Hỗ trợ ràng buộc loại trừ thời gian (`EXCLUDE USING gist`) chống chồng chéo ngày cư trú và đơn giá.
  * `pg_trgm`: Tăng tốc độ tìm kiếm gần đúng theo họ tên cư dân $\le 1\text{s}$ (`NFR-005`, `US-23`).

---

## 📂 3. Cấu trúc thư mục `database/`

```text
database/
├── 01_schema.sql                    # Kịch bản DDL tạo toàn bộ 33 bảng, 5 view, triggers và seed metadata
├── migrations/002_align_ssot.sql    # Nâng cấp từ schema cũ
├── tests/                           # Kiểm tra PostgreSQL
└── README.md                        # Hướng dẫn này
```

---

## 🚀 4. Hướng dẫn chạy PostgreSQL bằng Docker

Từ thư mục gốc dự án:

```bash
cp .env.example .env
# Cập nhật POSTGRES_DB, POSTGRES_USER và POSTGRES_PASSWORD trong .env

# Kiểm tra cấu hình Compose
docker compose config

# Tạo và khởi động PostgreSQL
docker compose up -d postgres

# Kiểm tra trạng thái và health check
docker compose ps
docker compose logs postgres
```

Container bind PostgreSQL tới `127.0.0.1:5432`, dùng named volume `postgres-data`, và mount `01_schema.sql` vào `/docker-entrypoint-initdb.d/` của official PostgreSQL image.

Lần khởi tạo volume đầu tiên, PostgreSQL sẽ tự:

1. Tạo database theo `POSTGRES_DB`.
2. Tạo user theo `POSTGRES_USER`.
3. Chạy `database/01_schema.sql` để tạo bảng, index, trigger, function, view và seed metadata.

Không cần chạy `psql -f database/01_schema.sql` thủ công sau lần khởi tạo đầu tiên. Khi container restart với cùng named volume, entrypoint không chạy lại file init.

Kiểm tra kết nối:

```bash
docker compose exec postgres sh -lc 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT 1;"'
```

Nếu schema thay đổi sau lần khởi tạo đầu tiên, dùng migration hoặc kiểm tra/cập nhật bằng `psql` có kiểm soát. Không chạy lại toàn bộ `01_schema.sql` mặc định để tránh thay đổi ngoài ý muốn.

### Nạp dữ liệu demo 100 căn

Trên DB thử nghiệm đã có schema 33 bảng, chỉ cần chạy [seed_demo_data.sql](../backend/sql/seed_demo_data.sql). File này tự tạo tài khoản cho cả 5 vai trò và toàn bộ dữ liệu demo. Không cần chạy hai seed Sprint trước. Chỉ sử dụng trên môi trường demo vì các tài khoản dùng mật khẩu mẫu công khai.

Từ thư mục gốc, sau khi PostgreSQL trong Docker Compose báo healthy, chạy lệnh sau trong Bash.

```bash
docker compose exec -T postgres sh -lc 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < backend/sql/seed_demo_data.sql
```

Nếu dùng PostgreSQL trực tiếp, chạy trên một DB trống với biến `TEST_DATABASE_URL` trỏ tới DB demo.

```bash
psql -X -v ON_ERROR_STOP=1 -d "${TEST_DATABASE_URL:?Cần URL của DB demo trống}" \
  -f database/01_schema.sql -f backend/sql/seed_demo_data.sql
```

Khi nạp trên DB trống, kết quả gồm 100 căn hộ, 94 hộ gia đình, 121 nhân khẩu và 10 tài khoản. Có thể chạy lại file demo hoặc nạp sau hai seed Sprint. Các bản ghi ngoài bộ mẫu vẫn được giữ nguyên.

## 5. Nâng cấp từ 28 bảng

Chỉ chạy [002_align_ssot.sql](migrations/002_align_ssot.sql) một lần trên lược đồ cũ. Với DB mới, chỉ chạy `01_schema.sql`. Trước khi nâng cấp, sao lưu, thử trên bản sao và dừng các tiến trình ghi. Triển khai cùng phiên bản Backend đã chuyển sang 5 vai trò, ghi địa chỉ và credit từng dòng, truy vấn tiện ích theo tháng và tạo biên lai kèm phân bổ trong cùng transaction.

```bash
docker compose exec -T postgres sh -lc 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < database/migrations/002_align_ssot.sql
```

- Migration giữ ID và quyền gán hiện tại của tài khoản cũ. Rà soát từng ADMIN, gán BQT cho nhân sự nghiệp vụ và giữ tài khoản quản trị kỹ thuật. Cấu hình nơi lưu độc lập qua `backup_policies` trước khi bật tác vụ sao lưu.
- Nếu đã biết địa chỉ, nạp trước vào `apartments.address` kiểu text. Dòng NULL dùng mã căn, tầng và tên chung cư. Kiểm tra lại địa chỉ sau chuyển đổi.
- Xác nhận ngày kết thúc và trạng thái các đợt DRAFT. Bổ sung nhà cung cấp cho các dòng thu hộ đã lập hóa đơn. Migration dừng và rollback nếu chưa đủ dữ liệu, không phân bổ hết credit theo FIFO hoặc phân bổ VALID không khớp tiền đã thu.
- Giữ giấy báo, biên lai BL và phân bổ gốc để kiểm toán. Dòng thu hộ cũ được sao sang hóa đơn tiện ích. Chỉ số chưa xuất hóa đơn vẫn chờ xử lý. Biên lai thu hộ lịch sử mang mã `LEGACY-<payment_id>-<provider_id>-<YYYYMM>-BL`, không cấp lại số TH. Nếu hộ có đúng một biên lai VALID chưa có phân bổ, có thu hộ đã trả và tổng tiền đã trả theo dòng khớp chính xác `allocated_amount`, migration khôi phục phân bổ từ các dòng này.
- Khi báo cáo, dùng phân bổ VALID theo từng luồng. Không cộng tiền gốc của biên lai hỗn hợp với bản tách LEGACY. Hai view phí bắt buộc loại `is_pass_through`. Kiểm tra tổng thu theo từng hộ, nhà cung cấp và tháng, kiểm tra nợ và số dư trước khi cho phép ghi. Sau commit, nếu cần quay lại phiên bản cũ, phục hồi bản sao trước nâng cấp và triển khai lại Backend tương ứng.

### Kiểm thử trên DB tạm

Bài kiểm thử `database/tests/test_database_constraints.sql` chạy được với bộ demo độc lập hoặc bộ dữ liệu Sprint. Để kiểm thử riêng Sprint, chạy lần lượt `database/01_schema.sql`, `backend/sql/seed_sprint1_test.sql`, `backend/sql/seed_sprint2_test.sql`, rồi `database/tests/test_database_constraints.sql` với `psql -X -v ON_ERROR_STOP=1`. Có thể chạy cùng bài kiểm thử sau khi nâng cấp DB chứa seed cũ. Bài kiểm thử tự rollback, các sequence identity vẫn có thể tăng.

### Kiểm thử riêng bộ demo 100 căn

Chạy từ thư mục gốc với `TEST_DATABASE_URL` trỏ tới một DB PostgreSQL thử nghiệm **trống**. Script tự tạo schema và chỉ nạp `seed_demo_data.sql`. Dữ liệu mẫu được commit vào DB thử nghiệm.

```bash
psql -X -d "${TEST_DATABASE_URL:?Cần URL của DB thử nghiệm trống}" -f database/tests/test_demo_seed.sql
```

[test_demo_seed.sql](tests/test_demo_seed.sql) kiểm tra tài khoản, đơn giá, hóa đơn, tổng thu hộ, 20 căn mỗi tòa A–E, 94 hộ, 121 nhân khẩu, liên kết của 76 căn bổ sung và căn trống C0901. Script nạp lại seed demo để so sánh nội dung các bảng rồi chạy tiếp [test_database_constraints.sql](tests/test_database_constraints.sql).

## 6. Sao lưu và phục hồi

Tạo backup và copy ra thư mục dự án:

```bash
docker compose exec postgres sh -lc 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -F c -f /tmp/bluemoon.dump'
docker compose cp postgres:/tmp/bluemoon.dump ./bluemoon.dump
```

Với `POST /system/backups/{id}/restore`, dừng phát hành cả ba loại chứng từ. Lưu mốc ngoài DB trước khi thay dữ liệu. Ví dụ sau dùng hai biến kết nối psql, `SOURCE_DB` cho DB hiện tại và `RESTORED_DB` cho DB đích trống. Nếu không có DB nguồn, cần dùng mốc đã lưu độc lập gần nhất và đối chiếu sổ chứng từ đã phát hành.

```bash
set -eu
psql -XAt -v ON_ERROR_STOP=1 "$SOURCE_DB" > counters-before.json <<'SQL'
SELECT sync_document_counters('{"RECEIPT":0,"UTILITY_RECEIPT":0,"DONATION":0}');
SQL
pg_restore --exit-on-error --single-transaction -d "$RESTORED_DB" ./bluemoon.dump
# Nếu bản sao thuộc schema 28 bảng, chạy migration trên DB đích tại đây.
psql -X -v ON_ERROR_STOP=1 "$RESTORED_DB" -v prior="$(cat counters-before.json)" <<'SQL'
SELECT sync_document_counters(:'prior'::jsonb);
SQL
```

Chỉ mở ghi trên DB đích sau khi xác nhận từng bộ đếm không thấp hơn mốc trước restore và số lớn nhất đã phát hành trong DB đích (kể cả phiếu hủy). Ghi nhật ký phục hồi theo AC-45.2. Giữ DB nguồn cho đến khi xác minh xong.
