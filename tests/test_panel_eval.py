"""真实十股面板接入研究评价：只允许 2018–2024，不计算 2025。"""

import csv
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

from evaluate_factor_panel import evaluate_window, load_periods, write_window_csv  # noqa: E402


class PanelEvalTests(unittest.TestCase):
    def test_window_file_drops_2025_labels(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "panel.csv"
            dest = Path(directory) / "window.csv"
            with source.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=[
                    "stock_id", "research_return_month", "research_return_phase", "next_close_adjusted",
                ])
                writer.writeheader()
                writer.writerow({
                    "stock_id": "000001", "research_return_month": "2018-01",
                    "research_return_phase": "development", "next_close_adjusted": "10",
                })
                writer.writerow({
                    "stock_id": "000001", "research_return_month": "2025-01",
                    "research_return_phase": "final_test", "next_close_adjusted": "SECRET-2025-PRICE",
                })
                writer.writerow({
                    "stock_id": "000001", "research_return_month": "2026-01",
                    "research_return_phase": "exit_buffer", "next_close_adjusted": "SECRET-BUFFER",
                })
            meta = write_window_csv(source, dest)
            text = dest.read_text(encoding="utf-8")
            self.assertEqual(meta["kept_rows"], 1)
            self.assertEqual(meta["dropped_rows_by_phase"]["final_test"], 1)
            self.assertNotIn("SECRET-2025-PRICE", text)
            self.assertNotIn("2025-01", text)

    def test_final_test_phase_and_release_flag_are_refused(self):
        config = load_periods()
        with self.assertRaises(PermissionError):
            evaluate_window(ROOT / "reports/W2-factor-panel/factor_panel.csv", config, phases=("final_test",))
        released = dict(config)
        released["final_test_released"] = True
        with self.assertRaises(PermissionError):
            evaluate_window(ROOT / "reports/W2-factor-panel/factor_panel.csv", released)

    def test_real_panel_blocks_development_and_finishes_later_phases(self):
        config = load_periods()
        with tempfile.TemporaryDirectory() as directory:
            summary = evaluate_window(
                ROOT / "reports/W2-factor-panel/factor_panel.csv",
                config,
                detail_dir=Path(directory),
                factors=("size_score_float", "reversal_20"),
            )
        self.assertEqual(summary["rows_passed_to_reader"], 840)
        self.assertFalse(summary["final_test_performance_computed"])
        self.assertEqual(summary["rows_not_passed_to_reader_by_phase"]["final_test"], 120)
        development = summary["phases"]["development"]["size_score_float"]
        self.assertEqual(development["status"], "blocked")
        self.assertIn("停止业绩", development["error"])
        self.assertTrue(development["coverage"]["blocking_rows"])
        validation = summary["phases"]["validation"]["size_score_float"]
        stability = summary["phases"]["stability"]["reversal_20"]
        self.assertEqual(validation["status"], "completed")
        self.assertEqual(validation["months"], 12)
        self.assertEqual(stability["status"], "completed")
        self.assertEqual(stability["months"], 24)
        for phase in summary["phases"].values():
            for item in phase.values():
                blob = json.dumps(item, ensure_ascii=False)
                self.assertNotIn("2025-", blob)
                if item["status"] == "completed":
                    self.assertEqual(set(item["terminal_nav"]), {"Q1", "Q2", "Q3", "Q4", "Q5", "BENCHMARK"})


if __name__ == "__main__":
    unittest.main()
