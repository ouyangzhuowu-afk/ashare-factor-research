"""简称链与除权残差：无 ST 标记才 covered；有 ST 仍 unknown。"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from ashare_size.data.corp_actions import ex_date_residual, ex_date_set_verified
from ashare_size.data.name_chains import coverage_from_name_chain, parse_name_chain


class NameChainTests(unittest.TestCase):
    def test_never_st_chain_is_covered_normal(self):
        names = parse_name_chain("浦发银行", "浦发银行→G浦发")
        cov = coverage_from_name_chain(names, "1999-11-10", "2018-03-30")
        self.assertEqual(cov["coverage"], "covered")
        self.assertEqual(cov["st_status"], "normal")
        self.assertEqual(cov["interval_start"], "1999-11-10")

    def test_chain_with_st_stays_unknown(self):
        names = parse_name_chain("退市吉恩", "吉恩镍业→*ST吉恩")
        cov = coverage_from_name_chain(names, "1990-01-01", "2018-01-31")
        self.assertEqual(cov["coverage"], "uncovered")
        self.assertEqual(cov["st_status"], "unknown")
        self.assertIn("st_marker", cov["reason"])

    def test_empty_former_uses_current_name(self):
        names = parse_name_chain("美的集团", None)
        self.assertEqual(names, ["美的集团"])
        cov = coverage_from_name_chain(names, "2013-09-18", "2017-12-29")
        self.assertEqual(cov["st_status"], "normal")

    def test_ex_date_residual_matches_hfq_when_formula_holds(self):
        prev_raw, cash10, bonus10, cap10 = 10.0, 1.0, 0.0, 0.0
        theoretical = (prev_raw - cash10 / 10) / 1.0
        # 市场本身涨 1%，后复权同步涨 1%，原价落在理论除权价再涨 1%
        raw_close = theoretical * 1.01
        result = ex_date_residual(prev_raw, raw_close, 20.0, 20.2, cash10, bonus10, cap10)
        self.assertLess(result["abs_gap_vs_hfq"], 1e-9)
        self.assertTrue(ex_date_set_verified([result["abs_gap_vs_hfq"]]))
        self.assertFalse(ex_date_set_verified([]))
        self.assertFalse(ex_date_set_verified([0.01]))


if __name__ == "__main__":
    unittest.main()
