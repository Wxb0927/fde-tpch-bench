# TPC-H Benchmark Report

> All numbers below are derived from `connection_continue.csv` — do not edit by hand.

fault injection: connection refused, fail_fast=false

## Run summary

- formal attempts: **22** (warmup excluded: 0)
- formal failures: **22**
- targets: broken
- queries: 22

## Scope and limitations

- **Scale: TPC-H SF=1 (~1 GB, 8,661,245 rows across 8 tables).** Official vendor reports commonly cite 1 TB — absolute times are **not** comparable to those; this report only claims relative differences within this same SF=1 dataset on this same machine.
- **Same schema and same indexes on both targets** (`lineitem(l_partkey)`, `lineitem(l_orderkey)`, `orders(o_custkey)`, `supplier(s_nationkey)` + ANALYZE). Indexes were added after a first run showed correlated-subplan blowups (q17/q20/q21 > timeout); both DBs were indexed identically before the recorded run.
- Single host, Docker containers, no auth/encryption tuning, no cluster scale-out: results characterize **this box**, not production capacity.
- Warmup rounds are executed but excluded from every statistic above.

## Failures by class (formal phase)

| error_class | count |
|---|---:|
| connection | 22 |

## Per-query latency (formal rounds, ms)

### target: broken

| query | n | avg | min | max | p95 | success_rate | note |
|---|---:|---:|---:|---:|---:|---:|---|
| q1 | 0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.00% | 全部失败，无耗时样本 |
| q2 | 0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.00% | 全部失败，无耗时样本 |
| q3 | 0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.00% | 全部失败，无耗时样本 |
| q4 | 0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.00% | 全部失败，无耗时样本 |
| q5 | 0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.00% | 全部失败，无耗时样本 |
| q6 | 0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.00% | 全部失败，无耗时样本 |
| q7 | 0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.00% | 全部失败，无耗时样本 |
| q8 | 0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.00% | 全部失败，无耗时样本 |
| q9 | 0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.00% | 全部失败，无耗时样本 |
| q10 | 0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.00% | 全部失败，无耗时样本 |
| q11 | 0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.00% | 全部失败，无耗时样本 |
| q12 | 0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.00% | 全部失败，无耗时样本 |
| q13 | 0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.00% | 全部失败，无耗时样本 |
| q14 | 0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.00% | 全部失败，无耗时样本 |
| q15 | 0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.00% | 全部失败，无耗时样本 |
| q16 | 0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.00% | 全部失败，无耗时样本 |
| q17 | 0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.00% | 全部失败，无耗时样本 |
| q18 | 0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.00% | 全部失败，无耗时样本 |
| q19 | 0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.00% | 全部失败，无耗时样本 |
| q20 | 0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.00% | 全部失败，无耗时样本 |
| q21 | 0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.00% | 全部失败，无耗时样本 |
| q22 | 0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.00% | 全部失败，无耗时样本 |

## Total per target (sum of per-query avg, formal)

| target | sum_avg_ms | queries_with_sample |
|---|---:|---:|
| broken | 0.0 | 0 |

## Top slow queries (by max avg across targets, formal)

| rank | query | avg_ms (worst target) |
|---:|---|---:|

