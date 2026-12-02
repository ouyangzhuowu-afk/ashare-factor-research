"""按 period_fetch_plan 执行单批分段取数；失败保留日志，不静默拼源。"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from ashare_size.data.coverage_matrix import P05_TEN_STOCKS  # noqa: E402

YEAR_BATCHES = {
    # 动量 120 日窗口的前置。信号仍从 2017-12 起，不缩短窗口，也不含 12 月（P05 已覆盖）。
    "development_ten_stock_daily_2017_prehistory": ("20170101", "20171130"),
    "development_ten_stock_daily_2018": ("20180101", "20181231"),
    "development_ten_stock_daily_2019": ("20190101", "20191231"),
    "development_ten_stock_daily_2020": ("20200101", "20201231"),
    "development_ten_stock_daily_2021": ("20210101", "20211231"),
    "validation_ten_stock_daily_2022": ("20220101", "20221231"),
    "stability_ten_stock_daily_2023": ("20230101", "20231231"),
    "stability_ten_stock_daily_2024": ("20240101", "20241231"),
    "final_test_ten_stock_daily_2025": ("20250101", "20251231"),
    "buffer_ten_stock_daily_202601": ("20260101", "20260131"),
}


def fetch_calendar(raw_dir: Path) -> dict:
    import akshare as ak
    import pandas as pd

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


def _worker_daily(payload: dict, path: Path) -> None:
    import akshare as ak

    frame = ak.stock_zh_a_daily(**payload)
    frame.to_csv(path, index=False, encoding="utf-8")
    issues = []
    if frame is None or frame.empty:
        issues.append("empty_response")
    else:
        required = {"date", "close", "outstanding_share"}
        if not required.issubset(frame.columns):
            issues.append("schema_mismatch")
    print(json.dumps({
        "rows": 0 if frame is None else int(len(frame)),
        "issues": issues,
        "raw_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }, ensure_ascii=False))


def fetch_daily(
    stock_id: str,
    exchange: str,
    start: str,
    end: str,
    adjust: str,
    raw_dir: Path,
    index: int,
    timeout: float,
) -> dict:
    symbol = f"{exchange}{stock_id}"
    fname = f"{index:02d}_{stock_id}_stock_zh_a_daily_{adjust or 'raw'}.csv"
    path = raw_dir / fname
    params = {
        "symbol": symbol,
        "start_date": start,
        "end_date": end,
        "adjust": adjust,
    }
    base = {
        "endpoint": "stock_zh_a_daily",
        "stock_id": stock_id,
        "exchange": exchange,
        "adjust": adjust,
        "start_date": start,
        "end_date": end,
        "path": str(path.relative_to(ROOT)),
    }
    try:
        result = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "--worker-daily",
                json.dumps(params),
                "--raw-file",
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return {**base, "status": "timeout", "issues": ["timeout"], "error": f">{timeout}s"}
    if result.returncode:
        return {
            **base,
            "status": "failed",
            "issues": ["request_failed"],
            "error": (result.stderr or result.stdout)[-2000:],
        }
    try:
        value = json.loads(result.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {**base, "status": "failed", "issues": ["bad_worker_json"], "error": result.stdout[-1000:]}
    issues = value.get("issues") or []
    return {
        **base,
        "rows": value.get("rows", 0),
        "raw_sha256": value.get("raw_sha256"),
        "status": "passed_checks" if not issues else "audit_failed",
        "issues": issues,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--batch",
        choices=("development_calendar", *YEAR_BATCHES.keys()),
    )
    parser.add_argument("--snapshot", default="")
    parser.add_argument("--timeout", type=float, default=45)
    parser.add_argument("--worker-daily", help=argparse.SUPPRESS)
    parser.add_argument("--raw-file", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.worker_daily:
        _worker_daily(json.loads(args.worker_daily), Path(args.raw_file))
        return 0
    if not args.batch:
        parser.error("--batch required")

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
        start, end = YEAR_BATCHES[args.batch]
        index = 0
        for stock_id, exchange in P05_TEN_STOCKS:
            for adjust in ("", "hfq"):
                records.append(
                    fetch_daily(
                        stock_id, exchange, start, end, adjust, raw_dir, index, args.timeout
                    )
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
        "failed": sum(r.get("status") in {"failed", "timeout"} for r in records),
        "audit_failed": sum(r.get("status") == "audit_failed" for r in records),
        "formal_research_ready": False,
        "notes": [
            "segmented_small_batch_not_full_market",
            "does_not_release_final_test",
            "eastmoney_not_used_in_this_batch",
            "per_request_subprocess_timeout",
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
