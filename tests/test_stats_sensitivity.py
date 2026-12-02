"""研究版描述统计与逐季剔除敏感性诊断单元测试。"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from ashare_size.stats import (
    describe_series,
    monthly_series,
    omit_quarters,
    summarize_sensitivity_dir,
)


class StatsSensitivityTests(unittest.TestCase):
    def test_describe_series_handles_normal_single_and_empty(self):
        s = pd.Series([0.02, -0.01, 0.05, np.nan])
        stat = describe_series(s)
        self.assertEqual(stat["valid_months"], 3)
        self.assertEqual(stat["missing_months"], 1)
        self.assertEqual(stat["positive_months"], 2)
        self.assertAlmostEqual(stat["mean"], 0.02)
        self.assertAlmostEqual(stat["median"], 0.02)
        self.assertIsNotNone(stat["monthly_sample_sd"])

        single = describe_series(pd.Series([0.03, np.nan]))
        self.assertEqual(single["valid_months"], 1)
        self.assertIsNone(single["monthly_sample_sd"])

        empty = describe_series(pd.Series([np.nan, np.nan]))
        self.assertEqual(empty["valid_months"], 0)
        self.assertIsNone(empty["mean"])
        self.assertIsNone(empty["median"])

    def test_omit_quarters_detects_sign_flip_and_stability(self):
        months = pd.period_range("2022-01", "2022-12", freq="M")
        # Q1 很强正收益，其余三个季度微负：去掉 Q1 后均值转负，去掉其他季度均值仍正 -> 跨零
        vals = pd.Series([0.10, 0.10, 0.10] + [-0.01] * 9, index=months.astype(str))
        res = omit_quarters(vals, months)
        self.assertEqual(len(res["omissions"]), 4)
        self.assertTrue(res["opposite_signs"])
        self.assertLess(res["min_mean"], 0)
        self.assertGreater(res["max_mean"], 0)

        all_pos = pd.Series([0.02] * 12, index=months.astype(str))
        res_pos = omit_quarters(all_pos, months)
        self.assertFalse(res_pos["opposite_signs"])
        self.assertAlmostEqual(res_pos["min_mean"], 0.02)
        self.assertAlmostEqual(res_pos["max_mean"], 0.02)

    def test_monthly_series_validates_months_and_missing(self):
        months = pd.period_range("2022-01", "2022-03", freq="M")
        with tempfile.TemporaryDirectory() as tmpdir:
            p = Path(tmpdir) / "returns.csv"
            pd.DataFrame(
                {
                    "return_month": ["2022-01", "2022-02", "2022-03", "2022-01"],
                    "series": ["Q5_MINUS_Q1", "Q5_MINUS_Q1", "Q5_MINUS_Q1", "BENCHMARK"],
                    "return": [0.01, -0.02, 0.03, 0.005],
                }
            ).to_csv(p, index=False)
            got = monthly_series(p, "return", months)
            self.assertEqual(list(got.index), ["2022-01", "2022-02", "2022-03"])
            self.assertAlmostEqual(got.iloc[1], -0.02)

            p_bad = Path(tmpdir) / "ic.csv"
            pd.DataFrame(
                {"return_month": ["2022-01", "2022-02", "2022-03"], "rank_ic": [0.1, np.nan, 0.2]}
            ).to_csv(p_bad, index=False)
            with self.assertRaises(ValueError):
                monthly_series(p_bad, "rank_ic", months, allow_missing=False)
            ok = monthly_series(p_bad, "rank_ic", months, allow_missing=True)
            self.assertTrue(pd.isna(ok.iloc[1]))

            p_missing_month = Path(tmpdir) / "short.csv"
            pd.DataFrame(
                {"return_month": ["2022-01", "2022-03"], "rank_ic": [0.1, 0.2]}
            ).to_csv(p_missing_month, index=False)
            with self.assertRaises(ValueError):
                monthly_series(p_missing_month, "rank_ic", months, allow_missing=True)

    def test_summarize_sensitivity_dir_end_to_end(self):
        months = pd.period_range("2022-01", "2022-06", freq="M")
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            folder = root / "validation" / "reversal_20"
            folder.mkdir(parents=True)
            pd.DataFrame(
                {
                    "return_month": months.astype(str),
                    "series": ["Q5_MINUS_Q1"] * len(months),
                    "return": [0.01, 0.02, 0.03, -0.01, 0.02, 0.01],
                }
            ).to_csv(folder / "returns.csv", index=False)
            pd.DataFrame(
                {
                    "return_month": months.astype(str),
                    "rank_ic": [0.1, 0.2, np.nan, -0.1, 0.2, 0.3],
                }
            ).to_csv(folder / "rank_ic.csv", index=False)
            out = summarize_sensitivity_dir(
                root,
                factors=("reversal_20",),
                windows={"validation": ("2022-01", "2022-06")},
            )
            block = out["phases"]["validation"]["reversal_20"]
            self.assertEqual(block["q5_minus_q1"]["valid_months"], 6)
            self.assertEqual(block["rank_ic"]["valid_months"], 5)
            self.assertEqual(block["rank_ic"]["missing_months"], 1)
            self.assertEqual(len(block["q5_minus_q1"]["omit_quarters"]["omissions"]), 2)


if __name__ == "__main__":
    unittest.main()
