# 股本跳变差异报告（G4）

日期：2026-10-21。窗口：2017-12-01–2018-03-31。  
命令：`.venv/bin/python scripts/report_share_jump_diffs.py`

| 股票 | 状态（G4 字段政策后） | 说明 |
| --- | --- | --- |
| 000002 | 跳变已按「人民币普通股」数值匹配 | 见 `docs/G4_FIELD_SEMANTICS.md`；仍非公司行动已验证 |
| 000333 | 2018-03-30 仍 unmatched | 近邻在窗口外 +34 天；不静默扩窗 |

`independent_corp_action_verified=false`。Pilot 窗分红 0；另开分红观察见 `reports/P06-dividend-probe/`。
