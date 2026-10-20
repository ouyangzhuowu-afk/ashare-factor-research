"""离线检查环境边界与月度接口；不生成模拟行情或回测结果。"""

import csv
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts.check_env import ROOT, main, read_pins, runtime_errors


class BootstrapTests(unittest.TestCase):
    def test_runtime_boundaries(self):
        for minor in range(10, 15):
            for bits in (32, 64):
                for isolated in (False, True):
                    with self.subTest(minor=minor, bits=bits, isolated=isolated):
                        errors = runtime_errors((3, minor, 0), bits, isolated)
                        self.assertEqual(not errors, minor == 12 and bits == 64 and isolated)

    def test_requirements(self):
        cases = [
            ("# 说明\nnumpy==2.3.5\n", {"numpy": "2.3.5"}),
            ("python_dateutil==2.9.0.post0 # 锁定\n", {"python-dateutil": "2.9.0.post0"}),
            ("numpy>=2\n", None), ("numpy==\n", None), ("", None),
            ("NumPy==2.3.5\nnumpy==2.3.5\n", None),
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "requirements.txt"
            for content, expected in cases:
                with self.subTest(content=content):
                    path.write_text(content, encoding="utf-8")
                    if expected is None:
                        with self.assertRaises(ValueError):
                            read_pins(path)
                    else:
                        self.assertEqual(read_pins(path), expected)

    def test_frozen_monthly_header(self):
        expected = (
            "stock_id,signal_month,asof_date,price_date,close_raw,close_adjusted,"
            "market_cap,cap_type,eligible,exclusion_reason,source,snapshot_id"
        ).split(",")
        with (ROOT / "docs/monthly_panel_header.csv").open(encoding="utf-8", newline="") as file:
            rows = list(csv.reader(file))
        self.assertEqual(rows, [expected])
        dictionary = (ROOT / "docs/DATA_DICTIONARY.md").read_text(encoding="utf-8")
        for field in expected:
            self.assertIn(f"`{field}`", dictionary)

    def test_missing_package_fails(self):
        # 只替换依赖清单，实际查询本机元数据；不安装、不改动项目文件。
        output = io.StringIO()
        with patch("scripts.check_env.read_pins", return_value={"ashare-nonexistent-package": "0"}):
            with patch("sys.argv", ["check_env.py"]), redirect_stdout(output):
                self.assertEqual(main(), 1)
        report = json.loads(output.getvalue())
        self.assertEqual(report["status"], "FAIL")
        self.assertIsNone(report["packages"]["ashare-nonexistent-package"]["actual"])

    def test_version_mismatch_fails(self):
        output = io.StringIO()
        with patch("scripts.check_env.read_pins", return_value={"numpy": "0"}):
            with patch("sys.argv", ["check_env.py"]), redirect_stdout(output):
                self.assertEqual(main(), 1)
        report = json.loads(output.getvalue())
        self.assertEqual(report["status"], "FAIL")
        self.assertNotEqual(report["packages"]["numpy"]["actual"], "0")

    def test_native_import_crash_is_reported(self):
        output = io.StringIO()
        failed = type("Probe", (), {"returncode": -7, "stderr": "本地库崩溃"})()
        with patch("scripts.check_env.subprocess.run", return_value=failed):
            with patch("sys.argv", ["check_env.py"]), redirect_stdout(output):
                self.assertEqual(main(), 1)
        report = json.loads(output.getvalue())
        self.assertEqual(report["status"], "FAIL")
        self.assertTrue(any("-7" in error for error in report["errors"]))


if __name__ == "__main__":
    unittest.main()
