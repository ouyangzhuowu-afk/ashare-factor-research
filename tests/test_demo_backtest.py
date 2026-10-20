"""B 的离线教学检查，均为模拟数据，不依赖行情网络。"""

from pathlib import Path
import sys
import unittest

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ashare_size.backtest.demo import read_calendar, read_panel, run_demo


class DemoTests(unittest.TestCase):
    def setUp(self):
        self.data = read_panel(ROOT / "tests/fixtures/demo_monthly.csv")
        self.calendar = read_calendar(ROOT / "tests/fixtures/demo_calendar.csv")

    def test_hand_calculated_results_and_initial_nav(self):
        result = run_demo(self.data, self.calendar)
        self.assertEqual(len(result.holdings), 30)
        self.assertEqual(len(result.returns), 15)
        self.assertEqual(len(result.nav), 20)
        expected = [1.157625, 1.061208, 1, 0.970299, 0.941192]
        for group, level in zip([f"Q{i}" for i in range(1, 6)], expected):
            rows = result.nav[result.nav.group.eq(group)]
            self.assertEqual(rows.nav.iloc[0], 1)
            self.assertAlmostEqual(rows.nav.iloc[-1], level, places=10)
        np.testing.assert_allclose(result.returns.weight_sum, 1)
        self.assertTrue(result.returns.stock_count.eq(2).all())

    def test_input_order_does_not_change_outputs(self):
        first = run_demo(self.data, self.calendar)
        second = run_demo(self.data.sample(frac=1, random_state=42), self.calendar.sample(frac=1, random_state=2))
        for attribute in ["holdings", "returns", "nav", "coverage"]:
            pd.testing.assert_frame_equal(getattr(first, attribute), getattr(second, attribute))

    def test_ties_use_stock_id_and_remainder_goes_to_first_group(self):
        self.data["market_cap"] = 1
        reduced = self.data[~self.data.stock_id.eq("SIM000010")]
        result = run_demo(reduced.sample(frac=1, random_state=1), self.calendar)
        selected = result.holdings[result.holdings.signal_month.eq("2017-12")]
        self.assertEqual(selected.groupby("group").size().tolist(), [2, 2, 2, 2, 1])
        self.assertEqual(selected[selected.group.eq("Q1")].stock_id.tolist(), ["SIM000001", "SIM000002"])

    def test_fewer_than_five_true_stocks(self):
        mask = self.data.stock_id.gt("SIM000004")
        self.data.loc[mask, ["eligible", "exclusion_reason"]] = ["unknown", "historical_st_unknown"]
        with self.assertRaisesRegex(ValueError, "少于5"):
            run_demo(self.data, self.calendar)

    def test_unknown_and_false_are_not_truthy(self):
        self.data.loc[self.data.stock_id.eq("SIM000010"), ["eligible", "exclusion_reason"]] = ["unknown", "unknown_status"]
        self.data.loc[self.data.stock_id.eq("SIM000009"), ["eligible", "exclusion_reason"]] = ["false", "excluded"]
        result = run_demo(self.data, self.calendar)
        self.assertTrue(result.coverage.eligible_true.eq(8).all())
        self.assertFalse(result.holdings.stock_id.isin(["SIM000009", "SIM000010"]).any())

    def test_missing_global_month_and_missing_stock_month(self):
        for mask in [self.data.signal_month.eq("2018-01"),
                     self.data.signal_month.eq("2018-01") & self.data.stock_id.eq("SIM000001")]:
            with self.subTest(mask_rows=int(mask.sum())), self.assertRaisesRegex(ValueError, "缺月|下一月|月份不一致"):
                run_demo(self.data[~mask], self.calendar)

    def test_nonconsecutive_calendar_cannot_skip_month(self):
        panel = self.data[~self.data.signal_month.eq("2018-01")]
        calendar = self.calendar[~self.calendar.signal_month.eq("2018-01")]
        with self.assertRaisesRegex(ValueError, "连续月份"):
            run_demo(panel, calendar)

    def test_duplicate_key(self):
        with self.assertRaisesRegex(ValueError, "重复"):
            run_demo(pd.concat([self.data, self.data.iloc[[0]]]), self.calendar)

    def test_missing_or_nonpositive_prices_and_caps(self):
        for field in ["close_adjusted", "close_raw", "market_cap"]:
            for value in [np.nan, 0, -1, np.inf]:
                panel = self.data.copy()
                panel[field] = panel[field].astype(float)
                panel.loc[0, field] = value
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    run_demo(panel, self.calendar)

    def test_missing_exit_price_and_stale_price(self):
        for field, value in [("close_adjusted", np.nan), ("price_date", "2018-03-29")]:
            panel = self.data.copy()
            panel.loc[panel.signal_month.eq("2018-03"), field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                run_demo(panel, self.calendar)

    def test_future_eligibility_does_not_remove_existing_holding(self):
        self.data.loc[self.data.signal_month.eq("2018-03"), ["eligible", "exclusion_reason"]] = ["unknown", "unknown_at_exit"]
        result = run_demo(self.data, self.calendar)
        self.assertEqual(len(result.holdings), 30)
        self.assertAlmostEqual(result.nav[result.nav.group.eq("Q1")].nav.iloc[-1], 1.157625)

    def test_future_prices_do_not_change_past_holdings(self):
        first = run_demo(self.data, self.calendar)
        self.data.loc[self.data.signal_month.eq("2018-03"), "close_adjusted"] *= 2
        second = run_demo(self.data, self.calendar)
        pd.testing.assert_frame_equal(first.holdings.drop(columns=["exit_adjusted", "stock_return", "weighted_return"]),
                                      second.holdings.drop(columns=["exit_adjusted", "stock_return", "weighted_return"]))
        pd.testing.assert_frame_equal(first.returns[first.returns.return_month.ne("2018-03")],
                                      second.returns[second.returns.return_month.ne("2018-03")])

    def test_grouping_uses_current_month_cap(self):
        self.data.loc[self.data.signal_month.eq("2018-01") & self.data.stock_id.eq("SIM000010"), "market_cap"] = 1
        result = run_demo(self.data, self.calendar)
        row = result.holdings[result.holdings.stock_id.eq("SIM000010")].set_index("signal_month")
        self.assertEqual(row.loc["2017-12", "group"], "Q5")
        self.assertEqual(row.loc["2018-01", "group"], "Q1")

    def test_heterogeneous_stock_returns_are_equally_weighted(self):
        mask = self.data.signal_month.eq("2018-01")
        self.data.loc[mask & self.data.stock_id.eq("SIM000001"), "close_adjusted"] = 110
        self.data.loc[mask & self.data.stock_id.eq("SIM000002"), "close_adjusted"] = 96
        result = run_demo(self.data, self.calendar)
        row = result.returns[result.returns.signal_month.eq("2017-12") & result.returns.group.eq("Q1")]
        self.assertAlmostEqual(row.group_return.iloc[0], 0.03)

    def test_real_data_mixed_caps_snapshots_and_boolean_flags_rejected(self):
        for field, value in [("source", "AKShare"), ("cap_type", "total"),
                             ("snapshot_id", "SIM-OTHER"), ("eligible", True),
                             ("stock_id", 1), ("asof_date", "2018-01-01")]:
            panel = self.data.copy()
            panel[field] = panel[field].astype(object)
            panel.loc[0, field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                run_demo(panel, self.calendar)


if __name__ == "__main__":
    unittest.main()
