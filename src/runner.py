"""Benchmark runner: warmup + formal rounds -> one CSV row per attempt.

CSV columns (fixed contract, report_gen depends on them):
  query_id, target, round, phase, start_time, end_time, elapsed_ms,
  success, error_class, error_message, row_count
phase = warmup | formal
"""
from __future__ import annotations

import csv
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

from .config import Config
from .db import load_sql_files, run_query

CSV_COLUMNS = [
    "query_id",
    "target",
    "round",
    "phase",
    "start_time",
    "end_time",
    "elapsed_ms",
    "success",
    "error_class",
    "error_message",
    "row_count",
]


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def _run_one(
    query_id: str, sql: str, target_name: str, dsn: str, round_no: int, phase: str, timeout: float
) -> dict:
    start = time.perf_counter()
    start_wall = time.time()
    outcome = run_query(dsn, sql, timeout)
    end_wall = time.time()
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    return {
        "query_id": query_id,
        "target": target_name,
        "round": round_no,
        "phase": phase,
        "start_time": _iso(start_wall),
        "end_time": _iso(end_wall),
        "elapsed_ms": f"{elapsed_ms:.3f}",
        "success": "true" if outcome.success else "false",
        "error_class": outcome.error_class or "",
        "error_message": (outcome.error_message or "").replace("\n", " ")[:500],
        "row_count": "" if outcome.row_count is None else str(outcome.row_count),
    }


def run_benchmark(cfg: Config, csv_path: Path) -> int:
    """Execute warmup + formal rounds for all targets. Returns process exit code.

    Exit codes: 0 = completed (failures may still be recorded in CSV),
                2 = connection error while fail_fast=true,
                1 = config/setup error.
    """
    sql_files = load_sql_files(cfg.sql_dir)
    if not sql_files:
        print(f"[runner] no q*.sql in {cfg.sql_dir}", file=sys.stderr)
        return 1

    # preload SQL text once
    queries: list[tuple[str, str]] = [(qid, p.read_text(encoding="utf-8")) for qid, p in sql_files]

    csv_path.parent.mkdir(parents=True, exist_ok=True)
    # write header first so a crash still leaves a valid CSV
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        writer.writeheader()

    total_rows = 0
    connection_abort = False

    def execute_phase(phase: str, round_no: int) -> list[dict]:
        nonlocal connection_abort
        rows: list[dict] = []
        # build job list
        jobs: list[tuple[str, str, str, str]] = []  # qid, sql, target, dsn
        for t in cfg.targets:
            for qid, sql in queries:
                jobs.append((qid, sql, t.name, t.dsn))

        def job(item: tuple[str, str, str, str]) -> dict:
            qid, sql, tname, dsn = item
            return _run_one(qid, sql, tname, dsn, round_no, phase, cfg.timeout_seconds)

        workers = max(1, cfg.concurrency)
        with ThreadPoolExecutor(max_workers=workers) as ex:
            futures = [ex.submit(job, j) for j in jobs]
            for fut in as_completed(futures):
                row = fut.result()
                rows.append(row)
                if (
                    row["success"] == "false"
                    and row["error_class"] == "connection"
                    and cfg.fail_fast
                ):
                    connection_abort = True
                    # cancel remaining — best effort
                    for pending in futures:
                        pending.cancel()
                    break
        return rows

    phases: list[tuple[str, int]] = []
    for w in range(1, cfg.warmup_rounds + 1):
        phases.append(("warmup", w))
    for r in range(1, cfg.rounds + 1):
        phases.append(("formal", r))

    with csv_path.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        for phase, round_no in phases:
            print(f"[runner] phase={phase} round={round_no} …", flush=True)
            rows = execute_phase(phase, round_no)
            for row in rows:
                writer.writerow(row)
            total_rows += rows and len(rows) or 0
            f.flush()
            n_fail = sum(1 for r in rows if r["success"] == "false")
            print(f"[runner]   wrote {len(rows)} rows ({n_fail} failed)", flush=True)
            if connection_abort:
                print("[runner] fail_fast: aborting on connection error", file=sys.stderr)
                return 2

    print(f"[runner] done: {total_rows} rows -> {csv_path}")
    return 0
