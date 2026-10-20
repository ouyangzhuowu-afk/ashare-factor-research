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
| P06 历史状态与公司行动 | 深市 3 股 ST 可覆盖；沪市/退市/复权仍缺口 | PR #4 待审（base=main） | https://github.com/ouyangzhuowu-afk/Quant/pull/4 |
| 正式研究 | 未开始 | 未开始 | 历史状态与独立公司行动门槛未通过 |

2026-10-20：A 交叉运行 B 的 PR #5（37 测试 + demo 净值核对）并通过；确认
协议差异见 docs/A_PROTOCOL_CONFIRMATION.md。已合并 PR #3 与 #5；PR #4 已
改以 main 为目标。

同日对接 B「第一周复盘四项 OK」反馈：运行成功、差异确认、代码同步均已满足；
数据路线与第二周计划写入 docs/WEEK1_REVIEW.md。**A 给出第一周复盘 OK。**

下一段：补沪市带日期 ST/简称区间，处理无更名记录股票的名称路径，继续独立
股本/复权事件核验。门槛解决前不扩大正式研究、不声称全市场覆盖。
