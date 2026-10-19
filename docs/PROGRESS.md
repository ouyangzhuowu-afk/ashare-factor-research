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
| P06 历史状态与公司行动 | 深市 3 股 ST 可覆盖；沪市/退市/复权仍缺口 | PR #4 本分支 | reports/P06_DELIVERY.md、reports/P06-20261019T061500Z-status |
| 正式研究 | 未开始 | 未开始 | 历史状态与独立公司行动门槛未通过 |

2026-10-20：A 交叉运行 B 的 PR #5（37 测试 + demo 净值核对）并通过；确认
协议差异见 docs/A_PROTOCOL_CONFIRMATION.md。已合并 PR #3 与 #5；第一周复盘
OK 见 PR #7 / docs/WEEK1_REVIEW.md。

2026-10-19 UTC 完成 P06：深交所简称变更表取得；000001/000002/000063 四个
月末截点简称状态为 normal（covered）。000333 无截至截点更名记录，沪市六股
无带日期来源，均保持 unknown。未使用当前 ST 名单。沪市终止表 6 个重复代码，
不可唯一连接。窗口内十股分红为 0；股本跳变与巨潮万股部分对齐，000002 与
000333 仍有未匹配跳变，独立公司行动/后复权核验未完成。formal_research_ready
仍为 false。

下一段：补沪市带日期 ST/简称区间，处理无更名记录股票的名称路径，起草
2018–2025 覆盖审计计划，继续独立股本/复权事件核验。门槛解决前不扩大正式
研究、不声称全市场覆盖。

每段同步流程：先更新远程并读适用规则 → 在任务分支实施 → 运行正常
与边界检查 → 更新本文件与审计 → 提交并推送 → 核对远程提交回执 → 记录
真实分支/提交/PR。没有回执时保持待同步，后续不自动合并。
