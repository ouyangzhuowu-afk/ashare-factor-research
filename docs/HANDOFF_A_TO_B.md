# A → B：P01、P03 与 P05 交接

当前该做的事看 `docs/COLLAB_BOARD.md`，不要用本文件后半段的旧状态代替那块板。

2026-11-03（Asia/Shanghai）：十股真实面板的 2018–2024 研究评价已合入 main `a1e32f0`（PR #11）。请看协作板 W2-EVAL-REAL 行，以及「需要对方」里同日交给 B 的评审事项。下面各节仍是更早的交接记录。

2026-11-03（Asia/Shanghai，续）：B 的复核已合入 main `54be840`（PR #13）。A 对日历、缺价和动量前置的回复在 `docs/A_CALENDAR_AND_GAPS_20261103.md`。协作板「找 A」那一行已回复。GATE-2025 与 GATE-UNIVERSE 仍关闭。

2026-11-03（Asia/Shanghai，动量前置）：十股 2017-01 至 2017-11 新浪日线已取到。动量窗口仍是 120 日。开发期动量仍整段停止，原因改为 2018-04 的 000063 缺下月末价。见协作板「动量前置」。

## 已交付

统一环境与固定依赖、模块目录、环境检查脚本、离线边界检查、月度字段
字典、研究规则和只有表头的 CSV 模板。所有可执行命令见根目录 README。
核心库为 numpy、pandas、matplotlib；P03 已添加并验证 AKShare 1.19.1，依赖
另存 requirements-data.txt。未添加统计库或回测实现。真实试取与缺口见 DATA_AUDIT。

## B 当前要做的事

P01/P03/P05 与第一周教学 demo 已在 main。PR #4 已合并。
十股 §4.2 的当前结论在 `docs/WEEK1_REVIEW.md`：试点面板 40 行是 `eligible=true`，
全市场研究不放行，`final_test_released` 仍是 false。A 的 2025 接触已于 2026-11-03 记为看过 / exposed，接触不等于解封。请按历史池而不是这十只预选股票做全市场研究；最终测试仍要等共同冻结和双方明确解封。

模拟回测需要当月 stock_id、signal_month、close_raw、market_cap、cap_type、
eligible，以及本月与下一日历月 close_adjusted；来源与快照必须标明模拟。
source=SIMULATED，snapshot_id 以 SIM- 开头。不要把只有表头的模板当行情。

## A 下一项任务

接入 Quant 仓库后先比对已有规则与接口，同步 P01/P03，并由 B 复现与评审。
P03 已实际试取；下一段补上市日期、交易日历和历史状态证据，并对股本/复权
做独立核对。满足对应门槛、固定范围后才实现 P05 月度面板。

## 当前尚未完成

- 仓库已连接；B 的共同约定 PR #2 已由 A 审阅合并。A 的 P01/P03/P05
  代码与检查证据在本分支同步中，请 B 复现环境并评审接口。
- B 的 Windows/macOS 复现：命令已准备，本次只实际验证 Linux。
- 已取得三只股票的新浪原价/后复权/历史流动股本；流通市值仅为开发候选。
历史总市值、历史 ST、完整退市状态及股票池未取得。上市日期和独立日历已在 P05 补取。
- 真实流程面板已产生，但可供正式分组研究的合格面板尚未产生。

## 需要理解的概念

虚拟环境隔离两人各自的依赖；依赖锁定让环境可比较。
数据契约是双方对列名、单位、时点和未知值的约定。
历史股本是当时的股本，不能拿现在的股本回填。
市值用不复权价，收益用核验的调整价；两者职责不同。
unknown 是缺证据，不是 false 的另一种写法，更不等于 true。

## P05 最新交付

完整命令见 P05_RUNBOOK.md。快照 P05-20261010T015927Z-59788f32 的输入在
data/processed/P05-20261010T015927Z-59788f32/monthly_panel.csv，十股四个月、
40 行，保持十二列。配套 panel_evidence.csv 保存上市日期、六个月判断、
历史状态缺口、股本日期与陈旧标记，calendar.csv 保存 80 个真实交易日。

市值为同日不复权价×历史流动股本，单位元、cap_type=float。后复权除权核验见
`reports/WEEK2-corp-actions/ex_date_residuals.json`。十股是预选样本，有幸存者偏差，
不能替代历史全市场名单。

P05 原快照 40 行全部 eligible=unknown，每月 true=0。2026-10-23 的重放在
`reports/P06-sample-panel/`，同一十股四个截点是 eligible=true。B 只排序字面量 true，不能把非
false、非空、上市年龄通过或请求成功当合格。十只股票可以排序，做不了全市场五组。
不能手改 CSV。可以继续独立的模拟教学。

P06 当时的深市更名审计仍在 `reports/P06-20261019T061500Z-status/`。
十股的当前结论以 `docs/WEEK1_REVIEW.md` §4.2 为准，不要按当时的 unknown 表理解现在的面板。
真实原始文件仍不入 Git。
