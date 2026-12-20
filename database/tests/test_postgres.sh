#!/usr/bin/env bash
# Chạy từ máy có Docker và Python 3. Toàn bộ DB, archive và log nằm trong container tạm.
set -euo pipefail
cd "$(dirname "$0")/../.."
fixture=$(mktemp -d)
trap 'rm -f "$fixture/load.sql" "$fixture/legacy.sql"; rmdir "$fixture"' EXIT
python3 database/scripts/generate_load_data.py > "$fixture/load.sql"
fixtures=(load.sql)
# Lấy đúng schema và dữ liệu Sprint trước lần chuyển từ 28 lên 33 bảng.
legacy=ae0f7537a3cdb870e24877b637424efa309e80ba
if git cat-file -e "$legacy:database/01_schema.sql" 2>/dev/null; then
    fixtures+=(legacy.sql)
    for file in database/01_schema.sql backend/sql/seed_sprint{1,2}_test.sql; do
        git show "$legacy:$file" >> "$fixture/legacy.sql"
        printf '\n' >> "$fixture/legacy.sql"
    done
    cat >> "$fixture/legacy.sql" <<'SQL'
INSERT INTO backup_jobs(status, file_path) VALUES ('SUCCEEDED', 'legacy.dump');
INSERT INTO billing_periods(period_month, name) VALUES ('2041-01-01', 'Thiếu hạn');
SQL
else
    echo "Bỏ qua kiểm thử migration vì thiếu lịch sử Git $legacy" >&2
fi
tar -cf - database/01_schema.sql database/migrations/*.sql database/scripts/backup_restore.sh \
    database/tests/*.sql backend/sql/seed_*.sql -C "$fixture" "${fixtures[@]}" |
docker run --rm -i --network none --user postgres --tmpfs /tmp:mode=1777 postgres:16 bash -ec '
    cd /tmp
    tar xf -
    initdb -D /tmp/data -A trust >/dev/null
    pg_ctl -D /tmp/data -o "-k /tmp -c listen_addresses=" -l /tmp/pg.log -w start >/dev/null
    export PGHOST=/tmp PGDATABASE=postgres PGOPTIONS="-c client_min_messages=warning"
    if [[ -f legacy.sql ]]; then
        createdb legacy
        migration=database/migrations/002_align_ssot.sql
        psql -Xq -d legacy -v ON_ERROR_STOP=1 -f legacy.sql
        if psql -Xq -d legacy -v ON_ERROR_STOP=1 -f "$migration" >migration.log 2>&1; then
            echo "Migration accepted missing due_date" >&2
            exit 1
        fi
        grep -q "billing_periods.due_date" migration.log
        psql -Xq -d legacy -v ON_ERROR_STOP=1 \
            -c "UPDATE billing_periods SET due_date = period_month + 19 WHERE due_date IS NULL" \
            -f "$migration" -f database/tests/test_migration_003.sql -f database/tests/test_database_constraints.sql
        test "$(psql -XAt -d legacy -c "SELECT count(*) FROM backup_jobs WHERE job_type = \$\$BACKUP\$\$ AND trigger_type = \$\$SCHEDULED\$\$ AND storage_location = \$\$legacy.dump\$\$")" = 1
    fi
    psql -Xq -v ON_ERROR_STOP=1 -f database/01_schema.sql -f load.sql -f load.sql -f database/tests/test_load_data.sql
    pgbench -n -c 20 -j 4 -t 50 -l -f database/tests/pgbench_search.sql
    # pgbench ghi độ trễ từng giao dịch bằng micro giây ở cột 3.
    awk "{
        if (\$3 !~ /^[0-9]+$/ || \$3 > 3000000) bad++
        if (\$3 > peak) peak = \$3
    } END {
        print \"Peak latency (ms):\", peak / 1000
        if (NR != 1000 || bad) exit 1
    }" pgbench_log.*

    createdb sprint
    psql -Xq -d sprint -v ON_ERROR_STOP=1 -f database/01_schema.sql \
        -f backend/sql/seed_sprint1_test.sql -f backend/sql/seed_sprint2_test.sql \
        -f database/tests/test_database_constraints.sql -f backend/sql/seed_demo_data.sql
    createdb demo
    export PGDATABASE=demo
    psql -Xq -v ON_ERROR_STOP=1 -f database/tests/test_demo_seed.sql
    if psql -Xq -v ON_ERROR_STOP=1 -f load.sql >mixed.log 2>&1; then
        echo "Unexpectedly mixed demo and load data" >&2
        exit 1
    fi
    grep -q "Dùng DB thử tải riêng" mixed.log

    tool=database/scripts/backup_restore.sh
    archive=$(bash "$tool" backup "/tmp/test backups" SCHEDULED)
    test "$(psql -XAt -c "SELECT count(*) FROM backup_jobs WHERE size_bytes > 0 AND file_path LIKE \$\$/tmp/test backups/%\$\$
        AND job_type = \$\$BACKUP\$\$ AND trigger_type = \$\$SCHEDULED\$\$
        AND storage_location = file_path AND expires_at >= finished_at + interval \$\$30 days\$\$")" = 1
    # Mô phỏng số đã phát hành sau khi tạo bản sao.
    psql -Xq -v ON_ERROR_STOP=1 -c "UPDATE document_counters SET last_no = last_no + 100"
    bash "$tool" counters > prior.json
    bash "$tool" restore "$archive" recovered
    PGDATABASE=offline bash "$tool" restore "$archive" recovered_offline prior.json

    if bash "$tool" restore "$archive" demo prior.json >existing.log 2>&1; then
        echo "Unexpected overwrite" >&2
        exit 1
    fi
    grep -q "already exists" existing.log
    echo "{}" > invalid.json
    if bash "$tool" restore "$archive" invalid invalid.json >invalid.log 2>&1; then
        echo "Unexpected restore without all three counters" >&2
        exit 1
    fi
    grep -q "mốc bộ đếm" invalid.log
    printf x >> "$archive"
    if bash "$tool" restore "$archive" corrupt >corrupt.log 2>&1; then
        echo "Unexpected restore of modified archive" >&2
        exit 1
    fi
    grep -q "SHA-256" corrupt.log
    for db in recovered recovered_offline; do
        test "$(PGDATABASE=$db bash "$tool" counters)" = "$(cat prior.json)"
        test "$(psql -XAt -d "$db" -c "SELECT count(*) FROM apartments")" = 100
        test "$(psql -XAt -d "$db" -c "SELECT sum(paid_amount) FROM utility_bills")" = 1335000.00
        test "$(psql -XAt -d "$db" -c "SELECT count(*) FROM audit_logs WHERE entity_id = current_database()")" = 1
        test "$(psql -XAt -d "$db" -c "SELECT count(*) FROM backup_jobs WHERE job_type = \$\$RESTORE\$\$ AND status = \$\$SUCCEEDED\$\$")" = 1
        psql -Xq -d "$db" -v ON_ERROR_STOP=1 -f database/tests/test_database_constraints.sql
    done
    echo "PostgreSQL tests passed"
'
