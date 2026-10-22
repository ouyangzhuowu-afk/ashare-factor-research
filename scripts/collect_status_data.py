"""P06：采集历史状态与公司行动证据；失败保留日志，禁止用当前 ST 回填。"""

from __future__ import annotations

import argparse
import hashlib
import json
import time
import warnings
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path

import pandas as pd

try:
    from scripts.collect_panel_data import ROOT, STOCKS, START, END
except ModuleNotFoundError:
    from collect_panel_data import ROOT, STOCKS, START, END


def snapshot_id(prefix: str = "P06") -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"{prefix}-{stamp}-status"


def fetch_sz_short_name_changes(path: Path) -> dict:
    """深交所简称变更；优先 curl_cffi，回退 akshare。"""
    detail = {"endpoint": "stock_info_sz_change_name", "params": {"symbol": "简称变更"}}
    try:
        from curl_cffi import requests as creq

        url = "https://www.szse.cn/api/report/ShowReport"
        params = {"SHOWTYPE": "xlsx", "CATALOGID": "SSGSGMXX", "TABKEY": "tab2", "random": "0.42"}
        response = creq.get(url, params=params, impersonate="chrome120", timeout=90)
        response.raise_for_status()
        with warnings.catch_warnings(record=True):
            frame = pd.read_excel(BytesIO(response.content))
        frame["证券代码"] = frame["证券代码"].astype(str).str.zfill(6)
        frame.to_csv(path, index=False)
        detail.update(status="passed", rows=len(frame), transport="curl_cffi",
                      sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        return detail
    except Exception as first:
        try:
            import akshare as ak

            frame = ak.stock_info_sz_change_name(symbol="简称变更")
            frame.to_csv(path, index=False)
            detail.update(status="passed", rows=len(frame), transport="akshare",
                          sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                          fallback_from=str(first))
            return detail
        except Exception as second:
            detail.update(status="failed", error=f"{type(second).__name__}: {second}",
                          prior_error=f"{type(first).__name__}: {first}")
            return detail


def fetch_frame(path: Path, endpoint: str, **params) -> dict:
    import akshare as ak

    detail = {"endpoint": endpoint, "params": params}
    try:
        frame = getattr(ak, endpoint)(**params)
        if not isinstance(frame, pd.DataFrame):
            raise TypeError(f"{endpoint} did not return DataFrame")
        frame.to_csv(path, index=False)
        detail.update(status="passed", rows=len(frame),
                      sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    except Exception as error:
        detail.update(status="failed", error=f"{type(error).__name__}: {error}")
    return detail


def collect(snapshot: str, sleep: float = 0.4) -> dict:
    raw = ROOT / "data" / "raw" / snapshot
    report = ROOT / "reports" / snapshot
    raw.mkdir(parents=True, exist_ok=True)
    report.mkdir(parents=True, exist_ok=True)
    log = []

    path = raw / "00_sz_stock_info_sz_change_name_short.csv"
    item = fetch_sz_short_name_changes(path)
    item["path"] = str(path.relative_to(ROOT)) if item.get("status") == "passed" else None
    log.append(item)

    for stock_id, _exchange in STOCKS:
        path = raw / f"div_{stock_id}_stock_history_dividend_detail.csv"
        item = fetch_frame(path, "stock_history_dividend_detail", symbol=stock_id, indicator="分红")
        item["stock_id"] = stock_id
        item["path"] = str(path.relative_to(ROOT)) if item.get("status") == "passed" else None
        log.append(item)
        time.sleep(sleep)

        path = raw / f"share_{stock_id}_stock_share_change_cninfo.csv"
        item = fetch_frame(path, "stock_share_change_cninfo", symbol=stock_id,
                           start_date="20170101", end_date="20180630")
        item["stock_id"] = stock_id
        item["path"] = str(path.relative_to(ROOT)) if item.get("status") == "passed" else None
        log.append(item)
        time.sleep(sleep)

        path = raw / f"sina_name_{stock_id}_stock_info_change_name.csv"
        item = fetch_frame(path, "stock_info_change_name", symbol=stock_id)
        item["stock_id"] = stock_id
        item["path"] = str(path.relative_to(ROOT)) if item.get("status") == "passed" else None
        item["note"] = "names_without_effective_dates_not_sufficient_for_historical_st_intervals"
        log.append(item)
        time.sleep(sleep)

    # 当前 ST 仅作负对照：若成功取得，明确禁止回填历史。
    path = raw / "current_only_stock_zh_a_st_em.csv"
    item = fetch_frame(path, "stock_zh_a_st_em")
    item["path"] = str(path.relative_to(ROOT)) if item.get("status") == "passed" else None
    item["note"] = "current_day_list_only_do_not_backfill_history"
    log.append(item)

    summary = {
        "snapshot_id": snapshot,
        "window": {"start": START, "end": END},
        "stocks": [s for s, _ in STOCKS],
        "passed": sum(1 for x in log if x.get("status") == "passed"),
        "failed": sum(1 for x in log if x.get("status") != "passed"),
        "requests": log,
        "docs": [
            "https://www.szse.cn/www/market/stock/changename/index.html",
            "https://akshare.akfamily.xyz/data/stock/stock.html",
        ],
    }
    (report / "collection_log.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", default=None, help="自定义快照编号；默认按 UTC 生成")
    parser.add_argument("--sleep", type=float, default=0.4)
    args = parser.parse_args(argv)
    snap = args.snapshot or snapshot_id()
    summary = collect(snap, sleep=args.sleep)
    print(json.dumps({"snapshot_id": snap, "passed": summary["passed"], "failed": summary["failed"],
                      "report": f"reports/{snap}/collection_log.json"}, ensure_ascii=False, indent=2))
    return 0 if summary["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
