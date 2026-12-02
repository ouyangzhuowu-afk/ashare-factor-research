"""采集十股东财简称链，并与交易所上市日连接。"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from ashare_size.data.coverage_matrix import P05_TEN_STOCKS  # noqa: E402
from ashare_size.data.name_chains import (  # noqa: E402
    coverage_from_name_chain,
    parse_name_chain,
)

P05 = ROOT / "data/raw/P05-20261010T015927Z-59788f32"
OUT = ROOT / "reports/P06-name-chains"


def listing_dates() -> dict[str, str]:
    sz = pd.read_csv(P05 / "01_sz_stock_info_sz_name_code.csv", dtype=str)
    sh = pd.read_csv(P05 / "02_sh_stock_info_sh_name_code.csv", dtype=str)
    out = {}
    for _, row in sz.iterrows():
        out[str(row["A股代码"]).zfill(6)] = str(row["A股上市日期"])[:10]
    for _, row in sh.iterrows():
        out[str(row["证券代码"]).zfill(6)] = str(row["上市日期"])[:10]
    return out


def fetch_f10(stock_id: str, exchange: str) -> dict:
    code = ("SH" if exchange == "sh" else "SZ") + stock_id
    url = "https://emweb.securities.eastmoney.com/PC_HSF10/CompanySurvey/PageAjax"
    response = requests.get(
        url,
        params={"code": code},
        timeout=20,
        headers={"User-Agent": "Mozilla/5.0"},
    )
    response.raise_for_status()
    row = (response.json().get("jbzl") or [{}])[0]
    return {
        "current_name": row.get("SECURITY_NAME_ABBR"),
        "former_names": row.get("FORMERNAME"),
    }


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    listed = listing_dates()
    rows = []
    for stock_id, exchange in P05_TEN_STOCKS:
        info = fetch_f10(stock_id, exchange)
        names = parse_name_chain(info["current_name"], info["former_names"])
        listing = listed.get(stock_id)
        cov = coverage_from_name_chain(names, listing, asof="2018-03-30")
        rows.append({
            "stock_id": stock_id,
            "exchange": exchange,
            "current_name": info["current_name"],
            "former_names": info["former_names"],
            **cov,
        })
        print(stock_id, cov["coverage"], cov["st_status"], cov["reason"])
    passed = all(r["coverage"] == "covered" and r["st_status"] == "normal" for r in rows)
    payload = {
        "collected_at": datetime.now(timezone.utc).isoformat(),
        "method": "eastmoney_f10_formername_chain_plus_exchange_listing_date",
        "not_current_st_list_backfill": True,
        "ten_stock_all_covered_normal": passed,
        "blocks_real_quintile": not passed,
        "stocks": rows,
    }
    path = OUT / "summary.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {path} all_covered={passed}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
