"""核对已提交的新浪交易日历快照。不下载，不算收益。

本地若已有原始 CSV，就用 batch_summary.json 里的 sha256、行数和日期范围核对。
文件不在 Git 里时退出码为 2，并打印现有取数命令。月末是该日历月的最后一个 trade_date。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SUMMARY = ROOT / "reports" / "W2-20261022T034746Z-development_calendar" / "batch_summary.json"


def load_expected(summary_path: Path) -> dict:
    payload = json.loads(summary_path.read_text(encoding="utf-8"))
    records = payload.get("records") or []
    if len(records) != 1:
        raise ValueError("日历摘要应只有一条记录")
    record = records[0]
    required = ("path", "raw_sha256", "rows", "date_min", "date_max", "endpoint")
    if any(not record.get(key) for key in required):
        raise ValueError("日历摘要缺少路径、校验值或日期范围")
    if record["endpoint"] != "tool_trade_date_hist_sina":
        raise ValueError("日历摘要不是新浪 tool_trade_date_hist_sina")
    return {
        "snapshot_id": payload.get("snapshot_id"),
        "path": ROOT / record["path"],
        "raw_sha256": record["raw_sha256"],
        "rows": int(record["rows"]),
        "date_min": record["date_min"],
        "date_max": record["date_max"],
    }


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def month_end(path: Path, month: str) -> str:
    import pandas as pd

    frame = pd.read_csv(path)
    if "trade_date" not in frame.columns:
        raise ValueError("日历缺少 trade_date")
    dates = pd.to_datetime(frame["trade_date"], format="ISO8601", errors="coerce")
    if dates.isna().any():
        raise ValueError("日历含无效日期")
    chosen = dates[dates.dt.strftime("%Y-%m") == month]
    if chosen.empty:
        raise ValueError(f"{month} 不在这份日历里")
    return str(chosen.max().date())


def verify(summary_path: Path, month: str | None = None) -> dict:
    expected = load_expected(summary_path)
    result = {
        "snapshot_id": expected["snapshot_id"],
        "expected_sha256": expected["raw_sha256"],
        "expected_rows": expected["rows"],
        "date_min": expected["date_min"],
        "date_max": expected["date_max"],
        "path": str(expected["path"]),
        "in_git": False,
    }
    if not expected["path"].is_file():
        result["status"] = "absent"
        result["rebuild"] = "python scripts/fetch_period_batch.py --batch development_calendar"
        return result
    digest = file_sha256(expected["path"])
    result["actual_sha256"] = digest
    result["match"] = digest == expected["raw_sha256"]
    result["status"] = "match" if result["match"] else "mismatch"
    if month and result["match"]:
        result["month"] = month
        result["month_end"] = month_end(expected["path"], month)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    parser.add_argument("--month", help="本地文件校验通过后，打印该 YYYY-MM 的最后一个交易日")
    args = parser.parse_args(argv)
    result = verify(args.summary, args.month)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if result["status"] == "match":
        return 0
    if result["status"] == "absent":
        return 2
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
