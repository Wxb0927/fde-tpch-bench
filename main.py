#!/usr/bin/env python3
"""CLI entry: run benchmark then derive report.

Usage:
  uv run python main.py --config config.yaml [--csv PATH] [--report-dir DIR]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from src.compare import compare_targets, render_comparison_markdown
from src.config import ConfigError, load_config
from src.report_gen import generate_report
from src.runner import run_benchmark


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="TPC-H dual-DB benchmark runner")
    ap.add_argument("--config", required=True, help="path to config YAML")
    ap.add_argument("--csv", default=None, help="output CSV path (default: <output_dir>/results.csv)")
    ap.add_argument("--report-dir", default=None, help="report output dir (default: config.output_dir)")
    ap.add_argument("--skip-run", action="store_true", help="only regenerate report from existing CSV")
    args = ap.parse_args(argv)

    try:
        cfg = load_config(args.config)
    except ConfigError as e:
        print(f"[config] {e}", file=sys.stderr)
        return 1

    csv_path = Path(args.csv) if args.csv else cfg.output_dir / "results.csv"
    report_dir = Path(args.report_dir) if args.report_dir else cfg.output_dir

    if not args.skip_run:
        rc = run_benchmark(cfg, csv_path)
        if rc != 0:
            return rc

    if not csv_path.is_file():
        print(f"[report] CSV not found: {csv_path}", file=sys.stderr)
        return 1

    note = (
        f"targets={', '.join(t.name for t in cfg.targets)}; "
        f"warmup={cfg.warmup_rounds} rounds={cfg.rounds} "
        f"concurrency={cfg.concurrency} timeout={cfg.timeout_seconds}s "
        f"fail_fast={cfg.fail_fast}"
    )
    if args.skip_run:
        note += "（--skip-run：参数横幅来自当前 config，测量数字来自既有 CSV；若 config 已改，横幅可能与当初实跑参数不同）"
    report = generate_report(csv_path, report_dir, config_note=note)
    print(f"[report] {report}")

    # also print comparison summary to stdout (same stable order as report_gen)
    if len(cfg.targets) == 2:
        names = sorted(t.name for t in cfg.targets)
        diffs = compare_targets(csv_path, names[0], names[1])
        print(render_comparison_markdown(diffs))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
