"""离线生成未匹配股本跳变差异报告（默认 000002、000333）。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from scripts.audit_status_events import load_p05_daily  # noqa: E402
from ashare_size.data.share_jump_diffs import build_share_jump_diff_report  # noqa: E402


DEFAULT_STOCKS = ("000002", "000333")
WINDOW = ("20171201", "20180331")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--status-snapshot", default="P06-20261019T061500Z-status")
    parser.add_argument("--p05-snapshot", default="P05-20261010T015927Z-59788f32")
    parser.add_argument("--stocks", nargs="+", default=list(DEFAULT_STOCKS))
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=ROOT / "reports" / "P06-share-jump-diffs",
    )
    args = parser.parse_args(argv)
    args.out_dir.mkdir(parents=True, exist_ok=True)

    summary = {
        "status_snapshot": args.status_snapshot,
        "p05_snapshot": args.p05_snapshot,
        "window": {"start": WINDOW[0], "end": WINDOW[1]},
        "stocks": [],
        "independent_corp_action_verified": False,
        "decision": "差异诊断不等于公司行动已验证；不静默改写匹配规则。",
    }
    for stock_id in args.stocks:
        daily = load_p05_daily(args.p05_snapshot, stock_id, "")
        cninfo_path = (
            ROOT / "data" / "raw" / args.status_snapshot
            / f"share_{stock_id}_stock_share_change_cninfo.csv"
        )
        cninfo = __import__("pandas").read_csv(cninfo_path)
        report = build_share_jump_diff_report(stock_id, daily, cninfo, WINDOW[0], WINDOW[1])
        out = args.out_dir / f"{stock_id}_share_jump_diff.json"
        out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        summary["stocks"].append({
            "stock_id": stock_id,
            "unmatched_count": len(report["unmatched_diagnostics"]),
            "path": str(out.relative_to(ROOT)),
            "field_semantics_note": report["field_semantics_note"],
        })
        print(f"wrote {out}")

    summary_path = args.out_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {summary_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
