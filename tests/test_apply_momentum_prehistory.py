"""动量前置只补历史不够的 score，不停牌填价，不改其他列。"""

import csv
from pathlib import Path
import sys
import tempfile
import unittest

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from apply_momentum_prehistory import (  # noqa: E402
    apply_rows,
    combine_prices,
    month_end_mismatches,
    write_panel,
    read_panel,
)


def calendar(n: int = 200) -> pd.DatetimeIndex:
    return pd.bdate_range("2017-01-02", periods=n)


class MomentumPrehistoryTests(unittest.TestCase):
    def test_fills_only_history_gap_and_skips_halt(self):
        days = calendar(180)
        asof = days[150]
        lag20 = days[130]
        lag120 = days[30]
        self.assertLess(lag120, pd.Timestamp("2017-12-01"))
        prices = pd.Series(100.0, index=days)
        prices.loc[lag20] = 110.0
        prices.loc[lag120] = 100.0
        halted = days[140]
        prices = prices.drop(halted)
        gaps = {"000001": [(halted, halted)]}
        combined = combine_prices({"000001": prices.iloc[:80]}, {"000001": prices.iloc[80:]}, gaps)
        rows = [
            {
                "stock_id": "000001",
                "signal_month": "2018-05",
                "asof_date": asof.strftime("%Y-%m-%d"),
                "research_return_month": "2018-06",
                "research_return_phase": "development",
                "momentum_120_20": "",
                "score_notes": "momentum_120_20:missing_hfq_on_calendar_lag",
                "close_adjusted": "100.0",
                "eligible": "true",
            },
            {
                "stock_id": "000001",
                "signal_month": "2018-06",
                "asof_date": days[160].strftime("%Y-%m-%d"),
                "research_return_month": "2018-07",
                "research_return_phase": "development",
                "momentum_120_20": "",
                "score_notes": "momentum_120_20:missing_hfq_on_calendar_lag",
                "close_adjusted": "",
                "eligible": "false",
            },
        ]
        # 第二行的 t-20 落在停牌日，不能补。
        self.assertEqual(days[140], days[160 - 20])
        report = apply_rows(rows, days, combined, gaps)
        self.assertEqual(len(report["filled"]), 1)
        self.assertAlmostEqual(float(rows[0]["momentum_120_20"]), 0.1)
        self.assertEqual(rows[0]["score_notes"], "")
        self.assertEqual(rows[0]["eligible"], "true")
        self.assertEqual(rows[1]["momentum_120_20"], "")
        self.assertEqual(report["left_blank"][0]["reason"], "lag_inside_known_halt")

    def test_month_end_mismatch_is_reported(self):
        day = pd.Timestamp("2018-01-31")
        prices = {"000001": pd.Series([10.0], index=[day])}
        rows = [{
            "stock_id": "000001",
            "signal_month": "2018-01",
            "asof_date": "2018-01-31",
            "close_adjusted": "11.0",
        }]
        problems = month_end_mismatches(rows, prices)
        self.assertEqual(len(problems), 1)

    def test_rewrite_keeps_other_columns(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "panel.csv"
            rows = [{
                "stock_id": "000001",
                "momentum_120_20": "",
                "score_notes": "momentum_120_20:missing_hfq_on_calendar_lag",
                "close_adjusted": "1534.0",
            }]
            write_panel(path, list(rows[0]), rows)
            fieldnames, loaded = read_panel(path)
            loaded[0]["momentum_120_20"] = "0.1"
            loaded[0]["score_notes"] = ""
            write_panel(path, fieldnames, loaded)
            text = path.read_text(encoding="utf-8")
            self.assertIn("1534.0", text)
            self.assertNotIn("missing_hfq", text)


if __name__ == "__main__":
    unittest.main()
