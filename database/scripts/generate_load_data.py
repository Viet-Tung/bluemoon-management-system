#!/usr/bin/env python3
"""Emit a reproducible psql fixture for a dedicated BlueMoon load-test DB."""

import argparse
import csv
import sys
from datetime import date, timedelta


def generate(households: int) -> None:
    # Stage the input first: an interrupted pipe cannot commit a partial fixture.
    print(r"""\set ON_ERROR_STOP on
BEGIN;
SET LOCAL search_path = public, pg_temp;
CREATE TEMP TABLE load_people (
    unit text, floor_no smallint, area numeric(8,2), member_no smallint,
    full_name text, dob date, gender text, cccd text, relation text,
    PRIMARY KEY (unit, member_no)
) ON COMMIT DROP;
COPY load_people FROM STDIN WITH (FORMAT csv);""")
    rows = csv.writer(sys.stdout, lineterminator="\n")
    surnames = ("Nguyễn", "Lê", "Trần", "Hoàng", "Đỗ", "Vũ", "Bùi", "Phạm")
    names = ("Minh", "An", "Bình", "Hà", "Nam", "Linh", "Huy", "Lan", "Phong")
    members = (
        ("Chủ hộ", "NAM", 1975),
        ("Vợ", "NU", 1978),
        ("Con", "NU", 2002),
        ("Con", "NAM", 2006),
        ("Mẹ", "NU", 1948),
    )
    for i in range(households):
        tower, offset = divmod(i, 200)
        floor, door = divmod(offset, 10)
        unit = f"LT{tower + 1:03d}-{floor + 1:02d}{door + 1:02d}"
        for j, (relation, gender, year) in enumerate(members):
            seq = i * len(members) + j
            name = " ".join((
                surnames[seq % len(surnames)],
                names[seq % len(names)],
                names[(seq // len(names) + j) % len(names)],
            ))
            dob = date(year, 1, 1) + timedelta(days=seq % 3650)
            rows.writerow((unit, floor + 1, 45 + i % 76, j, name, dob, gender,
                           f"9999{seq:08d}", relation))

    print(r"""\.
ANALYZE load_people;
-- Refuse mixed datasets, including the 100-apartment demo. Reruns keep existing rows.
LOCK TABLE apartments, households, apartment_occupancies, residents IN SHARE ROW EXCLUSIVE MODE;
DO $$
BEGIN
    IF EXISTS (SELECT FROM apartments a WHERE NOT EXISTS
               (SELECT FROM load_people p WHERE p.unit = a.code))
       OR EXISTS (SELECT FROM households h WHERE NOT EXISTS
               (SELECT FROM load_people p WHERE 'H-' || p.unit = h.household_code)) THEN
        RAISE EXCEPTION 'Dùng DB thử tải riêng, không trộn dữ liệu với hộ hiện có';
    END IF;
END $$;

INSERT INTO apartments (code, address, floor, area_m2)
SELECT unit, 'Căn ' || unit || ', BlueMoon', floor_no, area
FROM load_people WHERE member_no = 0 ON CONFLICT (code) DO NOTHING;

INSERT INTO households (household_code)
SELECT 'H-' || unit FROM load_people WHERE member_no = 0
ON CONFLICT (household_code) DO NOTHING;

INSERT INTO apartment_occupancies (apartment_id, household_id, start_date)
SELECT a.id, h.id, DATE '2025-01-01'
FROM apartments a JOIN households h ON h.household_code = 'H-' || a.code
WHERE NOT EXISTS (SELECT FROM apartment_occupancies o
                  WHERE o.apartment_id = a.id AND o.household_id = h.id AND o.end_date IS NULL);

INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, relationship_to_head, is_head)
SELECT h.id, p.full_name, p.dob, p.gender, p.cccd, p.relation, p.member_no = 0
FROM load_people p JOIN households h ON h.household_code = 'H-' || p.unit
ON CONFLICT (cccd) WHERE cccd IS NOT NULL AND NOT is_deleted DO NOTHING;

INSERT INTO fee_types (code, name, fee_group, calc_method, unit_label)
VALUES ('LT_MANAGEMENT', 'Phí quản lý thử tải', 'MANAGEMENT', 'PER_M2', 'm2')
ON CONFLICT (code) DO NOTHING;
INSERT INTO fee_rates (fee_type_id, unit_price, effective_from)
SELECT id, 7000, DATE '2025-01-01' FROM fee_types WHERE code = 'LT_MANAGEMENT'
ON CONFLICT DO NOTHING;

DO $$
BEGIN
    IF (SELECT count(*) FROM residents WHERE NOT is_deleted) <> (SELECT count(*) FROM load_people)
       OR EXISTS (
           SELECT FROM load_people p
           JOIN households h ON h.household_code = 'H-' || p.unit
           LEFT JOIN residents r ON r.household_id = h.id AND r.cccd = p.cccd AND NOT r.is_deleted
           WHERE r.id IS NULL OR r.is_head <> (p.member_no = 0)
       ) THEN
        RAISE EXCEPTION 'Dữ liệu nhân khẩu hiện có không khớp bộ thử tải';
    END IF;
END $$;
ANALYZE apartments;
ANALYZE households;
ANALYZE residents;
ANALYZE apartment_occupancies;
COMMIT;""")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--households", type=int, default=1000, help="1–100000 households, 5 people each")
    args = parser.parse_args()
    if not 1 <= args.households <= 100000:
        parser.error("--households must be between 1 and 100000")
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    generate(args.households)
