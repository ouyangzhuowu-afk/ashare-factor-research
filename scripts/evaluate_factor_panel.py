"""把已提交的十股因子面板接到研究评价流水线。只评价 2018–2024。

不读取最终测试期，不改 final_test_released，不扩股票池。
开发期若已选股票缺价格，沿用评价器的规则：整段业绩停止，不删股、不填 0。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from ashare_size.backtest.pipeline import (  # noqa: E402
    ALLOWED_PHASES,
    DAILY_CALENDAR_SHA256,
    FACTORS,
    WINDOW,
    calendar_from_panel,
    diagnose,
    evaluate_window as _evaluate_window,
    load_periods as _load_periods,
    render_report,
    write_window_csv,
)

PANEL = ROOT / "reports" / "W2-factor-panel" / "factor_panel.csv"
PERIODS = ROOT / "configs" / "research_periods.json"
SUMMARY_DIR = ROOT / "reports" / "W2-panel-eval-2018-2024"
DETAIL_DIR = ROOT / "reports" / "local" / "panel_eval_2018_2024"


def load_periods(path: Path = PERIODS) -> dict:
    return _load_periods(path)


def evaluate_window(
    panel_csv: Path,
    config: dict,
    *,
    detail_dir: Path | None = None,
    factors: tuple[str, ...] = FACTORS,
    phases: tuple[str, ...] = ALLOWED_PHASES,
) -> dict:
    return _evaluate_window(
        panel_csv,
        config,
        detail_dir=detail_dir,
        factors=factors,
        phases=phases,
        repo_root=ROOT,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel", type=Path, default=PANEL)
    parser.add_argument("--periods", type=Path, default=PERIODS)
    parser.add_argument("--summary-dir", type=Path, default=SUMMARY_DIR)
    parser.add_argument("--detail-dir", type=Path, default=DETAIL_DIR)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="仅在内存中校验并打印状态，不改写 summary.json 和 REPORT.md",
    )
    args = parser.parse_args(argv)

    config = load_periods(args.periods)
    summary = evaluate_window(
        args.panel,
        config,
        detail_dir=None if args.dry_run else args.detail_dir,
    )
    if "2025-" in json.dumps(summary["phases"]):
        raise PermissionError("摘要的评价结果里出现了 2025 收益月")
    if not args.dry_run:
        args.summary_dir.mkdir(parents=True, exist_ok=True)
        text = json.dumps(summary, ensure_ascii=False, indent=2) + "\n"
        (args.summary_dir / "summary.json").write_text(text, encoding="utf-8")
        (args.summary_dir / "REPORT.md").write_text(render_report(summary), encoding="utf-8")
    brief = {
        phase: {factor: item["status"] for factor, item in factors.items()}
        for phase, factors in summary["phases"].items()
    }
    print(
        json.dumps(
            {
                "dry_run": args.dry_run,
                "summary": (args.summary_dir / "summary.json").as_posix(),
                "detail": args.detail_dir.as_posix(),
                "rows_passed_to_reader": summary["rows_passed_to_reader"],
                "final_test_performance_computed": False,
                "phases": brief,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


__all__ = [
    "ALLOWED_PHASES",
    "DAILY_CALENDAR_SHA256",
    "DETAIL_DIR",
    "FACTORS",
    "PANEL",
    "PERIODS",
    "SUMMARY_DIR",
    "WINDOW",
    "calendar_from_panel",
    "diagnose",
    "evaluate_window",
    "load_periods",
    "main",
    "render_report",
    "write_window_csv",
]

if __name__ == "__main__":
    raise SystemExit(main())
