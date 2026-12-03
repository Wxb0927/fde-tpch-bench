#!/bin/bash
# Row-count reconciliation between two databases (YMatrix vs PostgreSQL).
# Expected SF=1 row counts are fixed; any mismatch => exit 1.
# Usage: reconcile_rows.sh <host1> <port1> <user1> <db1> <host2> <port2> <user2> <db2>
set -euo pipefail

A_HOST="${1:?}"; A_PORT="${2:?}"; A_USER="${3:?}"; A_DB="${4:?}"
B_HOST="${5:?}"; B_PORT="${6:?}"; B_USER="${7:?}"; B_DB="${8:?}"

# SF=1 canonical counts (dbgen 2.14.0)
declare -A EXPECT=(
  [region]=5 [nation]=25 [part]=200000 [supplier]=10000
  [partsupp]=800000 [customer]=150000 [orders]=1500000 [lineitem]=6001215
)

count_sql() {
  local h="$1" p="$2" u="$3" d="$4"
  psql -h "$h" -p "$p" -U "$u" -d "$d" -At -F',' -c "
    SELECT 'region', count(*) FROM region UNION ALL
    SELECT 'nation', count(*) FROM nation UNION ALL
    SELECT 'part', count(*) FROM part UNION ALL
    SELECT 'supplier', count(*) FROM supplier UNION ALL
    SELECT 'partsupp', count(*) FROM partsupp UNION ALL
    SELECT 'customer', count(*) FROM customer UNION ALL
    SELECT 'orders', count(*) FROM orders UNION ALL
    SELECT 'lineitem', count(*) FROM lineitem
    ORDER BY 1;"
}

echo "[reconcile] A=$A_USER@$A_HOST:$A_PORT/$A_DB"
echo "[reconcile] B=$B_USER@$B_HOST:$B_PORT/$B_DB"

A_OUT=$(count_sql "$A_HOST" "$A_PORT" "$A_USER" "$A_DB")
B_OUT=$(count_sql "$B_HOST" "$B_PORT" "$B_USER" "$B_DB")

FAIL=0
while IFS=',' read -r table cnt; do
  exp="${EXPECT[$table]}"
  a=$(echo "$A_OUT" | awk -F',' -v t="$table" '$1==t{print $2}')
  b=$(echo "$B_OUT" | awk -F',' -v t="$table" '$1==t{print $2}')
  ok="OK"
  if [ "$a" != "$exp" ] || [ "$b" != "$exp" ] || [ "$a" != "$b" ]; then
    ok="MISMATCH"; FAIL=1
  fi
  printf '  %-10s expected=%-9s A=%-9s B=%-9s %s\n' "$table" "$exp" "$a" "$b" "$ok"
done <<< "$(printf '%s\n' "${!EXPECT[@]}" | sort | while read t; do echo "$t,${EXPECT[$t]}"; done)"

if [ "$FAIL" -ne 0 ]; then
  echo "[reconcile] FAIL"
  exit 1
fi
echo "[reconcile] ALL MATCH (8/8 tables, both DBs == SF=1 expected)"
