"""月末信号行：资格筛选与四个 score。不计算分组收益。"""

from __future__ import annotations

import pandas as pd

from .scores import (
    _session_lag_normalized,
    low_vol_score,
    momentum_score,
    normalize_calendar,
    positive_float,
    price_on,
    reversal_score,
    size_score_float,
)


def screen_asof(
    *,
    st_coverage: str,
    st_status: str,
    delist_covered: bool,
    delist_active: bool | None,
    listing_date: str | None,
    asof: str,
    raw_close: float | None,
    hfq_close: float | None,
    shares: float | None,
    hfq_shares: float | None,
) -> tuple[str, str]:
    """
    与月度面板同一条规则：确定排除为 false，证据不足为 unknown，两者都空才是 true。
    """
    known_bad: list[str] = []
    unknown: list[str] = []
    if st_coverage == "covered" and st_status not in (None, "", "unknown"):
        if st_status != "normal":
            known_bad.append(f"historical_st_{st_status}")
    else:
        unknown.append("historical_st_unknown")
    if listing_date:
        listed = pd.Timestamp(listing_date)
        cutoff = pd.Timestamp(asof)
        if cutoff < listed + pd.DateOffset(months=6):
            known_bad.append("listing_age_under_six_calendar_months")
    else:
        unknown.append("listing_date_unknown")
    if delist_covered and delist_active is True:
        pass
    elif delist_covered and delist_active is False:
        known_bad.append("delisted_at_cutoff")
    else:
        unknown.append("historical_delisting_status_unknown")
    raw_val = positive_float(raw_close)
    hfq_val = positive_float(hfq_close)
    shares_val = positive_float(shares)
    hfq_shares_val = positive_float(hfq_shares)
    if raw_val is None:
        known_bad.append("raw_price_missing_on_asof")
    if hfq_val is None:
        known_bad.append("adjusted_price_missing_same_day")
    if shares_val is None:
        known_bad.append("historical_float_shares_invalid")
    elif hfq_shares_val is None or abs(shares_val - hfq_shares_val) > 1e-6:
        known_bad.append("raw_adjusted_share_mismatch")
    if known_bad:
        return "false", ";".join(known_bad + unknown)
    if unknown:
        return "unknown", ";".join(unknown)
    return "true", ""


def factor_values(
    calendar: pd.DatetimeIndex,
    asof: str,
    hfq: pd.Series,
    float_market_cap_yuan: float | None,
) -> dict:
    """用后复权价算反转、动量、低波动；市值 score 用传入的流通市值。"""
    days = normalize_calendar(calendar)
    day = pd.Timestamp(asof).normalize()
    lag20 = _session_lag_normalized(days, day, 20)
    lag120 = _session_lag_normalized(days, day, 120)
    price_t = price_on(hfq, day)
    price_20 = price_on(hfq, lag20)
    price_120 = price_on(hfq, lag120)
    if lag20 is None:
        low_vol = None
        low_vol_reason = "calendar_shorter_than_20_sessions"
    else:
        pos = int(days.searchsorted(day))
        window_days = days[pos - 20 : pos + 1]
        window_prices = [price_on(hfq, pd.Timestamp(session)) for session in window_days]
        low_vol = low_vol_score(window_prices)
        low_vol_reason = "" if low_vol is not None else "incomplete_20_session_returns"
    notes = []
    if reversal_score(price_t, price_20) is None:
        notes.append("reversal_20:missing_hfq_on_calendar_lag")
    if momentum_score(price_20, price_120) is None:
        notes.append("momentum_120_20:missing_hfq_on_calendar_lag")
    if low_vol is None:
        notes.append(f"low_vol_20:{low_vol_reason}")
    size = size_score_float(float_market_cap_yuan)
    if size is None:
        notes.append("size_score_float:non_positive_float_cap")
    return {
        "reversal_20": reversal_score(price_t, price_20),
        "momentum_120_20": momentum_score(price_20, price_120),
        "low_vol_20": low_vol,
        "size_score_float": size,
        "score_notes": ";".join(notes),
        "lag_20_date": None if lag20 is None else lag20.strftime("%Y-%m-%d"),
        "lag_120_date": None if lag120 is None else lag120.strftime("%Y-%m-%d"),
    }
