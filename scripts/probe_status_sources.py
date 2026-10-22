"""沪市/ST 候选源探查：可重放写入 reports/P06-source-survey/。

不把空结果写成非 ST；不请求全市场。默认只做离线已落盘摘要的说明性重跑入口。
需要联网时加 --live。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "reports" / "P06-source-survey"


def _write(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def probe_live() -> tuple[list, list]:
    import akshare as ak
    import inspect

    sh_findings: list = []
    cands = sorted(
        n
        for n in dir(ak)
        if "stock" in n.lower()
        and any(k in n.lower() for k in ("change_name", "name_change", "st_em", "sz_change", "sh_"))
    )
    sh_findings.append({"akshare_name_related": cands})

    try:
        df = ak.stock_info_change_name(symbol="600000")
        sh_findings.append({
            "endpoint": "stock_info_change_name",
            "symbol": "600000",
            "rows": int(len(df)),
            "columns": list(df.columns),
            "has_date_col": any("日" in c or "date" in c.lower() for c in df.columns),
            "sample": df.head(5).astype(str).to_dict("records"),
        })
    except Exception as exc:  # noqa: BLE001 — 探查保留异常文本
        sh_findings.append({"endpoint": "stock_info_change_name", "error": str(exc)})

    sh_findings.append({
        "stock_info_sz_change_name": "dated_short_name_for_SZ_only",
        "stock_info_sh_change_name": hasattr(ak, "stock_info_sh_change_name"),
    })
    sh_findings.append({
        "stock_zh_a_st_em_note": "current_day_list_only_forbidden_for_historical_backfill",
    })
    for name in (
        "stock_zh_a_disclosure_report_cninfo",
        "stock_notice_report",
        "stock_gsrl_gsdt_em",
    ):
        fn = getattr(ak, name, None)
        if fn is None:
            sh_findings.append({"endpoint": name, "present": False})
        else:
            sh_findings.append({"endpoint": name, "signature": str(inspect.signature(fn))})

    cninfo: list = []
    for symbol in ("600000", "000001"):
        for keyword in ("风险警示", "ST", "特别处理"):
            try:
                df = ak.stock_zh_a_disclosure_report_cninfo(
                    symbol=symbol,
                    market="沪深京",
                    keyword=keyword,
                    category="",
                    start_date="20170101",
                    end_date="20180630",
                )
                cninfo.append({
                    "symbol": symbol,
                    "keyword": keyword,
                    "status": "returned",
                    "rows": 0 if df is None else int(len(df)),
                    "columns": [] if df is None else list(df.columns),
                    "sample": []
                    if df is None or df.empty
                    else df.head(3).astype(str).to_dict("records"),
                })
            except Exception as exc:  # noqa: BLE001
                cninfo.append({
                    "symbol": symbol,
                    "keyword": keyword,
                    "status": "error",
                    "error": str(exc),
                })
    try:
        notice = ak.stock_notice_report(symbol="全部", date="20180301")
        cninfo.append({
            "endpoint": "stock_notice_report",
            "rows": int(len(notice)),
            "columns": list(notice.columns),
            "note": "day_snapshot_not_dated_st_interval",
        })
    except Exception as exc:  # noqa: BLE001
        cninfo.append({"endpoint": "stock_notice_report", "error": str(exc)})

    cninfo.append({
        "interpretation": "empty_keyword_rows_are_not_proof_of_non_st",
        "reason_code": "cninfo_keyword_empty_not_proof_of_non_st",
    })
    return sh_findings, cninfo


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live",
        action="store_true",
        help="联网重跑探查并覆盖 JSON；默认只检查已有证据文件存在",
    )
    args = parser.parse_args(argv)
    sh_path = OUT_DIR / "sh_st_source_probe.json"
    cn_path = OUT_DIR / "cninfo_st_keyword_probe.json"

    if not args.live:
        missing = [p for p in (sh_path, cn_path) if not p.is_file()]
        if missing:
            print("missing probe evidence; re-run with --live:", *missing, file=sys.stderr)
            return 1
        print(f"ok: existing probes at {OUT_DIR}")
        return 0

    sh_findings, cninfo = probe_live()
    _write(sh_path, sh_findings)
    _write(cn_path, cninfo)
    print(f"wrote {sh_path}")
    print(f"wrote {cn_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
