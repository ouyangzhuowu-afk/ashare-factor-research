"""十股月末因子面板：只写 score 和资格，不汇总任何收益。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from scripts.build_historical_pool import active_mask  # noqa: E402
from ashare_size.data.coverage_matrix import P05_TEN_STOCKS  # noqa: E402
from ashare_size.data.name_chains import coverage_from_name_chain  # noqa: E402
from ashare_size.factors.panel import factor_values, screen_asof  # noqa: E402
from ashare_size.factors.scores import positive_float  # noqa: E402

CALENDAR = ROOT / "data/raw/W2-20261022T034746Z-development_calendar/00_market_tool_trade_date_hist_sina.csv"
P05 = ROOT / "data/raw/P05-20261010T015927Z-59788f32"
CHAINS = ROOT / "reports/P06-name-chains/summary.json"
POOL = ROOT / "reports/WEEK2-historical-pool/historical_pool.csv"
MV = ROOT / "data/raw/W2-20261022T145336Z-total-market-cap"
OUT = ROOT / "reports/W2-factor-panel"
SIGNAL_START = "2017-12-01"
SIGNAL_END = "2025-12-31"
PRICE_END = "2026-01-31"


def phase_of(month: str) -> str:
    """研究收益所在月份的协议阶段。2026-01 只是退出缓冲。"""
    if month < "2018-01":
        return "before_development"
    if month <= "2021-12":
        return "development"
    if month <= "2022-12":
        return "validation"
    if month <= "2024-12":
        return "stability"
    if month <= "2025-12":
        return "final_test"
    if month == "2026-01":
        return "exit_buffer"
    return "outside_protocol"


def _passing_daily_dirs() -> list[Path]:
    found = []
    for summary_path in sorted((ROOT / "reports").glob("W2-*/batch_summary.json")):
        payload = json.loads(summary_path.read_text(encoding="utf-8"))
        if "daily" not in str(payload.get("batch_id") or ""):
            continue
        if payload.get("failed") or payload.get("audit_failed"):
            continue
        if payload.get("passed_checks") != payload.get("requests"):
            continue
        raw_dir = ROOT / "data" / "raw" / payload["snapshot_id"]
        if raw_dir.is_dir():
            found.append(raw_dir)
    return found


def _series(frame: pd.DataFrame, column: str) -> pd.Series:
    out = frame[["date", column]].dropna()
    out["date"] = pd.to_datetime(out["date"]).dt.normalize()
    if out["date"].duplicated().any():
        clash = out[out.duplicated("date", keep=False)]
        # 同一天数值一致则保留一行；不一致就停。
        for _, group in clash.groupby("date"):
            values = pd.to_numeric(group[column], errors="coerce")
            if values.max() - values.min() > 1e-6:
                raise ValueError(f"同一交易日 {column} 冲突: {group['date'].iloc[0].date()}")
        out = out.drop_duplicates("date", keep="last")
    return out.set_index("date")[column].astype(float).sort_index()


def load_pair(stock_id: str, p05_dir: Path = P05) -> tuple[pd.Series, pd.Series, pd.Series, pd.Series]:
    raw_frames, hfq_frames = [], []
    p05 = sorted(p05_dir.glob(f"*_{stock_id}_stock_zh_a_daily.csv"))
    if len(p05) >= 2:
        raw_frames.append(pd.read_csv(p05[0]))
        hfq_frames.append(pd.read_csv(p05[1]))
    for directory in _passing_daily_dirs():
        raw_hits = list(directory.glob(f"*_{stock_id}_stock_zh_a_daily_raw.csv"))
        hfq_hits = list(directory.glob(f"*_{stock_id}_stock_zh_a_daily_hfq.csv"))
        if raw_hits:
            raw_frames.append(pd.read_csv(raw_hits[0]))
        if hfq_hits:
            hfq_frames.append(pd.read_csv(hfq_hits[0]))
    if not raw_frames or not hfq_frames:
        raise ValueError(f"{stock_id} 缺少原价或后复权")
    raw = pd.concat(raw_frames, ignore_index=True)
    hfq = pd.concat(hfq_frames, ignore_index=True)
    return _series(raw, "close"), _series(hfq, "close"), _series(raw, "outstanding_share"), _series(hfq, "outstanding_share")


def load_total_mv(stock_id: str, mv_dir: Path = MV) -> pd.DataFrame:
    path = mv_dir / f"{stock_id}_stock_zh_valuation_baidu_total_mv.csv"
    if not path.exists():
        return pd.DataFrame(columns=["date", "value"])
    frame = pd.read_csv(path)
    frame["date"] = pd.to_datetime(frame["date"]).dt.normalize()
    return frame.dropna(subset=["date", "value"]).sort_values("date")


def month_ends(calendar: pd.DatetimeIndex, start: str, end: str) -> pd.Series:
    selected = calendar[(calendar >= pd.Timestamp(start)) & (calendar <= pd.Timestamp(end))]
    return pd.Series(selected, index=selected).groupby(selected.to_period("M")).max()


def nearest_total_mv(table: pd.DataFrame, asof: pd.Timestamp) -> tuple[float | None, str | None]:
    if table.empty:
        return None, None
    lag = (asof - table["date"]).dt.days
    ok = table[(lag >= 0) & (lag <= 5)]
    if ok.empty:
        return None, None
    row = ok.iloc[(asof - ok["date"]).dt.days.argmin()]
    return float(row["value"]), str(pd.Timestamp(row["date"]).date())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--calendar", type=Path, default=CALENDAR)
    parser.add_argument("--p05-dir", type=Path, default=P05)
    parser.add_argument("--chains", type=Path, default=CHAINS)
    parser.add_argument("--pool", type=Path, default=POOL)
    parser.add_argument("--mv-dir", type=Path, default=MV)
    parser.add_argument("--out-dir", type=Path, default=OUT)
    args = parser.parse_args(argv)

    calendar_frame = pd.read_csv(args.calendar)
    calendar = pd.DatetimeIndex(pd.to_datetime(calendar_frame["trade_date"])).normalize().unique().sort_values()
    signal_ends = month_ends(calendar, SIGNAL_START, SIGNAL_END)
    exit_ends = month_ends(calendar, SIGNAL_START, PRICE_END)
    chains = {row["stock_id"]: row for row in json.loads(args.chains.read_text(encoding="utf-8"))["stocks"]}
    pool = pd.read_csv(args.pool, dtype=str)
    pool_ids = set(pool["stock_id"])
    active_by_asof = {
        asof.strftime("%Y-%m-%d"): set(pool.loc[active_mask(pool, asof.strftime("%Y-%m-%d")), "stock_id"])
        for asof in signal_ends
    }
    rows = []
    for stock_id, _exchange in P05_TEN_STOCKS:
        raw_close, hfq_close, raw_shares, hfq_shares = load_pair(stock_id, p05_dir=args.p05_dir)
        total_mv = load_total_mv(stock_id, mv_dir=args.mv_dir)
        chain = chains[stock_id]
        in_pool = stock_id in pool_ids
        for period, asof in signal_ends.items():
            asof_text = asof.strftime("%Y-%m-%d")
            coverage = coverage_from_name_chain(chain["names"], chain["listing_date"], asof_text)
            active = stock_id in active_by_asof[asof_text]
            raw_px = positive_float(raw_close[asof]) if asof in raw_close.index else None
            hfq_px = positive_float(hfq_close[asof]) if asof in hfq_close.index else None
            shares = positive_float(raw_shares[asof]) if asof in raw_shares.index else None
            shares_hfq = positive_float(hfq_shares[asof]) if asof in hfq_shares.index else None
            cap = None if raw_px is None or shares is None else raw_px * shares
            eligible, exclusion = screen_asof(
                st_coverage=coverage["coverage"],
                st_status=coverage["st_status"],
                delist_covered=in_pool,
                delist_active=active if in_pool else None,
                listing_date=chain["listing_date"],
                asof=asof_text,
                raw_close=raw_px,
                hfq_close=hfq_px,
                shares=shares,
                hfq_shares=shares_hfq,
            )
            factors = factor_values(calendar, asof_text, hfq_close, cap)
            nxt = exit_ends.get(period + 1)
            next_px = None
            if nxt is not None and nxt in hfq_close.index and np.isfinite(hfq_close[nxt]) and hfq_close[nxt] > 0:
                next_px = float(hfq_close[nxt])
            return_month = str(period + 1)
            total_value, total_date = nearest_total_mv(total_mv, asof)
            rows.append({
                "stock_id": stock_id,
                "signal_month": str(period),
                "asof_date": asof_text,
                "close_raw": raw_px,
                "close_adjusted": hfq_px,
                "outstanding_share": shares,
                "float_market_cap_yuan": cap,
                "cap_type": "float",
                "total_mv_yi": total_value,
                "total_mv_date": total_date,
                "reversal_20": factors["reversal_20"],
                "momentum_120_20": factors["momentum_120_20"],
                "low_vol_20": factors["low_vol_20"],
                "size_score_float": factors["size_score_float"],
                "score_notes": factors["score_notes"],
                "eligible": eligible,
                "exclusion_reason": exclusion,
                "research_return_month": return_month,
                "research_return_phase": phase_of(return_month),
                "next_asof_date": None if nxt is None else nxt.strftime("%Y-%m-%d"),
                "next_close_adjusted": next_px,
                "next_label_status": "acquired" if next_px is not None else "missing",
                "price_convention": "scores_use_hfq;size_uses_raw_times_outstanding_share",
            })
    panel = pd.DataFrame(rows)
    if panel.duplicated(["stock_id", "signal_month"]).any():
        raise ValueError("因子面板主键重复")
    args.out_dir.mkdir(parents=True, exist_ok=True)
    panel.to_csv(args.out_dir / "factor_panel.csv", index=False)
    by_phase = {}
    for phase, part in panel.groupby("research_return_phase"):
        by_phase[str(phase)] = {
            "rows": int(len(part)),
            "eligible_true": int(part["eligible"].eq("true").sum()),
            "eligible_false": int(part["eligible"].eq("false").sum()),
            "eligible_unknown": int(part["eligible"].eq("unknown").sum()),
            "reversal_present": int(part["reversal_20"].notna().sum()),
            "momentum_present": int(part["momentum_120_20"].notna().sum()),
            "low_vol_present": int(part["low_vol_20"].notna().sum()),
            "size_present": int(part["size_score_float"].notna().sum()),
            "next_label_missing": int(part["next_label_status"].eq("missing").sum()),
        }
    summary = {
        "universe": "p05_ten_stocks",
        "rows": int(len(panel)),
        "eligible_counts": panel["eligible"].value_counts().to_dict(),
        "by_research_return_phase": by_phase,
        "formulas": {
            "reversal_20": "-(hfq_t / hfq_t_minus_20 - 1)",
            "momentum_120_20": "hfq_t_minus_20 / hfq_t_minus_120 - 1",
            "low_vol_20": "-std(20 complete hfq daily returns, ddof=1)",
            "size_score_float": "-ln(raw_close * outstanding_share)",
        },
        "cap_type_for_size_score": "float",
        "size_cap_pending_b_confirm": False,
        "size_basis_confirmed": "float",
        "size_basis_confirmed_on": "2026-11-03",
        "size_basis_confirmed_by": "A_and_B",
        "total_mv_column": "informational_yi_cny_not_used_in_size_score",
        "returns_not_summarized": True,
        "final_test_performance_not_read": True,
        "a_2025_exposure_recorded_elsewhere": "exposed",
        "a_2025_exposure_date": "2026-11-03",
        "formal_research_ready": False,
        "full_market": False,
        "momentum_history": "窗口仍是120个交易日。t-120早于本地后复权起点，或某个滞后交易日没有价格，则动量记缺失，不填0，也不改用相邻有价日",
        "ineligible_month_ends": "月末交易日停牌则eligible=false，不是下载失败",
        "note": "下月后复权价只作为 B 的标签输入。本摘要没有分组收益、IC 或 2025 业绩。A 已于 2026-11-03 把接触记为看过，记录在协作板和 configs，不把业绩数字写进本摘要。",
    }
    forbidden = ("mean_return", "quintile", "sharpe", "rank_ic")
    blob = json.dumps(summary)
    if any(word in blob for word in forbidden):
        raise ValueError("摘要里出现了收益汇总字段")
    (args.out_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "rows": summary["rows"],
        "eligible_counts": summary["eligible_counts"],
        "phases": list(by_phase),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
