"""汇总既有研究版月度输出，检查逐季剔除对均值的影响。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from ashare_size.stats.sensitivity import (  # noqa: E402
    DEFAULT_FACTORS as FACTORS,
    DEFAULT_WINDOWS as WINDOWS,
    describe_series as describe,
    monthly_series,
    omit_quarters,
    summarize_sensitivity_dir,
)

INPUT = ROOT / "reports/local/panel_eval_2018_2024"
OUTPUT = ROOT / "reports/local/week3_statistics_B"

__all__ = ["FACTORS", "WINDOWS", "describe", "monthly_series", "omit_quarters", "main"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=INPUT)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args(argv)

    result = summarize_sensitivity_dir(args.input, factors=FACTORS, windows=WINDOWS)
    args.output.mkdir(parents=True, exist_ok=True)
    path = args.output / "summary.json"
    path.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"8 phase-factor results written to {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
