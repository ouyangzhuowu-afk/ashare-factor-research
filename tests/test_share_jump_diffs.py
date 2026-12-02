"""股本跳变差异诊断：近邻解释不得写成已验证。"""

import sys
import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from ashare_size.data.share_jump_diffs import (
    build_share_jump_diff_report,
    diagnose_unmatched_jump,
)


class ShareJumpDiffTests(unittest.TestCase):
    def test_000002_style_a_share_field_now_matches_under_g4_policy(self):
        """G4 书面确认后：人民币普通股优先匹配；仍非公司行动已验证。"""
        daily = pd.DataFrame({
            "date": pd.to_datetime(["2017-12-29", "2018-01-02"]),
            "outstanding_share": [9709165105.0, 9715170043.0],
            "close": [10.0, 10.0],
        })
        cninfo = pd.DataFrame({
            "变动日期": ["2017-12-31"],
            "已流通股份": [1103012.5511],
            "人民币普通股": [971517.0043],
            "总股本": [1103915.2001],
            "变动原因": ["定期报告"],
        })
        report = build_share_jump_diff_report("000002", daily, cninfo, "2017-12-01", "2018-03-31")
        self.assertFalse(report["independent_corp_action_verified"])
        self.assertEqual(len(report["unmatched_diagnostics"]), 0)
        self.assertTrue(report["baseline_match"]["all_daily_jumps_matched"])
        self.assertEqual(report["baseline_match"]["matched_jumps"][0]["cninfo_field"], "人民币普通股")

    def test_post_window_cninfo_date_is_near_not_verified(self):
        daily_date = "2018-03-30"
        diag = diagnose_unmatched_jump(
            daily_date,
            6366694664.0,
            6358119286.0,
            pd.DataFrame({
                "变动日期": ["2018-05-03"],
                "已流通股份": [636669.4664],
                "人民币普通股": [636669.4664],
                "总股本": [658402.2574],
                "变动原因": ["期权行权"],
            }),
        )
        self.assertFalse(diag["verified"])
        self.assertTrue(diag["near_explanations"])
        self.assertGreater(diag["near_explanations"][0]["date_delta_days"], 0)


if __name__ == "__main__":
    unittest.main()
