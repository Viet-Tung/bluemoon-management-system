-- pgbench -n -c 20 -j 4 -t 50 -f database/tests/pgbench_search.sql
\set tower random(1, 5)
\set floor_no random(1, 20)
\set door random(1, 10)
SELECT household_code, head_name, member_count FROM v_household_overview
WHERE apartment_code = 'LT' || lpad(:tower::text, 3, '0') || '-' ||
      lpad(:floor_no::text, 2, '0') || lpad(:door::text, 2, '0');
