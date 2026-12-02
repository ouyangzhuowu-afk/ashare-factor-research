"""对已取得日线覆盖到的实施分红，核对除权残差是否贴近后复权收益。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from ashare_size.data.corp_actions import EX_DATE_GAP_LIMIT, ex_date_residual, ex_date_set_verified  # noqa: E402
from ashare_size.data.coverage_matrix import P05_TEN_STOCKS  # noqa: E402

P06 = ROOT / "data/raw/P06-20261019T061500Z-status"
OUT = ROOT / "reports/WEEK2-corp-actions"
PROBE = ROOT / "data/raw/P06-dividend-probe"


def _price_dirs() -> list[Path]:
    dirs: list[Path] = []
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
            dirs.append(raw_dir)
    return dirs


def load_pair(stock_id: str) -> pd.DataFrame:
    raws, hfqs = [], []
    for directory in _price_dirs():
        raw_hits = list(directory.glob(f"*_{stock_id}_stock_zh_a_daily_raw.csv"))
        hfq_hits = list(directory.glob(f"*_{stock_id}_stock_zh_a_daily_hfq.csv"))
        if raw_hits:
            raws.append(pd.read_csv(raw_hits[0]))
        if hfq_hits:
            hfqs.append(pd.read_csv(hfq_hits[0]))
    probe_raw = PROBE / f"{stock_id}_daily_raw.csv"
    probe_hfq = PROBE / f"{stock_id}_daily_hfq.csv"
    if probe_raw.exists() and probe_hfq.exists():
        raws.append(pd.read_csv(probe_raw))
        hfqs.append(pd.read_csv(probe_hfq))
    if not raws or not hfqs:
        return pd.DataFrame(columns=["date", "close", "hfq"])
    raw = pd.concat(raws, ignore_index=True)
    hfq = pd.concat(hfqs, ignore_index=True)
    raw["date"] = pd.to_datetime(raw["date"])
    hfq["date"] = pd.to_datetime(hfq["date"])
    raw = raw.drop_duplicates("date").sort_values("date")
    hfq = hfq.drop_duplicates("date").sort_values("date")
    merged = raw.merge(hfq[["date", "close"]].rename(columns={"close": "hfq"}), on="date", how="inner")
    return merged.sort_values("date").reset_index(drop=True)


def audit_stock(stock_id: str) -> dict:
    dividends = pd.read_csv(P06 / f"div_{stock_id}_stock_history_dividend_detail.csv")
    dividends = dividends[dividends["进度"].astype(str).str.contains("实施", na=False)].copy()
    dividends["除权除息日"] = pd.to_datetime(dividends["除权除息日"], errors="coerce")
    prices = load_pair(stock_id)
    events = []
    if prices.empty:
        return {"stock_id": stock_id, "events": [], "verified": False, "reason": "no_prices"}
    for _, event in dividends.iterrows():
        ex = event["除权除息日"]
        if pd.isna(ex):
            continue
        cash = float(event["派息"] or 0)
        bonus = float(event["送股"] or 0)
        cap = float(event["转增"] or 0)
        if cash == 0 and bonus == 0 and cap == 0:
            continue
        later = prices.index[prices["date"] >= ex]
        if len(later) == 0:
            continue
        pos = int(later[0])
        if pos == 0:
            continue
        current = prices.iloc[pos]
        if (current["date"] - ex).days > 5:
            continue
        prev = prices.iloc[pos - 1]
        residual = ex_date_residual(
            float(prev["close"]),
            float(current["close"]),
            float(prev["hfq"]),
            float(current["hfq"]),
            cash,
            bonus,
            cap,
        )
        events.append({
            "ex_date": str(pd.Timestamp(ex).date()),
            "trade_date": str(pd.Timestamp(current["date"]).date()),
            "cash_per_10": cash,
            "bonus_per_10": bonus,
            "cap_per_10": cap,
            "abs_gap_vs_hfq": residual["abs_gap_vs_hfq"],
            "passed": residual["abs_gap_vs_hfq"] <= EX_DATE_GAP_LIMIT,
        })
    gaps = [row["abs_gap_vs_hfq"] for row in events]
    return {
        "stock_id": stock_id,
        "audited_events": len(events),
        "max_abs_gap": None if not gaps else max(gaps),
        "verified": ex_date_set_verified(gaps),
        "events": events,
    }


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    stocks = [audit_stock(stock_id) for stock_id, _exchange in P05_TEN_STOCKS]
    gaps = [event["abs_gap_vs_hfq"] for stock in stocks for event in stock["events"]]
    verified = ex_date_set_verified(gaps, minimum_events=10) and all(
        stock["verified"] or stock["audited_events"] == 0 for stock in stocks
    )
    # 有价格覆盖却零事件，不算该股已验证。
    priced = [s for s in stocks if s.get("reason") != "no_prices"]
    missing = [s["stock_id"] for s in priced if s["audited_events"] == 0]
    verified = verified and not missing
    payload = {
        "gap_limit": EX_DATE_GAP_LIMIT,
        "cash_unit": "yuan_per_10_shares",
        "audited_events": len(gaps),
        "max_abs_gap": None if not gaps else max(gaps),
        "independent_corp_action_verified": verified,
        "scope": "implemented_dividends_whose_ex_date_falls_in_acquired_daily_prices",
        "stocks_without_audited_event": missing,
        "not_a_claim_outside_acquired_prices": True,
        "stocks": [{k: v for k, v in stock.items() if k != "events"} | {"events": stock["events"]} for stock in stocks],
    }
    # 事件明细保留，摘要去掉超长重复时仍完整写入。
    (OUT / "ex_date_residuals.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "verified": verified,
        "events": len(gaps),
        "max_abs_gap": payload["max_abs_gap"],
        "missing": missing,
    }, ensure_ascii=False))
    return 0 if verified else 1


if __name__ == "__main__":
    raise SystemExit(main())
