"""历史 ST 与公司行动核验的离线边界测试；不用真实快照当通过条件。"""

import sys
import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from ashare_size.data.corp_actions import (
    cninfo_shares_to_shares,
    match_share_events,
    summarize_corp_action_universe,
    audit_stock_corp_actions,
)
from ashare_size.data.status_events import (
    classify_short_name,
    normalize_sz_rename_table,
    status_asof,
    evaluate_universe,
    audit_delist_tables,
    uniquify_sh_delist_for_join,
)
from scripts.build_panel import build_monthly
from tests.test_panel import synthetic_frames


class StatusEventTests(unittest.TestCase):
    def test_classify_short_name(self):
        self.assertEqual(classify_short_name("*ST海润"), "*ST")
        self.assertEqual(classify_short_name("S*ST佳电"), "S*ST")
        self.assertEqual(classify_short_name("ST星源"), "ST")
        self.assertEqual(classify_short_name("平安银行"), "normal")
        self.assertEqual(classify_short_name(""), "unknown")

    def test_status_asof_uses_last_rename_not_current_list(self):
        renames = normalize_sz_rename_table(pd.DataFrame({
            "变更日期": ["2012-08-02", "2018-02-01"],
            "证券代码": ["000001", "000001"],
            "变更前简称": ["深发展Ａ", "平安银行"],
            "变更后简称": ["平安银行", "*ST示例"],
        }))
        before = status_asof(renames, "000001", "2018-01-31")
        after = status_asof(renames, "000001", "2018-02-28")
        missing = status_asof(renames, "000333", "2018-01-31")
        self.assertEqual(before["st_status"], "normal")
        self.assertEqual(before["coverage"], "covered")
        self.assertEqual(after["st_status"], "*ST")
        self.assertEqual(missing["coverage"], "uncovered")
        self.assertEqual(missing["st_status"], "unknown")

    def test_evaluate_universe_marks_shanghai_uncovered(self):
        renames = normalize_sz_rename_table(pd.DataFrame({
            "变更日期": ["2012-08-02"],
            "证券代码": ["000001"],
            "变更前简称": ["深发展Ａ"],
            "变更后简称": ["平安银行"],
        }))
        frame = evaluate_universe(
            renames,
            [("000001", "sz"), ("600000", "sh")],
            ["2017-12-29"],
        )
        sz = frame[frame.stock_id.eq("000001")].iloc[0]
        sh = frame[frame.stock_id.eq("600000")].iloc[0]
        self.assertEqual(sz["coverage"], "covered")
        self.assertEqual(sh["coverage"], "uncovered")
        self.assertIn("shanghai", sh["reason"])

    def test_delist_duplicate_blocks_unique_join(self):
        sz = pd.DataFrame({"证券代码": ["000001"], "终止上市日期": ["2019-01-01"]})
        sh = pd.DataFrame({
            "公司代码": ["600190", "600190"],
            "公司简称": ["退市锦港", "退市锦港"],
            "上市日期": ["1998-05-19", "1999-06-09"],
            "暂停上市日期": ["2025-07-28", "2025-07-28"],
        })
        audit = audit_delist_tables(sz, sh)
        # 去重后可代码连接，但仍不能证明历史未退市
        self.assertTrue(audit["usable_for_unique_historical_join"])
        self.assertFalse(audit["proves_historical_non_delisting"])
        self.assertEqual(audit["sh"]["duplicate_codes"], 1)

    def test_share_match_wan_shares_and_unmatched(self):
        daily = pd.DataFrame({
            "date": pd.to_datetime(["2017-12-29", "2018-01-02"]),
            "outstanding_share": [1.0e10, 16917983372.0],
            "close": [10.0, 10.0],
        })
        cninfo = pd.DataFrame({
            "变动日期": ["2017-12-31"],
            "已流通股份": [1691798.3372],
            "总股本": [1717041.1366],
            "变动原因": ["定期报告"],
        })
        matched = match_share_events(daily, cninfo, "2017-12-01", "2018-03-31")
        self.assertTrue(matched["all_daily_jumps_matched"])
        self.assertEqual(cninfo_shares_to_shares(1691798.3372), 16917983372.0)

        bad = match_share_events(
            daily,
            pd.DataFrame({"变动日期": ["2017-12-31"], "已流通股份": [1.0], "总股本": [1.0], "变动原因": ["x"]}),
            "2017-12-01",
            "2018-03-31",
        )
        self.assertFalse(bad["all_daily_jumps_matched"])

    def test_share_match_prefers_a_share_float_field(self):
        """书面确认后：日线优先对齐人民币普通股，而非已流通股份。"""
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
        matched = match_share_events(daily, cninfo, "2017-12-01", "2018-03-31")
        self.assertTrue(matched["all_daily_jumps_matched"])
        self.assertEqual(matched["matched_jumps"][0]["cninfo_field"], "人民币普通股")

    def test_share_match_lookforward_for_post_window_cninfo_date(self):
        daily = pd.DataFrame({
            "date": pd.to_datetime(["2018-03-29", "2018-03-30"]),
            "outstanding_share": [6358119286.0, 6366694664.0],
            "close": [10.0, 10.0],
        })
        cninfo = pd.DataFrame({
            "变动日期": ["2018-05-03"],
            "已流通股份": [636669.4664],
            "人民币普通股": [636669.4664],
            "总股本": [658402.2574],
            "变动原因": ["期权行权"],
        })
        matched = match_share_events(
            daily, cninfo, "2017-12-01", "2018-03-31", lookforward_days=40
        )
        self.assertTrue(matched["all_daily_jumps_matched"])
        self.assertEqual(matched["lookforward_days"], 40)

    def test_uniquify_sh_delist_does_not_claim_history(self):
        sh = pd.DataFrame({
            "公司代码": ["600190", "600190"],
            "公司简称": ["退市锦港", "退市锦港"],
            "上市日期": ["1998-05-19", "1999-06-09"],
            "暂停上市日期": ["2025-07-28", "2025-07-28"],
        })
        uniq, audit = uniquify_sh_delist_for_join(sh)
        self.assertEqual(len(uniq), 1)
        self.assertTrue(audit["join_key_unique"])
        self.assertFalse(audit["proves_historical_non_delisting"])
        full = audit_delist_tables(
            pd.DataFrame({"证券代码": ["000001"], "终止上市日期": ["2019-01-01"]}),
            sh,
        )
        self.assertTrue(full["usable_for_unique_historical_join"])
        self.assertFalse(full["proves_historical_non_delisting"])

    def test_panel_clears_st_unknown_only_when_covered_normal(self):
        frames = synthetic_frames()
        lookup = {
            ("000001", "2017-12-29"): {
                "st_status": "normal", "coverage": "covered",
                "source": "AKShare:stock_info_sz_change_name:简称变更",
            },
            ("000001", "2018-01-31"): {
                "st_status": "normal", "coverage": "covered",
                "source": "AKShare:stock_info_sz_change_name:简称变更",
            },
            ("000001", "2018-02-28"): {
                "st_status": "normal", "coverage": "covered",
                "source": "AKShare:stock_info_sz_change_name:简称变更",
            },
            ("000001", "2018-03-30"): {
                "st_status": "normal", "coverage": "covered",
                "source": "AKShare:stock_info_sz_change_name:简称变更",
            },
        }
        panel, evidence, _, audit = build_monthly(frames, "SIM-P06", status_lookup=lookup)
        one = panel[panel.stock_id.eq("000001")]
        self.assertTrue(one.exclusion_reason.str.contains("historical_st_unknown").eq(False).all())
        # 退市历史覆盖仍未知，故仍不可正式研究 / 仍非 true。
        self.assertTrue(one.eligible.ne("true").all())
        self.assertTrue(one.exclusion_reason.str.contains("historical_delisting_status_unknown").all())
        self.assertEqual(set(evidence.loc[evidence.stock_id.eq("000001"), "historical_st"]), {"normal"})
        other = panel[panel.stock_id.eq("600000")]
        self.assertTrue(other.exclusion_reason.str.contains("historical_st_unknown").all())
        self.assertFalse(audit["formal_research_ready"])

    def test_eligible_true_requires_covered_st_and_active_delist(self):
        frames = synthetic_frames()
        asofs = ["2017-12-29", "2018-01-31", "2018-02-28", "2018-03-30"]
        status = {("000001", day): {
            "st_status": "normal", "coverage": "covered", "source": "name_chain",
        } for day in asofs}
        active = {("000001", day): {
            "coverage": "covered", "active": True, "source": "historical_pool",
        } for day in asofs}
        panel, _, _, audit = build_monthly(
            frames, "SIM-P06", status_lookup=status, delist_lookup=active
        )
        one = panel[panel.stock_id.eq("000001")]
        self.assertTrue(one.eligible.eq("true").all())
        self.assertTrue(one.exclusion_reason.eq("").all())
        other = panel[panel.stock_id.eq("600000")]
        self.assertTrue(other.eligible.eq("unknown").all())
        self.assertEqual(audit["sample_eligible_true_rows"], 4)
        self.assertFalse(audit["formal_research_ready"])
        inactive = {("000001", day): {
            "coverage": "covered", "active": False, "source": "historical_pool",
        } for day in asofs}
        blocked, _, _, _ = build_monthly(
            frames, "SIM-P06", status_lookup=status, delist_lookup=inactive
        )
        bad = blocked[blocked.stock_id.eq("000001")]
        self.assertTrue(bad.eligible.eq("false").all())
        self.assertTrue(bad.exclusion_reason.str.contains("delisted_at_cutoff").all())

    def test_st_flag_becomes_false_not_true(self):
        frames = synthetic_frames()
        lookup = {("000001", d): {
            "st_status": "*ST", "coverage": "covered",
            "source": "AKShare:stock_info_sz_change_name:简称变更",
        } for d in ["2017-12-29", "2018-01-31", "2018-02-28", "2018-03-30"]}
        panel, _, _, _ = build_monthly(frames, "SIM-P06", status_lookup=lookup)
        one = panel[panel.stock_id.eq("000001")]
        self.assertTrue((one.eligible == "false").all())
        self.assertTrue(one.exclusion_reason.str.contains("historical_st_*ST", regex=False).all())

    def test_corp_summary_never_claims_full_verification(self):
        daily = pd.DataFrame({
            "date": pd.to_datetime(["2017-12-29", "2018-01-02"]),
            "outstanding_share": [1.0e10, 16917983372.0],
            "close": [10.0, 11.0],
        })
        result = audit_stock_corp_actions(
            "000001",
            daily,
            daily.assign(close=daily["close"] * 2),
            pd.DataFrame({
                "变动日期": ["2017-12-31"],
                "已流通股份": [1691798.3372],
                "总股本": [1717041.1366],
                "变动原因": ["定期报告"],
            }),
            pd.DataFrame({"除权除息日": [], "派息": [], "送股": [], "转增": []}),
            "2017-12-01",
            "2018-03-31",
        )
        summary = summarize_corp_action_universe([result])
        self.assertFalse(result["independent_corp_action_verified"])
        self.assertFalse(summary["independent_corp_action_verified"])
        self.assertEqual(summary["dividends_in_window_total"], 0)


if __name__ == "__main__":
    unittest.main()
