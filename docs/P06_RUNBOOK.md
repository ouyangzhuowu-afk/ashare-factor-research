# P06：历史状态与公司行动核验

2026-10-23 的十股结论已取代下表里的 unknown：见 `docs/WEEK1_REVIEW.md` §4.2。
本文件保留 P06 当时的采集步骤和当时的审计结果。

在固定十股、2017-12 至 2018-03 窗口上补历史 ST/风险警示证据、退市表覆盖审计，
以及对股本跳变与分红除权的独立对照。不扩大正式研究样本。

## 命令（仓库根目录）

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-data.txt
.venv/bin/python scripts/collect_status_data.py --snapshot P06-<UTC>-status
.venv/bin/python scripts/audit_status_events.py \
  --status-snapshot P06-<UTC>-status \
  --p05-snapshot P05-20261010T015927Z-59788f32
.venv/bin/python -m unittest discover -s tests -v
```

`collect_status_data.py` 会请求：深交所简称变更、十股分红明细、十股巨潮股本变动、
新浪曾用名（无日期，仅备查）。**不会**用当前 ST 名单回填历史。

`audit_status_events.py` 依赖已存在的 P05 原始日线（本地 `data/raw`，不入 Git）。
输出在 `reports/<status-snapshot>/`；可选 overlay 面板写入
`data/processed/<status-snapshot>-overlay/`（Git 忽略）。

## 本段已验证结论（2026-10-19）

快照 `P06-20261019T061500Z-status`：

| 项目 | 结果 |
| --- | --- |
| 深市带日期简称变更 | 7494 行取得；000001/000002/000063 四个截点均为 normal（covered） |
| 000333 | 表中无截至截点的更名 → 仍 uncovered / unknown |
| 沪市六股 | AKShare 1.19.1 无带日期简称变更源 → 全部 unknown |
| 当前 ST 名单 | 请求失败或即使成功也禁止回填 |
| 深市终止表 | 208 行、代码唯一；缺席≠历史正常 |
| 沪市终止表 | 159 行、6 个公司代码重复；字段为“暂停上市日期”，不可唯一连接 |
| 股本对照 | 巨潮“已流通股份”按万股×10000；000001/部分 000333 可数值对齐；000002 与 000333 仍有未匹配跳变 |
| 窗口内分红 | 十股均为 0，后复权除权事件核验未完成 |
| 正式研究 | `formal_research_ready=false`；overlay 40 行仍无 eligible=true |

## 证据位置

- `reports/P06-20261019T061500Z-status/status_audit.json`
- `reports/P06-20261019T061500Z-status/st_status_by_asof.csv`
- `reports/P06-20261019T061500Z-status/corp_action_by_stock.json`
- `reports/P06-20261019T061500Z-status/collection_log.json`
- `reports/P06_DELIVERY.md`

## 第二周覆盖矩阵与源探查（2026-10-20）

```bash
.venv/bin/python scripts/build_coverage_matrix.py
.venv/bin/python scripts/probe_status_sources.py          # 核对已有证据
.venv/bin/python scripts/probe_status_sources.py --live   # 联网重跑探查
```

- 计划：`docs/WEEK2_COVERAGE_PLAN.md`；缺口跟踪：`docs/WEEK2_GAP_TRACKER.md`
- 矩阵：`reports/WEEK2-coverage-matrix/coverage_matrix.json`
- 取数计划：`reports/WEEK2-coverage-matrix/period_fetch_plan.json`
- 探查：`reports/P06-source-survey/`
- 股本跳变差异：`.venv/bin/python scripts/report_share_jump_diffs.py` → `reports/P06-share-jump-diffs/`
