"""B第二周：只用教学数据演示时期隔离、费用、漂移与未成交，不读真实行情。"""

import json
from pathlib import Path
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ashare_size.backtest.cost_ledger import rebalance
from ashare_size.backtest.period_reader import read_phase_csv


def main():
    out = ROOT / "reports/local/week2_B"
    out.mkdir(parents=True, exist_ok=True)
    config = json.loads((ROOT / "configs/research_periods.json").read_text(encoding="utf-8"))
    # 仅从已存在的教学夹具读取数据，明确补上研究标签，保持不计算2025表现。
    fixture = pd.read_csv(ROOT / "tests/fixtures/demo_monthly.csv", dtype=str, keep_default_na=False)
    rows = []
    dates = {"2017-12": "2017-12-29", "2018-01": "2018-01-31",
             "2018-02": "2018-02-28", "2018-03": "2018-03-30"}
    for row in fixture.to_dict("records"):
        month = str(pd.Period(row["signal_month"], "M") + 1)
        if month in dates:
            rows.append({"stock_id": row["stock_id"], "signal_month": row["signal_month"],
                         "return_month": month, "entry_date": row["asof_date"],
                         "exit_date": dates[month], "source": "SIMULATED"})
    path = out / "SIM_period_labels.csv"
    pd.DataFrame(rows).to_csv(path, index=False)
    selected = read_phase_csv(path, phase="development", config=config)
    selected.to_csv(out / "development_labels.csv", index=False)
    blocked = False
    try:
        read_phase_csv(out / "NEVER_OPEN_REAL_2025.csv", phase="final_test", config=config)
    except PermissionError:
        blocked = True
    accounts, trade_rows = [], []
    for bps in (0, 10, 30):
        first = rebalance(quantities={}, cash=100, prices={"SIM-A": 10, "SIM-B": 10},
                          target_weights={"SIM-A": .5, "SIM-B": .5},
                          tradable={"SIM-A": True, "SIM-B": True}, cost_bps=bps)
        second = rebalance(quantities=first.quantities, cash=first.cash,
                           prices={"SIM-A": 12, "SIM-B": 10},
                           target_weights={"SIM-A": .5, "SIM-B": .5},
                           tradable={"SIM-A": True, "SIM-B": True}, cost_bps=bps)
        for step, account in [("initial_buy", first), ("after_price_drift", second)]:
            accounts.append({"source": "SIMULATED", "step": step, **account.audit})
            trade_rows.extend({"source": "SIMULATED", "step": step, "cost_bps": bps, **row}
                              for row in account.trades)
    halted = rebalance(quantities={"SIM-A": 10}, cash=0, prices={"SIM-A": 10, "SIM-B": 10},
                       target_weights={"SIM-B": 1}, tradable={"SIM-A": False, "SIM-B": True})
    pd.DataFrame(accounts).to_csv(out / "SIM_accounts.csv", index=False)
    pd.DataFrame(trade_rows).to_csv(out / "SIM_trades.csv", index=False)
    pd.DataFrame(halted.trades).assign(source="SIMULATED").to_csv(out / "SIM_unfilled.csv", index=False)
    summary = {"source": "SIMULATED", "selected_development_rows": len(selected),
               "final_test_blocked_before_file_open": blocked, "real_2025_performance_evaluated": False,
               "cost_bps": [0, 10, 30], "account_steps": len(accounts),
               "initial_single_asset_check": rebalance(quantities={}, cash=100,
                    prices={"SIM-A": 10}, target_weights={"SIM-A": 1},
                    tradable={"SIM-A": True}, cost_bps=10).audit,
               "limitations": ["continuous shares", "caller-supplied tradability",
                                "no real execution or company-action cash engine"]}
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=True, indent=2))
    print(f"Output: {out}")


if __name__ == "__main__":
    main()
