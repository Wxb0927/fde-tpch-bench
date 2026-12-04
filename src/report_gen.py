"""Derive report.md strictly from the results CSV.

Structure follows the assignment spec (six sections):
  1 方案设计 / 2 实现说明 / 3 测试过程 / 4 测试结果 / 5 问题和风险 / 6 后续改进方向

Rule: every measured number in this file is computed from CSV rows here.
Narrative sections (1,2,3,5,6) describe design and process only — no
hand-written latency figures. Section 4 carries all derived tables.
"""
from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path

from .stats import SAMPLE_INSUFFICIENT_N, compute_stats

REPORT_NAME = "report.md"


def _read_rows(csv_path: Path) -> list[dict]:
    with csv_path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def generate_report(csv_path: Path, output_dir: Path, config_note: str = "") -> Path:
    rows = _read_rows(csv_path)
    formal = [r for r in rows if r["phase"] == "formal"]
    warmup = [r for r in rows if r["phase"] == "warmup"]

    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for r in formal:
        groups[(r["target"], r["query_id"])].append(r)

    targets = sorted({r["target"] for r in formal})
    query_ids = sorted({r["query_id"] for r in formal}, key=lambda q: (len(q), q))

    n_formal = len(formal)
    n_warmup = len(warmup)
    n_fail = sum(1 for r in formal if r["success"] == "false")

    lines: list[str] = []
    lines.append("# TPC-H 双库基准测试报告")
    lines.append("")
    lines.append(f"> 本文档第 4 节的全部测量数字由 `{csv_path.name}` 派生"
                 "（`src/report_gen.py` 生成），禁止手改数字。")
    lines.append("")
    if config_note:
        lines.append(f"> 运行参数：{config_note}")
        lines.append("")

    # ---- 1 方案设计 ----
    lines.append("## 1. 方案设计")
    lines.append("")
    lines.append("目标是回答三个问题：**谁快、快多少、可信度如何**。"
                 "为此把工具的第一设计目标定为统计口径严谨，其余决策都是它的下位：")
    lines.append("")
    lines.append("- **配置驱动**：连接、SQL 目录、轮数、并发、预热、超时、fail_fast 全部在 "
                 "`config.yaml`，代码里不藏数字相关的默认魔法。")
    lines.append("- **同 runner 三同公平性**：两套数据库共用同一个执行器、同一批 SQL、"
                 "同一组轮数/并发/超时参数，只允许 DSN 不同。")
    lines.append("- **多轮 + 预热分离**：预热轮执行但不入统计；正式轮逐条留痕。")
    lines.append("- **p95 最近秩法**：排序后取第 ⌈0.95×n⌉ 小的值，样本数 n 随数字披露；"
                 f"n < {SAMPLE_INSUFFICIENT_N} 标注样本不足。该定义可手算复核。")
    lines.append("- **失败可诊断不静默**：单条失败记录 `error_class` 后默认继续；"
                 "`fail_fast=true` 时连接级失败以退出码 2 止损"
                 "（best-effort：在途查询跑完，见第 5 节第 8 条）。")
    lines.append("- **报告数字单一出处**：Markdown 报告只从 CSV 派生，禁止手写测量值。")
    lines.append("")
    lines.append("明确不做（Non-goals）：TPC-C（题目允许作扩展说明）、EXPLAIN 计划分析"
                 "（题目只要 Top 慢 SQL 排序）、可视化界面（交付物是 CSV+Markdown）、"
                 "重型框架/ORM（psycopg2 + 标准库 + PyYAML 足够）。")
    lines.append("")

    # ---- 2 实现说明 ----
    lines.append("## 2. 实现说明")
    lines.append("")
    lines.append("| 模块 | 职责 |")
    lines.append("|---|---|")
    lines.append("| `src/config.py` | 加载 YAML + fail-fast 校验（rounds/concurrency/sql_dir/targets/DSN 形态） |")
    lines.append("| `src/db.py` | 执行单条 SQL，异常分类为固定词表 connection/timeout/syntax/other |")
    lines.append("| `src/runner.py` | 预热+正式轮调度、线程池并发、逐条写 CSV（固定 11 列契约） |")
    lines.append("| `src/stats.py` | avg/min/max/p95 最近秩 + 成功率 + 样本不足标志 |")
    lines.append("| `src/compare.py` | 双库逐 query 比值与绝对差，只读 CSV 不重跑 |")
    lines.append("| `src/report_gen.py` | 六章报告，第 4 节表格全部由 CSV 计算 |")
    lines.append("| `main.py` | CLI：run → report 一键 |")
    lines.append("")
    lines.append("数据链路：官方 TPC-H dbgen（SF=1）生成 8 张表 → 两库同 DDL + 同索引 + ANALYZE → "
                 "行数对账通过后才进入基准。查询为 qgen 默认替换参数生成的 Q1–Q22。")
    lines.append("")

    # ---- 3 测试过程 ----
    lines.append("## 3. 测试过程")
    lines.append("")
    lines.append("三层验证，先闭环再补全（与设计笔记一致）：")
    lines.append("")
    lines.append("1. **单元/契约测试（pytest）**：p95 手算 fixture（n=20→第19、n=66→第63、"
                 "n=3→max、乱序、长尾 avg≠p95、n=20 单离群边界）、失败分类词表覆盖、"
                 "配置非法值拒绝矩阵。")
    lines.append("2. **能失败（变异）实测**：把 p95 实现改成 avg → 测试套件转红；"
                 "把 connection 分类改成一律 other → 转红；还原后全绿。"
                 "（「证明测试能失败的工具自己报出错数，比没测更糟」——变异必须真跑。）")
    lines.append("3. **主动构造异常（证据在 `results/faults/`）**：")
    lines.append("   - 连接失败：改错端口；`fail_fast=false` 记录后继续且报告照出，"
                 "`fail_fast=true` 以退出码 2 止损（best-effort，见第 5 节第 8 条）；")
    lines.append("   - 超时：`pg_sleep` 超过 `timeout_seconds`，快查询对照组不受污染；")
    lines.append("   - 语法错误：注入坏 SQL，仅该条记 `syntax`，同轮好查询成功；")
    lines.append("   - 非法配置：rounds=0 / concurrency=0 / 空 SQL 目录 → 可读错误拒绝。")
    lines.append("")
    lines.append("边界条件：预热轮不入任何统计；n<20 披露样本不足；0 行结果集仍计成功"
                 "（`row_count` 单独记录，成功率按尝试次数算）。")
    lines.append("")

    # ---- 4 测试结果（全部派生） ----
    lines.append("## 4. 测试结果")
    lines.append("")
    lines.append(f"- formal 尝试：**{n_formal}**（排除 warmup：{n_warmup}）")
    lines.append(f"- formal 失败：**{n_fail}**")
    lines.append(f"- targets：{', '.join(targets)}；queries：{len(query_ids)}")
    lines.append("")

    # Scope / fairness declaration (static run facts, not measurements)
    lines.append("### 4.0 运行范围与公平性声明（Scope）")
    lines.append("")
    lines.append("- **规模：TPC-H SF=1**（8 表合计 8,661,245 行，约 1 GB）。"
                 "官方厂商报告常见 1 TB 口径——绝对耗时**不可**与之对比；"
                 "本报告只声明同数据集、同机器内的相对差。")
    lines.append("- **两库同 schema、同 4 索引 + ANALYZE**："
                 "`lineitem(l_partkey)`、`lineitem(l_orderkey)`、"
                 "`orders(o_custkey)`、`supplier(s_nationkey)`。"
                 "首轮无索引时 q17/q20/q21 相关子计划超时，两库**同时**加同款索引后才记录正式数据——"
                 "这是调过的配置，不是裸库默认对比。")
    lines.append("- **单机 Docker**：无网络跳数、无鉴权开销、无集群扩缩；"
                 "双库共享同一主机资源（见第 5 节干扰披露）。")
    lines.append("- 预热轮执行但不计入本节任何统计。")
    lines.append("")

    # failure breakdown
    if n_fail:
        by_class: dict[str, int] = defaultdict(int)
        for r in formal:
            if r["success"] == "false":
                by_class[r["error_class"] or "unknown"] += 1
        lines.append("### 4.1 formal 失败分类")
        lines.append("")
        lines.append("| error_class | count |")
        lines.append("|---|---:|")
        for cls, cnt in sorted(by_class.items(), key=lambda x: -x[1]):
            lines.append(f"| {cls} | {cnt} |")
        lines.append("")
    else:
        lines.append("### 4.1 formal 失败分类")
        lines.append("")
        lines.append(f"本次正式轮 **0 失败**（{n_formal} 条尝试全部成功）。")
        lines.append("")

    # per-target per-query stats
    lines.append("### 4.2 逐 query 延迟（formal，ms）")
    lines.append("")
    for t in targets:
        lines.append(f"#### target: {t}")
        lines.append("")
        lines.append("| query | n | avg | min | max | p95 | success_rate | note |")
        lines.append("|---|---:|---:|---:|---:|---:|---:|---|")
        for q in query_ids:
            attempts = groups.get((t, q), [])
            if not attempts:
                continue
            durations = [float(r["elapsed_ms"]) for r in attempts if r["success"] == "true"]
            st = compute_stats(durations, attempts=len(attempts))
            note = ""
            if st.sample_insufficient:
                note = f"样本不足 (n<{SAMPLE_INSUFFICIENT_N})，仅供参考"
            if st.n == 0:
                # undefined timings must not render as 0.0 ("instant")
                lines.append(
                    f"| {q} | 0 |  |  |  |  | {st.success_rate:.2%} | "
                    f"全部失败，无耗时样本 |"
                )
            else:
                if st.sample_insufficient:
                    note = f"样本不足 (n<{SAMPLE_INSUFFICIENT_N})，仅供参考"
                lines.append(
                    f"| {q} | {st.n} | {st.avg:.1f} | {st.min:.1f} | {st.max:.1f} "
                    f"| {st.p95:.1f} | {st.success_rate:.2%} | {note} |"
                )
        lines.append("")

    # totals
    lines.append("### 4.3 各 target 合计（per-query avg 之和，formal）")
    lines.append("")
    lines.append("| target | sum_avg_ms | queries_with_sample |")
    lines.append("|---|---:|---:|")
    for t in targets:
        total = 0.0
        with_sample = 0
        for q in query_ids:
            attempts = groups.get((t, q), [])
            durations = [float(r["elapsed_ms"]) for r in attempts if r["success"] == "true"]
            if durations:
                st = compute_stats(durations, attempts=len(attempts))
                total += st.avg
                with_sample += 1
        lines.append(f"| {t} | {total:.1f} | {with_sample} |")
    lines.append("")

    # top slow
    lines.append("### 4.4 Top 慢查询（取各 target 中最差 avg，formal）")
    lines.append("")
    per_q_avg: list[tuple[str, float]] = []
    for q in query_ids:
        worst = 0.0
        for t in targets:
            attempts = groups.get((t, q), [])
            durations = [float(r["elapsed_ms"]) for r in attempts if r["success"] == "true"]
            if durations:
                st = compute_stats(durations, attempts=len(attempts))
                worst = max(worst, st.avg)
        if worst > 0:
            per_q_avg.append((q, worst))
    per_q_avg.sort(key=lambda x: -x[1])
    lines.append("| rank | query | avg_ms（最差 target） |")
    lines.append("|---:|---|---:|")
    for i, (q, v) in enumerate(per_q_avg[:10], 1):
        lines.append(f"| {i} | {q} | {v:.1f} |")
    lines.append("")

    # comparison
    if len(targets) == 2:
        from .compare import compare_targets, render_comparison_markdown

        diffs = compare_targets(csv_path, targets[0], targets[1])
        lines.append(render_comparison_markdown(diffs).rstrip())
        lines.append("")
    elif len(targets) > 2:
        lines.append("_双库对比表按恰好 2 个 target 生成；当前 "
                     f"{len(targets)} 个，见上方分 target 表。_")
        lines.append("")

    # ---- 5 问题和风险 ----
    lines.append("## 5. 问题和风险")
    lines.append("")
    lines.append("开发与联调中真实遇到、已处理或仍需披露的问题：")
    lines.append("")
    lines.append("1. **关联子计划爆炸（已处理）**：首轮无索引时 q17/q20/q21 超时——"
                 "相关子查询对每个外层行全表扫 lineitem。两库加同款索引 + ANALYZE 后恢复"
                 "（索引清单见 4.0 Scope）。**公平性代价**：索引是"
                 "调过的配置，已如实写明，不是「默认裸库」对比。")
    lines.append("2. **SQL 方言残留（已处理）**：qgen 默认 ORACLE 方言会产出 `rownum` 尾巴、"
                 "`interval 'x' day (3)` 精度后缀 PG 不认——生成后统一剥离并用正则复检。")
    lines.append("3. **连接层环境差异（已处理）**：Docker NAT 下客户端 IP 不是 127.0.0.1，"
                 "YMatrix `pg_hba` 需显式放行网段；两库统一密码与 DSN 形态。")
    lines.append("4. **样本量边界（披露）**：默认 3 个正式轮 ⇒ 每 query 每库 n=3 < "
                 f"{SAMPLE_INSUFFICIENT_N}，报告逐行标注样本不足；p95 在小样本下"
                 "接近 max，解读时必须看 n。")
    lines.append("5. **单机单容器（披露）**：无网络跳数、无鉴权开销、无集群扩缩——"
                 "结论只对本机本配置成立，不能外推生产容量。")
    lines.append("6. **单次运行噪声（披露）**：对比表是单次 run 的 formal 均值；"
                 "q2/q20 等离群项会主导合计差，解读应同时看逐 query 表与中位数形态。")
    lines.append("7. **双库同机并发干扰（披露）**：runner 用同一个线程池，"
                 "两库查询在同一主机上**同时**执行、共享 CPU/IO——"
                 "偏置方向不明确但存在；严格公平可改为按 target 分 phase 串行执行（改进项）。")
    lines.append("8. **fail_fast 是 best-effort（披露）**：连接级失败触发后，"
                 "已在途的查询会跑完才退出，已产生但未写出的行可能不落盘——"
                 "它是「止损开关」不是「即时 kill」。")
    lines.append("")

    # ---- 6 后续改进方向 ----
    lines.append("## 6. 后续改进方向")
    lines.append("")
    lines.append("- **增加正式轮数或重复 run**，让每 query 样本达到可报 p95 的量级，"
                 "并输出置信区间而非单点。")
    lines.append("- **对照库可插拔**：config 增加第三个 target 即可扩竞品；对比表改为"
                 "多列泛化。")
    lines.append("- **TPC-C 命令包装**（题目允许的扩展位）：同一套 runner 包一层事务脚本。")
    lines.append("- **失败注入进 CI**：`results/faults/evidence.json` 的断言并入 pytest，"
                 "防止分类词表回归。")
    lines.append("- **EXPLAIN 抓取开关**（非默认）：对 Top 慢 SQL 可选存计划，"
                 "回答「为什么慢」而不只「多慢」。")
    lines.append("- **资源画像**：并行轮次记录 CPU/IO，区分「库慢」与「机器抢资源」。")
    lines.append("")

    out = output_dir / REPORT_NAME
    out.parent.mkdir(parents=True, exist_ok=True)
    text = "\n".join(lines) + "\n"
    out.write_text(text, encoding="utf-8")

    # Keep root report.md in sync ONLY for the main results report —
    # fault-injection reports (other output dirs) must not clobber it.
    root = Path(__file__).resolve().parent.parent
    if out.resolve() == (root / "results" / REPORT_NAME).resolve():
        (root / REPORT_NAME).write_text(text, encoding="utf-8")
    return out
