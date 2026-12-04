"""Regression: comparison sums must cover the identical query set.

Bug this locks in: with one-sided failures, independent sums fabricated a
winner (reproduced as an 11x false claim on a synthetic CSV).
"""
from __future__ import annotations

import csv
from pathlib import Path

from src.compare import compare_targets, render_comparison_markdown

COLS = [
    "query_id", "target", "round", "phase", "start_time", "end_time",
    "elapsed_ms", "success", "error_class", "error_message", "row_count",
]


def _row(q: str, target: str, ms: float | None, ok: bool) -> dict:
    return {
        "query_id": q, "target": target, "round": "1", "phase": "formal",
        "start_time": "t0", "end_time": "t1",
        "elapsed_ms": "" if ms is None else f"{ms}",
        "success": "true" if ok else "false",
        "error_class": "" if ok else "connection",
        "error_message": "" if ok else "boom",
        "row_count": "1" if ok else "",
    }


def _write(tmp_path: Path, rows: list[dict]) -> Path:
    p = tmp_path / "r.csv"
    with p.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(rows)
    return p


def test_one_sided_failure_not_counted_in_sums(tmp_path: Path):
    # A (baseline) has q1 only; B has q1+q2. Old bug: sum_b included q2 →
    # fabricated "B slower/faster" over different sets.
    rows = [
        _row("q1", "a", 100.0, True),
        _row("q1", "b", 100.0, True),
        _row("q2", "a", None, False),   # A fails q2
        _row("q2", "b", 1000.0, True),  # B succeeds q2
    ]
    csvp = _write(tmp_path, rows)
    diffs = compare_targets(csvp, "a", "b")
    md = render_comparison_markdown(diffs)

    # comparable set = only q1 → sums must be 100 vs 100, not 100 vs 1100
    assert "100.0 ms" in md
    assert "1100" not in md.split("合计")[1].split("中位数")[0] if "合计" in md else True
    assert "排除 1 条单边失败" in md
    # equal sums → 持平, no fabricated winner
    assert "持平" in md


def test_no_comparable_queries_refuses_conclusion(tmp_path: Path):
    rows = [
        _row("q1", "a", None, False),
        _row("q1", "b", 10.0, True),
    ]
    csvp = _write(tmp_path, rows)
    diffs = compare_targets(csvp, "a", "b")
    md = render_comparison_markdown(diffs)
    assert "无可比 query" in md
    assert "更快的是" not in md


def test_dual_success_sums_and_median(tmp_path: Path):
    rows = [
        _row("q1", "a", 100.0, True),
        _row("q1", "b", 200.0, True),
        _row("q2", "a", 300.0, True),
        _row("q2", "b", 100.0, True),
    ]
    csvp = _write(tmp_path, rows)
    md = render_comparison_markdown(compare_targets(csvp, "a", "b"))
    assert "400.0 ms" in md   # sum a
    assert "300.0 ms" in md   # sum b
    # ratios: 2.0 and 0.333 → median = (0.333+2.0)/2 ≈ 1.17
    assert "1.17x" in md
