"""按百度日期对齐最近交易日：收盘价 × 巨潮总股本 / 1e8 是否等于百度总市值。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from ashare_size.data.corp_actions import cninfo_shares_to_shares  # noqa: E402
from ashare_size.data.coverage_matrix import P05_TEN_STOCKS  # noqa: E402

P05 = ROOT / "data/raw/P05-20261010T015927Z-59788f32"
P06 = ROOT / "data/raw/P06-20261019T061500Z-status"
MV = ROOT / "data/raw/W2-20261022T145336Z-total-market-cap"
OUT = ROOT / "reports/WEEK2-total-mv"
MAX_LAG_DAYS = 5


def _passing_daily_dirs() -> list[Path]:
    """只用整批通过的快照，避开中断后留下的半截目录。"""
    found: list[Path] = []
    for summary_path in sorted((ROOT / "reports").glob("W2-*/batch_summary.json")):
        payload = json.loads(summary_path.read_text(encoding="utf-8"))
        batch_id = str(payload.get("batch_id") or "")
        if "daily" not in batch_id:
            continue
        if payload.get("failed") or payload.get("audit_failed"):
            continue
        if payload.get("passed_checks") != payload.get("requests"):
            continue
        raw_dir = ROOT / "data" / "raw" / payload["snapshot_id"]
        if raw_dir.is_dir():
            found.append(raw_dir)
    return found


def _year_raw_files(stock_id: str) -> list[Path]:
    found: list[Path] = []
    for directory in _passing_daily_dirs():
        found.extend(directory.glob(f"*_{stock_id}_stock_zh_a_daily_raw.csv"))
    return found


def load_prices(stock_id: str) -> pd.DataFrame:
    frames = []
    p05 = sorted(P05.glob(f"*_{stock_id}_stock_zh_a_daily.csv"))
    if p05:
        # collect_panel_data 先请求不复权，再请求 hfq，序号更小的是原价。
        frames.append(pd.read_csv(p05[0]))
    for path in _year_raw_files(stock_id):
        frames.append(pd.read_csv(path))
    if not frames:
        return pd.DataFrame(columns=["date", "close"])
    price = pd.concat(frames, ignore_index=True)
    price["date"] = pd.to_datetime(price["date"])
    price = price.dropna(subset=["date", "close"]).drop_duplicates("date").sort_values("date")
    return price[["date", "close"]]


def _share_csv(stock_id: str) -> Path:
    """优先用拉全历史的巨潮股本；P06 文件只覆盖到 2018-06。"""
    summaries = sorted((ROOT / "reports").glob("W2-*-cninfo-shares/batch_summary.json"))
    for summary_path in reversed(summaries):
        payload = json.loads(summary_path.read_text(encoding="utf-8"))
        records = payload.get("records") or []
        if payload.get("passed") != len(records):
            continue
        if any(row.get("status") != "passed_checks" for row in records):
            continue
        path = ROOT / "data" / "raw" / payload["snapshot_id"] / f"share_{stock_id}_stock_share_change_cninfo.csv"
        if path.exists():
            return path
    return P06 / f"share_{stock_id}_stock_share_change_cninfo.csv"


def load_total_shares(stock_id: str) -> pd.DataFrame:
    cn = pd.read_csv(_share_csv(stock_id))
    cn["变动日期"] = pd.to_datetime(cn["变动日期"], errors="coerce")
    cn = cn.dropna(subset=["变动日期"]).sort_values("变动日期")
    cn["total_shares"] = cn["总股本"].map(cninfo_shares_to_shares)
    return cn[["变动日期", "total_shares"]].dropna()


def check(stock_id: str) -> dict:
    price = load_prices(stock_id).rename(columns={"date": "price_date"})
    shares = load_total_shares(stock_id)
    mv = pd.read_csv(MV / f"{stock_id}_stock_zh_valuation_baidu_total_mv.csv")
    mv["date"] = pd.to_datetime(mv["date"])
    mv = mv.dropna(subset=["date", "value"]).sort_values("date")
    aligned = pd.merge_asof(mv, price, left_on="date", right_on="price_date", direction="backward")
    aligned = aligned.dropna(subset=["price_date"])
    aligned = pd.merge_asof(
        aligned.sort_values("price_date"),
        shares,
        left_on="price_date",
        right_on="变动日期",
        direction="backward",
    )
    aligned["lag_days"] = (aligned["date"] - aligned["price_date"]).dt.days
    aligned = aligned[aligned["lag_days"].between(0, MAX_LAG_DAYS) & aligned["total_shares"].notna()]
    aligned["implied_yi"] = aligned["close"] * aligned["total_shares"] / 1e8
    aligned["rel"] = (aligned["value"] - aligned["implied_yi"]).abs() / aligned["implied_yi"]
    rel = aligned["rel"]
    median = None if rel.empty else float(rel.median())
    p95 = None if rel.empty else float(rel.quantile(0.95))
    worst = None
    if not aligned.empty:
        row = aligned.loc[aligned["rel"].idxmax()]
        worst = {
            "baidu_date": str(pd.Timestamp(row["date"]).date()),
            "price_date": str(pd.Timestamp(row["price_date"]).date()),
            "rel_abs_error": float(row["rel"]),
            "baidu_value": float(row["value"]),
            "implied_yi": float(row["implied_yi"]),
        }
    unit_ok = (
        median is not None
        and p95 is not None
        and len(aligned) >= 3
        and median < 0.02
        and p95 < 0.05
    )
    return {
        "stock_id": stock_id,
        "aligned_points": int(len(aligned)),
        "median_rel_abs_error": median,
        "p95_rel_abs_error": p95,
        "worst": worst,
        "unit_ok": unit_ok,
    }


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    rows = [check(stock_id) for stock_id, _exchange in P05_TEN_STOCKS]
    ok = all(row["unit_ok"] for row in rows)
    payload = {
        "unit": "yi_cny",
        "alignment": "last_trade_on_or_before_baidu_date",
        "max_lag_days": MAX_LAG_DAYS,
        "pass_rule": "n>=3 and median_rel<0.02 and p95_rel<0.05",
        "frequency": "approx_monthly",
        "sample_checks_passed": ok,
        "checks": rows,
        "acquired_for_ten_stock_sample": ok,
        "full_market_daily_total_cap": False,
        "share_source": str(_share_csv("000001").relative_to(ROOT).parent),
    }
    (OUT / "unit_crosscheck.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "ok": ok,
        "medians": {r["stock_id"]: r["median_rel_abs_error"] for r in rows},
        "points": {r["stock_id"]: r["aligned_points"] for r in rows},
    }, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
