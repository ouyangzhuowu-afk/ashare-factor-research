# 数据负责人进度

目标仓库：https://github.com/ouyangzhuowu-afk/Quant

用户已要求每完成一段任务同步代码、检查证据和本文件到该仓库。
沿用单仓库、任务分支与评审流程；授权允许推送任务分支。未获授权不自动合并
他人 PR；用户已明确授权审阅合并的 PR 按授权执行。

| 阶段 | 本地状态 | 仓库状态 | 验收证据 |
| --- | --- | --- | --- |
| 共同约定 | 已读取 AGENTS.md 与角色补充 | 已合并 PR #2 | https://github.com/ouyangzhuowu-afk/Quant/pull/2 |
| 时间划分 1.1 | 已读取 RESEARCH_TIME_SPLIT | 已合并 PR #6 | docs/RESEARCH_TIME_SPLIT.md |
| P01 环境与接口 | 已实施并检查通过 | 已合并 PR #3 | reports/P01_DELIVERY.md |
| P02 B 复现 | B 已 Windows 复现；A 已 Linux 交叉运行 | 已合并 PR #5 | reports/B_WEEK1_DELIVERY.md |
| P03 真实数据试取 | 已执行并审计 | 已合并 PR #3 | reports/P03-20261009T165851Z-e94b7403 |
| P05 参考证据与面板 | 十股四月、40 行；全 unknown | 已合并 PR #3 | reports/P05_DELIVERY.md |
| 第一周复盘 | 四项 OK 已齐 | 已合并 PR #7 | docs/WEEK1_REVIEW.md |
| P06 历史状态与公司行动 | 深市 3 股 ST 可覆盖；沪市/退市/复权仍缺口 | **已合并 PR #4** | reports/P06_DELIVERY.md、reports/P06-20261019T061500Z-status |
| 第二周覆盖审计 | 十股 2018–2025 与 2026-01 日线已取；矩阵已回填 | 已合并 PR #8 | docs/WEEK2_COVERAGE_PLAN.md、reports/WEEK2-coverage-matrix/ |
| 4.2 缺口跟踪 | 六项在十股范围内已过关 | 已合并 PR #8 | docs/WEEK1_REVIEW.md §4.2 |
| 协作板 | 流通市值双方已确认；2025 闸门仍关闭 | 本分支 | docs/COLLAB_BOARD.md |
| 十股因子面板 | 四个 score，主市值分为流通市值；不汇总收益 | 本分支 | docs/FACTOR_PANEL.md、reports/W2-factor-panel/ |
| B 教学交叉核对 | 94 项测试与两个模拟 demo 已跑 | 本分支 | reports/A_CROSSCHECK_20261103.md |
| 2025 接触 | A 记为看过 / exposed（2026-11-03） | 已记录，未解封 | configs/research_periods.json；`final_test_released=false` |
| 十股 2018–2024 研究评价 | 已接入 B 的评价器。开发期整段停止；2022 与 2023–2024 有研究版数字 | 本分支 | reports/W2-panel-eval-2018-2024/ |
| 日历与缺口回复 | 接受 #13 核算；缺价按停牌保留；动量前置另排 | 本分支 | docs/A_CALENDAR_AND_GAPS_20261103.md |
| 正式研究 | 十股可排序；全市场与 2025 评价未放行 | 未放行 | `formal_research_ready=false`；`final_test_released=false` |

2026-11-03（Asia/Shanghai，动量前置）：从 main `de224a2` 取十股新浪日线 20170101–20171130，20/20 通过。只补了原先因 120 日历史不够而空着的 59 行动量，停牌日没填。`evaluate_factor_panel.py` 仍只跑 2018–2024。开发期动量仍 blocked，停在 2018-04 的缺价。`final_test_released` 仍是 false。

2026-11-03（Asia/Shanghai，日历回复）：从 main `54be840` 回复 B 的四项请求。接受独立核算和价格检查修复。日历核对脚本是 `scripts/verify_trade_calendar.py`，不下载。四笔开发期 `next_close_adjusted` 空白与缺口清单一致，协议下不填。动量 2018-01 至 2018-06 缺的是 2017 年 12 月之前的后复权价；A 另排十股 2017-01-01 至 2017-11-30 日线，这次未取。`final_test_released` 仍是 false。不是业务验收。

2026-11-03（Asia/Shanghai，续）：从 main `d8c66c7` 把十股因子面板接到研究评价，只做收益月 2018–2024。`python scripts/evaluate_factor_panel.py` 已跑完。交给读取器 840 行；2025 的 120 行和 2026-01 的 10 行没有进入评价。开发期四个因子都没有完整净值：反转、低波动、流通市值停在 2018-04 的缺价，动量停在 2018-01 的有效股票不足 5 只。2022 与 2023–2024 的研究版数字在 `reports/W2-panel-eval-2018-2024/REPORT.md`。字符串空价格原先会被 pandas 的 `.all()` 跳过，已在评价器的价格检查里改成先转成浮点再判断，分组公式没有改。这不是业务验收，`final_test_released` 仍是 false。

2026-11-03（Asia/Shanghai）：A 确认市值基准继续流通市值，与 B 对齐，主 score 仍是 `size_score_float`。Joe 本人确认看过本项目真实 2025 分组收益、净值与 IC，接触记录写成看过 / exposed。`final_test_released` 仍是 false，GATE-2025 与全市场闸门保持关闭，本段没有输出真实 2025 业绩。已把 PR #10 的读取器、成本账本和研究评价快进到本分支。`.venv` 下 `python -m unittest discover -s tests -v` 为 94 OK；`scripts/demo_week2.py` 在打开文件前拒绝最终测试；`scripts/demo_research.py` 的模拟末净值 Q5=1.1576250000000001、Q1=0.941192、同池基准=1.0241925120000002，与约定一致。这不是第二周业务验收。

2026-10-23（Asia/Shanghai，续）：用户接受十股范围，PR #8 已合并为 `376f5b9`。
协作改成一块板 `docs/COLLAB_BOARD.md`：A 继续做数据和 score，B 只在市值口径和 2025 解封两道闸门上需要确认。
十股因子面板只含四个 score 和下月后复权价，摘要不汇总收益。

2026-10-23（Asia/Shanghai）：§4.2 六项按预选十股关闭。简称链十股均为 normal，
区间从上市日起；000333 深市更名 0 行。历史池 4967 只，十股试点截点均在池内。
百度月频总市值与巨潮总股本交叉核对通过，单位亿元。92 个除权日残差最大 0.00317。
2018–2025 与 2026-01 日线各 20/20。主源登记为新浪日线。试点面板 40 行
`eligible=true`。全市场 `formal_research_ready=false`，`final_test_released=false`。

2026-10-22（根因执行）：对照 §4.2 仍未过关的原因见 `docs/WEEK2_ROOT_CAUSE.md`。
已执行：G3 十股总市值 10/10；G5 development 日线 2018–2021 共 80/80；G4
lookforward=40d（000002/000333 跳变均匹配）；G2 沪市终止表去重；G6 腾讯价
备选审计（东财仍失败、禁静默拼源）。**右列正式阻断仍在**（尤其 G1）。
测试 53 OK；`formal_research_ready=false`。

2026-10-22：用户授权合并 PR #4 → `918613b`。本分支继续推进 §4.2：
G4 书面确认并落地「人民币普通股」优先匹配；000001 2016–2017 分红窗 2 笔
除权观察；G5 development 日历 + 2018 十股日线 20/20；G6 东财重试部分成功
未静默拼源；G1/G2/G3 再探查仍阻断。测试 51 OK；`formal_research_ready=false`。

2026-10-21：推进 G4/G1/G5 证据层并更新仓库。G4：
`reports/P06-share-jump-diffs/`（000002 字段语义近邻、000333 窗口外日期近邻，
均非验证）。G1：`sh_notice_st_title_probe.json`（公告日标题有 *ST 字样但无
生效区间，沪市仍 unknown）。G5：`period_fetch_plan.json` 8 批计划未取数。
测试 50 OK；`formal_research_ready=false`。

2026-10-20（跟踪）：对照复盘截图 §4.2 六项，建立
`docs/WEEK2_GAP_TRACKER.md`。结论：G1–G6 **阻断全部仍在**；相对复盘表仅有
G1 深市部分覆盖与 G5 审计骨架/源探查进展，不构成解封。

2026-10-20（本段）：完成第二周覆盖审计首段。起草
`docs/WEEK2_COVERAGE_PLAN.md`；联网探查确认 AKShare 1.19.1 无带日期沪市
简称变更、巨潮 ST 关键词样例 0 行（空≠非 ST），证据在
`reports/P06-source-survey/`；新增离线覆盖矩阵生成器与原因码文档，产出
`reports/WEEK2-coverage-matrix/coverage_matrix.json`。沪市与 000333 仍
unknown；`formal_research_ready=false`。未全市场下载、未回填当前 ST。

2026-10-20：A 交叉运行 B 的 PR #5（37 测试 + demo 净值核对）并通过；确认
协议差异见 docs/A_PROTOCOL_CONFIRMATION.md。已合并 PR #3 与 #5；第一周复盘
OK 见 PR #7 / docs/WEEK1_REVIEW.md。

2026-10-19 UTC 完成 P06：深交所简称变更表取得；000001/000002/000063 四个
月末截点简称状态为 normal（covered）。000333 无截至截点更名记录，沪市六股
无带日期来源，均保持 unknown。未使用当前 ST 名单。沪市终止表 6 个重复代码，
不可唯一连接。窗口内十股分红为 0；股本跳变与巨潮万股部分对齐，000002 与
000333 仍有未匹配跳变，独立公司行动/后复权核验未完成。formal_research_ready
仍为 false。

下一段：沪市带生效区间 ST 源（或确认缩小深市）；000333 日期窗论证；
development 2019–2021 日线小批；东财失败继续重试/备选重审计。门槛解决前
不扩大正式研究、不声称全市场覆盖。

每段同步流程：先更新远程并读适用规则 → 在任务分支实施 → 运行正常
与边界检查 → 更新本文件与审计 → 提交并推送 → 核对远程提交回执 → 记录
真实分支/提交/PR。没有回执时保持待同步，后续不自动合并。
