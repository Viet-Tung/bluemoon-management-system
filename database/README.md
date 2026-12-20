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
├── migrations/
│   ├── 002_align_ssot.sql           # Nâng cấp từ 28 lên 33 bảng
│   └── 003_unique_donation_provider.sql  # Khóa đóng góp và tên nhà cung cấp
├── scripts/
│   ├── generate_load_data.py        # Sinh dữ liệu thử tải cho psql
│   └── backup_restore.sh            # Tạo bản sao, lưu mốc và phục hồi
├── tests/
│   ├── test_database_constraints.sql
│   ├── test_demo_seed.sql
│   ├── test_migration_003.sql       # Kiểm tra giữ khóa đóng góp cũ
│   ├── test_load_data.sql           # Kiểm tra số liệu, tra cứu, lập giấy báo
│   ├── pgbench_search.sql           # Tra cứu hộ từ nhiều kết nối
│   └── test_postgres.sh             # Chạy tích hợp trong Docker tạm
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

DB demo mới có 100 căn, 94 hộ, 121 nhân khẩu và 98 tài khoản. Bốn nhân viên dùng `admin_01`, `bqt_01`, `ketoan_01` và `thuquy_01`. Mỗi hộ có một tài khoản theo mã căn viết thường, ví dụ `cudan_a0502`.

- Kỳ 09/2026 giữ khoản nợ 514.000 đ của A0502. Kỳ 10/2026 có đủ 94 giấy báo, A0502 còn nợ tổng cộng 1.268.000 đ. C0401 đã trả đủ và nộp dư 25.000 đ. Kỳ 11/2026 để nháp, có gói Internet để thử phát hành hóa đơn thu hộ.
- Đối soát tháng 10 gồm 915.000 đ tiền điện và 420.000 đ tiền nước. Lịch sử sao lưu ban đầu trống. Dùng tài khoản ADMIN để tạo bản sao thật trước khi thử phục hồi.
- Có thể nạp lại cùng phiên bản seed hoặc nạp sau hai seed Sprint hiện tại. Nếu đã dùng bộ demo cũ, hãy tạo DB demo riêng để giữ nguyên biên lai, tài khoản và nhật ký cũ. Migration chỉ nâng cấp schema và khôi phục khóa đóng góp.

## 5. Nâng cấp database hiện có

DB mới chỉ dùng `01_schema.sql`. Với DB 28 bảng, chạy `002` rồi `003`. Với DB 33 bảng chưa có hai ràng buộc mới, chỉ chạy `003`. Sao lưu và tạm dừng ghi trước khi nâng cấp.

### Migration 003 trên DB 33 bảng

Chạy một lần cùng đợt triển khai Backend ghi `donations.idempotency_key`.

```bash
docker compose exec -T postgres sh -lc 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < database/migrations/003_unique_donation_provider.sql
```

Migration sao chép khóa từ nhật ký `CREATE_DONATION` liên kết đúng phiếu. Phiếu thiếu khóa giữ NULL. Nếu trùng tên theo `lower(btrim(name))`, một khóa ứng với nhiều phiếu hoặc một phiếu có nhiều khóa, toàn bộ giao dịch sẽ rollback. Đối soát dữ liệu trước khi thử lại. Không xóa nhật ký kiểm toán.

### Migration 002 trên DB 28 bảng

Chỉ chạy [002_align_ssot.sql](migrations/002_align_ssot.sql) một lần trên lược đồ **28 bảng**. Không chạy lại trên DB 33 bảng. Với DB mới, chỉ chạy `01_schema.sql`. Trước khi nâng cấp, sao lưu, thử trên bản sao và dừng các tiến trình ghi. Triển khai cùng phiên bản Backend đã chuyển sang 5 vai trò, ghi địa chỉ và credit từng dòng, truy vấn tiện ích theo tháng và tạo biên lai kèm phân bổ trong cùng transaction.

```bash
# Xác minh và điền hạn nộp thực tế cho những kỳ trả về trước khi chạy migration.
docker compose exec -T postgres sh -lc 'psql -X -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT id, period_month, name FROM billing_periods WHERE due_date IS NULL"'
docker compose exec -T postgres sh -lc 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < database/migrations/002_align_ssot.sql
```

- Migration dừng nếu còn kỳ thu thiếu `due_date`. Kỳ cũ nhận `cycle = MONTHLY`. Kỳ mới hỗ trợ `MONTHLY`, `QUARTERLY` và `YEARLY`. Backend cần truyền hạn nộp khi tạo kỳ.
- Các khoản thu cũ nhận `is_mandatory = true`. Backend cần lọc `is_mandatory AND NOT is_pass_through` khi sinh giấy báo. Trigger từ chối đưa khoản tự nguyện vào giấy báo và thu hộ. Ghi nhận đóng góp qua quỹ.
- `residents.no_cccd_reason` và `residents.permanent_address` có thể trống với hồ sơ cũ. API tạo cư dân cần kiểm tra địa chỉ thường trú theo `ResidentCreate`.
- Khi lập hóa đơn, trigger `snapshot_utility_bill` lưu tên gói từ `subscription_id` hoặc mức tiêu thụ và chi tiết bậc thang từ `reading_id`. Hóa đơn chuyển từ bản 28 bảng cũng dùng trigger này. Nếu không có bản ghi nguồn, các trường tương ứng có thể để trống.
- Khi trả `UtilityBill`, đọc trực tiếp `package_name`, `consumption`, `tier_breakdown` trên `utility_bills`. Đổi tên gói, sửa chỉ số hoặc thanh toán sau đó không tự ghi lại các giá trị này. Khi tạo gói, Backend truyền `utility_subscriptions.created_by` nếu biết tài khoản thao tác. Cả hai bảng tự cập nhật `updated_at`.
- Lịch sử sao lưu cũ nhận `job_type = BACKUP`, lấy `storage_location` từ `file_path`. Theo quy ước của bản 28 bảng, tác vụ thiếu `requested_by` nhận `SCHEDULED`, còn lại nhận `MANUAL`.
- Migration giữ ID và quyền gán hiện tại của tài khoản cũ. Rà soát từng ADMIN, gán BQT cho nhân sự nghiệp vụ và giữ tài khoản quản trị kỹ thuật. Cấu hình nơi lưu độc lập qua `backup_policies` trước khi bật tác vụ sao lưu.
- Nếu đã biết địa chỉ, nạp trước vào `apartments.address` kiểu text. Dòng NULL dùng mã căn, tầng và tên chung cư. Kiểm tra lại địa chỉ sau chuyển đổi.
- Xác nhận ngày kết thúc và trạng thái các đợt DRAFT. Bổ sung nhà cung cấp cho các dòng thu hộ đã lập hóa đơn. Migration dừng và rollback nếu chưa đủ dữ liệu, không phân bổ hết credit theo FIFO hoặc phân bổ VALID không khớp tiền đã thu.
- Giữ giấy báo, biên lai BL và phân bổ gốc để kiểm toán. Dòng thu hộ cũ được sao sang hóa đơn tiện ích. Chỉ số chưa xuất hóa đơn vẫn chờ xử lý. Biên lai thu hộ lịch sử mang mã `LEGACY-<payment_id>-<provider_id>-<YYYYMM>-BL`, không cấp lại số TH. Nếu hộ có đúng một biên lai VALID chưa có phân bổ, có thu hộ đã trả và tổng tiền đã trả theo dòng khớp chính xác `allocated_amount`, migration khôi phục phân bổ từ các dòng này.
- Khi báo cáo, dùng phân bổ VALID theo từng luồng. Không cộng tiền gốc của biên lai hỗn hợp với bản tách LEGACY. Hai view phí bắt buộc loại khoản tự nguyện và thu hộ. Kiểm tra tổng thu theo từng hộ, nhà cung cấp và tháng, kiểm tra nợ và số dư trước khi cho phép ghi. Sau commit, nếu cần quay lại phiên bản cũ, phục hồi bản sao trước nâng cấp và triển khai lại Backend tương ứng.

### Kiểm thử trên DB tạm

Bài kiểm thử `database/tests/test_database_constraints.sql` chạy được với bộ demo độc lập hoặc bộ dữ liệu Sprint. Để kiểm thử riêng Sprint, chạy lần lượt `database/01_schema.sql`, `backend/sql/seed_sprint1_test.sql`, `backend/sql/seed_sprint2_test.sql`, rồi `database/tests/test_database_constraints.sql` với `psql -X -v ON_ERROR_STOP=1`. Có thể chạy cùng bài kiểm thử sau khi nâng cấp DB chứa seed cũ. Bài kiểm thử kiểm tra cả hóa đơn đồng giá, bậc thang và gói Internet, bao gồm việc giữ nguyên thông tin đã lập khi dữ liệu nguồn thay đổi. Bài kiểm thử tự rollback, các sequence identity vẫn có thể tăng.

### Kiểm thử riêng bộ demo 100 căn

Chạy từ thư mục gốc với `TEST_DATABASE_URL` trỏ tới một DB PostgreSQL thử nghiệm **trống**. Script tự tạo schema và chỉ nạp `seed_demo_data.sql`. Dữ liệu mẫu được commit vào DB thử nghiệm.

```bash
psql -X -d "${TEST_DATABASE_URL:?Cần URL của DB thử nghiệm trống}" -f database/tests/test_demo_seed.sql
```

[test_demo_seed.sql](tests/test_demo_seed.sql) kiểm tra tài khoản, đơn giá, hóa đơn, tổng thu hộ, 20 căn mỗi tòa A–E, 94 hộ, 121 nhân khẩu, liên kết của 76 căn bổ sung và căn trống C0901. Script nạp lại seed demo để so sánh nội dung các bảng rồi chạy tiếp [test_database_constraints.sql](tests/test_database_constraints.sql).

## 6. Kiểm thử tải PostgreSQL

### Chạy tự động trong Docker tạm

Cần Bash, Python 3.10+, tar và Docker với image `postgres:16`. Chạy từ thư mục gốc.

```bash
bash database/tests/test_postgres.sh
```

Script khởi tạo PostgreSQL trong container tạm không có mạng, không gắn volume dự án và không dùng `.env`. Các file thử nghiệm được dọn khi container thoát.

Nếu có commit `ae0f7537` trong lịch sử Git, script dựng DB 28 bảng với seed Sprint tại commit đó. Script kiểm tra `002` từ chối kỳ thiếu hạn nộp, bổ sung ngày thử nghiệm rồi chạy lại migration, kiểm tra khôi phục khóa từ nhật ký qua `003` và kiểm tra các ràng buộc. Nếu thiếu commit này, script báo bỏ qua phần migration. Các bước sau luôn chạy.

1. Nạp hai lần bộ tải 1.000 căn, 1.000 hộ, 5.000 nhân khẩu. Mỗi hộ có một chủ hộ và bốn thành viên.
2. Kiểm tra tên trên 5.000 nhân khẩu trong tối đa 1 giây và lập 1.000 giấy báo phí quản lý theo diện tích trong tối đa 10 giây. Kiểm tra công nợ rồi rollback phần giấy báo.
3. Dùng pgbench với 20 kết nối, mỗi kết nối thực hiện 50 lượt tra cứu theo mã căn. Kiểm tra đủ 1.000 lượt và không lượt nào vượt 3 giây.
4. Trên DB demo riêng, chạy lại bài test demo và kiểm tra bộ tải từ chối ghi vào DB này.
5. Sao lưu, tăng cả ba bộ đếm, phục hồi vào hai DB mới với nguồn trực tuyến và mốc lưu ngoài DB. Kiểm tra tiền đã thu, số căn, nhật ký, bộ đếm và các ràng buộc. Từ chối bản sao hỏng, DB đích có sẵn và mốc không hợp lệ.

Đây là số đo tầng SQL trong môi trường thử nghiệm. Để nghiệm thu AC-17.3, AC-23.2, AC-46.1 và RTO, cần đo thêm luồng API thực tế, đầy đủ loại phí, độ trễ mạng và thời gian chuyển ứng dụng sang DB phục hồi.

### Nạp bộ tải riêng để đo lại

Dùng DB thử tải trống, tách khỏi dữ liệu demo và Sprint. Đặt `LOAD_DATABASE_URL` trỏ tới DB này. Chạy trong Bash với công cụ PostgreSQL client đã cài đặt.

```bash
set -euo pipefail
psql -X -v ON_ERROR_STOP=1 -d "${LOAD_DATABASE_URL:?Cần DB thử tải trống}" -f database/01_schema.sql
python3 database/scripts/generate_load_data.py | psql -X -d "$LOAD_DATABASE_URL"
psql -X -d "$LOAD_DATABASE_URL" -f database/tests/test_load_data.sql
pgbench -n -c 20 -j 4 -t 50 -f database/tests/pgbench_search.sql "$LOAD_DATABASE_URL"
```

[generate_load_data.py](scripts/generate_load_data.py) xuất lệnh COPY cho psql qua stdout, chỉ dùng thư viện chuẩn Python. Dữ liệu sinh xác định với mã căn bắt đầu bằng `LT`. Có thể nạp lại cùng quy mô mà không xóa dữ liệu. Muốn thay quy mô, dùng `--households N` trên DB thử tải mới. Hai bài đo SQL và pgbench bên trên dùng quy mô mặc định.

## 7. Sao lưu và phục hồi

[backup_restore.sh](scripts/backup_restore.sh) dùng Bash, GNU coreutils và PostgreSQL client phù hợp phiên bản máy chủ (`psql`, `pg_dump`, `pg_restore`, `createdb`). Dùng schema 33 bảng. Với DB cũ 28 bảng, chạy `pg_dump -Fc` riêng trước migration. Công cụ không tự đổi kết nối ứng dụng, không cài cron và không xóa bản sao.

### Sao lưu thủ công và định kỳ

Chạy trên máy có quyền kết nối PostgreSQL và ghi vào thư mục lưu trữ độc lập đã gắn sẵn. Cấu hình `PGHOST`, `PGPORT`, `PGUSER`, `PGDATABASE` theo môi trường thực tế. Dùng `.pgpass` cho mật khẩu, không đưa chuỗi kết nối chứa mật khẩu vào lệnh. Tài khoản cần đọc được toàn bộ CSDL và ghi được lịch sử `backup_jobs`.

```bash
export PGHOST=127.0.0.1 PGPORT=5432 PGUSER=bluemoon PGDATABASE=bluemoon
tool=database/scripts/backup_restore.sh
archive=$(bash "$tool" backup /mnt/backup/bluemoon)
printf '%s\n' "$archive"
```

Lệnh trên ghi `trigger_type = MANUAL`. Truyền thêm `SCHEDULED` khi chạy bằng cron. Khi sao lưu thành công, script lưu đường dẫn tệp vào `storage_location` và tính `expires_at` từ `backup_policies.retention_days` (mặc định 30 ngày).

Mỗi lần chạy tạo thư mục riêng chứa `bluemoon.dump` và `bluemoon.dump.sha256`. Giữ cả hai tại nơi lưu độc lập ít nhất 30 ngày. Chỉ dùng bản sao từ nguồn tin cậy. SHA-256 kiểm tra lỗi nội dung, không xác nhận nguồn phát hành.

Ví dụ crontab lúc 02:00 theo múi giờ máy chạy cron. Thay đường dẫn, tên DB và tài khoản cho đúng máy. Cấu hình nơi lưu giữ tối thiểu 30 ngày và theo dõi mã thoát cùng lịch sử trong `backup_jobs`. Khi thay chính sách trong `backup_policies`, cần đồng bộ cấu hình cron và kho lưu trữ bên ngoài.

```cron
PATH=/usr/local/bin:/usr/bin:/bin
PGHOST=127.0.0.1
PGPORT=5432
PGUSER=bluemoon
PGDATABASE=bluemoon
0 2 * * * /bin/bash /opt/bluemoon/database/scripts/backup_restore.sh backup /mnt/backup/bluemoon SCHEDULED
```

### Phục hồi sang DB mới

Dừng các tiến trình ghi, kể cả cấp chứng từ, đến khi chuyển ứng dụng xong. Cần quyền tạo database, cài extension và ghi nhật ký. Chuẩn bị tên DB mới, chỉ dùng chữ thường, số và gạch dưới. Khi nguồn còn truy cập được, script lấy mốc trực tiếp từ `PGDATABASE` bằng `sync_document_counters` để tính cả chứng từ đã hủy.

```bash
bash "$tool" restore "$archive" bluemoon_restored
```

Nếu cần phục hồi khi nguồn đã ngừng hoạt động, lưu mốc ngoài DB sau khi dừng ghi và trước khi tắt nguồn. Dùng một file mới và giữ mốc cùng hồ sơ đối soát. Chỉ dùng mốc đã xác minh bao phủ mọi số từng cấp, kể cả sau ngày tạo bản sao. Nếu mất nguồn và không xác định được mốc, chưa được mở cấp số mới.

```bash
# Khi DB nguồn vẫn còn truy cập được
umask 077
prior=$(mktemp /mnt/backup/bluemoon/counters-XXXXXXXX)
bash "$tool" counters > "$prior"

# Khi nguồn đã dừng, chỉ định file mốc đã lưu
bash "$tool" restore "$archive" bluemoon_recovered "$prior"
```

Script kiểm tra SHA-256 và mốc trước khi tạo DB mới, sau đó chạy `pg_restore --single-transaction --no-owner --no-privileges`. Bước cuối đồng bộ ba dãy BL, TH, QT, ghi nhật ký `RESTORE_BACKUP` và tác vụ `RESTORE` tại DB đích trong cùng transaction. Script để trống `source_backup_id` vì bản dump được tạo trước khi ghi tác vụ sao lưu thành công. DB nguồn được giữ nguyên ngoài việc đồng bộ bộ đếm khi lấy mốc. Nếu phục hồi lỗi, DB đích có thể còn tồn tại, không chuyển ứng dụng sang đó. Sau khi thành công, kiểm tra lại quyền sở hữu và cấp quyền cho tài khoản ứng dụng, đối soát dữ liệu, số chứng từ và nhật ký trước khi đổi kết nối. Ghi nhận tổng thời gian đến khi dịch vụ hoạt động để kiểm tra mục tiêu RTO tối đa 2 giờ.
