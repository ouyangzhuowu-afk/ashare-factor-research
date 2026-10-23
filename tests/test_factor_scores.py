"""因子公式与停牌缺口：缺价保持缺失，不跳到相邻交易日。"""

import unittest

import numpy as np
import pandas as pd

from src.ashare_size.factors.panel import factor_values, screen_asof
from src.ashare_size.factors.scores import (
    low_vol_score,
    momentum_score,
    reversal_score,
    session_lag,
    size_score_float,
)


class FactorScoreTests(unittest.TestCase):
    def test_formulas(self):
        self.assertAlmostEqual(reversal_score(11.0, 10.0), -0.1)
        self.assertAlmostEqual(momentum_score(12.0, 10.0), 0.2)
        self.assertAlmostEqual(size_score_float(np.e), -1.0)
        flat = [10.0] * 21
        self.assertAlmostEqual(low_vol_score(flat), 0.0)
        self.assertIsNone(low_vol_score([10.0] * 20 + [None]))
        self.assertIsNone(reversal_score(10.0, None))

    def test_low_vol_matches_sample_std(self):
        closes = [10.0]
        for ret in (0.01, -0.01) * 10:
            closes.append(closes[-1] * (1.0 + ret))
        returns = [closes[i] / closes[i - 1] - 1.0 for i in range(1, 21)]
        self.assertAlmostEqual(low_vol_score(closes), -float(np.std(returns, ddof=1)))

    def test_lag_does_not_skip_missing_stock_price(self):
        calendar = pd.bdate_range("2020-01-01", periods=30)
        asof = calendar[-1]
        self.assertEqual(session_lag(calendar, asof, 20), pd.Timestamp(calendar[-21]))
        hfq = pd.Series(10.0, index=pd.DatetimeIndex(calendar).normalize())
        lag = session_lag(calendar, asof, 20)
        hfq = hfq.drop(lag)
        values = factor_values(calendar, str(asof.date()), hfq, float_market_cap_yuan=100.0)
        self.assertIsNone(values["reversal_20"])
        self.assertIsNone(values["low_vol_20"])
        self.assertIn("reversal_20", values["score_notes"])

    def test_screen_true_only_when_evidence_complete(self):
        eligible, reason = screen_asof(
            st_coverage="covered",
            st_status="normal",
            delist_covered=True,
            delist_active=True,
            listing_date="2010-01-01",
            asof="2018-01-31",
            raw_close=10.0,
            hfq_close=20.0,
            shares=1000.0,
            hfq_shares=1000.0,
        )
        self.assertEqual(eligible, "true")
        self.assertEqual(reason, "")
        blocked, why = screen_asof(
            st_coverage="uncovered",
            st_status="unknown",
            delist_covered=False,
            delist_active=None,
            listing_date="2010-01-01",
            asof="2018-01-31",
            raw_close=10.0,
            hfq_close=20.0,
            shares=1000.0,
            hfq_shares=1000.0,
        )
        self.assertEqual(blocked, "unknown")
        self.assertIn("historical_st_unknown", why)
        self.assertIn("historical_delisting_status_unknown", why)


if __name__ == "__main__":
    unittest.main()
