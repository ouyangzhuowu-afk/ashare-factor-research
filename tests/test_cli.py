"""统一离线 CLI (`ashare_size.cli`) 测试。"""

from __future__ import annotations

import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from ashare_size.cli import main, project_info, run_offline_verify


class CliTests(unittest.TestCase):
    def test_project_info_reports_closed_gate(self):
        info = project_info(ROOT)
        self.assertEqual(info["gate_2025"], "closed")
        self.assertIs(info["final_test_released"], False)
        self.assertEqual(len(info["factors"]), 4)

    def test_run_offline_verify_passes_all_checks(self):
        report = run_offline_verify(ROOT)
        self.assertEqual(report["status"], "PASS")
        self.assertEqual(report["demo_terminal_nav"]["Q1"], 1.157625)
        self.assertEqual(report["demo_terminal_nav"]["Q5"], 0.941192)
        self.assertEqual(report["real_eval_phases"]["development"]["reversal_20"], "blocked")
        self.assertEqual(report["real_eval_phases"]["validation"]["reversal_20"], "completed")
        self.assertEqual(report["sensitivity_phases_verified"], ["stability", "validation"])

    def test_cli_main_outputs_valid_json(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(["info"])
        self.assertEqual(code, 0)
        parsed = json.loads(buf.getvalue())
        self.assertEqual(parsed["project"], "ashare-size")


if __name__ == "__main__":
    unittest.main()
