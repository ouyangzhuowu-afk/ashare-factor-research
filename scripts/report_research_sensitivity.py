"""汇总既有研究版月度输出，检查逐季剔除对均值的影响。"""

import json
from pathlib import Path
from statistics import mean, median, stdev

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "reports/local/panel_eval_2018_2024"
OUTPUT = ROOT / "reports/local/week3_statistics_B"
FACTORS = ("reversal_20", "momentum_120_20", "low_vol_20", "size_score_float")
WINDOWS = {"validation": ("2022-01", "2022-12"), "stability": ("2023-01", "2024-12")}


def monthly_series(path, field, months, *, allow_missing=False):
    rows = pd.read_csv(path, dtype={"return_month": str})
    if field == "return":
        rows = rows.loc[rows.series.eq("Q5_MINUS_Q1")]
    if sorted(rows.return_month.tolist()) != months.astype(str).tolist():
        raise ValueError(f"收益月份缺失、重复或越界：{path}")
    values = pd.to_numeric(rows.set_index("return_month")[field], errors="raise")
    if values.isin([float("inf"), -float("inf")]).any() or (not allow_missing and values.isna().any()):
        raise ValueError(f"月度指标含无效数值：{path}")
    return values.reindex(months.astype(str))


def describe(values):
    sample = values.dropna().tolist()
    return {
        "valid_months": len(sample), "missing_months": int(values.isna().sum()),
        "mean": mean(sample) if sample else None,
        "median": median(sample) if sample else None,
        "monthly_sample_sd": stdev(sample) if len(sample) > 1 else None,
        "positive_months": sum(value > 0 for value in sample),
    }


def omit_quarters(values, months):
    quarters = months.asfreq("Q")
    omitted = []
    for quarter in quarters.unique():
        retained = describe(values.iloc[quarters != quarter])
        omitted.append({"omitted_quarter": str(quarter), "mean": retained["mean"],
                        "valid_months": retained["valid_months"]})
    means = [item["mean"] for item in omitted if item["mean"] is not None]
    return {"omissions": omitted, "min_mean": min(means) if means else None,
            "max_mean": max(means) if means else None,
            "opposite_signs": min(means) < 0 < max(means) if means else None}


def main():
    results = {}
    for phase, (start, end) in WINDOWS.items():
        months = pd.period_range(start, end, freq="M")
        results[phase] = {}
        for factor in FACTORS:
            path = INPUT / phase / factor
            metrics = {
                "q5_minus_q1": monthly_series(path / "returns.csv", "return", months),
                "rank_ic": monthly_series(path / "rank_ic.csv", "rank_ic", months, allow_missing=True),
            }
            results[phase][factor] = {
                name: {**describe(values), "omit_quarters": omit_quarters(values, months)}
                for name, values in metrics.items()
            }
    result = {"mode": "research", "universe": "ten_preselected_stocks",
              "development": "blocked", "phases": results}
    OUTPUT.mkdir(parents=True, exist_ok=True)
    path = OUTPUT / "summary.json"
    path.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    print(f"8 phase-factor results written to {path}")


if __name__ == "__main__":
    main()
