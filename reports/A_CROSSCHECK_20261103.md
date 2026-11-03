# A 交叉核对 B 第二周教学程序（2026-11-03）

负责人：A。日期：2026-11-03（Asia/Shanghai）。范围只是工程复现，不是第二周业务验收，也不是真实 2025 评价。

## 做了什么

PR #10 分支 `codex/b-week2-reader-ledger` 叠在本分支 `3cc4161` 上。已快进纳入 `2bb0162` 与 `1f818b0`（时期隔离读取器、教学成本账本、模拟 score 评价和两个 demo）。然后在本机安装 `requirements.txt` 并运行。

环境：仓库根目录，Python 3.12.3，虚拟环境 `.venv`。没有读取真实行情，没有打开 2025 最终测试。

## 命令与结果

```bash
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python scripts/demo_week2.py
.venv/bin/python scripts/demo_research.py
```

| 命令 | 实际结果 |
| --- | --- |
| 全部单元测试 | 94 项，OK，约 3.0 秒 |
| `scripts/demo_week2.py` | 开发期 30 行；`final_test_blocked_before_file_open=true`；`real_2025_performance_evaluated=false`。输出在 `reports/local/week2_B/`（不进 Git） |
| `scripts/demo_research.py` | 模拟研究版。`final_test_released=false`，`real_performance_evaluated=false`，持仓 30 行。输出在 `reports/local/week2_research_B/`（不进 Git） |

模拟末净值（`size_score_float` 升序，Q5 是高分，对应这份教学数据里的小市值）：

| 序列 | demo 实际值 | 约定值 | 是否一致 |
| --- | --- | --- | --- |
| Q5 | 1.1576250000000001 | 1.157625 | 一致，只多一个浮点尾数 |
| Q1 | 0.941192 | 0.941192 | 一致 |
| 同池等权基准 | 1.0241925120000002 | 1.024192512 | 一致，只多一个浮点尾数 |

第一周教学标签按原始市值从小到大，小市值在 Q1，末净值 1.157625。正式 score 是市值的负对数，小市值变成高分，所以同一个教学数字现在出现在 Q5。这只说明标签方向换过来了，不是真实股票的业绩。

## 同时写下的口径

- GATE-SIZE：A 确认继续流通市值，与 B 2026-10-24 的确认对齐。主 score 继续 `size_score_float`。
- GATE-2025：关闭。`final_test_released` 仍是 false。A 的接触记录是看过 / exposed，日期 2026-11-03（Asia/Shanghai）。接触不等于解封。B 本人 2026-10-24「未见过」的记录保持不动。
- GATE-UNIVERSE：未确认。没有扩大到 4967 只历史池。

配置位置：`configs/research_periods.json`、`configs/b_freeze_record.json`。状态板：`docs/COLLAB_BOARD.md`。

## 限制

- 94 项通过只覆盖仓库里的离线测试。没有在全新机器上由 B 再跑一遍。
- `reader_enforcement_implemented` 仍是 false。读取器代码已经在分支里，但共享配置没有把它标成已生效的解封条件。单独把 `final_test_released` 改成 true 仍然会被读取器拒绝。
- A 是否用看过的 2025 表现挑选过因子、窗口或模型，这次没有写成「否」。冻结清单的双方批准仍是 false，状态仍是 `draft_pending_peer_validation`。
- 本文件不包含真实 2025 分组收益、净值或 IC 的数字或图。
