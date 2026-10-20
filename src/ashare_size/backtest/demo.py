"""完全离线的模拟教学回测。仅接受明确标注的模拟输入，不是交易引擎。"""

from dataclasses import dataclass
from pathlib import Path
import re

import numpy as np
import pandas as pd


COLUMNS = [
    "stock_id", "signal_month", "asof_date", "price_date", "close_raw",
    "close_adjusted", "market_cap", "cap_type", "eligible", "exclusion_reason",
    "source", "snapshot_id",
]
STRINGS = {name: "string" for name in COLUMNS if name not in
           ("close_raw", "close_adjusted", "market_cap")}
GROUPS = [f"Q{i}" for i in range(1, 6)]


@dataclass
class DemoResult:
    holdings: pd.DataFrame
    returns: pd.DataFrame
    nav: pd.DataFrame
    coverage: pd.DataFrame


def read_panel(path: Path) -> pd.DataFrame:
    """代码、月份和资格状态始终按字符串读取。"""
    return pd.read_csv(path, dtype=STRINGS, keep_default_na=False)


def read_calendar(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, dtype="string", keep_default_na=False)


def _dates(series, label):
    if not series.map(lambda x: isinstance(x, str) and
                      re.fullmatch(r"\d{4}-\d{2}-\d{2}", x) is not None).all():
        raise ValueError(f"{label}必须为YYYY-MM-DD，不能缺失")
    try:
        return pd.to_datetime(series, format="%Y-%m-%d", errors="raise")
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label}含无效日期") from exc


def _positive(values, label):
    try:
        numeric = pd.to_numeric(values, errors="raise").astype(float)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label}缺失或非数值") from exc
    if not np.isfinite(numeric).all() or not numeric.gt(0).all():
        raise ValueError(f"{label}必须为有限正数，不能补零或删除持仓")
    return numeric


def run_demo(panel: pd.DataFrame, calendar: pd.DataFrame) -> DemoResult:
    """按当月原始市值分组，观察下一日历月末收益；任何持仓缺口均报错。"""
    if not set(COLUMNS).issubset(panel.columns) or panel.empty:
        raise ValueError("模拟面板为空或缺少十二列契约字段")
    if not {"signal_month", "asof_date", "source"}.issubset(calendar.columns) or calendar.empty:
        raise ValueError("必须提供独立的模拟月末日历")
    data, cal = panel.copy(), calendar.copy()
    for obj in (data, cal):
        if not obj.signal_month.map(lambda x: isinstance(x, str) and
                                    re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", x) is not None).all():
            raise ValueError("signal_month必须为YYYY-MM")
        if not obj.source.eq("SIMULATED").fillna(False).all():
            raise ValueError("此教学入口只接受SIMULATED，真实数据需独立审计和入口")
        obj["asof_date"] = _dates(obj.asof_date, "asof_date")
        if not obj.asof_date.dt.strftime("%Y-%m").eq(obj.signal_month).all():
            raise ValueError("截点不属于信号月份")
    if not data.stock_id.map(lambda x: isinstance(x, str) and
                             re.fullmatch(r"SIM\d{6}", x) is not None).all():
        raise ValueError("教学股票必须为SIM加六位代码，保留前导零")
    if not data.snapshot_id.map(lambda x: isinstance(x, str) and x.startswith("SIM-")).all():
        raise ValueError("模拟snapshot_id必须以SIM-开头")
    if data.snapshot_id.nunique() != 1:
        raise ValueError("不能混用快照")
    if data.duplicated(["stock_id", "signal_month"]).any():
        raise ValueError("重复股票月份主键")
    if cal.signal_month.duplicated().any():
        raise ValueError("日历月份重复")
    if not data.eligible.isin(["true", "false", "unknown"]).all():
        raise ValueError("eligible只接受字符串true/false/unknown，不能转bool")
    if ((data.eligible.eq("true") & data.exclusion_reason.ne("")) |
        (data.eligible.ne("true") & data.exclusion_reason.eq(""))).any():
        raise ValueError("资格与排除原因不一致")
    if set(data.signal_month) != set(cal.signal_month):
        raise ValueError("面板与日历月份不一致，存在缺月或多余月份")
    cal = cal.sort_values("signal_month").reset_index(drop=True)
    periods = pd.PeriodIndex(cal.signal_month, freq="M")
    if len(periods) < 2 or not (periods[1:].asi8 - periods[:-1].asi8 == 1).all():
        raise ValueError("日历必须至少有两个连续月份，不得跨缺月配对")
    expected_dates = cal.set_index("signal_month").asof_date
    if not data.asof_date.eq(data.signal_month.map(expected_dates)).all():
        raise ValueError("面板截点与模拟日历不一致")
    # 最终月份只用于退出，不因下月变成unknown/false而删除本期持仓。
    data["price_date"] = pd.to_datetime(data.price_date, format="%Y-%m-%d", errors="coerce")
    index = data.set_index(["stock_id", "signal_month"])
    holdings, cover = [], []
    selected_caps = set()
    for i, signal in enumerate(cal.signal_month[:-1]):
        month_rows = data[data.signal_month.eq(signal)]
        chosen = month_rows[month_rows.eligible.eq("true")].copy()
        cover.append({"signal_month": signal, "total": len(month_rows),
                      "eligible_true": len(chosen),
                      "eligible_false": int(month_rows.eligible.eq("false").sum()),
                      "eligible_unknown": int(month_rows.eligible.eq("unknown").sum())})
        if len(chosen) < 5:
            raise ValueError(f"{signal}明确合格股票少于5只：{len(chosen)}")
        if not chosen.cap_type.isin(["total", "float"]).all():
            raise ValueError("合格记录的市值口径未知")
        selected_caps.update(chosen.cap_type)
        if len(selected_caps) != 1:
            raise ValueError("不能混用市值口径")
        chosen["market_cap"] = _positive(chosen.market_cap, "信号市值")
        chosen["close_raw"] = _positive(chosen.close_raw, "信号原价")
        chosen["close_adjusted"] = _positive(chosen.close_adjusted, "入场调整价格")
        if not chosen.price_date.eq(chosen.asof_date).all():
            raise ValueError("信号价格缺失、陈旧或晚于截点")
        chosen = chosen.sort_values(["market_cap", "stock_id"]).reset_index(drop=True)
        sizes = [len(chosen) // 5 + int(g < len(chosen) % 5) for g in range(5)]
        labels = [group for group, count in zip(GROUPS, sizes) for _ in range(count)]
        chosen["group"] = labels
        following = cal.signal_month.iloc[i + 1]
        for _, row in chosen.iterrows():
            key = (row.stock_id, following)
            if key not in index.index:
                raise ValueError(f"持仓缺少下一月记录：{row.stock_id} {following}")
            exit_row = index.loc[key]
            if pd.isna(exit_row.price_date) or exit_row.price_date != expected_dates[following]:
                raise ValueError("退出价格缺失、陈旧或晚于截点")
            exit_price = float(_positive(pd.Series([exit_row.close_adjusted]), "退出调整价格").iloc[0])
            stock_return = exit_price / row.close_adjusted - 1
            group_size = sizes[GROUPS.index(row.group)]
            holdings.append({"signal_month": signal, "return_month": following,
                             "entry_date": row.asof_date.strftime("%Y-%m-%d"),
                             "exit_date": expected_dates[following].strftime("%Y-%m-%d"),
                             "stock_id": row.stock_id, "group": row.group,
                             "market_cap": float(row.market_cap), "cap_type": row.cap_type,
                             "weight": 1 / group_size, "entry_adjusted": row.close_adjusted,
                             "exit_adjusted": exit_price, "stock_return": stock_return,
                             "sort_field": "market_cap", "direction": "ascending",
                             "source": "SIMULATED", "snapshot_id": row.snapshot_id})
    held = pd.DataFrame(holdings)
    held["weighted_return"] = held.weight * held.stock_return
    ret = held.groupby(["signal_month", "return_month", "group"], sort=True).agg(
        group_return=("weighted_return", "sum"), stock_count=("stock_id", "size"),
        weight_sum=("weight", "sum")).reset_index()
    nav = [{"date": cal.asof_date.iloc[0].strftime("%Y-%m-%d"), "group": g, "nav": 1.0}
           for g in GROUPS]
    levels = dict.fromkeys(GROUPS, 1.0)
    for _, row in ret.iterrows():
        levels[row.group] *= 1 + row.group_return
        nav.append({"date": expected_dates[row.return_month].strftime("%Y-%m-%d"),
                    "group": row.group, "nav": levels[row.group]})
    return DemoResult(held, ret, pd.DataFrame(nav).sort_values(["date", "group"]).reset_index(drop=True),
                      pd.DataFrame(cover))
