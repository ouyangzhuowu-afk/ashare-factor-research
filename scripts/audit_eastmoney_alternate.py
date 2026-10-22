"""G6：东财重试 + 腾讯行情备选独立审计（不与新浪静默拼接）。"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "WEEK2-gap-source-survey"


def _try_em(stock_id: str, adjust: str, retries: int = 3) -> dict:
    import akshare as ak

    last_err = None
    for attempt in range(1, retries + 1):
        try:
            df = ak.stock_zh_a_hist(
                symbol=stock_id,
                period="daily",
                start_date="20171201",
                end_date="20180331",
                adjust=adjust,
                timeout=20,
            )
            return {
                "endpoint": "stock_zh_a_hist",
                "stock_id": stock_id,
                "adjust": adjust,
                "attempt": attempt,
                "status": "returned",
                "rows": 0 if df is None else int(len(df)),
                "columns": [] if df is None else list(df.columns),
                "has_market_cap_col": False
                if df is None
                else any("市值" in str(c) for c in df.columns),
            }
        except Exception as exc:  # noqa: BLE001
            last_err = str(exc)[-800:]
            time.sleep(1.5 * attempt)
    return {
        "endpoint": "stock_zh_a_hist",
        "stock_id": stock_id,
        "adjust": adjust,
        "status": "failed",
        "error": last_err,
    }


def _try_tx(symbol: str, adjust: str) -> dict:
    import akshare as ak

    try:
        df = ak.stock_zh_a_hist_tx(
            symbol=symbol,
            start_date="20171201",
            end_date="20180331",
            adjust=adjust,
        )
        return {
            "endpoint": "stock_zh_a_hist_tx",
            "symbol": symbol,
            "adjust": adjust,
            "status": "returned",
            "rows": 0 if df is None else int(len(df)),
            "columns": [] if df is None else list(df.columns),
            "has_outstanding_share": False
            if df is None
            else "outstanding_share" in df.columns,
            "note": "price_alternate_requires_separate_audit_not_silent_merge_with_sina",
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "endpoint": "stock_zh_a_hist_tx",
            "symbol": symbol,
            "adjust": adjust,
            "status": "failed",
            "error": str(exc)[-800:],
        }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)

    em = [
        _try_em("000001", ""),
        _try_em("000001", "hfq"),
        _try_em("000002", ""),
        _try_em("603777", ""),
    ]
    tx = [
        _try_tx("sz000001", ""),
        _try_tx("sz000002", ""),
        _try_tx("sh603777", ""),
    ]
    payload = {
        "gap": "G6",
        "eastmoney_retry_with_backoff": em,
        "tencent_price_alternate_audit": tx,
        "silent_merge_with_sina": False,
        "switch_decision": (
            "eastmoney_still_unstable;"
            "tencent_usable_as_price_only_alternate_after_pair_audit;"
            "do_not_fill_shares_from_sina_into_tencent_rows_silently"
        ),
        "formal_research_ready": False,
    }
    path = OUT / "g6_eastmoney_and_tx_alternate.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {path}")
    print("em", [r["status"] for r in em], "tx", [r["status"] for r in tx])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
