"""手算对照与防止未来信息筛选的研究评价测试。"""

from pathlib import Path
import sys
import unittest

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from demo_research import simulated_panel
from ashare_size.backtest.research import evaluate_research


class ResearchTests(unittest.TestCase):
    def setUp(self):
        self.panel = simulated_panel()
        self.panel["return_month"] = self.panel.research_return_month
        self.calendar = pd.read_csv(ROOT / "tests/fixtures/demo_calendar.csv", dtype=str).asof_date

    def run_panel(self, panel=None):
        return evaluate_research(self.panel if panel is None else panel,
                                 score_column="size_score_float", calendar=self.calendar)

    def test_manual_nav_benchmark_and_ic(self):
        r = self.run_panel()
        last = r["nav"].groupby("series").tail(1).set_index("series").nav
        self.assertAlmostEqual(last.Q5, 1.157625)
        self.assertAlmostEqual(last.Q1, .941192)
        self.assertAlmostEqual(last.BENCHMARK, 1.008**3)
        # score十个不同名次，收益每两只并列：平均秩相关=sqrt(80/82.5)。
        np.testing.assert_allclose(r["rank_ic"].rank_ic, np.sqrt(32/33))
        np.testing.assert_allclose(r["returns"].query("series == 'Q5_MINUS_Q1'")["return"], .07)
        self.assertNotIn("Q5_MINUS_Q1", r["nav"].series.tolist())

    def test_shuffled_input_invariant(self):
        a, b = self.run_panel(), self.run_panel(self.panel.sample(frac=1, random_state=42))
        for name in ("holdings", "returns", "nav", "rank_ic", "metrics", "coverage"):
            pd.testing.assert_frame_equal(a[name], b[name])

    def test_ties_and_remainder(self):
        p = self.panel[self.panel.return_month.eq("2018-01")].iloc[:7].copy()
        p["size_score_float"] = 1
        r = self.run_panel(p)
        self.assertEqual(r["holdings"].groupby("group").size().tolist(), [2, 2, 1, 1, 1])
        self.assertEqual(r["holdings"].stock_id.tolist(), sorted(p.stock_id))
        self.assertTrue(r["rank_ic"].rank_ic.isna().all())

    def test_missing_future_price_stops_not_filters(self):
        p = self.panel.copy()
        p.loc[0, "next_close_adjusted"] = ""
        with self.assertRaisesRegex(ValueError, "停止业绩"):
            self.run_panel(p)

    def test_string_dtype_blank_price_is_not_skipped(self):
        p = self.panel.copy()
        p["close_adjusted"] = p["close_adjusted"].astype("string")
        p["next_close_adjusted"] = p["next_close_adjusted"].astype("string")
        p.loc[0, "next_close_adjusted"] = ""
        with self.assertRaisesRegex(ValueError, "停止业绩"):
            self.run_panel(p)

    def test_missing_score_excluded_before_selection(self):
        p = self.panel.copy()
        p.loc[0, "size_score_float"] = np.nan
        r = self.run_panel(p)
        self.assertEqual(len(r["holdings"]), 29)
        self.assertEqual(r["coverage"].missing_score_count.sum(), 1)
        self.assertEqual(r["exclusions"].iloc[0].reason, "missing_score")

    def test_future_prices_do_not_change_holdings(self):
        p = self.panel.copy()
        p["next_close_adjusted"] = pd.to_numeric(p.next_close_adjusted)*3
        a, b = self.run_panel(), self.run_panel(p)
        pd.testing.assert_frame_equal(a["holdings"][["stock_id", "group", "weight"]],
                                      b["holdings"][["stock_id", "group", "weight"]])

    def test_missing_month_rejected(self):
        with self.assertRaisesRegex(ValueError, "缺口"):
            self.run_panel(self.panel[self.panel.return_month.ne("2018-02")])

    def test_dates_cannot_jump_month_or_calendar(self):
        for col, value in (("return_month", "2018-03"), ("next_asof_date", "2018-01-30")):
            p = self.panel.copy()
            p.loc[0, col] = value
            with self.assertRaises(ValueError):
                self.run_panel(p)

    def test_fewer_than_five_and_duplicates(self):
        with self.assertRaisesRegex(ValueError, "少于5"):
            self.run_panel(self.panel.iloc[:4])
        with self.assertRaisesRegex(ValueError, "重复"):
            self.run_panel(pd.concat([self.panel, self.panel.iloc[:1]]))

    def test_unknown_not_selected(self):
        p = self.panel.copy()
        p.loc[0, "eligible"] = "unknown"
        r = self.run_panel(p)
        self.assertEqual(len(r["holdings"]), 29)
        self.assertEqual(r["coverage"].ineligible_count.sum(), 1)

    def test_nonpositive_and_invalid_values(self):
        for col, value in (("next_close_adjusted", "0"), ("close_adjusted", "-1"),
                           ("size_score_float", float("inf")), ("size_score_float", "bad"),
                           ("eligible", True), ("stock_id", 1)):
            p = self.panel.copy().astype(object)
            p.loc[0, col] = value
            with self.assertRaises(ValueError):
                self.run_panel(p)

    def test_drawdown_includes_initial_nav(self):
        r = self.run_panel(self.panel[self.panel.return_month.eq("2018-01")])
        m = r["metrics"].set_index("series")
        self.assertAlmostEqual(m.loc["Q1", "max_drawdown"], -.02)
        self.assertTrue(pd.isna(m.loc["Q1", "annualized_volatility"]))

    def test_final_period_cannot_bypass_reader(self):
        p = self.panel.copy()
        p["signal_month"], p["return_month"] = "2024-12", "2025-01"
        p = p.drop_duplicates(["stock_id", "signal_month"])
        with self.assertRaises(PermissionError):
            self.run_panel(p)

    def test_input_not_mutated(self):
        before = self.panel.copy(deep=True)
        self.run_panel()
        pd.testing.assert_frame_equal(before, self.panel)


if __name__ == "__main__":
    unittest.main()
