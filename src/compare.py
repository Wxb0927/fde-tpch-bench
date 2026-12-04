"""Cross-target comparison derived only from formal-phase CSV rows.

Fairness contract: same runner, same SQL, same rounds/concurrency/timeout.
This module only reads the CSV — it never re-runs anything.
"""
from __future__ import annotations

import csv
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from .stats import compute_stats


@dataclass(frozen=True)
class QueryDiff:
    query_id: str
    target_a: str
    target_b: str
    avg_a: float
    avg_b: float
    p95_a: float
    p95_b: float
    ratio_b_over_a: float  # avg_b / avg_a  ( >1 => B slower )
    abs_diff_avg: float  # avg_b - avg_a
    success_a: bool
    success_b: bool


def _formal_rows(csv_path: Path) -> list[dict]:
    with csv_path.open(newline="", encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r["phase"] == "formal"]


def _group(rows: list[dict]) -> dict[tuple[str, str], list[dict]]:
    g: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for r in rows:
        g[(r["target"], r["query_id"])].append(r)
    return g


def compare_targets(csv_path: Path, target_a: str, target_b: str) -> list[QueryDiff]:
    """Return per-query diffs (sorted by query id). A = baseline, B = challenger."""
    rows = _formal_rows(csv_path)
    groups = _group(rows)
    query_ids = sorted({r["query_id"] for r in rows}, key=lambda q: (len(q), q))

    diffs: list[QueryDiff] = []
    for q in query_ids:
        ra = groups.get((target_a, q), [])
        rb = groups.get((target_b, q), [])
        dur_a = [float(r["elapsed_ms"]) for r in ra if r["success"] == "true"]
        dur_b = [float(r["elapsed_ms"]) for r in rb if r["success"] == "true"]
        # if one side has no formal attempts at all, skip (target missing)
        if not ra or not rb:
            continue
        sa = compute_stats(dur_a, attempts=len(ra)) if dur_a else None
        sb = compute_stats(dur_b, attempts=len(rb)) if dur_b else None
        avg_a = sa.avg if sa else float("nan")
        avg_b = sb.avg if sb else float("nan")
        p95_a = sa.p95 if sa else float("nan")
        p95_b = sb.p95 if sb else float("nan")
        if sa and sb and avg_a > 0:
            ratio = avg_b / avg_a
        else:
            ratio = float("nan")
        diffs.append(
            QueryDiff(
                query_id=q,
                target_a=target_a,
                target_b=target_b,
                avg_a=avg_a,
                avg_b=avg_b,
                p95_a=p95_a,
                p95_b=p95_b,
                ratio_b_over_a=ratio,
                abs_diff_avg=avg_b - avg_a,
                success_a=bool(dur_a),
                success_b=bool(dur_b),
            )
        )
    return diffs


def render_comparison_markdown(diffs: list[QueryDiff]) -> str:
    """Markdown section for the report. All numbers come from diffs (CSV-derived)."""
    if not diffs:
        return "### 双库对比\n\n_两个 target 没有可比的 formal 行。_\n"

    lines: list[str] = []
    a, b = diffs[0].target_a, diffs[0].target_b
    lines.append(f"### 4.5 双库对比：{b} vs {a}（formal，avg 延迟）")
    lines.append("")
    lines.append(f"> 公平性：同一 runner、同一批 SQL、同一组轮数/并发/超时。基线 = **{a}**。")
    lines.append("")
    lines.append(f"| query | avg {a} | avg {b} | ratio ({b}/{a}) | abs diff ms | notes |")
    lines.append("|---|---:|---:|---:|---:|---|")

    for d in diffs:
        notes = []
        if not d.success_a:
            notes.append(f"{a} failed")
        if not d.success_b:
            notes.append(f"{b} failed")
        if d.success_a and d.success_b and d.ratio_b_over_a == d.ratio_b_over_a:  # not NaN
            rtxt = f"{d.ratio_b_over_a:.2f}x"
        else:
            rtxt = "n/a"
        atxt = f"{d.avg_a:.1f}" if d.success_a else "fail"
        btxt = f"{d.avg_b:.1f}" if d.success_b else "fail"
        dtxt = f"{d.abs_diff_avg:.1f}" if d.success_a and d.success_b else "n/a"
        lines.append(f"| {d.query_id} | {atxt} | {btxt} | {rtxt} | {dtxt} | {'; '.join(notes)} |")

    lines.append("")
    # Direction-stable summary: raw sums + median of per-query ratios.
    # Sums MUST cover the identical query set on both sides — otherwise a
    # one-sided failure inflates/deflates a sum and fabricates a winner.
    comparable = [d for d in diffs if d.success_a and d.success_b]
    n_excluded = len(diffs) - len(comparable)
    ratios = sorted(
        d.ratio_b_over_a
        for d in comparable
        if d.ratio_b_over_a == d.ratio_b_over_a  # not NaN
    )
    if ratios:
        n = len(ratios)
        sum_a = sum(d.avg_a for d in comparable)
        sum_b = sum(d.avg_b for d in comparable)
        med = ratios[n // 2] if n % 2 else (ratios[n // 2 - 1] + ratios[n // 2]) / 2
        winner = a if sum_a < sum_b else b if sum_b < sum_a else None
        excl = f"（排除 {n_excluded} 条单边失败，不计入合计）" if n_excluded else ""
        lines.append(
            f"- **合计 avg 之和（{n} 条可比{excl}）**："
            f"{a} = **{sum_a:.1f} ms**，{b} = **{sum_b:.1f} ms**"
            + (f" → 合计更快的是 **{winner}**（{(max(sum_a, sum_b) / min(sum_a, sum_b)):.2f}x）" if winner else " → 持平")
        )
        lines.append(
            f"- **逐 query 比值（{b}/{a}）中位数 = {med:.2f}x**"
            f"（{n} 条；>1 表示 {b} 更慢）。中位数抗离群，"
            "算术均值会被个别慢查询主导，故不作头条。"
        )
        lines.append(
            "- 阅读顺序：先看合计（总工作量），再看中位数（典型 query），"
            "最后下钻逐 query 表找离群项；单次 run 结论只对本配置成立。"
        )
    elif n_excluded:
        lines.append(
            f"- 无可比 query（{n_excluded} 条均单边失败）——不输出合计/中位数结论。"
        )
    lines.append("")
    return "\n".join(lines) + "\n"
