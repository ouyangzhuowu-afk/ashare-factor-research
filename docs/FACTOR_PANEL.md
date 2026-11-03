# 十股因子面板（交给 B）

命令（仓库根目录，需要本地 `data/raw` 日线，原始行情不在 Git 里）：

```bash
.venv/bin/python scripts/build_factor_panel.py
```

输出：

- `reports/W2-factor-panel/factor_panel.csv`
- `reports/W2-factor-panel/summary.json`

## 算的是什么

月末截点是市场日历该月最后一个交易日。`t−k` 是往前 k 个市场交易日，股票当天没有价就记缺失，不改用相邻有行情的日子。

| 列 | 公式 | 价格 |
| --- | --- | --- |
| `reversal_20` | −(P_t / P_(t−20) − 1) | 后复权收盘价 |
| `momentum_120_20` | P_(t−20) / P_(t−120) − 1 | 后复权收盘价 |
| `low_vol_20` | −std(最近 20 个完整日收益, ddof=1) | 后复权收盘价 |
| `size_score_float` | −ln(流通市值) | 不复权收盘价 × 当日流动股本，单位元 |

`score_notes` 写明哪个 score 缺、为什么。缺 score 不是 0。一只股票可以 `eligible=true` 但某个 score 缺失，B 按因子分别丢掉缺失值，不要把缺失填成 0，也不要因为动量缺失就把该股从反转样本里删掉。

`eligible` 与月度面板同一规则：ST 已覆盖且为 normal、退市已覆盖且当时仍在池内、上市满六个自然月、截点当天原价和后复权价都在、流动股本为正且两边一致。否则是 `false` 或 `unknown`。B 只排序字面量 `true`。

`research_return_month` 是信号月的下一个月，阶段按这个收益月划分，不按 `signal_month`。`next_close_adjusted` 是下个月末的后复权价，给 B 算研究版收益：下月后复权价 / 本月后复权价 − 1。下个月末若停牌，这一格是空的，收益记缺失，不要填 0。A 的摘要不算这个收益，也不含五组、IC 或 2025 业绩。

读表时把 `eligible` 读成字符串：`pandas.read_csv(..., dtype={"eligible": str})`。不要让 pandas 把 `true` 读成布尔值。

2017-12 到 2018-05 的动量大多缺失，因为本地价格从 2017-12 才开始，凑不满 120 个交易日。2018-04、2018-05、2021-03 的 000063，2018-09 的 000333，2018-12 的 600030，月末当天在停牌，这几行是 `eligible=false`。

`total_mv_yi` 是百度月频总市值（亿元），只作对照。GATE-SIZE 已于 2026-11-03 由双方确认继续流通市值，它不进入 `size_score_float`。

## 接到 2018–2024 研究评价

真实评价不需要重新下载行情。在仓库根目录运行：

```bash
python scripts/evaluate_factor_panel.py
```

它只把收益月 2018-01 至 2024-12 的行交给 B 的时期读取器和研究评价。2025 行不进入评价。结果在 `reports/W2-panel-eval-2018-2024/`。开发期因为缺下月价格或有效股票少于 5 只，评价器停掉整段业绩，没有为了出净值而删股票。

## B 先不要做的

- 用这十只股票发表无幸存者偏差的结论。
- 在 `docs/COLLAB_BOARD.md` 的 GATE-2025 仍关闭时，报告 2025 分组业绩。
- 把研究版收益写成已经成交的回测。
