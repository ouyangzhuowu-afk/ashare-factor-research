"""覆盖矩阵与 ST 原因码：离线、不放行正式研究。"""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from ashare_size.data.coverage_matrix import (
    P06_SZ_ST_COVERED,
    build_coverage_matrix,
    write_coverage_matrix,
)
from ashare_size.data.status_events import COVERAGE_REASON_CODES


class CoverageMatrixTests(unittest.TestCase):
    def test_reason_codes_document_sh_and_empty_rename(self):
        self.assertIn("no_dated_shanghai_short_name_change_source_in_akshare_1_19_1", COVERAGE_REASON_CODES)
        self.assertIn("no_rename_on_or_before_asof", COVERAGE_REASON_CODES)
        self.assertIn("cninfo_keyword_empty_not_proof_of_non_st", COVERAGE_REASON_CODES)

    def test_matrix_never_ready_and_seeds_pilot(self):
        matrix = build_coverage_matrix()
        self.assertFalse(matrix["formal_research_ready"])
        self.assertFalse(matrix["full_market_formal_research_ready"])
        self.assertTrue(matrix["ten_stock_section_4_2_clear"])
        self.assertFalse(matrix["formal_blocked_by_any_cell"])
        self.assertEqual(matrix["row_count"], 10 * 6 * 8)

        pilot_st = [
            r
            for r in matrix["rows"]
            if r["period"] == "pilot_window_2017_12_2018_03"
            and r["field"] == "historical_st_interval"
        ]
        by_id = {r["stock_id"]: r for r in pilot_st}
        for sid in (*P06_SZ_ST_COVERED, "000333", "600000"):
            self.assertEqual(by_id[sid]["status"], "acquired")
            self.assertFalse(by_id[sid]["blocks_formal_research"])
            self.assertEqual(
                by_id[sid]["reason_code"],
                "complete_abbreviation_history_has_no_st_marker",
            )

        for period in ("development", "validation", "stability", "final_test", "exit_buffer_2026_01"):
            for field in ("trade_calendar", "raw_adjusted_prices", "historical_total_market_cap", "historical_st_interval"):
                rows = [r for r in matrix["rows"] if r["period"] == period and r["field"] == field]
                self.assertTrue(rows)
                self.assertTrue(all(r["status"] == "acquired" and not r["blocks_formal_research"] for r in rows))

    def test_write_roundtrip(self):
        out = ROOT / "reports" / "local" / "coverage_matrix_test.json"
        path = write_coverage_matrix(out)
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(data["schema"], "coverage_matrix_v1")
        self.assertFalse(data["formal_research_ready"])


if __name__ == "__main__":
    unittest.main()
