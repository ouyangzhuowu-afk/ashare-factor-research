"""按 period_fetch_plan 执行单批分段取数；失败保留日志，不静默拼源。"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.ashare_size.data.coverage_matrix import P05_TEN_STOCKS  # noqa: E402


def _month_to_yyyymmdd(month: str, end: bool) -> str:
    """'2018-01' -> start/end calendar day as YYYYMMDD."""
    ts = pd.Timestamp(month + "-01")
    if end:
        ts = ts + pd.offsets.MonthEnd(0)
    return ts.strftime("%Y%m%d")


def fetch_calendar(raw_dir: Path) -> dict:
    import akshare as ak

    path = raw_dir / "00_market_tool_trade_date_hist_sina.csv"
    frame = ak.tool_trade_date_hist_sina()
    frame.to_csv(path, index=False, encoding="utf-8")
    dates = pd.to_datetime(frame["trade_date"], format="ISO8601", errors="coerce")
    return {
        "endpoint": "tool_trade_date_hist_sina",
        "path": str(path.relative_to(ROOT)),
        "rows": int(len(frame)),
        "raw_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "date_min": None if dates.isna().all() else str(dates.min().date()),
        "date_max": None if dates.isna().all() else str(dates.max().date()),
        "issues": [] if not frame.empty and not dates.isna().any() else ["calendar_invalid"],
    }


def fetch_daily(
    stock_id: str,
    exchange: str,
    start: str,
    end: str,
    adjust: str,
    raw_dir: Path,
    index: int,
) -> dict:
    import akshare as ak

    symbol = f"{exchange}{stock_id}"
    fname = f"{index:02d}_{stock_id}_stock_zh_a_daily_{adjust or 'raw'}.csv"
    path = raw_dir / fname
    try:
        frame = ak.stock_zh_a_daily(
            symbol=symbol, start_date=start, end_date=end, adjust=adjust
        )
        frame.to_csv(path, index=False, encoding="utf-8")
        issues = []
        if frame is None or frame.empty:
            issues.append("empty_response")
        else:
            required = {"date", "close", "outstanding_share"}
            if not required.issubset(frame.columns):
                issues.append("schema_mismatch")
        return {
            "endpoint": "stock_zh_a_daily",
            "stock_id": stock_id,
            "exchange": exchange,
            "adjust": adjust,
            "start_date": start,
            "end_date": end,
            "path": str(path.relative_to(ROOT)),
            "rows": 0 if frame is None else int(len(frame)),
            "raw_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "status": "passed_checks" if not issues else "audit_failed",
            "issues": issues,
        }
    except Exception as exc:  # noqa: BLE001 — 保留失败文本
        return {
            "endpoint": "stock_zh_a_daily",
            "stock_id": stock_id,
            "exchange": exchange,
            "adjust": adjust,
            "start_date": start,
            "end_date": end,
            "status": "failed",
            "error": str(exc)[-2000:],
            "issues": ["request_failed"],
        }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--batch",
        required=True,
        choices=(
            "development_calendar",
            "development_ten_stock_daily_2018",
        ),
        help="首段只开放日历与 2018 年十股日线小批",
    )
    parser.add_argument(
        "--snapshot",
        default="",
        help="默认自动生成 W2- 快照编号",
    )
    args = parser.parse_args(argv)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    snapshot = args.snapshot or f"W2-{stamp}-{args.batch}"
    raw_dir = ROOT / "data" / "raw" / snapshot
    report_dir = ROOT / "reports" / snapshot
    raw_dir.mkdir(parents=True, exist_ok=True)
    report_dir.mkdir(parents=True, exist_ok=True)

    records: list[dict] = []
    if args.batch == "development_calendar":
        rec = fetch_calendar(raw_dir)
        rec["status"] = "passed_checks" if not rec["issues"] else "audit_failed"
        records.append(rec)
    else:
        start, end = "20180101", "20181231"
        index = 0
        for stock_id, exchange in P05_TEN_STOCKS:
            for adjust in ("", "hfq"):
                records.append(
                    fetch_daily(stock_id, exchange, start, end, adjust, raw_dir, index)
                )
                index += 1
                print(
                    f"{index}/20 {stock_id} adjust={adjust!r}: {records[-1]['status']}",
                    flush=True,
                )

    summary = {
        "snapshot_id": snapshot,
        "batch_id": args.batch,
        "requested_at": datetime.now(timezone.utc).isoformat(),
        "requests": len(records),
        "passed_checks": sum(r.get("status") == "passed_checks" for r in records),
        "failed": sum(r.get("status") == "failed" for r in records),
        "audit_failed": sum(r.get("status") == "audit_failed" for r in records),
        "formal_research_ready": False,
        "notes": [
            "segmented_small_batch_not_full_market",
            "does_not_release_final_test",
            "eastmoney_not_used_in_this_batch",
        ],
        "records": records,
    }
    (report_dir / "batch_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (report_dir / "requests.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in records) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({k: summary[k] for k in (
        "snapshot_id", "batch_id", "requests", "passed_checks", "failed", "formal_research_ready"
    )}, ensure_ascii=False))
    return 0 if summary["failed"] == 0 and summary["audit_failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
