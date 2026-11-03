"""B独立核算与逐月阻断清单。仅2018—2024，不选择因子，不修改研究规则。"""

import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from evaluate_factor_panel import (ALLOWED_PHASES, FACTORS, PANEL, PERIODS,
                                   diagnose, load_periods, write_window_csv)
from ashare_size.backtest.period_reader import read_phase_csv


def check(actual, expected, label):
    if not math.isclose(float(actual), float(expected), rel_tol=1e-10, abs_tol=1e-12):
        raise AssertionError(f"independent check failed: {label}")


def main():
    out = ROOT / "reports/local/week2_B_audit"
    out.mkdir(parents=True, exist_ok=True)
    config = load_periods(PERIODS)
    window = out / "input_2018_2024.csv"
    write_window_csv(PANEL, window)
    monthly, examples = [], []
    for phase in ALLOWED_PHASES:
        frame = read_phase_csv(window, phase=phase, config=config, data_kind="REAL")
        for factor in FACTORS:
            for month, rows in frame.groupby("return_month", sort=True):
                d = diagnose(rows, factor)
                monthly.append({"phase": phase, "factor": factor, "return_month": month,
                                "input_count": len(rows), "selected_count": d["selected_rows"],
                                "missing_score_count": d["missing_score_rows"],
                                "missing_price_count": len(d["blocking_rows"]),
                                "blockers": json.dumps(d["blocking_rows"], ensure_ascii=False),
                                "ready_for_price_evaluation": d["selected_rows"] >= 5 and not d["blocking_rows"]})
            if phase == "development":
                continue  # 只诊断，不拼接可用月份，不计算开发期收益。
            directory = ROOT / "reports/local/panel_eval_2018_2024" / phase / factor
            holdings = pd.read_csv(directory / "holdings.csv", dtype={"stock_id": str})
            returns = pd.read_csv(directory / "returns.csv")
            nav = pd.read_csv(directory / "nav.csv")
            metrics = pd.read_csv(directory / "metrics.csv")
            ics = pd.read_csv(directory / "rank_ic.csv")
            for month, rows in frame.groupby("return_month", sort=True):
                # 从源表独立重建，不调用evaluate_research。
                chosen = rows[rows.eligible.eq("true")].copy()
                chosen["score"] = pd.to_numeric(chosen[factor], errors="coerce")
                chosen = chosen[chosen.score.notna()].sort_values(["score", "stock_id"])
                n = len(chosen)
                if n < 5:
                    raise AssertionError("completed period has insufficient stocks")
                chunks = np.array_split(np.arange(n), 5)
                realized = []
                for i, indices in enumerate(chunks, 1):
                    group = f"Q{i}"
                    selected = chosen.iloc[indices]
                    hs = holdings[holdings.return_month.eq(month) & holdings.group.eq(group)]
                    if set(selected.stock_id) != set(hs.stock_id):
                        raise AssertionError("holding membership mismatch")
                    for weight in hs.weight:
                        check(weight, 1/len(selected), "equal weights")
                    raw_returns = [float(r.next_close_adjusted)/float(r.close_adjusted)-1
                                   for r in selected.itertuples()]
                    expected = math.fsum(raw_returns)/len(raw_returns)
                    actual = returns[returns.return_month.eq(month) & returns.series.eq(group)]["return"].iloc[0]
                    check(actual, expected, "group return")
                    realized.extend(raw_returns)
                    if month == sorted(frame.return_month.unique())[0] and group == "Q5":
                        examples.append({"phase": phase, "factor": factor, "return_month": month,
                                         "group": group, "stocks": ";".join(selected.stock_id),
                                         "weights": ";".join(str(1/len(selected)) for _ in indices),
                                         "independent_group_return": expected})
                benchmark = returns[returns.return_month.eq(month) & returns.series.eq("BENCHMARK")]["return"].iloc[0]
                check(benchmark, math.fsum(realized)/len(realized), "benchmark")
                # 平均秩用显式中心化内积重算相关。
                x = chosen.score.rank(method="average").to_numpy(float)
                y = pd.Series([float(r.next_close_adjusted)/float(r.close_adjusted)-1
                               for r in chosen.itertuples()]).rank(method="average").to_numpy(float)
                x, y = x-x.mean(), y-y.mean()
                denominator = math.sqrt(float(x@x)*float(y@y))
                actual_ic = ics[ics.return_month.eq(month)].rank_ic.iloc[0]
                if denominator:
                    check(actual_ic, float(x@y)/denominator, "rank IC")
                elif not pd.isna(actual_ic):
                    raise AssertionError("constant ranks must have NA IC")
            for series, rows in nav.groupby("series"):
                value, peak, worst = 1.0, 1.0, 0.0
                check(rows.iloc[0].nav, 1, "initial NAV")
                for r in rows.iloc[1:].itertuples():
                    ret = returns[returns.return_month.eq(r.return_month) & returns.series.eq(series)]["return"].iloc[0]
                    value *= 1+ret
                    check(r.nav, value, "NAV")
                    peak = max(peak, value)
                    worst = min(worst, value/peak-1)
                check(metrics[metrics.series.eq(series)].max_drawdown.iloc[0], worst, "drawdown")
    audit = pd.DataFrame(monthly)
    audit.to_csv(out / "monthly_readiness.csv", index=False)
    pd.DataFrame(examples).to_csv(out / "holding_examples.csv", index=False)
    summary = {"source": "REAL", "window": "2018-2024", "universe": "ten_preselected_stocks",
               "panel_sha256": hashlib.sha256(PANEL.read_bytes()).hexdigest(),
               "independent_completed_phase_factor_checks": 8,
               "monthly_diagnostics": len(audit), "holding_examples": len(examples),
               "blocked_months_by_factor": audit[~audit.ready_for_price_evaluation].groupby(["phase", "factor"]).size().to_dict(),
               "business_acceptance": False, "final_test_performance_computed": False,
               "calendar_independently_verified": False}
    summary["blocked_months_by_factor"] = {"/".join(k): int(v) for k, v in summary["blocked_months_by_factor"].items()}
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
