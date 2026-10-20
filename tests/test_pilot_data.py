"""纯合成表只验证审计逻辑，不写入真实原始数据目录。"""

from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

import pandas as pd
from scripts.pilot_data import SCHEMAS, audit_frame, audit_pair, collect, request_plan


def synthetic_daily():
    return pd.DataFrame({"date": ["2017-12-01", "2018-01-02", "2018-02-01", "2018-03-01"],
                         "open": [10]*4, "high": [11]*4, "low": [9]*4, "close": [10]*4,
                         "volume": [100]*4, "amount": [1000]*4,
                         "outstanding_share": [10000, 10000, 20000, 20000],
                         "turnover": [0.01, 0.01, 0.005, 0.005]})


class PilotTests(unittest.TestCase):
    def test_plan_fixed(self):
        plan = request_plan()
        self.assertEqual({r["stock_id"] for r in plan}, {"000001", "000002", "603777"})
        self.assertEqual(len(plan), 15)
        for request in plan:
            if request["endpoint"] in SCHEMAS:
                self.assertEqual((request["params"]["start_date"], request["params"]["end_date"]), ("20171201", "20180331"))

    def test_normal_and_share_change(self):
        result = audit_frame(synthetic_daily(), "stock_zh_a_daily")
        self.assertEqual(result["issues"], [])
        self.assertEqual(result["share_changes"], 1)
        self.assertEqual(result["turnover_identity_bad"], 0)
        self.assertEqual(result["cap_type_candidate"], "float")

    def test_bad_data(self):
        for field, value in [("date", "future"), ("date", "2019-01-01"), ("close", 0),
                             ("close", float("inf")), ("outstanding_share", -1), ("turnover", 50)]:
            with self.subTest(field=field, value=value):
                frame = synthetic_daily()
                if field != "date":
                    frame[field] = frame[field].astype(float)
                frame.loc[0, field] = value
                self.assertTrue(audit_frame(frame, "stock_zh_a_daily")["issues"])

    def test_empty_missing_duplicate_and_gap(self):
        self.assertIn("empty_response", audit_frame(pd.DataFrame(), "stock_zh_a_daily")["issues"])
        frame = synthetic_daily()
        self.assertIn("schema_mismatch", audit_frame(frame.drop(columns="amount"), "stock_zh_a_daily")["issues"])
        self.assertIn("duplicate_dates", audit_frame(pd.concat([frame, frame.iloc[:1]]), "stock_zh_a_daily")["issues"])
        self.assertEqual(audit_frame(frame.drop(index=2), "stock_zh_a_daily")["missing_months"], ["2018-02"])

    def test_listing_and_current_cap(self):
        frame = pd.DataFrame({"item": ["上市时间", "总市值"], "value": ["19910403", 100]})
        result = audit_frame(frame, "stock_individual_info_em")
        self.assertEqual(result["listing_date"], "1991-04-03")
        self.assertFalse(result["current_cap_usable_for_history"])
        missing = audit_frame(frame[frame["item"] != "上市时间"], "stock_individual_info_em")
        self.assertIn("listing_date_missing_or_invalid", missing["issues"])

    def test_timeout_and_crash(self):
        request = request_plan()[0]
        with patch("scripts.pilot_data.subprocess.run", side_effect=subprocess.TimeoutExpired("probe", 1)):
            self.assertEqual(collect(request, Path("unused.csv"), 1)["status"], "timeout")
        with patch("scripts.pilot_data.subprocess.run", return_value=subprocess.CompletedProcess([], -7, "", "crash")):
            self.assertEqual(collect(request, Path("unused.csv"), 1)["status"], "failed")

    def test_pair_and_units(self):
        raw, adjusted = synthetic_daily(), synthetic_daily()
        adjusted["close"] = adjusted["close"] * 2
        east = pd.DataFrame({"日期": raw["date"], "收盘": raw["close"], "成交量": raw["volume"] / 100})
        result = audit_pair(raw, adjusted, east)
        self.assertEqual(result["shares_mismatch_dates"], 0)
        self.assertTrue(result["cap_inverse_check"])
        self.assertEqual(result["cross_source"]["volume_hands_to_shares_mismatch"], 0)
        self.assertFalse(result["formal_panel_ready"])
        self.assertEqual(audit_pair(raw, adjusted.drop(index=0))["unpaired_dates"], 1)
        adjusted.loc[0, "outstanding_share"] *= 2
        self.assertEqual(audit_pair(raw, adjusted)["shares_mismatch_dates"], 1)

    def test_pair_bad_dates(self):
        raw = synthetic_daily()
        with self.assertRaises(ValueError):
            audit_pair(pd.concat([raw, raw.iloc[:1]]), raw)
        far = raw.copy()
        far["date"] = ["2020-01-01", "2020-01-02", "2020-01-03", "2020-01-04"]
        with self.assertRaises(ValueError):
            audit_pair(raw, far)


if __name__ == "__main__":
    unittest.main()
