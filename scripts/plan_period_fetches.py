"""按研究时期生成分段小批取数计划（不下载体）。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from ashare_size.data.coverage_matrix import P05_TEN_STOCKS, load_research_periods  # noqa: E402


def build_fetch_plan(phases: list[dict]) -> dict:
    """每时期一批：日历 + 十股原价/后复权；明确不含全市场。"""
    batches = []
    for phase in phases:
        name = phase["name"]
        batches.append({
            "batch_id": f"{name}_calendar",
            "period": name,
            "start": phase["start"],
            "end": phase["end"],
            "endpoints": ["tool_trade_date_hist_sina"],
            "universe": "market_calendar_only",
            "status": "planned_not_fetched",
            "blocks_if_missing": ["trade_calendar"],
        })
        batches.append({
            "batch_id": f"{name}_ten_stock_daily",
            "period": name,
            "start": phase["start"],
            "end": phase["end"],
            "endpoints": ["stock_zh_a_daily"],
            "adjust": ["", "hfq"],
            "universe": [{"stock_id": s, "exchange": e} for s, e in P05_TEN_STOCKS],
            "status": "planned_not_fetched",
            "blocks_if_missing": ["raw_adjusted_prices", "historical_float_shares"],
            "notes": [
                "segmented_small_batch_not_full_market",
                "do_not_release_final_test_until_gates_pass",
                "eastmoney_failures_must_not_silent_merge",
            ],
        })
    return {
        "schema": "period_fetch_plan_v1",
        "formal_research_ready": False,
        "execution_exit_buffer_month": "2026-01",
        "batch_count": len(batches),
        "batches": batches,
        "decision": "计划已生成；未执行取数前覆盖矩阵研究时期保持 missing/blocked。",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--periods-config",
        type=Path,
        default=ROOT / "configs" / "research_periods.json",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=ROOT / "reports" / "WEEK2-coverage-matrix" / "period_fetch_plan.json",
    )
    args = parser.parse_args(argv)
    phases = load_research_periods(args.periods_config)
    plan = build_fetch_plan(phases)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {args.out} batches={plan['batch_count']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
