"""用简称链和历史池生成十股试点面板。证据不足的行保持 unknown。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from scripts.build_panel import build_monthly  # noqa: E402
from scripts.collect_panel_data import STOCKS, load_verified  # noqa: E402
from ashare_size.data.name_chains import coverage_from_name_chain  # noqa: E402

SNAPSHOT = "P05-20261010T015927Z-59788f32"
ASOFS = ("2017-12-29", "2018-01-31", "2018-02-28", "2018-03-30")
OUT = ROOT / "reports/P06-sample-panel"
CHAIN = ROOT / "reports/P06-name-chains/summary.json"
POOL = ROOT / "reports/WEEK2-historical-pool/historical_pool.csv"
RENAMES = ROOT / "data/raw/P06-20261019T061500Z-status/00_sz_stock_info_sz_change_name_short.csv"


def _active(row: pd.Series, asof: str) -> bool:
    day = pd.Timestamp(asof)
    listed = pd.to_datetime(row["list_date"], errors="coerce")
    ended = pd.to_datetime(row["delist_date"], errors="coerce")
    if pd.isna(listed) or listed > day:
        return False
    if pd.notna(ended) and ended <= day:
        return False
    return True


def main() -> int:
    chains = json.loads(CHAIN.read_text(encoding="utf-8"))
    by_id = {row["stock_id"]: row for row in chains["stocks"]}
    renames = pd.read_csv(RENAMES, dtype=str)
    renames["证券代码"] = renames["证券代码"].astype(str).str.zfill(6)
    rename_counts = renames.groupby("证券代码").size().to_dict()
    for row in chains["stocks"]:
        if row["exchange"] == "sz":
            row["sz_rename_rows"] = int(rename_counts.get(row["stock_id"], 0))
        else:
            row["sz_rename_rows"] = None
    chains["sz_000333_rename_rows"] = int(rename_counts.get("000333", 0))
    chains["sz_rename_crosscheck"] = "000333_has_no_sz_rename_row_consistent_with_null_former_name"
    CHAIN.write_text(json.dumps(chains, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    status_lookup = {}
    for stock_id, _exchange in STOCKS:
        chain = by_id[stock_id]
        for asof in ASOFS:
            status_lookup[(stock_id, asof)] = coverage_from_name_chain(
                chain["names"], chain["listing_date"], asof
            )

    pool = pd.read_csv(POOL, dtype=str)
    delist_lookup = {}
    for stock_id, _exchange in STOCKS:
        match = pool[pool["stock_id"].eq(stock_id)]
        for asof in ASOFS:
            if len(match) != 1:
                delist_lookup[(stock_id, asof)] = {"coverage": "uncovered", "active": None, "source": None}
                continue
            delist_lookup[(stock_id, asof)] = {
                "coverage": "covered",
                "active": _active(match.iloc[0], asof),
                "source": "P05_listing_plus_delist_pool",
            }

    frames, _records = load_verified(SNAPSHOT)
    panel, evidence, _calendar, audit = build_monthly(
        frames, SNAPSHOT, status_lookup=status_lookup, delist_lookup=delist_lookup
    )
    OUT.mkdir(parents=True, exist_ok=True)
    panel.to_csv(OUT / "monthly_panel.csv", index=False)
    evidence.to_csv(OUT / "panel_evidence.csv", index=False)
    audit["name_chain_evidence"] = "reports/P06-name-chains/summary.json"
    audit["historical_pool_evidence"] = "reports/WEEK2-historical-pool/summary.json"
    audit["full_market_formal_research_ready"] = False
    audit["ten_stock_pilot_panel_eligible_true"] = bool(panel["eligible"].eq("true").all())
    audit["not_a_five_group_return_study"] = True
    (OUT / "panel_audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "rows": len(panel),
        "eligible_counts": audit["eligible_counts"],
        "all_true": audit["ten_stock_pilot_panel_eligible_true"],
        "000333_sz_rename_rows": chains["sz_000333_rename_rows"],
    }, ensure_ascii=False))
    return 0 if audit["ten_stock_pilot_panel_eligible_true"] and chains["sz_000333_rename_rows"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
