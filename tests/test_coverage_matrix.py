"""覆盖矩阵与 ST 原因码：离线、不放行正式研究。"""

import json
import unittest
from pathlib import Path

from src.ashare_size.data.coverage_matrix import (
    P06_SZ_ST_COVERED,
    build_coverage_matrix,
    write_coverage_matrix,
)
from src.ashare_size.data.status_events import COVERAGE_REASON_CODES


ROOT = Path(__file__).resolve().parents[1]


class CoverageMatrixTests(unittest.TestCase):
    def test_reason_codes_document_sh_and_empty_rename(self):
        self.assertIn("no_dated_shanghai_short_name_change_source_in_akshare_1_19_1", COVERAGE_REASON_CODES)
        self.assertIn("no_rename_on_or_before_asof", COVERAGE_REASON_CODES)
        self.assertIn("cninfo_keyword_empty_not_proof_of_non_st", COVERAGE_REASON_CODES)

    def test_matrix_never_ready_and_seeds_pilot(self):
        matrix = build_coverage_matrix()
        self.assertFalse(matrix["formal_research_ready"])
        self.assertTrue(matrix["formal_blocked_by_any_cell"])
        self.assertEqual(matrix["row_count"], 10 * 5 * 8)

        pilot_st = [
            r
            for r in matrix["rows"]
            if r["period"] == "pilot_window_2017_12_2018_03"
            and r["field"] == "historical_st_interval"
        ]
        by_id = {r["stock_id"]: r for r in pilot_st}
        for sid in P06_SZ_ST_COVERED:
            self.assertEqual(by_id[sid]["status"], "acquired")
        self.assertEqual(by_id["000333"]["status"], "missing")
        self.assertEqual(by_id["600000"]["status"], "blocked")
        self.assertIn("shanghai", by_id["600000"]["reason_code"])

        dev_st = [
            r
            for r in matrix["rows"]
            if r["period"] == "development" and r["field"] == "historical_st_interval"
        ]
        self.assertTrue(all(r["status"] == "blocked" for r in dev_st))
        self.assertTrue(all(r["blocks_formal_research"] for r in dev_st))
        dev_cal = [
            r for r in matrix["rows"]
            if r["period"] == "development" and r["field"] == "trade_calendar"
        ]
        self.assertTrue(all(r["status"] == "acquired" for r in dev_cal))
        dev_px = [
            r for r in matrix["rows"]
            if r["period"] == "development" and r["field"] == "raw_adjusted_prices"
        ]
        self.assertTrue(all(r["status"] == "acquired" for r in dev_px))
        dev_tmv = [
            r for r in matrix["rows"]
            if r["period"] == "development" and r["field"] == "historical_total_market_cap"
        ]
        self.assertTrue(all(r["status"] == "partial" for r in dev_tmv))

    def test_write_roundtrip(self):
        out = ROOT / "reports" / "local" / "coverage_matrix_test.json"
        path = write_coverage_matrix(out)
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(data["schema"], "coverage_matrix_v1")
        self.assertFalse(data["formal_research_ready"])


if __name__ == "__main__":
    unittest.main()
