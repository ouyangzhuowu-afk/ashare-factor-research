"""股本与分红事件的独立核对；不能把适配器内部一致性当成公司行动已验证。"""

from __future__ import annotations

from typing import Iterable

import numpy as np
import pandas as pd

# 巨潮股本变动表中“已流通股份/总股本”常见单位为万股。
WAN_SHARES = 10_000.0


def cninfo_shares_to_shares(value: object) -> float | None:
    """将巨潮万股数值转为股；无效则 None。"""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not np.isfinite(number) or number <= 0:
        return None
    return number * WAN_SHARES


def daily_share_change_events(daily: pd.DataFrame) -> pd.DataFrame:
    """从日线 outstanding_share 提取变化日（相对前一交易日）。"""
    if daily is None or daily.empty:
        return pd.DataFrame(columns=["date", "outstanding_share", "prev_outstanding_share"])
    frame = daily.copy()
    frame["date"] = pd.to_datetime(frame["date"], format="ISO8601", errors="raise")
    frame = frame.sort_values("date")
    frame["prev_outstanding_share"] = frame["outstanding_share"].shift(1)
    changed = frame[frame["outstanding_share"].ne(frame["prev_outstanding_share"]) & frame["prev_outstanding_share"].notna()]
    return changed[["date", "outstanding_share", "prev_outstanding_share"]].reset_index(drop=True)


def match_share_events(
    daily: pd.DataFrame,
    cninfo: pd.DataFrame,
    window_start: str,
    window_end: str,
    tolerance_shares: float = 1.0,
    lookforward_days: int = 40,
) -> dict:
    """
    将日线流通股本跳变与巨潮股本字段（×10000）对照。

    巨潮「变动日期」可晚于日线跳变；允许巨潮行落在
    [window_start−40d, window_end+lookforward_days]（默认 +40d，见 G4_FIELD_SEMANTICS）。
    必须有数值匹配，否则记为未核验。
    """
    start, end = pd.Timestamp(window_start), pd.Timestamp(window_end)
    cninfo_end = end + pd.Timedelta(days=int(lookforward_days))
    changes = daily_share_change_events(daily)
    changes = changes[(changes["date"] >= start) & (changes["date"] <= end)]
    info = cninfo.copy() if cninfo is not None else pd.DataFrame()
    if not info.empty:
        info["变动日期"] = pd.to_datetime(info["变动日期"], errors="coerce")
        info = info[
            (info["变动日期"] >= start - pd.Timedelta(days=40))
            & (info["变动日期"] <= cninfo_end)
        ]
        # 日线 outstanding_share 对齐对照「人民币普通股」（见 docs/G4_FIELD_SEMANTICS.md）；
        # 无该列时回退「已流通股份」。不得把两字段静默等同。
        info["float_shares_流通A"] = (
            info["人民币普通股"].map(cninfo_shares_to_shares)
            if "人民币普通股" in info.columns
            else pd.Series([None] * len(info), index=info.index)
        )
        info["float_shares_已流通"] = info["已流通股份"].map(cninfo_shares_to_shares)
        info["total_shares"] = info["总股本"].map(cninfo_shares_to_shares)
    matches = []
    unmatched_daily = []
    for _, row in changes.iterrows():
        target = float(row["outstanding_share"])
        matched_row = None
        matched_field = None
        matched_value = None
        if not info.empty:
            for field, col in (("人民币普通股", "float_shares_流通A"), ("已流通股份", "float_shares_已流通")):
                candidates = info[info[col].notna()]
                hit = candidates[np.isclose(candidates[col], target, rtol=0, atol=tolerance_shares)]
                if len(hit):
                    matched_row = hit.iloc[0]
                    matched_field = field
                    matched_value = float(matched_row[col])
                    break
        if matched_row is not None:
            matches.append({
                "daily_date": row["date"].strftime("%Y-%m-%d"),
                "daily_outstanding_share": target,
                "cninfo_change_date": matched_row["变动日期"].strftime("%Y-%m-%d"),
                "cninfo_float_shares": matched_value,
                "cninfo_field": matched_field,
                "cninfo_reason": matched_row.get("变动原因"),
                "matched": True,
            })
        else:
            unmatched_daily.append({
                "daily_date": row["date"].strftime("%Y-%m-%d"),
                "daily_outstanding_share": target,
                "matched": False,
            })
    report_only = []
    if not info.empty:
        for _, row in info.iterrows():
            ref = row.get("float_shares_流通A")
            if ref is None or (isinstance(ref, float) and np.isnan(ref)):
                ref = row.get("float_shares_已流通")
            if ref is None or (isinstance(ref, float) and np.isnan(ref)):
                continue
            if any(
                np.isclose(m["cninfo_float_shares"], ref, rtol=0, atol=tolerance_shares)
                for m in matches
                if m.get("cninfo_float_shares") is not None
            ):
                continue
            # 窗口内仅有定期报告、日线无跳变：记录为点检而非失败。
            report_only.append({
                "cninfo_change_date": row["变动日期"].strftime("%Y-%m-%d") if pd.notna(row["变动日期"]) else None,
                "cninfo_float_shares": float(ref),
                "cninfo_reason": row.get("变动原因"),
                "daily_jump_in_window": False,
            })
    return {
        "daily_jumps_in_window": int(len(changes)),
        "cninfo_rows_near_window": int(len(info)),
        "matched_jumps": matches,
        "unmatched_daily_jumps": unmatched_daily,
        "cninfo_rows_without_daily_jump": report_only,
        "all_daily_jumps_matched": bool(len(changes) == 0 or (len(unmatched_daily) == 0 and len(matches) == len(changes))),
        "unit_assumption": "cninfo_人民币普通股_preferred_else_已流通股份_and_总股本_in_wan_shares_times_10000",
        "field_policy": "docs/G4_FIELD_SEMANTICS.md",
        "lookforward_days": int(lookforward_days),
        "cninfo_date_window": {
            "start": (start - pd.Timedelta(days=40)).strftime("%Y-%m-%d"),
            "end": cninfo_end.strftime("%Y-%m-%d"),
        },
    }


EX_DATE_GAP_LIMIT = 0.005


def ex_date_set_verified(
    gaps: Iterable[float],
    *,
    limit: float = EX_DATE_GAP_LIMIT,
    minimum_events: int = 1,
) -> bool:
    """全部已审计除权日的残差都不超过阈值时，才算这批事件已核对。"""
    values = [float(gap) for gap in gaps]
    if len(values) < minimum_events:
        return False
    return all(gap <= limit for gap in values)


def ex_date_residual(
    prev_raw: float,
    raw_close: float,
    prev_hfq: float,
    hfq_close: float,
    cash_per_10_shares: float,
    bonus_shares_per_10: float,
    capitalization_per_10: float,
) -> dict:
    """
    派息/送股/转增按每 10 股口径。
    理论除权价 = (前收 - 每股派息) / (1 + 每股送转)。
    去掉该机械跌幅后的收益应接近后复权收益。
    """
    cash = float(cash_per_10_shares) / 10.0
    bonus = float(bonus_shares_per_10) / 10.0
    cap = float(capitalization_per_10) / 10.0
    theoretical = (float(prev_raw) - cash) / (1.0 + bonus + cap)
    raw_ret = float(raw_close) / float(prev_raw) - 1.0
    theo_ret = theoretical / float(prev_raw) - 1.0
    hfq_ret = float(hfq_close) / float(prev_hfq) - 1.0
    residual = (1.0 + raw_ret) / (1.0 + theo_ret) - 1.0
    gap = abs(residual - hfq_ret)
    return {
        "theoretical_raw_close": theoretical,
        "raw_return": raw_ret,
        "theoretical_return": theo_ret,
        "hfq_return": hfq_ret,
        "residual_return": residual,
        "abs_gap_vs_hfq": gap,
        "cash_unit": "yuan_per_10_shares",
    }


def dividend_events_in_window(dividend: pd.DataFrame, window_start: str, window_end: str) -> pd.DataFrame:
    """筛选除权除息日落在窗口内的分红送转记录。"""
    if dividend is None or dividend.empty:
        return pd.DataFrame()
    frame = dividend.copy()
    if "除权除息日" not in frame.columns:
        return pd.DataFrame()
    frame["除权除息日"] = pd.to_datetime(frame["除权除息日"], errors="coerce")
    start, end = pd.Timestamp(window_start), pd.Timestamp(window_end)
    return frame[(frame["除权除息日"] >= start) & (frame["除权除息日"] <= end)].reset_index(drop=True)


def ex_date_price_check(
    raw: pd.DataFrame,
    hfq: pd.DataFrame,
    dividends: pd.DataFrame,
) -> list[dict]:
    """
    在除权日核对原价与后复权收益差。

    本函数只做可观测对照，不宣称已还原全部公司行动；窗口无分红时返回空列表。
    """
    if dividends is None or dividends.empty:
        return []
    raw = raw.copy()
    hfq = hfq.copy()
    raw["date"] = pd.to_datetime(raw["date"])
    hfq["date"] = pd.to_datetime(hfq["date"])
    merged = raw.merge(hfq[["date", "close"]].rename(columns={"close": "close_hfq"}), on="date", how="inner")
    merged = merged.sort_values("date")
    merged["raw_ret"] = merged["close"].pct_change()
    merged["hfq_ret"] = merged["close_hfq"].pct_change()
    rows = []
    for _, event in dividends.iterrows():
        ex = pd.Timestamp(event["除权除息日"])
        day = merged[merged["date"] >= ex].head(1)
        if day.empty:
            rows.append({"ex_date": ex.strftime("%Y-%m-%d"), "matched_trade_date": None, "status": "no_trade_on_or_after_ex"})
            continue
        current = day.iloc[0]
        rows.append({
            "ex_date": ex.strftime("%Y-%m-%d"),
            "matched_trade_date": current["date"].strftime("%Y-%m-%d"),
            "cash_dividend": float(event.get("派息") or 0),
            "stock_dividend": float(event.get("送股") or 0),
            "capitalization": float(event.get("转增") or 0),
            "raw_return": None if pd.isna(current["raw_ret"]) else float(current["raw_ret"]),
            "hfq_return": None if pd.isna(current["hfq_ret"]) else float(current["hfq_ret"]),
            "status": "observed",
            "note": "observation_only_not_full_total_return_proof",
        })
    return rows


def audit_stock_corp_actions(
    stock_id: str,
    raw: pd.DataFrame,
    hfq: pd.DataFrame,
    cninfo: pd.DataFrame,
    dividend: pd.DataFrame,
    window_start: str,
    window_end: str,
) -> dict:
    """单只股票的股本与分红独立核验摘要。"""
    share = match_share_events(raw, cninfo, window_start, window_end)
    divs = dividend_events_in_window(dividend, window_start, window_end)
    ex_checks = ex_date_price_check(raw, hfq, divs)
    return {
        "stock_id": str(stock_id).zfill(6),
        "window": {"start": window_start, "end": window_end},
        "share_audit": share,
        "dividends_in_window": int(len(divs)),
        "ex_date_observations": ex_checks,
        "independent_corp_action_verified": False,
        "notes": [
            "akshare_stock_zh_a_daily_forwards_fills_and_scales_shares_internally",
            "cninfo_periodic_report_dates_may_lag_daily_share_updates",
            "empty_dividend_window_means_no_ex_date_price_check_not_proof_of_no_events_elsewhere",
        ],
    }


def summarize_corp_action_universe(results: Iterable[dict]) -> dict:
    """汇总十股核对：任一未匹配跳变则整体不可宣称公司行动已独立验证。"""
    results = list(results)
    unmatched = [r["stock_id"] for r in results if r["share_audit"]["unmatched_daily_jumps"]]
    div_total = sum(r["dividends_in_window"] for r in results)
    return {
        "stocks": len(results),
        "stocks_with_unmatched_daily_share_jumps": unmatched,
        "dividends_in_window_total": div_total,
        "independent_corp_action_verified": False,
        "share_jumps_all_matched_numerically": all(r["share_audit"]["all_daily_jumps_matched"] for r in results),
        "decision": "数值匹配不等价于独立公司行动验证；窗口无分红则后复权事件核验未完成。",
    }
