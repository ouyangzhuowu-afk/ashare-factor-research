"""研究版五分组评价；不撮合交易，不读取文件，不支持尚未放行的2025。"""

import numpy as np
import pandas as pd


def evaluate_research(panel, *, score_column, calendar):
    """输入须先经时期读取器；calendar是独立市场交易日期序列。

    先仅凭eligible和当期score形成持仓，再检查标签价格；缺持仓价格整次失败。
    返回持仓、覆盖/剔除、收益、净值、IC、汇总。模拟与真实沿用相同公式。
    """
    required = {"stock_id", "signal_month", "return_month", "eligible", "asof_date",
                "next_asof_date", "close_adjusted", "next_close_adjusted", score_column}
    if not required.issubset(panel.columns) or panel.empty:
        raise ValueError("输入为空或缺少研究字段")
    frame = panel.copy(deep=True)
    if not frame.stock_id.map(lambda x: isinstance(x, str) and bool(x.strip())).all():
        raise ValueError("stock_id必须为非空字符串，保留前导零")
    if frame.duplicated(["stock_id", "signal_month"]).any():
        raise ValueError("重复股票与信号月份主键")
    if not frame.eligible.isin(["true", "false", "unknown"]).all():
        raise ValueError("eligible必须为约定字符串")
    for col in ("signal_month", "return_month"):
        if not frame[col].astype(str).str.fullmatch(r"\d{4}-(0[1-9]|1[0-2])").all():
            raise ValueError("无效月份")
    signals = pd.PeriodIndex(frame.signal_month, freq="M")
    labels = pd.PeriodIndex(frame.return_month, freq="M")
    if not (labels.asi8 - signals.asi8 == 1).all():
        raise ValueError("不能跨过缺月配对")
    # 此初版明确仅支持2018—2024；最终期必须另经冻结评审接入，不能绕过读取器。
    if not frame.return_month.between("2018-01", "2024-12").all():
        raise PermissionError("当前评价器仅支持2018至2024；2025最终期保持关闭")
    months = sorted(frame.return_month.unique())
    if list(pd.period_range(months[0], months[-1], freq="M").astype(str)) != months:
        raise ValueError("收益月份缺口，不能累计跨缺月净值")
    dates = pd.DatetimeIndex(pd.to_datetime(list(calendar), errors="raise"))
    if dates.empty or dates.has_duplicates or dates.hasnans:
        raise ValueError("独立交易日历为空、重复或无效")
    if not dates.normalize().equals(dates):
        raise ValueError("日历必须为日期，不含时刻")
    month_ends = pd.Series(dates, index=dates.to_period("M")).groupby(level=0).max()
    for col, month_col in (("asof_date", "signal_month"), ("next_asof_date", "return_month")):
        actual = pd.to_datetime(frame[col], errors="raise")
        expected = pd.to_datetime(frame[month_col].map(lambda m: month_ends.get(pd.Period(m, "M"), pd.NaT)))
        if actual.isna().any() or not actual.eq(expected).all():
            raise ValueError("价格截点不是独立日历的月末；日历须完整覆盖")
    # 空score可按因子剔除；非法非空字符串、无穷值属于输入错误。
    text = frame[score_column].astype("string").fillna("")
    numeric = pd.to_numeric(text.replace("", pd.NA), errors="coerce")
    if ((text.ne("") & numeric.isna()) | (numeric.notna() & ~np.isfinite(numeric.astype(float)))).any():
        raise ValueError("score含非法数值")
    frame["score"] = numeric.astype(float)
    frame["reason"] = np.where(frame.eligible.ne("true"), "eligible_" + frame.eligible,
                               np.where(frame.score.isna(), "missing_score", "selected"))
    holdings, coverage, returns, ics = [], [], [], []
    for month, all_rows in frame.groupby("return_month", sort=True):
        chosen = all_rows[all_rows.reason.eq("selected")].sort_values(["score", "stock_id"]).copy()
        n = len(chosen)
        coverage.append({"return_month": month, "input_count": len(all_rows), "selected_count": n,
                         "missing_score_count": int(all_rows.reason.eq("missing_score").sum()),
                         "ineligible_count": int(all_rows.eligible.ne("true").sum())})
        if n < 5:
            raise ValueError(f"{month}有效股票{n}只，少于5只；不能生成完整业绩")
        counts = [n // 5 + (i < n % 5) for i in range(5)]
        chosen["group"] = np.repeat([f"Q{i}" for i in range(1, 6)], counts)
        chosen["weight"] = chosen.groupby("group").stock_id.transform("size").rdiv(1.0)
        # 分组完成后才核验未来价格，绝不按未来收益可得性删股。
        # 字符串面板里的空价格会变成 pd.NA。Series.all 默认跳过 NA，
        # 缺价会被当成通过，所以先落到 numpy 浮点再检查。
        for col in ("close_adjusted", "next_close_adjusted"):
            values = pd.to_numeric(chosen[col], errors="coerce").to_numpy(dtype="float64")
            if not (np.isfinite(values) & (values > 0)).all():
                raise ValueError(f"{month}持仓{col}缺失或非正；停止业绩，不删股或填零")
            chosen[col] = values
        chosen["stock_return"] = chosen.next_close_adjusted / chosen.close_adjusted - 1
        if not np.isfinite(np.asarray(chosen.stock_return, dtype="float64")).all():
            raise ValueError("收益非有限数值")
        chosen["weighted_return"] = chosen.weight * chosen.stock_return
        group_returns = chosen.groupby("group").weighted_return.sum()
        for group, value in group_returns.items():
            returns.append({"return_month": month, "series": group, "return": float(value)})
        returns.append({"return_month": month, "series": "BENCHMARK", "return": float(chosen.stock_return.mean())})
        returns.append({"return_month": month, "series": "Q5_MINUS_Q1", "return": float(group_returns.Q5-group_returns.Q1)})
        sr, rr = chosen.score.rank(method="average"), chosen.stock_return.rank(method="average")
        valid = sr.nunique() > 1 and rr.nunique() > 1
        ics.append({"return_month": month, "rank_ic": float(sr.corr(rr)) if valid else np.nan,
                    "reason": "" if valid else "constant_score_or_return", "count": n})
        holdings.append(chosen)
    ret = pd.DataFrame(returns)
    navs, stats = [], []
    for series, rows in ret.groupby("series", sort=True):
        # 收益差不是自融资可交易组合，不为其画复利净值。
        if series == "Q5_MINUS_Q1":
            continue
        values = rows["return"].to_numpy()
        nav = np.r_[1.0, np.cumprod(1 + values)]
        drawdown = nav / np.maximum.accumulate(nav) - 1
        for month, value in zip(["INITIAL"] + rows.return_month.tolist(), nav):
            navs.append({"return_month": month, "series": series, "nav": value})
        stats.append({"series": series, "months": len(values), "total_return": nav[-1]-1,
                      "mean_monthly_return": values.mean(),
                      "annualized_volatility": values.std(ddof=1)*np.sqrt(12) if len(values)>1 else np.nan,
                      "max_drawdown": drawdown.min()})
    return {"holdings": pd.concat(holdings, ignore_index=True), "coverage": pd.DataFrame(coverage),
            "exclusions": frame[frame.reason.ne("selected")].copy(), "returns": ret,
            "nav": pd.DataFrame(navs), "rank_ic": pd.DataFrame(ics), "metrics": pd.DataFrame(stats)}
