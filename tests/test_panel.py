"""合成输入仅在内存/临时目录测试时点规则，绝不混入真实快照。"""

import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import pandas as pd

from scripts.build_panel import COLUMNS, build_monthly, calendar_period
from scripts.collect_panel_data import STOCKS, audit_reference, collect, load_verified, request_plan, snapshot_dirs


def synthetic_frames():
    dates = pd.bdate_range("2017-12-01", "2018-03-31").difference(
        pd.DatetimeIndex([pd.Timestamp("2018-01-01"), *pd.date_range("2018-02-15", "2018-02-21")]))
    frames = {("tool_trade_date_hist_sina", "market", ""): pd.DataFrame({"trade_date": dates})}
    for stock_id, _ in STOCKS:
        shares = [10000 if d < pd.Timestamp("2018-02-01") else 20000 for d in dates]
        raw = pd.DataFrame({"date": dates, "close": [10.0]*len(dates), "outstanding_share": shares})
        hfq = raw.copy()
        hfq["close"] = 20.0
        frames[("stock_zh_a_daily", stock_id, "")] = raw
        frames[("stock_zh_a_daily", stock_id, "hfq")] = hfq
    frames[("stock_info_sz_name_code", "sz", "")] = pd.DataFrame(
        {"A股代码": [s for s, e in STOCKS if e == "sz"], "A股上市日期": ["1991-01-29"]*4})
    frames[("stock_info_sh_name_code", "sh", "")] = pd.DataFrame(
        {"证券代码": [s for s, e in STOCKS if e == "sh"], "上市日期": ["2010-01-01"]*6})
    return frames


class PanelTests(unittest.TestCase):
    def test_contract_cap_dates_and_unknown(self):
        panel, evidence, calendar, audit = build_monthly(synthetic_frames(), "SIM-P05-test")
        self.assertEqual(list(panel.columns), COLUMNS)
        self.assertEqual(len(panel), 40)
        self.assertEqual(len(calendar), 80)
        self.assertEqual(audit["month_ends"], {"2017-12": "2017-12-29", "2018-01": "2018-01-31",
                                             "2018-02": "2018-02-28", "2018-03": "2018-03-30"})
        one = panel[panel.stock_id.eq("000001")]
        self.assertEqual(one.market_cap.tolist(), [100000, 100000, 200000, 200000])
        self.assertEqual(one.close_adjusted.tolist(), [20]*4)
        self.assertTrue(panel.price_date.eq(panel.asof_date).all())
        self.assertEqual(set(panel.eligible), {"unknown"})
        self.assertTrue(evidence.listing_age_pass.eq("true").all())
        self.assertEqual(audit["coverage"]["000001"]["observed_share_changes"], 1)
        self.assertFalse(audit["formal_research_ready"])

    def test_stale_missing_month_and_no_future_fill(self):
        frames = synthetic_frames()
        key = ("stock_zh_a_daily", "000001", "")
        raw = frames[key]
        frames[key] = raw[~raw.date.eq(pd.Timestamp("2017-12-29")) & ~raw.date.dt.month.eq(2)]
        panel, _, _, _ = build_monthly(frames, "SIM-P05-test")
        one = panel[panel.stock_id.eq("000001")].set_index("signal_month")
        self.assertEqual(one.loc["2017-12", "price_date"], "2017-12-28")
        self.assertIn("stale_price", one.loc["2017-12", "exclusion_reason"])
        self.assertTrue(pd.isna(one.loc["2018-02", "market_cap"]))
        self.assertEqual(one.loc["2018-02", "eligible"], "false")
        self.assertEqual(one.loc["2018-03", "market_cap"], 200000)
        self.assertIn("historical_st_unknown", one.loc["2018-02", "exclusion_reason"])

    def test_missing_adjusted_and_share_mismatch(self):
        frames = synthetic_frames()
        key = ("stock_zh_a_daily", "000001", "hfq")
        hfq = frames[key]
        hfq.loc[hfq.date.eq(pd.Timestamp("2018-01-31")), "outstanding_share"] = 99999
        frames[key] = hfq[~hfq.date.eq(pd.Timestamp("2017-12-29"))]
        panel, _, _, _ = build_monthly(frames, "SIM-P05-test")
        one = panel[panel.stock_id.eq("000001")].set_index("signal_month")
        self.assertIn("adjusted_price_missing_same_day", one.loc["2017-12", "exclusion_reason"])
        self.assertIn("raw_adjusted_share_mismatch", one.loc["2018-01", "exclusion_reason"])
        self.assertEqual(one.loc["2018-01", "eligible"], "false")

    def test_listing_six_calendar_months_and_future_delisting(self):
        frames = synthetic_frames()
        frames[("stock_info_sz_name_code", "sz", "")].loc[0, "A股上市日期"] = "2017-07-31"
        frames[("stock_info_sz_delist", "sz", "")] = pd.DataFrame(
            {"证券代码": ["000001"], "终止上市日期": ["2018-02-20"]})
        panel, _, _, _ = build_monthly(frames, "SIM-P05-test")
        one = panel[panel.stock_id.eq("000001")].set_index("signal_month")
        self.assertIn("listing_age_under_six_calendar_months", one.loc["2017-12", "exclusion_reason"])
        self.assertEqual(one.loc["2018-01", "eligible"], "unknown")
        self.assertNotIn("delisted_at_cutoff", one.loc["2018-01", "exclusion_reason"])
        self.assertIn("delisted_at_cutoff", one.loc["2018-02", "exclusion_reason"])
        self.assertEqual(len(one), 4)

    def test_missing_stock_and_listing_retained(self):
        frames = synthetic_frames()
        del frames[("stock_zh_a_daily", "000001", "")]
        del frames[("stock_info_sz_name_code", "sz", "")]
        panel, _, _, audit = build_monthly(frames, "SIM-P05-test")
        self.assertEqual(len(panel), 40)
        one = panel[panel.stock_id.eq("000001")]
        self.assertTrue(one.eligible.eq("false").all())
        self.assertTrue(one.exclusion_reason.str.contains("listing_date_unknown").all())
        self.assertEqual(len(audit["coverage"]["000001"]["missing_raw_trade_dates"]), 80)

    def test_shuffle_duplicates_nontrading_and_calendar_failure(self):
        frames = synthetic_frames()
        expected = build_monthly(frames, "SIM-P05-test")[0]
        shuffled = {k: v.sample(frac=1, random_state=7) for k, v in frames.items()}
        pd.testing.assert_frame_equal(build_monthly(shuffled, "SIM-P05-test")[0], expected)
        for bad in ("duplicate", "nontrading"):
            changed = synthetic_frames()
            key = ("stock_zh_a_daily", "000001", "")
            if bad == "duplicate":
                changed[key] = pd.concat([changed[key], changed[key].iloc[:1]])
            else:
                changed[key].loc[0, "date"] = pd.Timestamp("2017-12-02")
            with self.assertRaises(ValueError):
                build_monthly(changed, "SIM-P05-test")
        calendar = frames[("tool_trade_date_hist_sina", "market", "")]
        with self.assertRaises(ValueError):
            calendar_period(calendar.iloc[:-1])
        with self.assertRaises(ValueError):
            calendar_period(pd.DataFrame())

    def test_plan_reference_timeout_and_invalid_snapshot(self):
        self.assertEqual(len(request_plan()), 25)
        self.assertEqual(len({s for s, _ in STOCKS}), 10)
        bad = audit_reference(pd.DataFrame({"trade_date": ["2018-01-01", "bad"]}), "tool_trade_date_hist_sina")
        self.assertIn("invalid_dates", bad["issues"])
        with patch("scripts.collect_panel_data.subprocess.run", side_effect=subprocess.TimeoutExpired("x", 1)):
            self.assertEqual(collect(request_plan()[0], Path("unused"), 1)["status"], "timeout")
        for value in ("../bad", "P05-../bad", "P05-x\\bad"):
            with self.assertRaises(ValueError):
                snapshot_dirs(value)

    def test_raw_hash_and_plan_tampering(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            snapshot = "P05-test"
            raw, report = root/"data/raw"/snapshot, root/"reports"/snapshot
            raw.mkdir(parents=True)
            report.mkdir(parents=True)
            plan = request_plan()
            records = [{**r, "snapshot_id": snapshot, "status": "failed"} for r in plan]
            path = raw/"00_market_tool_trade_date_hist_sina.csv"
            content = b"trade_date\n2017-12-29\n"
            path.write_bytes(content)
            records[0].update(status="passed_checks", raw_sha256=hashlib.sha256(content).hexdigest())
            plan_path = report/"request_plan.json"
            plan_path.write_text(json.dumps({"snapshot_id": snapshot, "requests": plan}))
            (report/"requests.jsonl").write_text("\n".join(json.dumps(r) for r in records))
            with patch("scripts.collect_panel_data.ROOT", root):
                self.assertEqual(len(load_verified(snapshot)[0]), 1)
                path.write_bytes(content+b"2018-01-31\n")
                with self.assertRaisesRegex(ValueError, "摘要不符"):
                    load_verified(snapshot)
                plan_path.write_text(json.dumps({"snapshot_id": snapshot, "requests": plan[:-1]}))
                with self.assertRaisesRegex(ValueError, "固定请求"):
                    load_verified(snapshot)


if __name__ == "__main__":
    unittest.main()
