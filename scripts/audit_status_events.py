"""P06：离线审计历史 ST 覆盖、退市表唯一性与股本/分红事件。"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd

import sys

try:
    from scripts.collect_panel_data import ROOT, STOCKS, START, END, request_plan, load_verified
    from scripts.build_panel import build_monthly
except ModuleNotFoundError:
    from collect_panel_data import ROOT, STOCKS, START, END, request_plan, load_verified
    from build_panel import build_monthly

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from ashare_size.data.corp_actions import audit_stock_corp_actions, summarize_corp_action_universe
from ashare_size.data.status_events import (
    audit_delist_tables,
    evaluate_universe,
    normalize_sz_rename_table,
)


ASOF_DATES = ["2017-12-29", "2018-01-31", "2018-02-28", "2018-03-30"]


def _read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(path)
    return pd.read_csv(path)


def load_p05_daily(p05_snapshot: str, stock_id: str, adjust: str) -> pd.DataFrame:
    plan = request_plan()
    for index, request in enumerate(plan):
        if request["endpoint"] != "stock_zh_a_daily":
            continue
        if request["stock_id"] != stock_id:
            continue
        if request["params"].get("adjust", "") != adjust:
            continue
        path = ROOT / "data" / "raw" / p05_snapshot / f"{index:02d}_{stock_id}_stock_zh_a_daily.csv"
        frame = pd.read_csv(path)
        frame["date"] = pd.to_datetime(frame["date"])
        return frame
    raise KeyError(f"missing daily {stock_id} adjust={adjust!r}")


def run_audit(status_snapshot: str, p05_snapshot: str) -> dict:
    raw = ROOT / "data" / "raw" / status_snapshot
    p05_raw = ROOT / "data" / "raw" / p05_snapshot
    report = ROOT / "reports" / status_snapshot
    report.mkdir(parents=True, exist_ok=True)

    rename_path = raw / "00_sz_stock_info_sz_change_name_short.csv"
    renames = normalize_sz_rename_table(_read_csv(rename_path))
    status = evaluate_universe(renames, STOCKS, ASOF_DATES)
    status_path = report / "st_status_by_asof.csv"
    status.to_csv(status_path, index=False)

    sz_delist = _read_csv(p05_raw / "03_sz_stock_info_sz_delist.csv")
    sh_delist = _read_csv(p05_raw / "04_sh_stock_info_sh_delist.csv")
    delist_audit = audit_delist_tables(sz_delist, sh_delist)

    corp_results = []
    for stock_id, _exchange in STOCKS:
        raw_daily = load_p05_daily(p05_snapshot, stock_id, "")
        hfq_daily = load_p05_daily(p05_snapshot, stock_id, "hfq")
        cninfo = _read_csv(raw / f"share_{stock_id}_stock_share_change_cninfo.csv")
        dividend = _read_csv(raw / f"div_{stock_id}_stock_history_dividend_detail.csv")
        corp_results.append(audit_stock_corp_actions(
            stock_id, raw_daily, hfq_daily, cninfo, dividend, START, END))
    corp_summary = summarize_corp_action_universe(corp_results)

    lookup = {
        (row["stock_id"], row["asof_date"]): row.to_dict()
        for _, row in status.iterrows()
    }

    # 可选：在内存中套用状态后重建面板统计（不覆盖 P05 已冻结输出）。
    try:
        frames, _records = load_verified(p05_snapshot)
        panel, evidence, _calendar, panel_audit = build_monthly(
            frames, f"{p05_snapshot}+{status_snapshot}", status_lookup=lookup)
        panel_stats = {
            "eligible_counts": panel["eligible"].value_counts().to_dict(),
            "reason_counts": panel["exclusion_reason"].str.split(";").explode().value_counts().to_dict(),
            "historical_st_coverage_counts": evidence["historical_st_coverage"].value_counts().to_dict(),
            "historical_st_status_counts": evidence["historical_st"].value_counts().to_dict(),
            "rows_still_st_unknown": int(evidence["historical_st"].eq("unknown").sum()),
            "formal_research_ready": False,
        }
        overlay_dir = ROOT / "data" / "processed" / f"{status_snapshot}-overlay"
        overlay_dir.mkdir(parents=True, exist_ok=True)
        panel.to_csv(overlay_dir / "monthly_panel.csv", index=False)
        evidence.to_csv(overlay_dir / "panel_evidence.csv", index=False)
        panel_stats["overlay_dir"] = str(overlay_dir.relative_to(ROOT))
        panel_stats["panel_audit_flags"] = {
            "formal_research_ready": panel_audit["formal_research_ready"],
            "historical_st": panel_audit["historical_st"],
        }
    except (FileNotFoundError, ValueError, OSError, KeyError) as error:
        panel_stats = {"overlay_skipped": True, "error": str(error)}

    covered = status[status["coverage"].eq("covered")]
    audit = {
        "status_snapshot": status_snapshot,
        "price_snapshot": p05_snapshot,
        "window": {"start": START, "end": END},
        "asof_dates": ASOF_DATES,
        "sz_rename_rows": int(len(renames)),
        "sz_rename_sha256": hashlib.sha256(rename_path.read_bytes()).hexdigest(),
        "st_coverage": {
            "covered_rows": int(len(covered)),
            "uncovered_rows": int((status["coverage"] == "uncovered").sum()),
            "covered_stock_ids": sorted(covered["stock_id"].unique().tolist()),
            "uncovered_stock_ids": sorted(status.loc[status["coverage"] == "uncovered", "stock_id"].unique().tolist()),
            "shanghai_dated_source": False,
            "current_st_list_used_for_history": False,
        },
        "delist_audit": delist_audit,
        "corp_action_summary": corp_summary,
        "corp_action_by_stock": corp_results,
        "panel_overlay": panel_stats,
        "formal_research_ready": False,
        "decision": (
            "深市部分股票可用带日期简称变更核验截点简称状态；沪市仍缺带日期来源；"
            "当前终止表不能证明历史未退市；股本数值可部分对齐巨潮万股，但独立公司行动/"
            "后复权事件核验未完成（本窗口无分红除权）。不得开展正式五组研究。"
        ),
    }
    (report / "status_audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
    (report / "corp_action_by_stock.json").write_text(
        json.dumps(corp_results, ensure_ascii=False, indent=2), encoding="utf-8")
    return audit


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--status-snapshot", required=True)
    parser.add_argument("--p05-snapshot", default="P05-20261010T015927Z-59788f32")
    args = parser.parse_args(argv)
    audit = run_audit(args.status_snapshot, args.p05_snapshot)
    print(json.dumps({
        "status_snapshot": args.status_snapshot,
        "st_covered_rows": audit["st_coverage"]["covered_rows"],
        "st_uncovered_rows": audit["st_coverage"]["uncovered_rows"],
        "share_jumps_all_matched": audit["corp_action_summary"]["share_jumps_all_matched_numerically"],
        "dividends_in_window": audit["corp_action_summary"]["dividends_in_window_total"],
        "formal_research_ready": False,
        "report": f"reports/{args.status_snapshot}/status_audit.json",
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
