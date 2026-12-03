# TPC-H 数据生成说明（SF=1）

数据不进 git（约 1 GB `.tbl`）。生成与灌库流程可复现如下。

## 1. dbgen 来源

- 仓库：`github.com/electrum/tpch-dbgen`（业界常用的 TPC-H dbgen 镜像，TPC 官方工具的开源构建）
- 在 YMatrix 容器内克隆并编译（已实测的命令序列）：

```bash
# 容器内
git clone --depth 1 https://github.com/electrum/tpch-dbgen.git /opt/tpch/tpch-dbgen
cd /opt/tpch/tpch-dbgen
make            # 产出 dbgen / qgen
```

## 2. 生成数据（SF=1）

```bash
cd /opt/tpch/tpch-dbgen
./dbgen -s 1 -f -q
# 预期 8 个 .tbl，合计 8,661,245 行：
#   customer 150000  lineitem 6001215  nation 25  orders 1500000
#   partsupp 800000  part 200000  region 5  supplier 10000
```

## 3. 查询模板（Q1–Q22）

`qgen` 默认 ORACLE 方言会带 `rownum` 尾巴；PG/YMatrix 可用的生成方式（已实测）：

```bash
DSS_QUERY=queries ./qgen -d <N> > qN.sql    # -d = 默认替换参数
sed -i '/^where rownum <= /d' q*.sql         # 剥 Oracle 尾巴
# 复检：不应再有 :N 占位、rownum、day (3) 精度后缀
```

生成物已入库：`sql/tpch/q1.sql` … `q22.sql`。

## 4. 灌入两库

- DDL：`sql/tpch/ddl.sql`（两库同构）
- `.tbl` 行尾带 `|`，COPY 前需 `sed 's/|$//'`（否则「extra data after last expected column」）
- 两库执行同款 `ANALYZE` + 同款 4 索引（见 report.md 第 5 节），否则 q17/q20/q21 相关子计划会超时

## 5. 行数对账（进入基准前的门禁）

8 表行数必须同时满足：== SF=1 期望 && YMatrix == PostgreSQL。任何一列不符不得开跑。

实测记录：RECONCILE PASS（8/8）。
