"""另开有分红窗口做除权日原价/后复权观察（不宣称总回报已验证）。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from ashare_size.data.corp_actions import (  # noqa: E402
    audit_stock_corp_actions,
    dividend_events_in_window,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stock-id", default="000001")
    parser.add_argument("--exchange", default="sz")
    parser.add_argument("--start", default="20160501")
    parser.add_argument("--end", default="20161231")
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=ROOT / "reports" / "P06-dividend-probe",
    )
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=ROOT / "data" / "raw" / "P06-dividend-probe",
        help="原始行情与分红 CSV 本地保存目录（Git 忽略，不写入 reports/）",
    )
    args = parser.parse_args(argv)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    args.raw_dir.mkdir(parents=True, exist_ok=True)

    import akshare as ak

    symbol = f"{args.exchange}{args.stock_id}"
    log: dict = {"stock_id": args.stock_id, "window": {"start": args.start, "end": args.end}}
    try:
        div = ak.stock_history_dividend_detail(symbol=args.stock_id, indicator="分红")
    except Exception as exc:  # noqa: BLE001
        # fallback: some versions use different signature
        try:
            div = ak.stock_history_dividend_detail(symbol=args.stock_id)
        except Exception as exc2:  # noqa: BLE001
            log["dividend_error"] = f"{exc!s} | {exc2!s}"
            (args.out_dir / f"{args.stock_id}_dividend_probe.json").write_text(
                json.dumps(log, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            print(json.dumps(log, ensure_ascii=False))
            return 1

    div_path = args.raw_dir / f"{args.stock_id}_dividends_raw.csv"
    div.to_csv(div_path, index=False, encoding="utf-8")
    in_window = dividend_events_in_window(div, args.start, args.end)
    log["dividend_rows_total"] = int(len(div))
    log["dividends_in_window"] = int(len(in_window))
    log["dividend_sample"] = (
        in_window.head(5).astype(str).to_dict("records") if len(in_window) else []
    )

    if in_window.empty:
        log["status"] = "no_dividends_in_chosen_window"
        log["independent_corp_action_verified"] = False
    else:
        raw = ak.stock_zh_a_daily(symbol=symbol, start_date=args.start, end_date=args.end, adjust="")
        hfq = ak.stock_zh_a_daily(symbol=symbol, start_date=args.start, end_date=args.end, adjust="hfq")
        # cninfo optional
        try:
            cninfo = ak.stock_share_change_cninfo(symbol=args.stock_id)
        except Exception as exc:  # noqa: BLE001
            cninfo = pd.DataFrame()
            log["cninfo_error"] = str(exc)
        result = audit_stock_corp_actions(
            args.stock_id, raw, hfq, cninfo, div, args.start, args.end
        )
        log["status"] = "observed"
        log["ex_date_observations"] = result["ex_date_observations"]
        log["independent_corp_action_verified"] = False
        log["note"] = "observation_only_not_formal_total_return_proof"
        raw.to_csv(args.raw_dir / f"{args.stock_id}_daily_raw.csv", index=False)
        hfq.to_csv(args.raw_dir / f"{args.stock_id}_daily_hfq.csv", index=False)

    out = args.out_dir / f"{args.stock_id}_dividend_probe.json"
    out.write_text(json.dumps(log, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {out} status={log.get('status')} divs={log.get('dividends_in_window')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
