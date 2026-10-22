"""G1/G2/G3/G6 源探查与东财重试；空结果/失败不静默拼源。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "WEEK2-gap-source-survey"


def retry_eastmoney() -> dict:
    import akshare as ak

    results = []
    for stock_id, adjust in (("000001", ""), ("000001", "hfq"), ("000002", ""), ("603777", "")):
        try:
            df = ak.stock_zh_a_hist(
                symbol=stock_id,
                period="daily",
                start_date="20171201",
                end_date="20180331",
                adjust=adjust,
                timeout=15,
            )
            results.append({
                "endpoint": "stock_zh_a_hist",
                "stock_id": stock_id,
                "adjust": adjust,
                "status": "returned",
                "rows": 0 if df is None else int(len(df)),
                "columns": [] if df is None else list(df.columns),
                "has_market_cap_col": False
                if df is None
                else any("市值" in str(c) for c in df.columns),
            })
        except Exception as exc:  # noqa: BLE001
            results.append({
                "endpoint": "stock_zh_a_hist",
                "stock_id": stock_id,
                "adjust": adjust,
                "status": "failed",
                "error": str(exc)[-1500:],
            })
    return {
        "probe": "G6_eastmoney_retry",
        "results": results,
        "decision": "failures_keep_logs_no_silent_merge_with_sina",
        "alternate_used": False,
    }


def probe_g1_g2_g3() -> dict:
    import akshare as ak
    import inspect

    findings: dict = {"probe": "G1_G2_G3_source_survey", "items": []}

    # G1: dated SH ST
    findings["items"].append({
        "gap": "G1",
        "stock_info_sh_change_name": hasattr(ak, "stock_info_sh_change_name"),
        "stock_info_change_name_has_dates": False,
        "tushare_namechange": "documented_alternate_requires_token_not_connected",
        "notice_titles": "day_snapshot_only_see_P06-source-survey/sh_notice_st_title_probe.json",
        "usable_dated_shanghai_st_interval": False,
        "000333_policy": "keep_unknown_if_no_rename_on_or_before_asof",
    })

    # G2: delist — live SSE 可能 SSL 失败；失败时回退 P05 已落盘表，不静默拼其他源。
    g2 = {
        "gap": "G2",
        "endpoint": "stock_info_sh_delist",
        "usable_for_historical_non_delist_proof": False,
        "note": "current_table_absence_not_proof_of_past_normal",
    }
    try:
        sh = ak.stock_info_sh_delist(symbol="全部")
        codes = sh["公司代码"].astype(str).str.zfill(6)
        g2.update({
            "source": "live",
            "rows": int(len(sh)),
            "duplicate_codes": int(codes.duplicated().sum()),
            "code_unique": bool(not codes.duplicated().any()),
            "date_column": "暂停上市日期",
        })
    except Exception as exc:  # noqa: BLE001
        p05 = ROOT / "data/raw/P05-20261010T015927Z-59788f32/04_sh_stock_info_sh_delist.csv"
        if p05.is_file():
            import pandas as pd

            sh = pd.read_csv(p05, dtype={"公司代码": str})
            codes = sh["公司代码"].astype(str).str.zfill(6)
            g2.update({
                "source": "p05_cached_csv_after_live_ssl_failure",
                "live_error": str(exc)[-500:],
                "rows": int(len(sh)),
                "duplicate_codes": int(codes.duplicated().sum()),
                "code_unique": bool(not codes.duplicated().any()),
                "date_column": "暂停上市日期",
            })
        else:
            g2.update({"source": "unavailable", "live_error": str(exc)[-500:]})
    findings["items"].append(g2)

    # G3: total cap / total shares
    g3 = {"gap": "G3", "candidates": []}
    for name in ("stock_individual_info_em", "stock_value_em", "stock_zh_a_hist"):
        fn = getattr(ak, name, None)
        g3["candidates"].append({
            "endpoint": name,
            "present": fn is not None,
            "signature": None if fn is None else str(inspect.signature(fn)),
            "historical_total_market_cap": False,
            "note": "spot_or_no_cap_column_not_historical_total_cap_panel",
        })
    # cninfo has 总股本 in share change — event table not daily total cap
    try:
        cn = ak.stock_share_change_cninfo(symbol="000001")
        g3["candidates"].append({
            "endpoint": "stock_share_change_cninfo",
            "rows": int(len(cn)),
            "has_总股本": "总股本" in cn.columns,
            "historical_total_market_cap": False,
            "note": "event_total_shares_wan_not_daily_total_market_cap",
        })
    except Exception as exc:  # noqa: BLE001
        g3["candidates"].append({"endpoint": "stock_share_change_cninfo", "error": str(exc)})
    g3["acquired_historical_total_market_cap"] = False
    findings["items"].append(g3)

    findings["formal_research_ready"] = False
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-eastmoney", action="store_true")
    args = parser.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)

    survey = probe_g1_g2_g3()
    (OUT / "g1_g2_g3_survey.json").write_text(
        json.dumps(survey, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"wrote {OUT / 'g1_g2_g3_survey.json'}")

    if not args.skip_eastmoney:
        em = retry_eastmoney()
        (OUT / "g6_eastmoney_retry.json").write_text(
            json.dumps(em, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(f"wrote {OUT / 'g6_eastmoney_retry.json'}")
        print("eastmoney_statuses", [r["status"] for r in em["results"]])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
