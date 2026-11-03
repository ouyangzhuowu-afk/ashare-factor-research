"""交易日历校验脚本：只看摘要和本地文件字节，不下载。"""

import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from verify_trade_calendar import load_expected, verify  # noqa: E402


def write_summary(directory: Path, raw_name: str, digest: str, rows: int = 1) -> Path:
    summary = directory / "batch_summary.json"
    summary.write_text(json.dumps({
        "snapshot_id": "TEST-calendar",
        "records": [{
            "endpoint": "tool_trade_date_hist_sina",
            "path": raw_name,
            "rows": rows,
            "raw_sha256": digest,
            "date_min": "2018-01-02",
            "date_max": "2018-01-31",
        }],
    }), encoding="utf-8")
    return summary


class CalendarVerifyTests(unittest.TestCase):
    def test_committed_summary_names_sina_calendar(self):
        expected = load_expected(ROOT / "reports/W2-20261022T034746Z-development_calendar/batch_summary.json")
        self.assertEqual(expected["snapshot_id"], "W2-20261022T034746Z-development_calendar")
        self.assertEqual(expected["rows"], 8797)
        self.assertEqual(expected["date_min"], "1990-12-19")
        self.assertEqual(expected["date_max"], "2026-12-31")
        self.assertEqual(expected["raw_sha256"], "1d5ff82a6718fc4e19b95c98456813043b30aeaa1b452d591376b1d427c2b60d")

    def test_match_mismatch_and_absent(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            body = b"trade_date\n2018-01-31\n"
            raw = root / "calendar.csv"
            raw.write_bytes(body)
            digest = hashlib.sha256(body).hexdigest()
            summary = write_summary(root, "calendar.csv", digest)
            import verify_trade_calendar as module
            original = module.ROOT
            module.ROOT = root
            try:
                matched = verify(summary, "2018-01")
                self.assertEqual(matched["status"], "match")
                self.assertEqual(matched["month_end"], "2018-01-31")
                raw.write_bytes(b"trade_date\n2018-01-30\n")
                self.assertEqual(verify(summary)["status"], "mismatch")
                raw.unlink()
                absent = verify(summary)
                self.assertEqual(absent["status"], "absent")
                self.assertIn("fetch_period_batch.py", absent["rebuild"])
            finally:
                module.ROOT = original


if __name__ == "__main__":
    unittest.main()
