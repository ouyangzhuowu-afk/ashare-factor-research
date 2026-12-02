"""正式 score 的纯计算。公式来自 AGENTS.md，不在这里做分组或收益汇总。"""

from __future__ import annotations

import numpy as np
import pandas as pd


def normalize_calendar(calendar: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """规范化并去重排序交易日历；供多次滞后查找复用，避免重复排序。"""
    return pd.DatetimeIndex(pd.to_datetime(calendar)).normalize().unique().sort_values()


def _session_lag_normalized(days: pd.DatetimeIndex, asof: pd.Timestamp, lag: int) -> pd.Timestamp | None:
    if lag < 0:
        raise ValueError("lag 必须 ≥ 0")
    asof = pd.Timestamp(asof).normalize()
    pos = int(days.searchsorted(asof))
    if pos >= len(days) or days[pos] != asof:
        return None
    target = pos - int(lag)
    if target < 0:
        return None
    return pd.Timestamp(days[target])


def session_lag(calendar: pd.DatetimeIndex, asof: pd.Timestamp, lag: int) -> pd.Timestamp | None:
    """asof 往前 lag 个市场交易日。asof 本身必须是交易日；不够长则返回 None。"""
    if lag < 0:
        raise ValueError("lag 必须 ≥ 0")
    days = normalize_calendar(calendar)
    return _session_lag_normalized(days, asof, lag)


def positive_float(value: object) -> float | None:
    """有限正数返回 float，否则返回 None（屏蔽 0、负数、NaN、inf 及非法字符串）。"""
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not np.isfinite(number) or number <= 0:
        return None
    return number


_positive = positive_float


def price_on(prices: pd.Series, day: pd.Timestamp | None) -> float | None:
    """只取该交易日的价格。停牌或缺口不改用相邻有行情的日子。"""
    if day is None or prices is None or prices.empty:
        return None
    day = pd.Timestamp(day).normalize()
    if day not in prices.index:
        return None
    return _positive(prices.loc[day])


def reversal_score(price_t: float | None, price_lag_20: float | None) -> float | None:
    """score = −(P_t / P_(t−20) − 1)。价格必须是同一复权口径。"""
    if price_t is None or price_lag_20 is None:
        return None
    return -(price_t / price_lag_20 - 1.0)


def momentum_score(price_lag_20: float | None, price_lag_120: float | None) -> float | None:
    """score = P_(t−20) / P_(t−120) − 1。"""
    if price_lag_20 is None or price_lag_120 is None:
        return None
    return price_lag_20 / price_lag_120 - 1.0


def low_vol_score(closes_oldest_first: list[float | None]) -> float | None:
    """
    最近 20 个完整日收益的样本标准差，再取负号。

    closes 为连续 21 个市场交易日的价格，从旧到新，最后一天是 t。
    任一天没有价格，整段记为缺失，不用较短窗口代替。
    """
    if len(closes_oldest_first) != 21:
        return None
    closes = [_positive(value) for value in closes_oldest_first]
    if any(value is None for value in closes):
        return None
    returns = [closes[i] / closes[i - 1] - 1.0 for i in range(1, 21)]
    return -float(np.std(returns, ddof=1))


def size_score_float(float_market_cap_yuan: float | None) -> float | None:
    """score = −ln(流通市值)。流通市值单位是元，且必须为正。"""
    cap = _positive(float_market_cap_yuan)
    if cap is None:
        return None
    return -float(np.log(cap))
