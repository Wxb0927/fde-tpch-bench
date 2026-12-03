#!/bin/bash
# Load TPC-H .tbl files into a PostgreSQL-wire database via COPY.
# Usage: load_tpch.sh <host> <port> <user> <db> <tbl_dir>
set -euo pipefail

HOST="${1:?host}"; PORT="${2:?port}"; USER="${3:?user}"; DB="${4:?db}"; TBLDIR="${5:?tbl_dir}"

PSQL="psql -h $HOST -p $PORT -U $USER -d $DB -v ON_ERROR_STOP=1 -q"

echo "[load] target=$USER@$HOST:$PORT/$DB tbl=$TBLDIR"

$PSQL -f "$(dirname "$0")/../sql/tpch/ddl.sql"

load_one() {
  local table="$1"
  local f="$TBLDIR/${table}.tbl"
  [ -f "$f" ] || { echo "[load] MISSING $f"; exit 1; }
  echo "[load] $table ..."
  $PSQL -c "\\copy $table FROM '$f' WITH (FORMAT text, DELIMITER '|', NULL '')"
}

load_one region
load_one nation
load_one part
load_one supplier
load_one partsupp
load_one customer
load_one orders
load_one lineitem

echo "[load] done, row counts:"
$PSQL -tc "
SELECT 'region', count(*) FROM region UNION ALL
SELECT 'nation', count(*) FROM nation UNION ALL
SELECT 'part', count(*) FROM part UNION ALL
SELECT 'supplier', count(*) FROM supplier UNION ALL
SELECT 'partsupp', count(*) FROM partsupp UNION ALL
SELECT 'customer', count(*) FROM customer UNION ALL
SELECT 'orders', count(*) FROM orders UNION ALL
SELECT 'lineitem', count(*) FROM lineitem
ORDER BY 1;"
