"""用固定模拟事件串联月末信号、延迟成交与成本账本。"""

import json
import math
from pathlib import Path
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ashare_size.backtest.cost_ledger import rebalance


def execution_schedule(calendar, signals):
    """从调用方提供的市场日历选月末及下两月首日。"""
    dates = pd.DatetimeIndex(pd.to_datetime(list(calendar), errors="raise"))
    if dates.empty or dates.hasnans or dates.has_duplicates or not dates.is_monotonic_increasing:
        raise ValueError("日历须非空、无重复并按日期升序")
    sessions = pd.Series(dates, index=dates.to_period("M"))
    schedule = []
    for signal in pd.DatetimeIndex(pd.to_datetime(list(signals), errors="raise")):
        month = signal.to_period("M")
        if any(key not in sessions.index for key in (month, month+1, month+2)):
            raise ValueError("市场日历缺信号月、执行月或退出缓冲")
        if signal != sessions.loc[[month]].max():
            raise ValueError("信号日须为市场月末")
        entry = sessions.loc[[month+1]].min()
        exit_day = sessions.loc[[month+2]].min()
        if schedule and schedule[-1][2] != entry:
            raise ValueError("模拟信号须连续，上一期退出日须等于本期执行日")
        schedule.append((signal, entry, exit_day))
    if not schedule:
        raise ValueError("至少需要一期信号")
    return schedule


def main():
    # 教学日历仅列出本案例所需的市场边界。
    calendar = ["2017-12-29", "2018-01-02", "2018-01-31", "2018-02-01",
                "2018-02-28", "2018-03-01", "2018-04-02"]
    signals = ["2017-12-29", "2018-01-31", "2018-02-28"]
    targets = [{"SIM-A": 1.0}, {"SIM-B": 1.0}, {"SIM-B": 1.0}]
    marks = {"2018-01-02": {"SIM-A": 10}, "2018-02-01": {"SIM-A": 12, "SIM-B": 10},
             "2018-03-01": {"SIM-A": 9, "SIM-B": 10}, "2018-04-02": {"SIM-B": 11}}
    tradable = [{"SIM-A": True}, {"SIM-A": False, "SIM-B": True},
                {"SIM-A": True, "SIM-B": True}]
    schedule = execution_schedule(calendar, signals)
    accounts, trades, intervals, endings = [], [], [], {}
    for bps in (0, 10, 30):
        cash, quantities, steps = 100.0, {}, []
        for (signal, entry, exit_day), weights, flags in zip(schedule, targets, tradable):
            date = entry.strftime("%Y-%m-%d")
            result = rebalance(quantities=quantities, cash=cash, prices=marks[date],
                               target_weights=weights, tradable=flags, cost_bps=bps)
            quantities = {stock: qty for stock, qty in result.quantities.items() if qty > 0}
            cash = result.cash
            step = dict(source="SIMULATED", signal_date=str(signal.date()), entry_date=date,
                        exit_date=str(exit_day.date()), return_month=str(entry.to_period("M")),
                        **result.audit)
            steps.append(step)
            accounts.append(step)
            trades.extend(dict(source="SIMULATED", entry_date=date, cost_bps=bps, **trade)
                          for trade in result.trades)
        terminal = cash + sum(qty * marks[str(schedule[-1][2].date())][stock]
                              for stock, qty in quantities.items())
        ends = [step["pre_equity"] for step in steps[1:]] + [terminal]
        for step, end in zip(steps, ends):
            intervals.append({**step, "exit_equity_before_orders": end,
                              "period_return": end / step["pre_equity"] - 1,
                              "exit_nav": end / 100})
        endings[bps] = terminal / 100
        blocked = steps[1]
        if blocked["fees"] != 0 or blocked["turnover_two_way"] != 0:
            raise AssertionError("未成交时费用和成交换手应为零")
        if not math.isclose(math.prod(end / step["pre_equity"] for step, end in zip(steps, ends)),
                            terminal / 100):
            raise AssertionError("分期收益须与期末净值对齐")
    # 零费手算：100元买10份A，经历120→90，再换成9份B，终值99。
    if not (math.isclose(endings[0], .99) and endings[0] > endings[10] > endings[30]):
        raise AssertionError("手算或成本方向核验失败")
    out = ROOT / "reports/local/week3_execution_B"
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in (("accounts", accounts), ("trades", trades), ("intervals", intervals)):
        pd.DataFrame(rows).to_csv(out / f"{name}.csv", index=False)
    summary = {"source": "SIMULATED", "terminal_nav": endings,
               "terminal_date": str(schedule[-1][2].date()), "terminal_treatment": "mark_only",
               "real_evaluation": False}
    (out / "summary.json").write_text(json.dumps(summary, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
