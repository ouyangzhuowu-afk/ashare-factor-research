"""P05 离线月度面板；缺证据保持 unknown，缺行情/陈旧价格明确排除。"""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

try:
    from scripts.collect_panel_data import ROOT, STOCKS, START, END, load_verified, snapshot_dirs
    from scripts.pilot_data import audit_pair
except ModuleNotFoundError:
    from collect_panel_data import ROOT, STOCKS, START, END, load_verified, snapshot_dirs
    from pilot_data import audit_pair

COLUMNS = ["stock_id", "signal_month", "asof_date", "price_date", "close_raw", "close_adjusted",
           "market_cap", "cap_type", "eligible", "exclusion_reason", "source", "snapshot_id"]
CALENDAR_NOTICES = [
    "https://www.sse.com.cn/disclosure/announcement/general/c/c_20161222_4218613.shtml",
    "https://www.sse.com.cn/disclosure/announcement/general/c/c_20171222_4438363.shtml",
]


def calendar_period(frame):
    """以独立日历为截点，并用本固定窗口的交易所休市公告核对全部日期。"""
    if "trade_date" not in frame or frame.empty:
        raise ValueError("独立交易日历缺失")
    dates = pd.to_datetime(frame["trade_date"], format="ISO8601", errors="raise")
    if dates.isna().any() or dates.duplicated().any() or not dates.eq(dates.dt.normalize()).all():
        raise ValueError("交易日历含空值、重复或非日频日期")
    selected = pd.DatetimeIndex(dates[(dates >= pd.Timestamp(START)) & (dates <= pd.Timestamp(END))]).sort_values()
    # 2017 全年公告没有十二月节假日；2018 本窗口休市为元旦和春节。
    # 公告用于独立核对，不能在源请求失败时伪装为已取得新浪日历。
    expected = pd.bdate_range(START, END).difference(
        pd.DatetimeIndex([pd.Timestamp("2018-01-01"), *pd.date_range("2018-02-15", "2018-02-21")]))
    if not selected.equals(expected):
        raise ValueError("新浪日历与交易所公告推导的固定窗口日期不一致")
    return selected


def listing_dates(frames):
    """只提取历史上市日期；当前简称和股本均不能填入历史信号。"""
    result = {}
    for endpoint, exchange, code_col, date_col in [
        ("stock_info_sz_name_code", "sz", "A股代码", "A股上市日期"),
        ("stock_info_sh_name_code", "sh", "证券代码", "上市日期"),
    ]:
        frame = frames.get((endpoint, exchange, ""))
        if frame is None:
            continue
        for stock_id, stock_exchange in STOCKS:
            if stock_exchange != exchange:
                continue
            match = frame[frame[code_col].eq(stock_id)]
            if len(match) != 1:
                continue
            date = pd.to_datetime(match.iloc[0][date_col], format="ISO8601", errors="coerce")
            if pd.notna(date):
                result[stock_id] = (date, endpoint)
    return result


def prepare_daily(frame, calendar):
    """拒绝重复、非交易日和范围外价格；不跨月补价格或股本。"""
    if frame is None:
        return pd.DataFrame(columns=["date", "close", "outstanding_share"])
    frame = frame.copy()
    if not {"date", "close", "outstanding_share"}.issubset(frame.columns):
        raise ValueError("日线缺字段")
    frame["date"] = pd.to_datetime(frame["date"], format="ISO8601", errors="raise")
    if frame["date"].isna().any() or frame["date"].duplicated().any():
        raise ValueError("日线日期空缺或重复")
    if not frame["date"].isin(calendar).all():
        raise ValueError("日线出现非交易日或窗口外日期")
    return frame.sort_values("date")


def positive(value):
    try:
        number = float(value)
        return number if np.isfinite(number) and number > 0 else None
    except (ValueError, TypeError):
        return None


def build_monthly(frames, snapshot, status_lookup=None, delist_lookup=None):
    """构造所有预选股票×月份，失败股票仍有不可用记录，不按收益选样。

    status_lookup 可选：键为 (stock_id, asof_date YYYY-MM-DD)，值为
    {st_status, coverage, source, ...}。仅当 coverage=covered 时移除
    historical_st_unknown。
    delist_lookup 可选：同样的键，值为 {coverage, active, source}。
    coverage=covered 且 active 时移除 historical_delisting_status_unknown；
    active 为 false 时记 delisted_at_cutoff。未提供查找表时仍保持 unknown。
    只有确定排除为空且未知原因也为空时，eligible 才是 true。
    """
    calendar = calendar_period(frames.get(("tool_trade_date_hist_sina", "market", ""), pd.DataFrame()))
    cuts = pd.Series(calendar, index=calendar).groupby(calendar.to_period("M")).max()
    listing = listing_dates(frames)
    status_lookup = status_lookup or {}
    delist_lookup = delist_lookup or {}
    rows, evidence, coverage = [], [], {}
    for stock_id, exchange in STOCKS:
        raw = prepare_daily(frames.get(("stock_zh_a_daily", stock_id, "")), calendar)
        adjusted = prepare_daily(frames.get(("stock_zh_a_daily", stock_id, "hfq")), calendar)
        if not raw.empty and not adjusted.empty:
            try:
                pairing = audit_pair(raw, adjusted)
            except ValueError as error:
                pairing = {"status": "pair_audit_failed", "error": str(error)}
        else:
            pairing = {"status": "pair_not_acquired"}
        coverage[stock_id] = {"raw_rows": len(raw), "adjusted_rows": len(adjusted),
                              "missing_raw_trade_dates": [d.strftime("%Y-%m-%d") for d in calendar.difference(raw["date"])],
                              "pair_audit": pairing,
                              "observed_share_changes": int(raw["outstanding_share"].diff().dropna().ne(0).sum())}
        terminal = frames.get(("stock_info_sz_delist", "sz", "")) if exchange == "sz" else None
        # 沪市适配字段叫“暂停上市日期”，含义尚需复核，不作为确定终止日期。
        delist_date = None
        if terminal is not None:
            match = terminal[terminal["证券代码"].eq(stock_id)]
            if len(match) == 1:
                delist_date = pd.to_datetime(match.iloc[0]["终止上市日期"], format="ISO8601", errors="coerce")
        for month, cutoff in cuts.items():
            asof_key = cutoff.strftime("%Y-%m-%d")
            status = status_lookup.get((stock_id, asof_key), {})
            st_covered = status.get("coverage") == "covered" and status.get("st_status") not in (None, "unknown")
            known_bad, unknown = [], []
            if st_covered:
                if status["st_status"] != "normal":
                    known_bad.append(f"historical_st_{status['st_status']}")
            else:
                unknown.append("historical_st_unknown")
            row = {"stock_id": stock_id, "signal_month": str(month), "asof_date": asof_key,
                   "price_date": None, "close_raw": None, "close_adjusted": None, "market_cap": None,
                   "cap_type": "unknown", "eligible": "unknown", "exclusion_reason": "",
                   "source": "AKShare:stock_zh_a_daily:Sina;calendar:tool_trade_date_hist_sina;listing:exchange_current_table_date_only",
                   "snapshot_id": snapshot}
            detail = {"stock_id": stock_id, "signal_month": str(month),
                      "historical_st": status.get("st_status", "unknown"),
                      "historical_st_coverage": status.get("coverage", "uncovered"),
                      "historical_st_source": status.get("source"),
                      "listing_date": None, "listing_source": None, "listing_age_pass": "unknown",
                      "delisting_status": "unknown", "shares_date": None, "outstanding_share": None,
                      "stale_price": None, "snapshot_id": snapshot}
            if st_covered and status.get("source"):
                row["source"] = row["source"] + ";st:" + status["source"]
            if stock_id in listing:
                date, endpoint = listing[stock_id]
                detail.update(listing_date=date.strftime("%Y-%m-%d"), listing_source=endpoint,
                              listing_age_pass=str(cutoff >= date + pd.DateOffset(months=6)).lower())
                row["source"] = row["source"].replace("exchange_current_table_date_only", endpoint + ":listing_date_only")
                if cutoff < date + pd.DateOffset(months=6):
                    known_bad.append("listing_age_under_six_calendar_months")
            else:
                unknown.append("listing_date_unknown")
                row["source"] = row["source"].replace("exchange_current_table_date_only", "unknown")
            delist_info = delist_lookup.get((stock_id, asof_key))
            if delist_info and delist_info.get("coverage") == "covered":
                detail["delisting_source"] = delist_info.get("source")
                if delist_info.get("active") is True:
                    detail["delisting_status"] = "active"
                    row["source"] = row["source"] + ";delist:" + str(delist_info.get("source") or "historical_pool")
                elif delist_info.get("active") is False:
                    known_bad.append("delisted_at_cutoff")
                    detail["delisting_status"] = "known_delisted"
                else:
                    unknown.append("historical_delisting_status_unknown")
            elif delist_date is not None and pd.notna(delist_date) and delist_date <= cutoff:
                known_bad.append("delisted_at_cutoff")
                detail["delisting_status"] = "known_delisted"
            else:
                # 未提供历史池、也未出现在当前终止名单，不等于该月状态已核验。
                unknown.append("historical_delisting_status_unknown")
            candidates = raw[raw["date"].dt.to_period("M").eq(month)] if not raw.empty else raw
            if candidates.empty:
                known_bad.append("raw_price_missing_in_month")
            else:
                current = candidates.iloc[-1]
                price_date = current["date"]
                price, shares = positive(current["close"]), positive(current["outstanding_share"])
                row.update(price_date=price_date.strftime("%Y-%m-%d"), close_raw=price)
                detail.update(shares_date=price_date.strftime("%Y-%m-%d"), outstanding_share=shares,
                              stale_price=str(price_date != cutoff).lower())
                if price_date != cutoff:
                    known_bad.append("stale_price")
                if price is None:
                    known_bad.append("raw_price_invalid")
                if shares is None:
                    known_bad.append("historical_float_shares_invalid")
                if price is not None and shares is not None:
                    cap = positive(price * shares)
                    if cap is not None:
                        row.update(market_cap=cap, cap_type="float")
                    else:
                        known_bad.append("market_cap_invalid")
                paired = adjusted[adjusted["date"].eq(price_date)]
                if paired.empty:
                    known_bad.append("adjusted_price_missing_same_day")
                else:
                    row["close_adjusted"] = positive(paired.iloc[0]["close"])
                    if row["close_adjusted"] is None:
                        known_bad.append("adjusted_price_invalid")
                    adjusted_shares = positive(paired.iloc[0]["outstanding_share"])
                    if shares is None or adjusted_shares is None or not np.isclose(shares, adjusted_shares, rtol=0, atol=1e-6):
                        known_bad.append("raw_adjusted_share_mismatch")
            if known_bad:
                row["eligible"] = "false"
                row["exclusion_reason"] = ";".join(known_bad + unknown)
            elif unknown:
                row["eligible"] = "unknown"
                row["exclusion_reason"] = ";".join(unknown)
            else:
                row["eligible"] = "true"
                row["exclusion_reason"] = ""
            rows.append(row)
            evidence.append(detail)
    panel = pd.DataFrame(rows, columns=COLUMNS)
    if panel.duplicated(["stock_id", "signal_month"]).any():
        raise ValueError("月度主键重复")
    if len(panel) != len(STOCKS) * len(cuts):
        raise ValueError("预选股票或月份被静默丢弃")
    audit = {"snapshot_id": snapshot, "rows": len(panel), "stocks": len(STOCKS),
             "months": len(cuts), "calendar_rows": len(calendar),
             "month_ends": {str(m): d.strftime("%Y-%m-%d") for m, d in cuts.items()},
             "calendar_crosscheck_notices": CALENDAR_NOTICES,
             "listing_dates_obtained": len(listing), "eligible_counts": panel["eligible"].value_counts().to_dict(),
             "reason_counts": panel["exclusion_reason"].replace("", pd.NA).str.split(";").explode().dropna().value_counts().to_dict(),
             "coverage": coverage, "formal_research_ready": False,
             "sample_eligible_true_rows": int((panel["eligible"] == "true").sum()),
             "sample_scope": "rows_in_this_panel_only_not_full_market",
             "historical_st": "lookup_applied" if status_lookup else "not_obtained",
             "historical_delist": "lookup_applied" if delist_lookup else "not_obtained",
             "corporate_action_independent_check": "see_reports/WEEK2-corp-actions",
             "decision": (
                 "全部行 eligible=true。范围只限本面板股票与截点，不是全市场。"
                 if panel["eligible"].eq("true").all()
                 else "仅当 ST 与退市覆盖都已闭合且无确定排除时 eligible=true；"
                 "未知行不能排序。formal_research_ready 仍为 false。"
             )}
    return panel, pd.DataFrame(evidence), pd.DataFrame({"trade_date": calendar.strftime("%Y-%m-%d")}), audit


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True, help="collect_panel_data.py 产生的完整 P05 快照编号")
    args = parser.parse_args(argv)
    try:
        _, report = snapshot_dirs(args.snapshot)
        frames, records = load_verified(args.snapshot)
        panel, evidence, calendar, audit = build_monthly(frames, args.snapshot)
    except (ValueError, KeyError, OSError) as error:
        parser.exit(2, f"面板未生成：{error}\n")
    output = ROOT / "data/processed" / args.snapshot
    # 已存在的快照输出只能重放相同字节，不能静默覆盖被修改的交接文件。
    output.mkdir(parents=True, exist_ok=True)
    prepared = []
    for name, frame in [("monthly_panel.csv", panel), ("panel_evidence.csv", evidence), ("calendar.csv", calendar)]:
        content = frame.to_csv(index=False).encode("utf-8")
        path = output / name
        if path.exists() and path.read_bytes() != content:
            parser.exit(2, f"已有输出与重放不一致：{name}\n")
        prepared.append((path, content))
    for path, content in prepared:
        path.write_bytes(content)
    audit["output_sha256"] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(output.glob("*.csv"))}
    audit["requests"] = len(records)
    audit["passed_requests"] = sum(r["status"] == "passed_checks" for r in records)
    (report / "panel_audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"output": str(output / "monthly_panel.csv"), "rows": len(panel),
                      "eligible_counts": audit["eligible_counts"], "formal_research_ready": False}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
