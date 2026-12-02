"""仓库卫生与工程基线守卫测试：防止原始行情入库、导入分裂或误开闸门。"""

from __future__ import annotations

import importlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

FORBIDDEN_REPORT_SUFFIXES = (
    "_daily_raw.csv",
    "_daily_hfq.csv",
    "_dividends_raw.csv",
    "_stock_zh_a_daily.csv",
    "_stock_zh_a_daily_raw.csv",
    "_stock_zh_a_daily_hfq.csv",
)

OHLCV_HEADER = ("date", "open", "high", "low", "close", "volume")


class RepoHygieneTests(unittest.TestCase):
    def test_no_raw_market_csv_under_reports(self):
        reports = ROOT / "reports"
        offenders: list[str] = []
        for path in sorted(reports.rglob("*.csv")):
            if "local" in path.relative_to(reports).parts:
                continue
            rel = path.relative_to(ROOT).as_posix()
            if path.name.endswith(FORBIDDEN_REPORT_SUFFIXES):
                offenders.append(f"{rel} (forbidden raw market suffix)")
                continue
            first_line = path.read_text(encoding="utf-8", errors="ignore").splitlines()[:1]
            header = tuple(col.strip() for col in first_line[0].split(",")) if first_line else ()
            if all(col in header for col in OHLCV_HEADER):
                offenders.append(f"{rel} (raw OHLCV header)")
        self.assertEqual(offenders, [], f"原始行情 CSV 不得留在 reports/ 中: {offenders}")

    def test_no_src_prefix_imports_in_code(self):
        offenders: list[str] = []
        for folder in ("src", "scripts", "tests"):
            for path in sorted((ROOT / folder).rglob("*.py")):
                if path.name == Path(__file__).name:
                    continue
                text = path.read_text(encoding="utf-8")
                if "from src.ashare_size" in text or "import src.ashare_size" in text:
                    offenders.append(path.relative_to(ROOT).as_posix())
        self.assertEqual(offenders, [], f"应统一使用 ashare_size 导入而非 src.ashare_size: {offenders}")

    def test_packaging_and_offline_ci_template_exist(self):
        pyproject = ROOT / "pyproject.toml"
        ci_live = ROOT / ".github" / "workflows" / "ci.yml"
        ci_template = ROOT / "configs" / "github_actions_offline_ci.yml"
        self.assertTrue(pyproject.is_file(), "缺少 pyproject.toml")
        ci = ci_live if ci_live.is_file() else ci_template
        self.assertTrue(ci.is_file(), "缺少离线 CI 配置或模板")
        self.assertIn('name = "ashare-size"', pyproject.read_text(encoding="utf-8"))
        self.assertIn("unittest discover -s tests", ci.read_text(encoding="utf-8"))

    def test_core_modules_importable_from_src_layout(self):
        modules = (
            "ashare_size",
            "ashare_size.cli",
            "ashare_size.data.corp_actions",
            "ashare_size.data.coverage_matrix",
            "ashare_size.data.name_chains",
            "ashare_size.data.share_jump_diffs",
            "ashare_size.data.status_events",
            "ashare_size.factors.scores",
            "ashare_size.factors.panel",
            "ashare_size.backtest.demo",
            "ashare_size.backtest.period_reader",
            "ashare_size.backtest.pipeline",
            "ashare_size.backtest.research",
            "ashare_size.backtest.cost_ledger",
            "ashare_size.stats",
            "ashare_size.stats.sensitivity",
        )
        for mod in modules:
            self.assertIsNotNone(importlib.import_module(mod))

    def test_final_test_gate_remains_closed(self):
        cfg = json.loads((ROOT / "configs" / "research_periods.json").read_text(encoding="utf-8"))
        self.assertIs(cfg.get("final_test_released"), False)
        self.assertEqual(cfg.get("gate_2025"), "closed")


if __name__ == "__main__":
    unittest.main()
