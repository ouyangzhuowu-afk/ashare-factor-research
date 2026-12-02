"""研究版月度描述统计与逐季剔除敏感性诊断（不做正式显著性推断）。"""

from __future__ import annotations

from pathlib import Path
from statistics import mean, median, stdev
from typing import Any

import pandas as pd

DEFAULT_FACTORS: tuple[str, ...] = (
    "reversal_20",
    "momentum_120_20",
    "low_vol_20",
    "size_score_float",
)
DEFAULT_WINDOWS: dict[str, tuple[str, str]] = {
    "validation": ("2022-01", "2022-12"),
    "stability": ("2023-01", "2024-12"),
}


def monthly_series(
    path: Path,
    field: str,
    months: pd.PeriodIndex,
    *,
    allow_missing: bool = False,
) -> pd.Series:
    """读取单因子月度输出并校验月份完整性与数值有限性。"""
    rows = pd.read_csv(path, dtype={"return_month": str})
    if field == "return":
        rows = rows.loc[rows["series"].eq("Q5_MINUS_Q1")]
    expected = months.astype(str).tolist()
    if sorted(rows["return_month"].tolist()) != expected:
        raise ValueError(f"收益月份缺失、重复或越界：{path}")
    values = pd.to_numeric(rows.set_index("return_month")[field], errors="raise")
    if values.isin([float("inf"), -float("inf")]).any() or (
        not allow_missing and values.isna().any()
    ):
        raise ValueError(f"月度指标含无效数值：{path}")
    return values.reindex(expected)


def describe_series(values: pd.Series) -> dict[str, Any]:
    """返回有效月数、缺失月数、均值、中位数、月度样本标准差与正收益月数。"""
    sample = values.dropna().tolist()
    return {
        "valid_months": len(sample),
        "missing_months": int(values.isna().sum()),
        "mean": mean(sample) if sample else None,
        "median": median(sample) if sample else None,
        "monthly_sample_sd": stdev(sample) if len(sample) > 1 else None,
        "positive_months": sum(value > 0 for value in sample),
    }


def omit_quarters(values: pd.Series, months: pd.PeriodIndex) -> dict[str, Any]:
    """逐个剔除自然季并观察剩余样本均值范围及是否跨零。"""
    quarters = months.asfreq("Q")
    omitted = []
    for quarter in quarters.unique():
        retained = describe_series(values.iloc[quarters != quarter])
        omitted.append(
            {
                "omitted_quarter": str(quarter),
                "mean": retained["mean"],
                "valid_months": retained["valid_months"],
            }
        )
    means = [item["mean"] for item in omitted if item["mean"] is not None]
    return {
        "omissions": omitted,
        "min_mean": min(means) if means else None,
        "max_mean": max(means) if means else None,
        "opposite_signs": (min(means) < 0 < max(means)) if means else None,
    }


def summarize_sensitivity_dir(
    input_dir: Path,
    *,
    factors: tuple[str, ...] = DEFAULT_FACTORS,
    windows: dict[str, tuple[str, str]] | None = None,
) -> dict[str, Any]:
    """对研究版月度明细目录汇总各阶段四因子的描述统计与逐季剔除结果。"""
    input_dir = Path(input_dir)
    active_windows = windows if windows is not None else DEFAULT_WINDOWS
    results: dict[str, Any] = {}
    for phase, (start, end) in active_windows.items():
        months = pd.period_range(start, end, freq="M")
        results[phase] = {}
        for factor in factors:
            folder = input_dir / phase / factor
            metrics = {
                "q5_minus_q1": monthly_series(folder / "returns.csv", "return", months),
                "rank_ic": monthly_series(
                    folder / "rank_ic.csv", "rank_ic", months, allow_missing=True
                ),
            }
            results[phase][factor] = {
                name: {**describe_series(values), "omit_quarters": omit_quarters(values, months)}
                for name, values in metrics.items()
            }
    return {
        "mode": "research",
        "universe": "ten_preselected_stocks",
        "development": "blocked",
        "phases": results,
    }
