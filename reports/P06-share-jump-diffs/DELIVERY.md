# 股本跳变差异报告（G4）

日期：2026-10-21。窗口：2017-12-01–2018-03-31。  
命令：`.venv/bin/python scripts/report_share_jump_diffs.py`

| 股票 | 状态（字段优先 + lookforward=40d） | 说明 |
| --- | --- | --- |
| 000002 | 跳变匹配（人民币普通股） | 见 `docs/G4_FIELD_SEMANTICS.md` |
| 000333 | 跳变匹配（窗后 +34d 巨潮行，≤40d） | 书面 lookforward；仍非总回报验证 |

`independent_corp_action_verified=false`。另开分红观察见 `reports/P06-dividend-probe/`。
