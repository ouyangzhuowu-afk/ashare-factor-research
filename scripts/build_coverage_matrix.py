"""离线生成 2018–2025 覆盖矩阵（十股种子）；不联网、不宣称 formal_research_ready。"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from ashare_size.data.coverage_matrix import (  # noqa: E402
    build_coverage_matrix,
    load_research_periods,
    write_coverage_matrix,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out",
        type=Path,
        default=ROOT / "reports" / "WEEK2-coverage-matrix" / "coverage_matrix.json",
        help="输出 JSON 路径",
    )
    parser.add_argument(
        "--periods-config",
        type=Path,
        default=ROOT / "configs" / "research_periods.json",
        help="校验 research_periods.json 存在且含 phases",
    )
    args = parser.parse_args(argv)
    phases = load_research_periods(args.periods_config)
    matrix = build_coverage_matrix()
    matrix["research_periods_config"] = str(args.periods_config.relative_to(ROOT))
    matrix["research_phases"] = phases
    path = write_coverage_matrix(args.out, matrix)
    print(f"wrote {path} rows={matrix['row_count']} formal_research_ready={matrix['formal_research_ready']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
