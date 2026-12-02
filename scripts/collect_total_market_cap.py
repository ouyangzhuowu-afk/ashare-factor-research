"""G3：取百度历史总市值（period=全部）；约月频，不作日频总市值面板。"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from ashare_size.data.coverage_matrix import P05_TEN_STOCKS  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sleep", type=float, default=0.4)
    args = parser.parse_args(argv)
    import akshare as ak
    import pandas as pd

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    snapshot = f"W2-{stamp}-total-market-cap"
    raw = ROOT / "data" / "raw" / snapshot
    report = ROOT / "reports" / snapshot
    raw.mkdir(parents=True, exist_ok=True)
    report.mkdir(parents=True, exist_ok=True)

    records = []
    for stock_id, exchange in P05_TEN_STOCKS:
        try:
            df = ak.stock_zh_valuation_baidu(
                symbol=stock_id, indicator="总市值", period="全部"
            )
            path = raw / f"{stock_id}_stock_zh_valuation_baidu_total_mv.csv"
            df.to_csv(path, index=False, encoding="utf-8")
            dates = pd.to_datetime(df["date"], errors="coerce")
            issues = []
            if df.empty:
                issues.append("empty")
            if dates.isna().any():
                issues.append("invalid_dates")
            # 单位推断：平安银行等约数千，记为亿元量级候选，需人工对照
            records.append({
                "stock_id": stock_id,
                "exchange": exchange,
                "endpoint": "stock_zh_valuation_baidu",
                "indicator": "总市值",
                "period": "全部",
                "rows": int(len(df)),
                "date_min": None if dates.isna().all() else str(dates.min().date()),
                "date_max": None if dates.isna().all() else str(dates.max().date()),
                "median_spacing_days": None
                if len(dates.dropna()) < 2
                else float(dates.sort_values().diff().median().days),
                "value_min": float(df["value"].min()),
                "value_max": float(df["value"].max()),
                "unit_assumption": "likely_yi_cny_needs_cross_check",
                "raw_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "path": str(path.relative_to(ROOT)),
                "status": "passed_checks" if not issues else "audit_failed",
                "issues": issues,
            })
        except Exception as exc:  # noqa: BLE001
            records.append({
                "stock_id": stock_id,
                "exchange": exchange,
                "status": "failed",
                "error": str(exc)[-1500:],
            })
        time.sleep(args.sleep)
        print(f"{stock_id}: {records[-1]['status']}", flush=True)

    summary = {
        "snapshot_id": snapshot,
        "gap": "G3",
        "requested_at": datetime.now(timezone.utc).isoformat(),
        "stocks": len(records),
        "passed_checks": sum(r.get("status") == "passed_checks" for r in records),
        "failed": sum(r.get("status") == "failed" for r in records),
        "formal_research_ready": False,
        "acquired_historical_total_market_cap_series": sum(
            r.get("status") == "passed_checks" for r in records
        ) == len(records),
        "frequency": "approx_monthly_not_daily",
        "blocks_remaining": [
            "not_full_market",
            "unit_cross_check_pending",
            "not_a_substitute_for_daily_total_shares_panel",
        ],
        "records": records,
    }
    (report / "batch_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "snapshot_id": snapshot,
        "passed_checks": summary["passed_checks"],
        "failed": summary["failed"],
        "acquired_series": summary["acquired_historical_total_market_cap_series"],
    }, ensure_ascii=False))
    return 0 if summary["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
