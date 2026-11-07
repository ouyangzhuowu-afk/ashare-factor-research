# A / B 协作板

这是「现在谁做什么、什么时候必须等对方」的唯一状态板。
`AGENTS.md` 定目标，角色文件定职责。周计划、旧交接和聊天记录不覆盖本板。

## 规则

1. 一件事只有一个负责人。对方评审 PR，不重写对方的模块。
2. 聊天不是进度。对方要能只看本板和对应 PR 就知道该不该动手。
3. 三条车道：
   - **A 单独做**：下载、审计、股票池、因子 score、覆盖矩阵。做完写进本板，不必先问 B。
   - **B 单独做**：模拟测试、分组与统计代码、成本账本、时期隔离读取器。真实面板还没到时用 fixture，不必等 A。
   - **共同闸门**：两人都在本板写上「确认」之前，谁也不能把闸门改成通过。
4. 需要对方时，在下面「需要对方」加一行，并在 PR 里点名。不要只在聊天里说。

## 现在的板

日期：2026-11-06（Asia/Shanghai）。A 已在已提交证据里逐条核对四条缺价。同日收盘价、复权依据、交易所状态目前都无法核验。A 接受 B 的口径：只有同日行情和复权口径都能核验，才考虑修复。这四条两项都没有，缺价保留，开发期动量继续 blocked。GATE-2025 与 GATE-UNIVERSE 仍关闭。这不是第二周业务验收。`final_test_released` 仍是 false。

| ID | 事项 | 负责人 | 状态 | 对方 |
| --- | --- | --- | --- | --- |
| W2-DATA | 十股 §4.2：ST、历史池、月频总市值、除权、2018–2025 与 2026-01 日线、主源切换 | A | 已合并 main `376f5b9`（PR #8） | B 阅读 `docs/WEEK1_REVIEW.md` §4.2 即可，不用重做数据 |
| W2-FACTOR | 十股月末四个 score 面板，不含分组收益 | A | 已合并 main `d8c66c7`（PR #9）。主 score 为 `size_score_float` | B 可以接面板；GATE-2025 关闭时不要报真实 2025 业绩 |
| W2-EVAL-REAL | 十股真实面板接入研究评价，收益月 2018–2024 | A | 已合并 main `a1e32f0`（PR #11）。开发期四个因子按评价器规则整段停止；2022 与 2023–2024 有研究版数字。见 `reports/W2-panel-eval-2018-2024/` | B 的复核已合并 main `54be840`（PR #13）。不是业务验收，不是 2025 解封，不是全市场 |
| B-READER | 按 `configs/research_periods.json` 做时期隔离读取器 | B | A 于 2026-11-03 交叉运行通过。见下方核对 | 按收益月份隔离；未解封的 2025 请求在打开文件前拒绝。不是文件级访问控制，也不是业务验收 |
| B-COST | 执行版成本、停牌与权重漂移的模拟账本 | B | A 于 2026-11-03 交叉运行 `scripts/demo_week2.py` 通过 | 连续份额教学，不是完整实盘撮合 |
| B-EVAL | 正式 score 方向五分组、同池基准、净值、回撤、Rank IC | B | A 交叉运行模拟 demo，净值与约定一致。见下方核对。不是真实业绩 | 不因模拟通过宣布第二周真实研究完成，也不支持 2025 |
| GATE-SIZE | 市值基准用流通市值还是总市值 | 双方 | **双方确认继续流通市值 float**。B 2026-10-24 确认；A 于 2026-11-03（Asia/Shanghai）确认对齐。主 score 继续 `size_score_float`。总市值仍只作对照列 | 见 `docs/B_WEEK2_RESPONSE.md` 与 `configs/b_freeze_record.json`。这不是第二周业务验收 |
| GATE-2025 | `final_test_released` | 双方 | **关闭**。开关仍是 false。A 接触记录：**看过 / exposed**，2026-11-03（Asia/Shanghai）。Joe 本人确认看过本项目真实 2025 分组收益、净值与 IC。接触≠解封。B 自己的记录仍是 2026-10-24 未见过 | 见 `configs/research_periods.json` 与 `configs/b_freeze_record.json`。不出真实 2025 收益图，不跑最终测试 |
| GATE-UNIVERSE | 研究宇宙从十股扩到历史池（4967 只） | 双方 | **未确认** | 确认前 A 不下全市场，B 不用十股结果声称无幸存者偏差 |

## 需要对方

| 日期 | 找谁 | 要做什么 | 不做什么 |
| --- | --- | --- | --- |
| 2026-10-23 | B | 看 `docs/FACTOR_PANEL.md`。确认 GATE-SIZE：继续用流通市值，或改成已核对的月频总市值 | 不用重下数据，不用先跑五组 |
| 2026-10-23 | B | 做 B-READER 和 B-COST。要跑 2025 评价时，先补 GATE-2025 的冻结记录 | 未冻结前不要把 `final_test_released` 当成 true |
| 2026-11-03 | B | 评审 `research.py` 空价格浮点检查改动（接受或由 B 改写）；复跑 `python -m unittest discover -s tests -v` 与 `python scripts/evaluate_factor_panel.py`；对照 `reports/W2-panel-eval-2018-2024/REPORT.md`；在板上回复 W2-EVAL-REAL 评审结果 | 不解封 GATE-2025；不扩 GATE-UNIVERSE；不用 2022/2023–2024 数字挑因子后再把 2025 当未见过独立测试；不宣布第二周真实研究验收 |
| 2026-11-04 | B | 在本机完成独立交易日历核验（对照 A 已写的快照 sha256 `1d5ff82a6718fc4e19b95c98456813043b30aeaa1b452d591376b1d427c2b60d`，命令见 `docs/A_CALENDAR_AND_GAPS_20261103.md`：`python scripts/verify_trade_calendar.py` / 必要时 `python scripts/fetch_period_batch.py --batch development_calendar`）；核验结果写回协作板或短证据文档。本行已由 PR #18 回复，不再是未办 | 不解封 GATE-2025；不扩 GATE-UNIVERSE；不填停牌/缺价；不宣布第二周业务验收；不把验证/稳定期数字当选因子依据 |
| 2026-11-04 | B | 按 `docs/A_PRICE_SNAPSHOT_REBUILD_20261104.md` 在本机独立重核优先价格快照：动量前置 `W2-20261103T111534Z-development_ten_stock_daily_2017_prehistory`、t−20 桥接 `W2-20261103T111807Z-momentum_lag20_bridge_201712_201805`、缺价年 `W2-20261022T034753Z-development_ten_stock_daily_2018` 与 `W2-20261022T150652Z-development_ten_stock_daily_2021`。逐文件对照已提交 `batch_summary.json` 的 path / rows / `raw_sha256`；缺口块仍在。结果写回协作板或短证据文档。本行已由 PR #20 回复，不再是未办 | 不解封 GATE-2025；不扩 GATE-UNIVERSE；不把原始行情提交进 Git；不填停牌或缺价；不缩短 120 日窗口；不宣布第二周业务验收；不把验证期或稳定期数字当选因子依据；不以无行情自动证明停牌 |
| 2026-11-04 | 双方 | 若要让研究版缺价四个月进入评价，先在本板写明处理语义、来源和验收标准。双方都写下确认之后，才改协议和代码。本行已由下方 2026-11-06 的核对回复：四条目前无法核验，不进入修复。不再是未办的填价请求 | 不填停牌或缺价；不用相邻有价日代替月末；不缩短 120 日窗口；不改面板、评价脚本或 configs 闸门；不解封 GATE-2025；不扩 GATE-UNIVERSE；不宣布第二周业务验收；不以无行情自动证明停牌；2019 与 2022 的缺口块不在 PR #20 这四批里，不自动视为已重核 |
| 2026-11-07 | A | 查看 `docs/B_DELAYED_EXECUTION_DEMO.md`，核对十股开发期一个调仓切片的日历、原价、买卖可成交状态、持仓估值及公司行动证据 | 先交付现有材料的定位和缺口，真实接入的字段语义由双方确认 |

2026-10-23 那两行是历史请求。B 已在 2026-10-24 回复，A 已在 2026-11-03 确认流通市值并写下接触记录。2026-11-03 找 B 的评审一行已由 PR #13（main `54be840`）回复。2026-11-04 找 B 的「独立交易日历核验」一行已由 PR #18（main `ef89cf5ba4c23483ee4152548971f8f02bae704e`）回复，不再是未办。2026-11-04 找 B 的「优先价格快照重核」一行已由 PR #20（main `d7f0d81542994faba20274f40d03afb4424cd481`）回复，不再是未办。2026-11-04 双方那一行的填价语义，已由 2026-11-06 的核对写明，不再是未办。当前没有单方未办的取数或复核。A 继续不扩全市场，不汇总真实 2025 分组收益，不另下价格数据，不填停牌价。

## B 回复及需要 A 接续

2026-10-24：B已回复上述两项，细节见docs/B_WEEK2_RESPONSE.md。市值主基准确认继续流通市值；读取器和成本账本已实现且教学验证通过。A无需再等B从零开发，可评审新模块并在板上确认float和本人接触记录；全市场扩样与最终测试闸门均保持关闭。

| 日期 | 找谁 | 要做什么 | 不做什么 |
| --- | --- | --- | --- |
| 2026-10-24 | A | 确认继续float；运行B教学测试和demo；填写本人2025接触记录 | 不把B回复等同于冻结已完成或2025解封，不自动扩全市场 |
| 2026-10-31 | A | 运行scripts/demo_research.py，核对持仓、同池基准、Q5净值；先处理PR #9，再调整PR #10目标分支评审 | 不因模拟验证通过宣布第二周真实研究完成 |

## A 回复（2026-11-03，Asia/Shanghai）

1. GATE-SIZE：A 确认继续流通市值，与 B 对齐。主 score 继续 `size_score_float`。总市值对照列不进入这个 score。
2. GATE-2025：保持关闭。`final_test_released` 仍是 false。A 的 2025 接触记录是 **看过 / exposed**。Joe 本人确认看过本项目真实 2025 的分组收益、净值与 IC。接触不等于解封，本次不出真实 2025 收益图，也不跑最终测试。B 在 2026-10-24 写下的「本人未见过」保持原样。是否已经用这次接触去挑选因子、窗口或模型，本次没有改成「否」，所以还不能把 2025 说成从未看过的独立测试。
3. GATE-UNIVERSE：仍未确认。不下全市场。
4. 工程交叉核对（只含模拟教学，不含真实 2025 业绩）见 `reports/A_CROSSCHECK_20261103.md`。

| 命令 | 结果 |
| --- | --- |
| `python -m unittest discover -s tests -v` | 94 项 OK（Python 3.12.3，`.venv`，`requirements.txt`） |
| `python scripts/demo_week2.py` | 开发期选出 30 行；`final_test_blocked_before_file_open=true`；`real_2025_performance_evaluated=false` |
| `python scripts/demo_research.py` | 模拟末净值 Q5=`1.1576250000000001`，Q1=`0.941192`，同池基准=`1.0241925120000002`。与约定 1.157625 / 0.941192 / 1.024192512 一致，差别只在浮点尾数。`final_test_released=false` |

这三步只说明 B 的教学程序在本机可复现。不宣布第二周真实研究验收通过。PR #9 已合入 main `d8c66c7`。

## A 接入真实评价（2026-11-03，Asia/Shanghai）

从 main `d8c66c7` 新开分支。用已提交的 `reports/W2-factor-panel/factor_panel.csv`，按收益月接到 B 的 `period_reader` 和 `evaluate_research`。窗口是 development 2018–2021、validation 2022、stability 2023–2024。没有读取 final_test，`final_test_released` 仍是 false，股票池仍是十股。

命令：`python scripts/evaluate_factor_panel.py`

开发期四个因子都没有完整净值：反转、低波动和流通市值在 2018-04 因已选股票缺下月价格而整段停止；动量在 2018-01 有效股票为 0（历史窗口不够）而停止。2022 与 2023–2024 的研究版末净值和平均 Rank IC 写在 `reports/W2-panel-eval-2018-2024/REPORT.md`。这是研究版月末收益，不是成交回测，也不是第二周验收。这段当时在功能分支上完成，现已合入 main `a1e32f0`（PR #11）。

## B 交接复核（2026-11-03，Asia/Shanghai）

- W2-EVAL-REAL：确认已合并 main `a1e32f0`（PR #11）。本日需要B评审一行已回复。
- 接受research.py价格检查修复：转numpy float64后检查有限正数，防止nullable字符串空价格经Series.all跳过；不改变分组、收益、净值或Rank IC语义。新增回归用例已运行通过。
- B在Python 3.12.13环境复跑98项测试全部通过；evaluate_factor_panel.py运行成功，840行进入允许时期。开发期四因子blocked；验证/稳定性各四因子completed。与A共享摘要对照，除Windows路径分隔符外全部一致。
- 接入完成不等于业务验收。日历由面板月末构造，尚不是独立日历重核；开发期缺价与动量前置不足未解决。不据验证/稳定性表现选择因子。
- 2025与扩样闸门不变；A exposed记录保留，不将2025称为双方未见过的独立测试。B未查看真实2025表现。
- 命令：`.\\.venv\\Scripts\\python.exe -m unittest discover -s tests -v`；`.\\.venv\\Scripts\\python.exe scripts/evaluate_factor_panel.py`。
- 本地证据reports/local/B_nov3_tests.txt及reports/local/panel_eval_2018_2024/。这段复核已合入 main `54be840`（PR #13），不代表第二周业务验收通过。

## B 独立核算与阻断诊断（2026-11-03）

B已完成scripts/audit_week2_b.py，8组允许时期/因子逐月持仓、权重、组收益、同池基准、净值、回撤与Rank IC核算通过，生成336行逐月诊断。开发期仅诊断，不拼接可用月份。反转/低波动/市值各4个阻断月，动量9个。见docs/B_WEEK2_ACCEPTANCE.md与reports/B_WEEK2_ACCEPTANCE/。A 已接受这次核算和价格检查修复。状态随 PR #13 合入 main `54be840`。不是业务验收。

| 日期 | 找谁 | 要做什么 | 不做什么 |
| --- | --- | --- | --- |
| 2026-11-03 | A | 评审B独立核算；提供可复核的独立交易日历/重建办法，确认缺价停牌区间及动量前置历史可得性 | 不补造停牌价、不用下一条记录替代月末，不解封2025或扩样 |

2026-11-03（Asia/Shanghai）A 的回复：上面这一行已经回答，细节在 `docs/A_CALENDAR_AND_GAPS_20261103.md`。

1. 接受 B 的独立核算脚本和板上复核；价格检查修复的接受维持。PR #13 已在 main `54be840`。
2. 日历仍是新浪 `tool_trade_date_hist_sina`，快照 `W2-20261022T034746Z-development_calendar`，sha256 `1d5ff82a6718fc4e19b95c98456813043b30aeaa1b452d591376b1d427c2b60d`。原始 CSV 不在 Git。本地核对用 `python scripts/verify_trade_calendar.py`；重下用 `python scripts/fetch_period_batch.py --batch development_calendar`。
3. 四笔已选股票的 `next_close_adjusted` 空白与 `reports/WEEK2-coverage-audit/price_calendar_gaps.json` 的缺失块一致。协议下不能填。
4. 动量 2018-01 至 2018-06 是 120 日历史不够。已提交价格从 2017-12-01 起。A 将另排十股 2017-01-01 至 2017-11-30 的新浪日线，不缩短窗口。这次不下载。

上面第 4 点的取数已在同日完成，见下方「动量前置」。当时没有新的「找 B」事项。验证期和稳定期的研究版数字没有因这次补数而改变。估值、停牌处理和起始期在共同确认前不改。不按业绩挑因子。GATE-2025 与 GATE-UNIVERSE 仍关闭。

## 动量前置（2026-11-03，Asia/Shanghai）

十股新浪 `stock_zh_a_daily` 原价与后复权，`20170101`–`20171130`，快照 `W2-20261103T111534Z-development_ten_stock_daily_2017_prehistory`，20/20 通过。原始 CSV 不在 Git。`t−20` 用同一来源的 `20171201`–`20180531` 桥接行情，快照 `W2-20261103T111807Z-momentum_lag20_bridge_201712_201805`；写入前与面板已有月末后复权价一致。同日重下的交易日历 sha256 仍是 `1d5ff82a6718fc4e19b95c98456813043b30aeaa1b452d591376b1d427c2b60d`。

`scripts/apply_momentum_prehistory.py` 只改了 59 行的 `momentum_120_20` 和对应 `score_notes`。收益月 2018-01 至 2018-05 十只都有动量；2018-06 有 9 只。000063 收益月 2018-06 的 `t−20` 在已知停牌块里，继续空着。其余原先因停牌而缺的动量没有填。

`python scripts/evaluate_factor_panel.py` 仍只评价 2018–2024。开发期动量状态仍是 blocked，第一处停止从「2018-01 有效股票 0 只」变为「2018-04 持仓 next_close_adjusted 缺失」。000063 信号月 2018-03 的下月末价仍空，没有删股、没有填 0。2022 与 2023–2024 四个因子仍 completed。没有计算 2025 业绩。

## B 动量补数复核（2026-11-04）

已在477f723快照复跑：101项测试通过；评价与独立核算均通过。面板仅59行momentum_120_20及score_notes变化。动量开发期停点变为2018-04缺价，阻断月9→4；validation/stability完整摘要与补数前相等。证据reports/B_MOMENTUM_RECHECK_20261104.md及json。请A评审；不等于业务验收，独立日历本机核验仍待完成。2025与扩样闸门不变。

## A 回复（2026-11-04，Asia/Shanghai）

上一段里的「请A评审」已经回复，不再是未办。

1. 接受 B 的动量补数复核记录与证据。PR #16 已合入 main `44141698`。证据仍是 `reports/B_MOMENTUM_RECHECK_20261104.md` 与同名 json。A 这次没有重跑评价，也没有改面板。
2. 确认面板只改了 59 行的 `momentum_120_20` 和对应 `score_notes`。开发期动量仍是 blocked，停在 2018-04，原因是已选股票的 `next_close_adjusted` 缺失。验证期与稳定期的完整摘要没有因这次补数改变。
3. 这不是第二周业务验收。不按验证期或稳定期的表现挑选因子。GATE-2025 与 GATE-UNIVERSE 保持关闭。A 的 2025 接触记录仍是看过 / exposed，保留原样。
4. 独立交易日历：A 已在 `docs/A_CALENDAR_AND_GAPS_20261103.md` 写下快照、sha256、核对命令和重下命令。原始 CSV 不在 Git。B 用本机原文件或按该文档重建后再核验，仍由 B 完成。A 这次不另下数据，不缩短 120 日窗口，不填停牌价。

当时请 B 做的日历核验，就是上方「需要对方」第一条 2026-11-04。该行已由 PR #18 回复，见下方。

## B 日历接续（2026-11-04）

日历本机重建完成，85个月末核对零差异。新CSV原字节hash不同，CRLF转LF后与A旧hash完全一致，内容核验通过；原始文件不改写。补齐两项日历测试后103项通过。详见reports/B_CALENDAR_RECHECK_20261104.md。价格原始快照复核仍未完成，业务验收false。

| 日期 | 找谁 | 要做什么 | 不做什么 |
| --- | --- | --- | --- |
| 2026-11-04 | A | 评审日历内容复核；提供价格快照合规交付或精确重建/字段比较清单，优先前置/桥接及四笔缺价年份 | 不以无行情自动证明停牌；不进Git提交原始行情；不解封或扩样 |

## A 回复（2026-11-04，Asia/Shanghai）

这一段回复的是上方「B 日历接续」里找 A 的那一行。更早同一天的动量补数回复仍在上面，两段不要混成一件事。

「请 A 评审」已经回复，不再是未办。

1. 接受 B 的日历内容核验与证据 `reports/B_CALENDAR_RECHECK_20261104.md`。PR #18 已 squash 合入 main `ef89cf5ba4c23483ee4152548971f8f02bae704e`。内容一致指仅把 CRLF 换成 LF 之后，与旧 sha256 `1d5ff82a6718fc4e19b95c98456813043b30aeaa1b452d591376b1d427c2b60d` 相同。新文件原字节 sha256 是 `172f3b5360876bb7cf1ce714da28124390690d25b002814c2c43fc971c434e2d`，与旧快照原字节不同，这项差异已经记在证据里。A 这次没有重下日历，也没有重跑那 103 项测试。
2. B 写的「独立」是相对面板月末而言：允许收益月 2018–2024 的 85 个信号月末与退出月末对零差异。来源仍是同一新浪 `tool_trade_date_hist_sina`。这里不声称做过第二数据源核验。
3. 这不是第二周业务验收。A 的 2025 接触记录仍是看过 / exposed，保留原样。GATE-2025 与 GATE-UNIVERSE 仍关闭。`final_test_released` 仍是 false。开发期动量仍因 2018-04 缺价整段停止。
4. 当时价格原始快照的独立重核仍待 B。A 当时不另下数据，不填停牌价，不缩短 120 日窗口，不把新浪无行情自动当成停牌公告已经证实。

可直接转发的重建清单仍在 `docs/A_PRICE_SNAPSHOT_REBUILD_20261104.md`。当时请 B 做的是「需要对方」里价格快照那一行。该行已由 PR #20 回复，见下方。

## B 四批价格快照复核（2026-11-04）

80/80请求passed_checks，逐文件行数均与A摘要一致。原字节相同0/80；80/80仅CRLF→LF后hash与A原raw_sha256匹配。桥接000063两种口径89行；四块缺口39/29/4/1交易日均保留。详见reports/B_PRICE_REBUILD_20261104.md及B_PRICE_REBUILD_20261104/{files,summary}.json。请A评审并确认约定四批本机重核完成；业务验收仍false，开发期缺价仍阻断。不以无行情自动证明停牌，2025/扩样闸门不变。

## A 回复（2026-11-04，Asia/Shanghai）

这一段回复的是上方「B 四批价格快照复核」。更早同一天的日历回复仍在上面，两段不要混成一件事。

「请 A 评审」已经回复，不再是未办。

1. 接受 B 对约定四批的本机重核。PR #20 已 squash 合入 main `d7f0d81542994faba20274f40d03afb4424cd481`。证据是 `reports/B_PRICE_REBUILD_20261104.md`、`reports/B_PRICE_REBUILD_20261104/files.json` 与 `summary.json`。A 把 80 条的行数、`expected_raw_sha256` 和 `lf_sha256` 与四份已提交 `batch_summary.json` 逐条对过：行数全部相同；仅把 CRLF 换成 LF 之后，hash 全部等于旧 `raw_sha256`；新文件自己的原字节 hash 全部不同。所以这是换行对齐后的内容一致，不是原字节相等。四批请求窗、十只股票、未复权与后复权都与重建清单一致。前置批里 000002 仍是 218 行、000063 仍是 214 行，没有被补齐。A 这次没有重下这 80 个文件，也没有打开原始 CSV 重数日期。原始 CSV 和 B 的本机脚本仍不在 Git。内容能对上，是因为换行对齐后的 hash 与已审计快照相同，缺行不可能在新副本里被填上。
2. 000063 桥接未复权与后复权都是 89 行。未复权旧 hash 是 `f4410c98df4c3c9941b0c5fc95ef80b0013425d10926d19b2e72cfd9a5fd7ba3`，后复权旧 hash 是 `4e548b3d05f6f4977582f3d98fcf6a752588462eb97a6a711954b3cf1453b207`。同批其余文件是 120 行。120 减 89 是 31。B 的 `summary.json` 把这 31 个交易日记在 2018-04-17 至 2018-05-31，两种口径的 `present_rows` 都是 0。这与重建清单一致：39 日缺口里、桥接截止日 2018-05-31 之前的那一段留在桥接文件里。31 不是第五块，也不把全年的 39 日改成 31。A 这次没有用日历文件把这 31 天再数一遍。
3. 四块缺口与 `reports/WEEK2-coverage-audit/price_calendar_gaps.json` 以及重建清单的日期和天数一致。B 对未复权和后复权都记下 `present_rows` 为 0：000063 为 2018-04-17 至 2018-06-12 的 39 日，000333 为 2018-09-10 至 2018-10-26 的 29 日，600030 为 2018-12-25 至 2018-12-28 的 4 日，000063 为 2021-03-31 的 1 日。对应短文件行数仍是 204、214、239、242，没有被补长。旧清单里的 shape 用过 suspension 这个词，只表示连续缺失的形状。本轮接受的是这些缺口仍保留。不接受「新浪无行情已经由交易所停牌公告证实」。仓库里仍然没有停牌公告。
4. 这不是第二周业务验收。`summary.json` 里 `business_acceptance` 仍是 false，`final_test_released` 仍是 false。A 的 2025 接触记录仍是看过 / exposed，保留原样。GATE-2025 与 GATE-UNIVERSE 仍关闭。没有改面板、评价脚本或 configs 闸门，没有填价，没有缩短 120 日窗口。开发期动量仍因 2018-04 的 000063 缺下月末价整段停止。内容一致说明缺价还在，这段不能改成可评价。2019 与 2022 的缺口块不在这四批里，没有一并重核。

可直接转发：

请 B：约定四批价格本机重核已由 A 接受（PR #20，main `d7f0d81542994faba20274f40d03afb4424cd481`）。不要再重抓这四批，不要改面板或评价脚本，不要把快照一致写成业务验收，不要填价，不要用相邻有价日代替月末。2019 与 2022 的缺口块这次没有重核。

请 Joe：GATE-2025 与 GATE-UNIVERSE 保持关闭，`final_test_released` 仍是 false。开发期动量继续因 2018-04 缺价整段停止。若要让这四个缺价月进入研究版评价，先和 B 在协作板上写明处理语义、来源和验收标准。双方确认前不改协议，不改代码，不另下价格，不填停牌价，不缩短 120 日窗口。

2026-11-04 当时的共同下一步，是「需要对方」里最后一行。该行已由下方 2026-11-06 的核对回复，不再是未办。确认前谁也不实现缺价估值或执行数据方案。

## A 回复：四条缺价能否核验（2026-11-06，Asia/Shanghai）

这一段回复 Joe / B 的核对请求：下面四个日期，手头已提交的材料里，有没有可以核验的同日收盘价、复权依据，或交易所状态（例如停牌公告）。

这次只读仓库里已经提交的文件：协作板、`docs/A_CALENDAR_AND_GAPS_20261103.md`、`docs/A_PRICE_SNAPSHOT_REBUILD_20261104.md`、`docs/FACTOR_PANEL.md`、四份 `batch_summary.json`、`reports/WEEK2-coverage-audit/price_calendar_gaps.json`、`reports/W2-factor-panel/factor_panel.csv`、`reports/B_CALENDAR_RECHECK_20261104.md`、`reports/B_PRICE_REBUILD_20261104.md` 与 `summary.json`、`reports/WEEK2-corp-actions/ex_date_residuals.json`、`reports/P06-20261019T061500Z-status/corp_action_by_stock.json`。没有新下行情，没有打开不在 Git 里的原始 CSV，没有填价，没有改面板、评价脚本或 configs 闸门。

先接受 B 的口径，再看每一条。只有这一天的行情，和这一天的复权口径，两样都能核验，才考虑修复。缺任何一样，就继续把价格留空，开发期动量继续 blocked。新浪文件里没有这一行，只说明快照里没有这个收盘价。不能把「没有这一行」写成交易所已经发了停牌公告。

四条的结论相同：同日收盘价、复权依据、交易所状态，目前都无法核验。

| 股票 | 日期 | 同日收盘价 | 复权依据 | 交易所状态 |
| --- | --- | --- | --- | --- |
| 000063 | 2018-04-27 | 目前无法核验 | 目前无法核验 | 目前无法核验 |
| 000063 | 2021-03-31 | 目前无法核验 | 目前无法核验 | 目前无法核验 |
| 000333 | 2018-09-28 | 目前无法核验 | 目前无法核验 | 目前无法核验 |
| 600030 | 2018-12-28 | 目前无法核验 | 目前无法核验 | 目前无法核验 |

1. 000063，2018-04-27。同日收盘价目前无法核验。面板 `reports/W2-factor-panel/factor_panel.csv` 里，信号月 2018-04、`asof_date` 2018-04-27 这一行，`close_raw` 和 `close_adjusted` 都是空的，`exclusion_reason` 含 `raw_price_missing_on_asof;adjusted_price_missing_same_day`。2018 全年批次里，这只股票未复权与后复权都是 204 行，见 `reports/W2-20261022T034753Z-development_ten_stock_daily_2018/batch_summary.json`（未复权 hash `1a78368ff160c2917085204d2ddd906c7ae551308aea047a08418a721f6e4659`，后复权 hash `74f2cfd7809258a16c945d5b7bc167c73a6e84718dffe57c01aaf530457a0d78`）。没有这段缺口的股票，未复权与后复权都是 243 行。桥接批次两种口径都是 89 行，见 `reports/W2-20261103T111807Z-momentum_lag20_bridge_201712_201805/batch_summary.json`。B 的 `reports/B_PRICE_REBUILD_20261104/summary.json` 记下：2018-04-17 至 2018-06-12，未复权与后复权 `present_rows` 都是 0；桥接段 2018-04-17 至 2018-05-31 也是 0。缺口清单 `reports/WEEK2-coverage-audit/price_calendar_gaps.json` 把这一天放在 39 个交易日的块里。这些位置证明的是新浪快照没有这一行，不是一个可以填进去的收盘价。这一行里如果还有动量数字，用的是更早交易日的滞后价，不是 2018-04-27 的收盘价。复权依据目前无法核验。后复权文件同一天也没有行。`reports/WEEK2-corp-actions/ex_date_residuals.json` 里 000063 已审计的除权日是 2020-08-12、2021-08-20、2022-05-10、2023-05-16、2024-07-15、2025-04-16，没有 2018-04-27。那些记录只核对「已经有价格的日子」上的分红，不能当作缺价这一天的复权依据。`reports/P06-20261019T061500Z-status/corp_action_by_stock.json` 的窗口停在 2018-03-31，而且 `independent_corp_action_verified` 是 false。交易所状态目前无法核验。缺口清单的 shape 写成 `one_suspension_block`，只表示连续缺了 39 个交易日。`docs/FACTOR_PANEL.md` 和 `reports/W2-factor-panel/summary.json` 里出现过「停牌」两个字，那是早先用缺口形状起的名字，不是交易所公告。仓库里仍然没有停牌公告。`reports/B_CALENDAR_RECHECK_20261104.md` 确认 2018-04 的月末交易日是 2018-04-27，别的股票这一天有价。这只说明市场那天没有全体休市，不能证明 000063 停牌，也不能证明它有收盘价。

2. 000063，2021-03-31。同日收盘价目前无法核验。面板信号月 2021-03、`asof_date` 2021-03-31，两列收盘价都是空的，排除原因与上一条相同。2021 全年批次未复权与后复权都是 242 行，见 `reports/W2-20261022T150652Z-development_ten_stock_daily_2021/batch_summary.json`（未复权 hash `1537d1707a8ba3bd517efc125987284e64b4cd7b5f14690d820016bf36059fdd`，后复权 hash `f6a562400ec198a7b526f8d2fa916cf2be06caa141181684e9396dbdbfd1f820`）。B 的 `summary.json` 里，这一天未复权与后复权 `present_rows` 都是 0。同一行的下月末 2021-04-30 有 `next_close_adjusted` 494.7，那是另一个交易日，不能拿来填 2021-03-31。复权依据目前无法核验。除权清单没有 2021-03-31；000063 已审计、离得最近的一条是 2021-08-20，那是另一天，而且那天本来就有价格。交易所状态目前无法核验。缺口清单的 shape 是 `single_session`，不是停牌公告。`docs/A_CALENDAR_AND_GAPS_20261103.md` 已经写过：没有停牌公告，批次虽然通过，也不能当成漏下载之后用相邻日填上。

3. 000333，2018-09-28。同日收盘价目前无法核验。面板信号月 2018-09、`asof_date` 2018-09-28，`close_raw` 与 `close_adjusted` 为空，排除原因同样含 `raw_price_missing_on_asof;adjusted_price_missing_same_day`。同一行的 `total_mv_yi` 是 2677.8，`total_mv_date` 是 2018-09-27。这是前一日的总市值对照列，不是 2018-09-28 的收盘价，也不能乘股本去造这一天的价格。2018 全年批次未复权与后复权都是 214 行，hash 分别是 `4a27850925fd8e4b31d0a6e4c4068414e291899036e2d37eda2c3d1d2d2f7045` 与 `e38c19bf78273c5732d85a3dad67dd001253dc23d50b607f9bf096b90c8a545d`。B 的 `summary.json`：2018-09-10 至 2018-10-26，两种口径 `present_rows` 都是 0，共 29 个交易日。复权依据目前无法核验。`ex_date_residuals.json` 里 000333 已审计除权日向下排到 2018-05-04，没有 2018-09-28。P06 公司行动窗口只到 2018-03-31，覆盖不到这一天。交易所状态目前无法核验。shape `one_suspension_block_across_national_day` 只说明这段缺失跨过国庆，不是交易所停牌公告。

4. 600030，2018-12-28。同日收盘价目前无法核验。面板信号月 2018-12、`asof_date` 2018-12-28，两列收盘价为空，排除原因相同。同一行 `total_mv_yi` 是 1939.92，`total_mv_date` 是 2018-12-27，同样是前一日总市值对照，不是当天收盘价。2018 全年批次未复权与后复权都是 239 行，hash 分别是 `1044ec84742d248ad73a4e8b055bd37bff1a11cdd3c92c5e809ec6ca1185c2bb` 与 `526fd069c58444d9a2791680a40d1afada15c85461a51ab062f9ad6c2fdb27f7`。B 的 `summary.json`：2018-12-25 至 2018-12-28，两种口径 `present_rows` 都是 0，共 4 个交易日。复权依据目前无法核验。`ex_date_residuals.json` 里 600030 已审计除权日最早一条是 2018-08-24，没有 2018-12-28。交易所状态目前无法核验。shape `short_block` 不是停牌公告。

因此这四条都不进入修复。缺价保留。开发期动量仍因 2018-04 的 000063 缺下月末价整段停止。2018-04-27 同时是信号月 2018-03 的 `next_close_adjusted`。另外三个日期上的缺价也还在。本次只核这四个日期。000063 那 39 个交易日里面还有 2018-05-31，不在这四条里，这次同样没有为它找到同日收盘价。不要理解成整个缺口只差这四天。

这不是第二周业务验收。`reports/B_PRICE_REBUILD_20261104/summary.json` 里 `business_acceptance` 仍是 false，`final_test_released` 仍是 false。`configs/research_periods.json` 里 `final_test_released` 仍是 false。A 的 2025 接触记录仍是看过 / exposed，保留原样。GATE-2025 与 GATE-UNIVERSE 仍关闭。没有改面板、评价脚本或 configs 闸门，没有填价，没有缩短 120 日窗口，没有另下价格。2019 与 2022 的缺口块不在这次核对里。

可直接转发：

请 B：四条缺价已由 A 在已提交证据里逐条看过。000063 的 2018-04-27 与 2021-03-31、000333 的 2018-09-28、600030 的 2018-12-28，同日收盘价、复权依据、交易所状态目前都无法核验。A 接受你提出的口径：只有同日行情和复权口径都能核验，才考虑修复。现在两样都没有，所以不修复，缺价保留，开发期动量继续 blocked。不要新下这四天去填价，不要用相邻有价日或前一日总市值代替，不要把新浪无行写成停牌已证实，不要改面板或评价脚本。

请 Joe：GATE-2025 与 GATE-UNIVERSE 保持关闭，`final_test_released` 仍是 false，业务验收仍是 false。这四条继续留空。以后若真的同时拿到某一天的同日行情和复权依据，先把来源和定位写回协作板，双方确认后再谈修复。确认前不改协议，不改代码。

## B 确认四条缺价的处理决定（2026-11-07）

B 接受 A 2026-11-06 的逐条核验结论。000063（2018-04-27、2021-03-31）、000333（2018-09-28）、600030（2018-12-28）目前均缺可核验的同日收盘价和复权依据，交易所状态也待核验。双方确认保留四条空值和原有评价口径，开发期继续 `blocked`，第二周业务验收仍待完成。

若以后取得同日真实行情及可复算的同口径复权依据，先记录来源、日期、快照或公告定位及核验结果，由双方确认后再决定逐行纠错。邻日行情及总市值对照列不满足该条件。2025 与扩样须另行确认。
