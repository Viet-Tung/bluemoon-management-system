#!/usr/bin/env bash
# Dùng PostgreSQL client 15+ và biến kết nối libpq. Không ghi đè DB hiện có.
set -euo pipefail
umask 077

usage() {
    cat >&2 <<'HELP'
  backup_restore.sh backup DIRECTORY
  backup_restore.sh counters > prior.json
  backup_restore.sh restore ARCHIVE NEW_DATABASE [PRIOR_JSON_FILE]

Set PGDATABASE to the source DB. Stop document issuance before counters/restore.
If the source is offline, provide a verified high-water mark from outside the DB.
HELP
    exit 2
}

fail() { echo "$*" >&2; exit 1; }
sql() { psql -X -qAt -v ON_ERROR_STOP=1 "$@"; }
require_source() {
    [[ -n ${PGDATABASE:-} ]] || fail 'Cần PGDATABASE cho DB nguồn.'
}

counters() {
    require_source
    sql <<'SQL'
SELECT public.sync_document_counters('{"RECEIPT":0,"UTILITY_RECEIPT":0,"DONATION":0}');
SQL
}

backup() {
    require_source
    local directory archive digest started
    mkdir -p -- "$1"
    directory=$(mktemp -d -- "$(cd -- "$1" && pwd -P)/bluemoon-$(date -u +%Y%m%dT%H%M%SZ)-XXXXXXXX")
    archive="$directory/bluemoon.dump"

    started=$(sql -c 'SELECT now()')
    # Chỉ công bố file .dump sau khi ghi và đọc được mục lục archive.
    if ! pg_dump -Fc -f "$archive.partial" ||
       ! pg_restore --list "$archive.partial" >/dev/null; then
        sql -v started="$started" -v path="$archive" <<'SQL'
INSERT INTO public.backup_jobs (status, requested_at, finished_at, file_path, error_message)
VALUES ('FAILED', :'started', now(), :'path', 'pg_dump hoặc kiểm tra archive thất bại');
SQL
        fail "Sao lưu thất bại. Kiểm tra $directory."
    fi
    digest=$(sha256sum < "$archive.partial")
    printf '%s\n' "${digest%% *}" > "$archive.sha256"
    mv -- "$archive.partial" "$archive"
    sql -v started="$started" -v path="$archive" -v bytes="$(wc -c < "$archive")" <<'SQL'
INSERT INTO public.backup_jobs (status, requested_at, finished_at, file_path, size_bytes)
VALUES ('SUCCEEDED', :'started', now(), :'path', :'bytes'::bigint);
SQL
    printf '%s\n' "$archive"
}

restore() {
    local archive=$1 target=$2 digest prior
    [[ $target =~ ^[a-z][a-z0-9_]{0,62}$ ]] || fail 'Tên DB đích phải gồm chữ thường, số hoặc dấu gạch dưới.'
    [[ -f $archive && -f $archive.sha256 ]] || fail 'Thiếu archive hoặc file .sha256.'
    digest=$(sha256sum < "$archive")
    digest=${digest%% *}
    [[ $digest == "$(cat -- "$archive.sha256")" ]] || fail 'SHA-256 không khớp. Dừng phục hồi.'
    pg_restore --list "$archive" >/dev/null

    if [[ $# == 3 ]]; then
        prior=$(cat -- "$3")
    else
        prior=$(counters)
    fi
    # Xác thực mốc trên DB bảo trì trước khi tạo đích. Không nội suy JSON vào SQL.
    local valid
    valid=$(sql -d postgres -v prior="$prior" <<'SQL'
SELECT jsonb_typeof(:'prior'::jsonb) = 'object'
   AND NOT EXISTS (
       SELECT FROM unnest(ARRAY['RECEIPT','UTILITY_RECEIPT','DONATION']) AS k
       WHERE COALESCE(:'prior'::jsonb ->> k, '') !~ '^[0-9]+$'
   );
SQL
    )
    [[ $valid == t ]] || fail 'Thiếu hoặc sai mốc bộ đếm trước phục hồi.'
    # createdb từ chối DB đã tồn tại. Không chạy --clean và không tự đổi DB ứng dụng.
    createdb --maintenance-db=postgres --template=template0 "$target"
    pg_restore --exit-on-error --single-transaction --no-owner --no-privileges \
        --dbname="$target" "$archive"
    sql -d "$target" -v prior="$prior" -v digest="$digest" <<'SQL'
BEGIN;
SELECT public.sync_document_counters(:'prior'::jsonb);
INSERT INTO public.audit_logs(action, entity_type, entity_id, new_value)
VALUES ('RESTORE_BACKUP', 'Database', current_database(),
        jsonb_build_object('archive_sha256', :'digest', 'prior', :'prior'::jsonb,
                           'operator', current_user));
COMMIT;
SQL
    echo "Đã phục hồi vào $target trong ${SECONDS}s. Kiểm tra dữ liệu trước khi chuyển ứng dụng."
}

case ${1:-} in
    backup)   [[ $# == 2 && -n $2 ]] || usage; backup "$2" ;;
    counters) [[ $# == 1 ]] || usage; counters ;;
    restore)  [[ $# == 3 || $# == 4 ]] || usage; shift; restore "$@" ;;
    *) usage ;;
esac
