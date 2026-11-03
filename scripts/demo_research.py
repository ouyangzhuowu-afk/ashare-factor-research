"""完全离线：以正式score方向验证评价器，不加载任何真实面板。"""

import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ashare_size.backtest.period_reader import read_phase_csv
from ashare_size.backtest.research import evaluate_research


def simulated_panel():
    fixture = pd.read_csv(ROOT / "tests/fixtures/demo_monthly.csv", dtype=str, keep_default_na=False)
    dates = fixture[["signal_month", "asof_date"]].drop_duplicates().set_index("signal_month").asof_date.to_dict()
    keyed = fixture.set_index(["stock_id", "signal_month"])
    rows = []
    for row in fixture.to_dict("records"):
        month = str(pd.Period(row["signal_month"], "M") + 1)
        if month not in dates:
            continue
        rows.append({**row, "research_return_month": month, "next_asof_date": dates[month],
                     "next_close_adjusted": keyed.loc[(row["stock_id"], month), "close_adjusted"],
                     "size_score_float": -np.log(float(row["market_cap"]))})
    return pd.DataFrame(rows)


def main():
    out = ROOT / "reports/local/week2_research_B"
    out.mkdir(parents=True, exist_ok=True)
    panel = simulated_panel()
    path = out / "SIM_factor_panel.csv"
    panel.to_csv(path, index=False)
    config = json.loads((ROOT / "configs/research_periods.json").read_text(encoding="utf-8"))
    selected = read_phase_csv(path, phase="development", config=config)
    calendar = pd.read_csv(ROOT / "tests/fixtures/demo_calendar.csv", dtype=str)
    result = evaluate_research(selected, score_column="size_score_float", calendar=calendar.asof_date)
    for name, table in result.items():
        table.assign(source="SIMULATED", mode="research", sort_field="size_score_float",
                     sort_direction="ascending").to_csv(out / f"{name}.csv", index=False)
    final_nav = result["nav"].groupby("series").tail(1).set_index("series").nav.to_dict()
    summary = {"source": "SIMULATED", "mode": "research", "real_performance_evaluated": False,
               "final_test_released": False, "holdings": len(result["holdings"]),
               "expected_final_Q5": 1.157625, "expected_final_Q1": .941192,
               "actual_final_nav": final_nav,
               "explanation": "Q5高score，对应模拟小市值；与第一周原始市值标签相反"}
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=True, indent=2))
    print(out)


if __name__ == "__main__":
    main()
