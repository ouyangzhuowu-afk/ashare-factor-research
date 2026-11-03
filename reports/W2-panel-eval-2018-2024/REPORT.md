# 十股真实面板研究评价（收益月 2018–2024）

这不是第二周业务验收，也不是 2025 解封。`final_test_released` 仍是 false。股票池仍是预选十股。

## 怎么重跑

在仓库根目录、已安装 `requirements.txt` 的 Python 3.12 环境：

```bash
python scripts/evaluate_factor_panel.py
```

输入是已提交的 `reports/W2-factor-panel/factor_panel.csv`，不需要 `data/raw` 里的原始行情。
脚本先丢掉收益月在 2025-01 及以后的行，再交给 `period_reader` 和 `evaluate_research`。
共享摘要是本目录的 `summary.json`。持仓、月收益和净值明细在 `reports/local/panel_eval_2018_2024/`，不进 Git。

## 输入

- 面板 `reports/W2-factor-panel/factor_panel.csv`，sha256 `5f5ba94aa6021e65031c0c75c34e701eab67c9171936ca29658f53595475cb8a`。
- 交给读取器的行数：840。
- 未交给读取器的行：{"final_test": 120, "exit_buffer": 10}。
- 时期按收益月划分：development 2018–2021，validation 2022，stability 2023–2024。三段分开算，没有接成一条 2018–2024 净值。
- 评价器只核对价格日是否等于传入日历的当月最后一天。完整新浪日线日历不在 Git，这里用面板已写下的月末复核分组，不能重新证明日历没有漏日。

## 结果

研究版收益是下月末后复权价 / 本月末后复权价 − 1。Q5−Q1 只是月度差，没有复利净值。没有扣成本，也不是成交回测。

| 时期 | 因子 | 状态 | Q5 末净值 | Q1 末净值 | 同池基准末净值 | 月均 Q5−Q1 | 平均 Rank IC |
| --- | --- | --- | --- | --- | --- | --- | --- |
| development | reversal_20 | blocked | NA | NA | NA | NA | NA |
| development | momentum_120_20 | blocked | NA | NA | NA | NA | NA |
| development | low_vol_20 | blocked | NA | NA | NA | NA | NA |
| development | size_score_float | blocked | NA | NA | NA | NA | NA |
| validation | reversal_20 | completed | 1.477805 | 0.748325 | 0.923744 | 0.054542 | 0.302273 |
| validation | momentum_120_20 | completed | 1.041338 | 0.822670 | 0.923744 | 0.019865 | 0.018813 |
| validation | low_vol_20 | completed | 0.919765 | 0.957354 | 0.924852 | -0.009883 | 0.069697 |
| validation | size_score_float | completed | 1.092010 | 0.839318 | 0.919441 | 0.021422 | -0.035354 |
| stability | reversal_20 | completed | 0.690414 | 1.136311 | 1.157680 | -0.020291 | -0.089394 |
| stability | momentum_120_20 | completed | 0.983179 | 0.995485 | 1.157680 | -0.003180 | 0.043434 |
| stability | low_vol_20 | completed | 1.128148 | 0.866815 | 1.157680 | 0.007854 | 0.102525 |
| stability | size_score_float | completed | 0.946085 | 1.068956 | 1.157680 | -0.002342 | -0.115657 |

## 停住的评价

### development / reversal_20

评价器停止：2018-04持仓next_close_adjusted缺失或非正；停止业绩，不删股或填零

这是按月份顺序遇到的第一处错误。下面的缺价清单覆盖整段已选股票，用来说明后面还有哪些月过不了价格检查。

已选股票里缺价或非正价格的行（没有计算这些行的收益）：

- 000063 信号月 2018-03，收益月 2018-04，字段 `next_close_adjusted`
- 000333 信号月 2018-08，收益月 2018-09，字段 `next_close_adjusted`
- 600030 信号月 2018-11，收益月 2018-12，字段 `next_close_adjusted`
- 000063 信号月 2021-02，收益月 2021-03，字段 `next_close_adjusted`

### development / momentum_120_20

评价器停止：2018-04持仓next_close_adjusted缺失或非正；停止业绩，不删股或填零

这是按月份顺序遇到的第一处错误。下面的缺价清单覆盖整段已选股票，用来说明后面还有哪些月过不了价格检查。

已选股票里缺价或非正价格的行（没有计算这些行的收益）：

- 000063 信号月 2018-03，收益月 2018-04，字段 `next_close_adjusted`
- 000333 信号月 2018-08，收益月 2018-09，字段 `next_close_adjusted`
- 600030 信号月 2018-11，收益月 2018-12，字段 `next_close_adjusted`
- 000063 信号月 2021-02，收益月 2021-03，字段 `next_close_adjusted`

### development / low_vol_20

评价器停止：2018-04持仓next_close_adjusted缺失或非正；停止业绩，不删股或填零

这是按月份顺序遇到的第一处错误。下面的缺价清单覆盖整段已选股票，用来说明后面还有哪些月过不了价格检查。

已选股票里缺价或非正价格的行（没有计算这些行的收益）：

- 000063 信号月 2018-03，收益月 2018-04，字段 `next_close_adjusted`
- 000333 信号月 2018-08，收益月 2018-09，字段 `next_close_adjusted`
- 600030 信号月 2018-11，收益月 2018-12，字段 `next_close_adjusted`
- 000063 信号月 2021-02，收益月 2021-03，字段 `next_close_adjusted`

### development / size_score_float

评价器停止：2018-04持仓next_close_adjusted缺失或非正；停止业绩，不删股或填零

这是按月份顺序遇到的第一处错误。下面的缺价清单覆盖整段已选股票，用来说明后面还有哪些月过不了价格检查。

已选股票里缺价或非正价格的行（没有计算这些行的收益）：

- 000063 信号月 2018-03，收益月 2018-04，字段 `next_close_adjusted`
- 000333 信号月 2018-08，收益月 2018-09，字段 `next_close_adjusted`
- 600030 信号月 2018-11，收益月 2018-12，字段 `next_close_adjusted`
- 000063 信号月 2021-02，收益月 2021-03，字段 `next_close_adjusted`

## 限制

- 十只股票是预先选定的存续样本，不能当成没有幸存者偏差的全市场。
- 开发期只要有一个月的已选股票缺下月价格，这一整个开发期就没有完整净值。这是评价器的既定规则，没有为了出曲线而删掉停牌股票。
- 验证期和稳定性检验期的数字只描述这两段。不能把它们和被停住的开发期拼成全样本结论，也不能据此挑选因子后再把 2025 称为未见过的独立测试。
- A 已于 2026-11-03 记录看过真实 2025 表现。本报告没有读取、计算或写出 2025 业绩。
