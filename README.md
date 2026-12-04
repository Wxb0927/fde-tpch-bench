# TPC-H 双库基准执行与汇总工具

配置驱动的 TPC-H Q1–Q22 执行器：同一 runner 对比 **YMatrix 5.2.1 community** 与 **PostgreSQL 16**，多轮统计（avg/min/max/**p95 最近秩**/成功率），逐条留痕 CSV，Markdown 报告全部由 CSV 派生。

核心目标一句话：**用可复现的多轮基准，把「谁快、快多少、可信度如何」一次说清。** 设计取舍详见 [RFC.md](RFC.md)，完整测试数据见 [report.md](report.md)。

## 1. 项目目标

- 回答三问：谁快（排序）、快多少（比值/绝对差）、可信度如何（样本数披露 + 可手算的 p95 + 失败分类）。
- 公平性靠三个「同」：同 runner、同一批 SQL、同一组参数；只允许 DSN 不同。
- 报告数字单一出处：`report.md` 第 4 节全部由 `results/results.csv` 经 `src/report_gen.py` 计算，禁止手改。

## 2. 环境依赖

| 依赖 | 版本 / 说明 |
|---|---|
| Python | ≥ 3.11（本项目用 uv 管理，自带 CPython 3.11） |
| uv | 项目与依赖执行入口（`uv sync` / `uv run`） |
| Docker Desktop | 运行 YMatrix 与 PostgreSQL 容器 |
| YMatrix 5.2.1 community | 容器 `ymatrix`，宿主机端口 **5434** → 容器 5432 |
| PostgreSQL 16 | 容器 `tpch-pg16`，宿主机端口 **5433** |
| **YMatrix 安装包（.deb，约 364 MB）** | **不入 git**（见 `.gitignore`）。需放入 `packages/matrixdb5_5.2.1+community-1_amd64.deb` 才能构建 ymatrix 镜像——来源见下方安装步骤 |
| TPC-H 数据 | SF=1，由 `data_generator` 说明的 dbgen 流程生成（8 表 8,661,245 行） |

Python 包与选型理由：`psycopg2-binary`（PostgreSQL 协议原生驱动，无 ORM 黑盒，超时/错误码可控）、`PyYAML`（标准配置格式，零代码生成）、`uv`（锁版本 + 依赖可复现）、Docker Compose（两库环境一键一致）。开发用 `pytest`（见 `pyproject.toml`）。

## 3. 安装步骤

```bash
# 0) 前置：把 YMatrix 安装包放进 packages/（不入 git，约 364 MB）
#    - 来源 A：作业方（HR）提供的下载链接（有时效，失效需重新取）
#    - 来源 B：已有副本的机器 scp 过来
#    文件名必须为：packages/matrixdb5_5.2.1+community-1_amd64.deb
#    （可用 md5sum 核验；本仓库开发时该包 MD5 与发放方一致）
ls packages/*.deb   # 确认存在

# 1) 起两库（在仓库根目录；首次会构建 ymatrix 镜像，约 5-10 分钟）
docker compose up -d

# 2) 装 Python 依赖
uv sync
# 可选：把 uv 缓存钉到非系统盘（如 Linux 下想避开 / 分区）
#   在 ~/.config/uv/uv.toml 写 cache-dir = "/path/to/cache"

# 3) 首次需要 TPC-H 数据时：按 data_generator/README.md 生成并灌入两库，
#    然后跑行数对账（8 表 == SF=1 期望 == 两库互等）通过后再基准。
```

**无 .deb 的快速体验路径**（只看工具与报告，不起 YMatrix）：

```bash
docker compose up -d postgres   # 只起对照库
uv sync
uv run pytest -q
uv run python main.py --config config.yaml --skip-run   # 用入库 CSV 重生成报告，无需数据库
```

数据库侧初始化（容器内一次）与索引清单见 [report.md](report.md) **4.0 Scope** 与第 5 节——两库必须同索引 + `ANALYZE` 后才可对比。

## 4. 配置说明

复制 `config.example.yaml` 为 `config.yaml`，所有影响数字的旋钮都在这里：

| 键 | 含义 | 默认 |
|---|---|---|
| `sql_dir` | 含 `q1.sql`…`q22.sql` 的目录 | `sql/tpch` |
| `output_dir` | CSV 与报告输出目录 | `results` |
| `warmup_rounds` | 预热轮（执行但**不入统计**） | `1` |
| `rounds` | 正式轮数（每 query 每库样本 = rounds） | `3` |
| `concurrency` | 单轮内并行 query 数；`1` = 串行基线 | `4` |
| `fail_fast` | `false`=记录失败继续；`true`=连接错误以退出码 2 止损（best-effort，见 report §5） | `false` |
| `timeout_seconds` | 单条 SQL 超时 | `60` |
| `targets[].name/dsn` | 对比目标；libpq key=value 连接串 | 见 example |

配置非法（`rounds=0`、`concurrency=0`、空 `sql_dir`、缺 host/user/dbname 等）会 **fail-fast** 报可读错误，不会静默用默认值。

## 5. 运行方式

```bash
# 完整跑：执行基准 → 生成 results/report.md（含双库对比）
uv run python main.py --config config.yaml

# 只从已有 CSV 重新生成报告（不重跑）
uv run python main.py --config config.yaml --skip-run

# 测试（含 p95 手算 fixture、分类词表、配置拒绝矩阵）
uv run pytest -q --basetemp=.tmp/pytest
```

产物：

- `results/results.csv` — 逐条留痕（11 列契约：`query_id,target,round,phase,start_time,end_time,elapsed_ms,success,error_class,error_message,row_count`）
- `results/report.md` / 根目录 [report.md](report.md) — 六章报告（方案设计→后续改进）
- `results/faults/` — 四类异常注入的真实证据（CSV + `evidence.json`）

## 6. 示例输出

一次完整运行的形状（数字以你本机 report 为准，此处只示意结构）：

```text
[runner] phase=warmup round=1 …
[runner]   wrote 44 rows (0 failed)
[runner] phase=formal round=1 …
[runner]   wrote 44 rows (0 failed)
...
[runner] done: 176 rows -> results\results.csv
[report] results\report.md
```

报告第 4.5 节为双库对比表（逐 query avg / ratio / 绝对差）+ 合计与中位数汇总；第 4.2 节为每库每 query 的 n/avg/min/max/p95/成功率，n<20 时带「样本不足」标注。

## 7. 已知限制

- **规模：TPC-H SF=1（约 1 GB）**。官方厂商报告常见 1 TB 口径——**绝对耗时不可与之对比**；本报告只声明同数据集、同机器内的相对差。
- **同索引是调过的配置**：首轮无索引时 q17/q20/q21 相关子计划超时；两库加同款 4 索引 + ANALYZE 后才记录正式结果。这是公平的（两边一样），但不是「裸库默认」。
- **单机 Docker**：无网络跳数、无鉴权开销、无集群扩缩；结论不外推生产容量。
- **样本量**：默认正式 3 轮 ⇒ n=3 < 20，p95 报告均标注样本不足；解读必须看 n。
- **单次 run**：合计/中位数可能被离群 query（如 q2/q20）主导，需结合逐 query 表阅读。
- **TPC-C 未实现**：题目允许作扩展说明；接法见 report 第 6 节（同 runner 包事务脚本）。
- **不做**：EXPLAIN 默认抓取、可视化界面、重型 ORM——理由见 [RFC.md](RFC.md) Non-goals。

## 与 MxBench 的关系（面试常问）

YMatrix 自带 `mxbench`（`tools/mxbench` 文档）：面向**车联网时序造数 + 加载 + 定制查询**的压测器。本作业要的是**跨库可对比的 TPC-H 执行与汇总工具**（多轮统计、p95、失败分类、双库 diff、CSV→报告）——两者问题域不同，故自建；且作业本身要求自研执行器。

## 文档地图

| 文件 | 内容 |
|---|---|
| [RFC.md](RFC.md) | 设计笔记：关键判断与放弃的替代方案 |
| [report.md](report.md) | 六章测试报告（数字由 CSV 派生；与 results/report.md 同步生成） |
| [ai_usage.md](ai_usage.md) | AI 使用说明（题目六问） |
| [supplement.md](supplement.md) | HR 补充评估材料（核心目标 / 关键判断 / 验证场景） |
| [INTERVIEW.md](INTERVIEW.md) | 面试文档：PDF 复盘 10 问逐问答案 + 注意事项对照 + 评分自映射 |
| [WALKTHROUGH.md](WALKTHROUGH.md) | 逐项打开提交物的讲解流程（对着文件讲的剧本） |
| [DEMO.md](DEMO.md) | 演示命令手册（PowerShell / Git Bash 双版本） |
| `docs/screenshots/` | 关键运行截图（真实输出渲染，`tools/make_screenshots.py` 可再生） |
| `config.example.yaml` | 配置样例 |
| `sql/tpch/` | Q1–Q22 + DDL |
| `results/` | CSV、报告、异常注入证据 |
