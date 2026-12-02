"""用上市日 + 终止日重建历史股票池，并核对十股在试点截点是否已退市。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from ashare_size.data.coverage_matrix import P05_TEN_STOCKS  # noqa: E402
from ashare_size.data.status_events import uniquify_sh_delist_for_join  # noqa: E402

P05 = ROOT / "data/raw/P05-20261010T015927Z-59788f32"
OUT = ROOT / "reports/WEEK2-historical-pool"
ASOFS = ["2017-12-29", "2018-01-31", "2018-02-28", "2018-03-30", "2021-12-31", "2022-12-30", "2024-12-31", "2025-12-31"]


def _date(value: object) -> pd.Timestamp | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    text = str(value).strip()
    if not text or text.lower() == "nan":
        return None
    ts = pd.to_datetime(text, errors="coerce")
    if pd.isna(ts):
        return None
    return pd.Timestamp(ts).normalize()


def build_pool() -> pd.DataFrame:
    sz = pd.read_csv(P05 / "01_sz_stock_info_sz_name_code.csv", dtype=str)
    sh = pd.read_csv(P05 / "02_sh_stock_info_sh_name_code.csv", dtype=str)
    sz_del = pd.read_csv(P05 / "03_sz_stock_info_sz_delist.csv", dtype=str)
    sh_del = pd.read_csv(P05 / "04_sh_stock_info_sh_delist.csv", dtype=str)
    sh_del_u, _audit = uniquify_sh_delist_for_join(sh_del)

    rows: dict[str, dict] = {}
    for _, row in sz.iterrows():
        code = str(row["A股代码"]).zfill(6)
        rows[code] = {
            "stock_id": code,
            "exchange": "sz",
            "list_date": str(row["A股上市日期"])[:10],
            "delist_date": None,
            "in_current_list": True,
        }
    for _, row in sz_del.iterrows():
        code = str(row["证券代码"]).zfill(6)
        item = rows.get(code, {"stock_id": code, "exchange": "sz", "list_date": None, "in_current_list": False})
        item["delist_date"] = str(row["终止上市日期"])[:10]
        if item.get("list_date") in (None, "nan"):
            item["list_date"] = str(row["上市日期"])[:10]
        item["exchange"] = "sz"
        rows[code] = item
    for _, row in sh.iterrows():
        code = str(row["证券代码"]).zfill(6)
        rows[code] = {
            "stock_id": code,
            "exchange": "sh",
            "list_date": str(row["上市日期"])[:10],
            "delist_date": None,
            "in_current_list": True,
        }
    for _, row in sh_del_u.iterrows():
        code = str(row["公司代码"]).zfill(6)
        item = rows.get(code, {"stock_id": code, "exchange": "sh", "list_date": None, "in_current_list": False})
        item["delist_date"] = None if pd.isna(row["暂停上市日期"]) else str(row["暂停上市日期"])[:10]
        if not item.get("list_date") or str(item.get("list_date")).lower() == "nan":
            item["list_date"] = None if pd.isna(row["上市日期"]) else str(row["上市日期"])[:10]
        item["exchange"] = "sh"
        item["sh_delist_date_semantics"] = "暂停上市日期_used_as_termination_date"
        rows[code] = item
    return pd.DataFrame(rows.values())


def active_mask(pool: pd.DataFrame, asof: str) -> pd.Series:
    day = pd.Timestamp(asof)
    listed = pool["list_date"].map(_date)
    ended = pool["delist_date"].map(_date)
    return listed.notna() & (listed <= day) & (ended.isna() | (ended > day))


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    pool = build_pool()
    pool.to_csv(OUT / "historical_pool.csv", index=False)
    ten = {s for s, _ in P05_TEN_STOCKS}
    checks = []
    counts = []
    for asof in ASOFS:
        mask = active_mask(pool, asof)
        alive = set(pool.loc[mask, "stock_id"])
        counts.append({"asof": asof, "active_count": int(mask.sum())})
        for stock_id, _ex in P05_TEN_STOCKS:
            checks.append({
                "stock_id": stock_id,
                "asof": asof,
                "active": stock_id in alive,
                "in_pool_table": stock_id in set(pool["stock_id"]),
            })
    ten_ok = all(c["active"] for c in checks if c["asof"] <= "2018-03-30")
    summary = {
        "pool_rows": int(len(pool)),
        "sh_date_semantics": "暂停上市日期 treated as termination date after code dedupe",
        "rule": "active if list_date<=asof and (delist_date is null or delist_date>asof)",
        "counts": counts,
        "ten_stock_active_through_pilot_window": ten_ok,
        "ten_stock_ids": sorted(ten),
        "proves_full_market_backtest_has_no_bias": False,
        "data_item_acquired": True,
        "note": "池已重建。十股仍是预选样本；全市场研究必须改用本池，不能把十股当成全市场。",
    }
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (OUT / "ten_stock_membership.json").write_text(
        json.dumps(checks, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({"rows": summary["pool_rows"], "ten_ok": ten_ok, "counts": counts}, ensure_ascii=False))
    return 0 if ten_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
