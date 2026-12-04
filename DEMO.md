# 面试演示脚本（DEMO.md）

> 照着敲即可。**PowerShell 和 Git Bash 两套命令都给了**，用你顺手的那个。
> 演示前先跑完「第 0 步」，面试现场主要演 1–4 步（约 10 分钟）。

---

## 第 0 步 · 演示前一晚准备（做一次）

**PowerShell：**

```powershell
cd D:\fde-tpch-bench
docker compose up -d
docker ps                      # 看到 ymatrix 和 tpch-pg16 两行 Up 即可
uv run pytest -q --basetemp=.tmp/pytest    # 期望：32 passed
uv run python main.py --config config.yaml # 完整跑一遍（5-10 分钟），热身 + 刷新报告
cp results/report.md report.md             # 同步根目录报告
```

**Git Bash：**

```bash
cd /d/fde-tpch-bench
docker compose up -d
docker ps --format '{{.Names}} {{.Status}}' | grep -E 'ymatrix|tpch'
uv run pytest -q --basetemp=.tmp/pytest
uv run python main.py --config config.yaml
cp results/report.md report.md
```

检查清单：

- [ ] Docker Desktop 已启动（托盘绿色）
- [ ] `docker ps` 里 ymatrix、tpch-pg16 都是 Up
- [ ] pytest 32 passed
- [ ] main.py 跑完 0 failed，report.md 已刷新
- [ ] 浏览器能打开 https://github.com/Wxb0927/fde-tpch-bench

---

## 第 1 步 · 开场 30 秒：这是什么

打开 `report.md`，指着标题说：

> 我做的是配置驱动的 TPC-H 双库基准工具，回答三个问题：**谁快、快多少、可信度如何**。
> 同一个 runner、同一批 22 条 SQL、同一组参数，对比 YMatrix 社区版和 PostgreSQL 16。
> 设计取舍在 RFC.md，全部测试数字在 report.md 第 4 节——都是从 CSV 派生的，手改不了。

---

## 第 2 步 · 先给结论（2 分钟）

滚到 report.md **4.5 双库对比**，念这两行：

> 合计 avg 之和：PostgreSQL 87484 ms，YMatrix 22111 ms，总工作量 YMatrix 快约 4 倍；
> 但逐 query **中位数比是 1.15**——典型 query 上 YMatrix 反而略慢。
>
> 两个数不矛盾：合计被 q2、q20 两条离群查询主导，中位数抗离群。
> 我**拒绝用均值比做头条**——均值比会随 target 顺序翻转结论，这是我调试时真实踩过的坑，
> 所以报告改成「合计 + 中位数」双披露，并写明阅读顺序。

**这段是差异化**：你展示的是「怎么读数字」，不是「谁赢了」。

---

## 第 3 步 · 可信度怎么来（2 分钟）

滚到 **4.2 逐 query 表**：

> 每行都有 n / avg / min / max / p95 / 成功率。
> p95 用最近秩法：排序取第 ⌈0.95×n⌉ 小的值，样本数随数字披露，n<20 标注样本不足。
> 面试官你要的话我现场手算：n=66 时 ceil(0.95×66)=63，取第 63 小——tests/test_stats.py 里有对应 fixture。

再指 **第 5 节问题和风险** 第 1 条：

> 首轮没索引时 q17/q20/q21 超时，根因是关联子计划对每行全表扫 600 万行的 lineitem。
> 我给两库加了**同款索引**才记录正式数据——公平性代价写在 Scope 里，这不是裸库默认对比。

---

## 第 4 步 · 现场跑（3 分钟）

**PowerShell：**

```powershell
# 4a. 测试（10 秒）
uv run pytest -q --basetemp=.tmp/pytest
# 念：32 passed——含 p95 手算 fixture、失败分类词表、配置拒绝矩阵

# 4b. 从已有 CSV 秒出报告（不重跑）
uv run python main.py --config config.yaml --skip-run
# 念：报告数字全部从 results.csv 派生，这是数字单一出处

# 4c.（对方想看实时跑才做）完整重跑
uv run python main.py --config config.yaml
# 等待时讲 CSV 契约：11 列，每条查询一行，报告每个数字都能指回这几行
```

**Git Bash 对应：** 把上面命令原样用即可（语法相同）。

---

## 第 5 步 · 主动构造异常（2 分钟，HR 要的记忆点）

**PowerShell：**

```powershell
Get-Content results\faults\evidence.json
```

**Git Bash：**

```bash
cat results/faults/evidence.json
```

指着五个 PASS 念：

> 四类故障是我**主动注入**的，不是等它坏：
> 1. **连接失败**——改错端口；fail_fast=false 时记录 connection 继续跑（rc=0，报告照出），
>    fail_fast=true 时立即退出码 2。两种态都验过。
> 2. **超时**——pg_sleep 超过 timeout，对照组 q19 约 200ms 正常，证明单条超时不污染整轮。
> 3. **语法错误**——注入坏 SQL，只有该条记 syntax，同轮好查询不受影响。
> 4. **非法配置**——rounds=0、concurrency=0、空 SQL 目录，全部可读报错拒绝，不静默用默认值。
>
> 另外还有变异测试：把 p95 实现改成 avg，测试必须变红；改回来必须变绿。
> 这是证明「测试本身是活的」——不然绿了也没意义。

---

## 第 5.5 步 · HR 补充文档走查（1 分钟）

打开 `supplement.md`，按三块念标题即可：

> HR 要的三块都在这份里，和报告同源同数：①核心目标（三问式）；
> ②五条关键判断——每条都写了「我选了什么、放弃了什么、为什么」；
> ③验证场景——正常读数 + 五类主动构造的异常（evidence.json 五个 PASS）+ 六条边界。

（详细逐项讲解流程见 `WALKTHROUGH.md` 第 10 步。）

---

## 第 6 步 · 收尾：边界与 AI 使用（1 分钟）

> 限制都写在 Scope：SF=1 不跟官方 1TB 报告比绝对值；单机 Docker 不外推生产；
> 默认 3 轮样本不足已逐行标注。
>
> AI 使用按题目六问答在 ai_usage.md：分工是我定口径、写验收、抓 AI 的错，AI 写样板。
> AI 犯过的 6 个错我逐个实测抓出来了——包括我自己把 p95 测试期望写错的那次，
> 是测试错不是实现错，修正后还补了边界用例钉死。

---

## 常见追问 → 一句话弹药

| 面试官问 | 你答 |
|---|---|
| 为什么选这题？ | FDE 日常就是性能测试/PoC/竞品对比（JD 原文）；我的评测工程经验（p95、失败分类、数字单一出处）直接平移到骨架 |
| 为什么不直接用 MxBench？ | MxBench 是车联网造数+加载+定制查询的压测器；这题要跨库可对比的 TPC-H 执行与汇总，问题域不同，且作业要求自建 |
| 数据量×100 怎么改？ | 灌数时间先爆；runner 按 config 横向扩；报告要加置信区间、CSV 分片、并发资源画像 |
| 最大风险？ | TPC-H 数据链路在关键路径上——所以第一天先打通 dbgen→灌数→行数对账，对账不过不进下一步 |
| p95 被挑战？ | 现场手算 fixture + 指 tests/test_stats.py |
| 和上一份工作什么关系？ | 同一套方法论：评测流水线、能失败测试、数字从数据派生——那套用在 Agent 评测，这套用在 SQL 基准 |
| 客户现场还缺什么？ | EXPLAIN 抓取开关、多机并发资源画像、置信区间、TPC-C 事务包装——都写在 report 第 6 节 |

---

## 出问题时的急救

| 症状 | 处理 |
|---|---|
| `docker ps` 没有 ymatrix | Docker Desktop 没启动 → 先开 Docker，再 `docker compose up -d` |
| 端口 5432 被占（Dify 等） | 本仓库 compose 已映射 5434/5433，不冲突；若你改过 compose 检查端口 |
| pytest 报 `.tmp` 路径错误 | `New-Item -ItemType Directory -Force .tmp` 后重跑（新版仓库已带 .tmp/.keep，不应出现） |
| main.py 连不上库 | `docker ps` 确认 Up；等 10 秒重试；再不行 `docker compose restart` |
| 报告数字觉得旧 | `uv run python main.py --config config.yaml --skip-run` 从当前 CSV 重生成 |
| 想从零开始 | `git status` 干净的话：`git clone https://github.com/Wxb0927/fde-tpch-bench.git` 到新目录演示 |
