"""日线流通股本跳变与巨潮对照的差异诊断；不静默改写匹配结论。"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from src.ashare_size.data.corp_actions import (
    WAN_SHARES,
    cninfo_shares_to_shares,
    daily_share_change_events,
    match_share_events,
)


def _prep_cninfo(cninfo: pd.DataFrame) -> pd.DataFrame:
    info = cninfo.copy()
    info["变动日期"] = pd.to_datetime(info["变动日期"], errors="coerce")
    info["float_shares"] = info["已流通股份"].map(cninfo_shares_to_shares)
    if "人民币普通股" in info.columns:
        info["a_share_float"] = info["人民币普通股"].map(cninfo_shares_to_shares)
    else:
        info["a_share_float"] = np.nan
    if "总股本" in info.columns:
        info["total_shares"] = info["总股本"].map(cninfo_shares_to_shares)
    else:
        info["total_shares"] = np.nan
    return info


def diagnose_unmatched_jump(
    daily_date: pd.Timestamp,
    daily_shares: float,
    prev_shares: float | None,
    cninfo: pd.DataFrame,
    tolerance_shares: float = 1.0,
) -> dict[str, Any]:
    """
    对单次未匹配跳变给出可审计近邻解释，不把近邻写成已验证。

    常见近邻：
    - 日线对齐巨潮「人民币普通股」而非「已流通股份」
    - 巨潮变动日期在窗口末日之后（日线先更新）
    """
    info = _prep_cninfo(cninfo)
    explanations: list[dict[str, Any]] = []

    for field, col in (("已流通股份", "float_shares"), ("人民币普通股", "a_share_float")):
        if col not in info.columns:
            continue
        hits = info[info[col].notna() & np.isclose(info[col], daily_shares, rtol=0, atol=tolerance_shares)]
        for _, row in hits.iterrows():
            explanations.append({
                "kind": "numeric_match_alternate_or_out_of_window",
                "cninfo_field": field,
                "cninfo_change_date": row["变动日期"].strftime("%Y-%m-%d") if pd.notna(row["变动日期"]) else None,
                "cninfo_value_shares": float(row[col]),
                "cninfo_reason": row.get("变动原因"),
                "date_delta_days": None
                if pd.isna(row["变动日期"])
                else int((row["变动日期"] - pd.Timestamp(daily_date)).days),
            })

    nearest = None
    if not info.empty and info["float_shares"].notna().any():
        deltas = (info["float_shares"] - daily_shares).abs()
        idx = deltas.idxmin()
        row = info.loc[idx]
        nearest = {
            "cninfo_change_date": row["变动日期"].strftime("%Y-%m-%d") if pd.notna(row["变动日期"]) else None,
            "cninfo_float_shares": float(row["float_shares"]) if pd.notna(row["float_shares"]) else None,
            "cninfo_a_share_float": float(row["a_share_float"]) if pd.notna(row.get("a_share_float")) else None,
            "cninfo_reason": row.get("变动原因"),
            "abs_diff_vs_已流通股份": float(deltas.loc[idx]) if pd.notna(deltas.loc[idx]) else None,
            "abs_diff_vs_人民币普通股": None
            if pd.isna(row.get("a_share_float"))
            else abs(float(row["a_share_float"]) - daily_shares),
        }

    return {
        "daily_date": pd.Timestamp(daily_date).strftime("%Y-%m-%d"),
        "daily_outstanding_share": float(daily_shares),
        "prev_outstanding_share": None if prev_shares is None or pd.isna(prev_shares) else float(prev_shares),
        "delta_shares": None
        if prev_shares is None or pd.isna(prev_shares)
        else float(daily_shares) - float(prev_shares),
        "near_explanations": explanations,
        "nearest_cninfo_row": nearest,
        "verified": False,
        "note": "near_explanation_is_not_independent_corp_action_verification",
    }


def build_share_jump_diff_report(
    stock_id: str,
    daily: pd.DataFrame,
    cninfo: pd.DataFrame,
    window_start: str,
    window_end: str,
) -> dict[str, Any]:
    """生成单只股票窗口内跳变差异报告（含已匹配摘要）。"""
    stock_id = str(stock_id).zfill(6)
    baseline = match_share_events(daily, cninfo, window_start, window_end)
    changes = daily_share_change_events(daily)
    start, end = pd.Timestamp(window_start), pd.Timestamp(window_end)
    changes = changes[(changes["date"] >= start) & (changes["date"] <= end)]

    unmatched_details = []
    for um in baseline["unmatched_daily_jumps"]:
        day = changes[changes["date"] == pd.Timestamp(um["daily_date"])]
        prev = None if day.empty else day.iloc[0]["prev_outstanding_share"]
        unmatched_details.append(
            diagnose_unmatched_jump(
                um["daily_date"],
                um["daily_outstanding_share"],
                prev,
                cninfo,
            )
        )

    field_note = None
    date_lag_note = None
    for d in unmatched_details:
        fields = {e.get("cninfo_field") for e in d["near_explanations"]}
        if "人民币普通股" in fields and "已流通股份" not in fields:
            field_note = (
                "日线 outstanding_share 可能对齐巨潮「人民币普通股」而非「已流通股份」；"
                "不得在未书面确认字段语义前改写匹配规则为自动通过。"
            )
        if any((e.get("date_delta_days") or 0) > 0 for e in d["near_explanations"]):
            date_lag_note = (
                "存在巨潮变动日期晚于日线跳变日的数值近邻；"
                "扩大日期窗前须书面确认公告时点与可得时点，不得静默放宽为已验证。"
            )

    return {
        "stock_id": stock_id,
        "window": {"start": window_start, "end": window_end},
        "unit_assumption": baseline["unit_assumption"],
        "baseline_match": {
            "daily_jumps_in_window": baseline["daily_jumps_in_window"],
            "matched_jumps": baseline["matched_jumps"],
            "unmatched_daily_jumps": baseline["unmatched_daily_jumps"],
            "cninfo_rows_without_daily_jump": baseline["cninfo_rows_without_daily_jump"],
            "all_daily_jumps_matched": baseline["all_daily_jumps_matched"],
        },
        "unmatched_diagnostics": unmatched_details,
        "field_semantics_note": field_note,
        "date_lag_note": date_lag_note,
        "independent_corp_action_verified": False,
        "wan_shares_factor": WAN_SHARES,
    }
