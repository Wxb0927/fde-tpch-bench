# 作业补充评估材料（supplement.md）

> 与 [RFC.md](RFC.md) 同源、与 [report.md](report.md) 读数一致。本文按 HR 要求的三块组织：
> ①核心目标 ②关键判断（≥3，含「为什么 + 放弃了什么」）③验证场景（正常 / 异常 / 边界）。

---

## ① 本次作业的核心目标

题目的背景写得很清楚：FDE 的工作里，**性能测试、PoC 验证、竞品对比是常规动作**——客户问「你家数据库跑我们这批查询到底行不行」「比我们现在用的快多少」，这类问题不能靠口头保证，得靠一轮可复现的跑分给出证据。本工具本质上就是把这类现场问题固化成一个可以反复跑、可以交出去的交付物。

但真到现场，跑分工具最常死在两件事上：**一是数字口径不清**——只给一个均值，长尾被抹掉，客户拿第 95 分位的体感来对质就露馅；**二是结论不可复现**——这次跑比对手快、下次跑反而慢，说不清是真差异还是噪声。工具跑起来了不等于问题答了。

所以核心目标定为三件事：**用可复现的多轮基准，把「谁快、快多少、可信度如何」一次说清**。谁快是排序，快多少是差值，可信度是误差范围和样本披露——三问缺一个，给客户的就是半个结论。后面所有设计决策都从这条往下推：口径不严谨的统计不做，不可复现的参数不进默认值，说不清可信度的数字不进报告。

---

## ② 我做了哪些关键判断（5 条，每条：为什么这么选 + 放弃了什么）

### 判断一：统计口径放在第一优先级（p95 最近秩 + 样本披露）

**我选**：p95 用最近秩法——排序后取第 ⌈0.95×n⌉ 小的值，样本数 n 随数字一起披露；n < 20 时报告标注「样本不足，仅供参考」。默认预热 1 轮（不入统计）+ 正式 3 轮。

**我放弃了**：①线性插值（更平滑，但面试现场手算不出来，解释成本高）；②只报均值（均值掩盖长尾，跑分工具只报均值是耍流氓）；③正式 5 轮（样本更稳，但双库总时长翻倍，一周内不值）。

**为什么**：这把工具的第一属性是「尺子」，刻度必须能被验算。最近秩法我当场能用手算复核——测试里钉死了 n=20→第 19 小、n=66→第 63 小的 fixture。这也解释了为什么报告同时给 max：n=20 时单个排第 20 位的离群值不进 p95（rank=19），只看 p95 会漏掉尾巴，必须两列一起读。

### 判断二：单条失败默认继续，但留 fail_fast 开关

**我选**：默认记录 `error_class`（connection / timeout / syntax / other）后继续跑完本轮，报告如实呈现失败；配置里 `fail_fast: true` 时连接级失败立即非零退出（退出码 2）。

**我放弃了**：①纯 fail-fast（一条慢查询超时就整轮作废，拿不到全量对比数据）；②纯继续不设开关（环境挂了还傻跑完全部 query，浪费时间且掩盖问题）。

**为什么**：跑 benchmark 的常态是「个别查询出问题」，要的是全量数据；FDE 现场的常态是「环境根本没起来」，这时快速失败才是对的。两种现场都真实存在，所以做成开关而不是站队。两种态都在异常注入里实测过（见下节）。

### 判断三：对照库选 PostgreSQL，公平性靠「同」字实现

**我选**：第二库用 PostgreSQL 16。公平性不靠调参玄学，靠三个「同」：同一个 runner 进程、同一批 22 条 SQL、同一组轮数/并发/超时参数。索引也两边同款（4 个索引 + ANALYZE 一致）。环境差异如实写进报告。

**我放弃了**：①找真竞品（ClickHouse 等）——环境重、一周内引入的变量太多，对比结论反而站不住；②单库方案——题目明确要求双库对比，砍掉等于自废一块分。

**为什么**：对比的是「我这把尺子量出来的差」，不是「我精心调过的参」。换竞品只需改 config 的 DSN——这本身就是工具的设计目标。公平性代价也交底：索引是首轮超时后两边一起加的，不是裸库默认对比，已写进报告 Scope。

### 判断四：SF=1，规模差距写进限制而不是藏起来

**我选**：TPC-H scale factor = 1（8 表合计 8,661,245 行），报告限制说明明确写「官方报告常见 1 TB 口径，绝对值不可比；本报告只对同规模内相对差负责」。

**我放弃了**：①SF=10（灌数据 + 双库多轮的时间不可控）；②宣称对标官方 1 TB 报告（数字不同源，这么写就是无法证明的结论，题目明令禁止）。

**为什么**：一周的作业，可信的小规模 > 虚张声势的大规模。数据不够就如实降级说明，绝不静默填一个好看的数。

### 判断五：默认小并发，串行基线保留

**我选**：默认 `concurrency=4`（贴近真实负载；题目要求「并发数」可配但未指定档位），config 可调；串行（=1）作为基线档保留，可出「串行基线 vs 小并发」两组数。

**我放弃了**：①只做串行（题目要求并发数可配，只交串行覆盖不全）；②默认大并发（单机开太大互相干扰，对比数据反而脏）。

**为什么**：先把口径做对再谈快；并发是负载形态不是精度来源，默认值选贴近现场的 4，但一键可退回 1 做基线。

---

## ③ 我验证过的场景

### 正常场景（功能跑通）

**执行**：`uv run python main.py --config config.yaml` —— 双库 × 预热 1 + 正式 3 × Q1–Q22。

**验收读数**（出自 `results/results.csv`，报告第 4 节派生）：

| 项 | 值 |
|---|---|
| 总行数 | 176 = 22 query × 4 轮（1 预热 + 3 正式）× 2 库 |
| formal 尝试 | 132；warmup 44（不入统计） |
| formal 失败 | **0** |
| 双库对比 | 22/22 条可比；报告 4.5 节含逐 query 比值 + 合计/中位数双披露 |

**关键运行截图**（真实命令/文件输出渲染，已入库 `docs/screenshots/`；面试屏幕共享可直接打开 PNG，或现场复跑同款命令）：

| 截图文件 | 内容 | 看什么 |
|---|---|---|
| `docs/screenshots/01_pytest.png` | `uv run pytest -q` 真实输出 | **38 passed** |
| `docs/screenshots/02_report_compare.png` | report.md §4.5 双库对比 | 合计 87484 vs 22111 ms（ymatrix 快 3.96x）+ 中位数 1.15x 双披露 |
| `docs/screenshots/03_evidence.png` | `results/faults/evidence.json` | 五类主动构造异常全 PASS |
| `docs/screenshots/04_skip_run.png` | `main.py --skip-run` 真实输出 | 报告从 CSV 秒级重生成 |
| `docs/screenshots/05_csv_head.png` | `results/results.csv` 头部 | 11 列逐条留痕契约 + 总行数 |

（重新生成：`uv run python tools/make_screenshots.py`，内容取自当时真实输出。）

**运行形态**（示意，数字以本机 report 为准）：

```text
[runner] phase=warmup round=1 …  wrote 44 rows (0 failed)
[runner] phase=formal round=1 …  wrote 44 rows (0 failed)
[runner] phase=formal round=2 …  wrote 44 rows (0 failed)
[runner] phase=formal round=3 …  wrote 44 rows (0 failed)
[runner] done: 176 rows -> results\results.csv
[report] results\report.md
```

### 异常场景（我主动构造的五类，覆盖 HR 点名的写入失败 / 网络故障 / 数据不一致）

证据统一在 `results/faults/`（前五行对应 `evidence.json` 五项，各带真实 CSV 输出，全部 PASS）；末行「数据不一致」是灌数阶段的一致性门禁，实测读数见 `data_generator/README.md`。

| 场景 | 对应 HR 举例 | 构造方式 | 预期 → 实测 |
|---|---|---|---|
| **连接失败（默认继续）** | 网络波动 / 连不上 | DSN 指向未监听端口 59999，`fail_fast=false` | 记录 `error_class=connection` 后继续；22 行全失败但 **rc=0**，报告仍生成（`faults/connection_continue_report/report.md`）✅ |
| **连接失败（快速失败）** | 网络中断 | 同上，`fail_fast=true` | 写 1 行后 **rc=2** 立即中止，不跑完剩余 query ✅ |
| **超时中断** | 网络抖动 / 下游变慢 | `timeout_seconds=2` + `SELECT pg_sleep(5)`，对照组用快查询 q19 | q98 → `error_class=timeout`；同轮 **q19 成功（199.8ms）**，单条超时不拖死整轮，rc=0 ✅ |
| **SQL 执行失败**（类比写入/执行报错） | 写入失败 | 注入 `SELECT * FROM no_such_table_xyz` | 该条 → `syntax`（UndefinedTable），同轮 q1 **成功不被污染** ✅ |
| **非法配置拒绝** | —（防御性） | `rounds=0` / `concurrency=0` / 空 SQL 目录 | 三个全部 `ConfigError` 可读报错，不静默用默认值 ✅ |
| **数据不一致门禁** | **数据不一致** | 灌库后跨库行数对账：8 表必须 == SF=1 期望 && YMatrix == PostgreSQL，任一不符**禁止进入基准** | 实测 RECONCILE PASS（8/8 表三列全等）；门禁脚本逻辑在 `data_generator/README.md` 第 5 节，对账不过 D2 不开工 ✅ |

**过程中修过的一个测试设计错误（如实记录）**：超时注入第一版对照组误用 q1（本身约 2s），`timeout=1` 把对照一起杀掉——是测试设计错了不是实现错了；改为 q19（约 200ms）+ timeout=2 才真正验证出「单条超时不污染整轮」。

### 边界条件

| 边界 | 处理方式 | 验证 |
|---|---|---|
| **n < 20 样本不足** | 每行标注「样本不足 (n<20)，仅供参考」；默认 3 正式轮 → n=3，全部带标 | pytest fixture + 报告 4.2 节实见 ✅ |
| **p95 的 n=20 单离群边界** | 最近秩 rank=19，第 20 位离群值不进 p95——显式测试钉死，故报告同时给 max | `test_p95_n20_boundary_single_outlier_not_included` ✅ |
| **预热轮不入统计** | CSV `phase` 区分 warmup/formal；report 只读 formal | 正常场景 44 行 warmup 被排除 ✅ |
| **空 SQL 目录 / rounds=0 / concurrency=0** | 配置层 fail-fast 拒绝 | 见异常表「非法配置」✅ |
| **0 行结果集** | 仍计成功，`row_count` 单独记录；成功率按尝试次数算 | 代码路径 + 分类测试覆盖 ✅ |
| **avg 被长尾稀释** | p95 与 avg 必须不等价的测试（长尾 fixture） | `test_avg_is_not_p95_when_long_tail` ✅ |

### 能失败（变异）实测——证明测试本身是活的

| 变异 | 结果 |
|---|---|
| 把 p95 实现改成 avg | **8 failed**（转红）✅ |
| 把 connection 分类改成一律 other | **2 failed**（转红）✅ |
| 还原源码 | **38 passed**（转绿）✅ |

---

## 附：交付物索引

| 交付 | 路径 |
|---|---|
| 可运行代码 | `src/` + `main.py` |
| 配置样例 | `config.example.yaml` |
| 数据生成方式 | `data_generator/README.md` + `sql/tpch/ddl.sql` |
| 运行结果 | `results/results.csv`、`results/report.md` |
| 测试与验证 | `tests/`（38 passed）、`results/faults/evidence.json` |
| 完整报告 | [report.md](report.md)（六章） |
| AI 使用说明 | [ai_usage.md](ai_usage.md) |
| 设计笔记 | [RFC.md](RFC.md) |
