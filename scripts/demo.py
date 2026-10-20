"""从项目根目录运行的完全离线模拟回测，不下载真实数据。"""

import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ashare_size.backtest.demo import read_calendar, read_panel, run_demo


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=ROOT / "tests/fixtures/demo_monthly.csv")
    parser.add_argument("--calendar", type=Path, default=ROOT / "tests/fixtures/demo_calendar.csv")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "reports/local/demo")
    args = parser.parse_args()
    result = run_demo(read_panel(args.input), read_calendar(args.calendar))
    # 在所有数据校验通过后才生成本次输出，避免留下半套业绩。
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name, frame in [("holdings", result.holdings), ("group_returns", result.returns),
                        ("nav", result.nav), ("coverage", result.coverage)]:
        frame.to_csv(args.output_dir / f"{name}.csv", index=False, encoding="utf-8-sig", float_format="%.12g")
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import font_manager
    import matplotlib.pyplot as plt
    import pandas as pd
    available = {font.name for font in font_manager.fontManager.ttflist}
    chinese = next((x for x in ["Microsoft YaHei", "SimHei", "Noto Sans CJK SC", "PingFang SC"]
                    if x in available), None)
    if chinese:
        plt.rcParams["font.sans-serif"] = [chinese]
    plt.rcParams["axes.unicode_minus"] = False
    fig, ax = plt.subplots(figsize=(9, 5), layout="constrained")
    for group, rows in result.nav.groupby("group", sort=True):
        ax.plot(pd.to_datetime(rows.date), rows.nav, marker="o", label=group)
    ax.set_title("模拟数据 | 市值五分组教学回测" if chinese else "SIMULATED DATA | Size quintile teaching demo")
    ax.set_ylabel("净值 初始值为1" if chinese else "NAV (initial = 1)")
    ax.set_xlabel("月末日期" if chinese else "Month end")
    ax.set_xticks(pd.to_datetime(sorted(result.nav.date.unique())))
    from matplotlib.dates import DateFormatter
    ax.xaxis.set_major_formatter(DateFormatter("%Y-%m-%d"))
    ax.legend(title="Q1 smallest | Q5 largest")
    ax.grid(alpha=0.2)
    fig.savefig(args.output_dir / "nav.png", dpi=160)
    plt.close(fig)
    summary = {
        "source": "SIMULATED", "mode": "research_month_end_to_month_end",
        "sort_field": "market_cap", "direction": "ascending", "q1": "smallest_cap",
        "q5": "largest_cap", "python": platform.python_version(),
        "input_sha256": hashlib.sha256(args.input.read_bytes()).hexdigest(),
        "calendar_sha256": hashlib.sha256(args.calendar.read_bytes()).hexdigest(),
        "final_nav": result.nav.groupby("group").nav.last().to_dict(),
        "periods": int(result.returns.signal_month.nunique()), "holdings_rows": len(result.holdings),
        "limitations": ["模拟数据，无真实市场结论", "不含成本、成交或现金引擎", "日历仅为固定教学夹具"],
    }
    (args.output_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("SIMULATED DATA - completed offline teaching demo")
    print(json.dumps(summary["final_nav"], indent=2))
    print(f"Output: {args.output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
