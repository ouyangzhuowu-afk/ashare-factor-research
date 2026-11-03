"""把已提交的十股因子面板接到 B 的研究评价。只评价 2018–2024。

不读取最终测试期，不改 final_test_released，不扩股票池。
开发期若已选股票缺价格，沿用评价器的规则：整段业绩停止，不删股、不填 0。
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ashare_size.backtest.period_reader import read_phase_csv  # noqa: E402
from ashare_size.backtest.research import evaluate_research  # noqa: E402

PANEL = ROOT / "reports" / "W2-factor-panel" / "factor_panel.csv"
PERIODS = ROOT / "configs" / "research_periods.json"
SUMMARY_DIR = ROOT / "reports" / "W2-panel-eval-2018-2024"
DETAIL_DIR = ROOT / "reports" / "local" / "panel_eval_2018_2024"
WINDOW = ("2018-01", "2024-12")
ALLOWED_PHASES = ("development", "validation", "stability")
FACTORS = ("reversal_20", "momentum_120_20", "low_vol_20", "size_score_float")
DAILY_CALENDAR_SHA256 = "1d5ff82a6718fc4e19b95c98456813043b30aeaa1b452d591376b1d427c2b60d"


def load_periods(path: Path = PERIODS) -> dict:
    config = json.loads(Path(path).read_text(encoding="utf-8"))
    if config.get("final_test_released") is not False:
        raise PermissionError("final_test_released 必须保持 false；本命令不评价 2025")
    return config


def write_window_csv(source: Path, dest: Path, start: str = WINDOW[0], end: str = WINDOW[1]) -> dict:
    """按收益月份复制 2018-01 至 2024-12 的行。不计算收益，不保留 2025 行。"""
    dest.parent.mkdir(parents=True, exist_ok=True)
    kept = 0
    dropped = {}
    with source.open(encoding="utf-8", newline="") as incoming, dest.open("w", encoding="utf-8", newline="") as outgoing:
        reader = csv.DictReader(incoming)
        if reader.fieldnames is None or "research_return_month" not in reader.fieldnames:
            raise ValueError("因子面板缺少 research_return_month")
        writer = csv.DictWriter(outgoing, fieldnames=reader.fieldnames)
        writer.writeheader()
        for row in reader:
            month = row["research_return_month"]
            phase = row.get("research_return_phase", "")
            if start <= month <= end and phase in ALLOWED_PHASES:
                writer.writerow(row)
                kept += 1
            else:
                dropped[phase or "unlabeled"] = dropped.get(phase or "unlabeled", 0) + 1
    if kept == 0:
        raise ValueError("2018–2024 窗口内没有可评价的行")
    return {"kept_rows": kept, "dropped_rows_by_phase": dropped}


def calendar_from_panel(frame: pd.DataFrame) -> pd.DatetimeIndex:
    """评价器只核对月末。用面板里已写下的月末，不另造交易日。"""
    raw = pd.concat([frame["asof_date"], frame["next_asof_date"]], ignore_index=True)
    parsed = pd.to_datetime(raw, format="%Y-%m-%d", errors="coerce")
    if parsed.isna().any() or parsed.empty:
        raise ValueError("面板月末日期无效，不能当作独立日历")
    dates = pd.DatetimeIndex(parsed.drop_duplicates().sort_values())
    if dates.has_duplicates:
        raise ValueError("日历月末重复")
    return dates


def _selected_mask(frame: pd.DataFrame, score_column: str) -> pd.Series:
    score = frame[score_column].astype("string").fillna("").str.strip()
    return frame["eligible"].eq("true") & score.ne("")


def diagnose(frame: pd.DataFrame, score_column: str) -> dict:
    """只数资格、缺分和缺价，不计算收益。"""
    selected = _selected_mask(frame, score_column)
    score = frame[score_column].astype("string").fillna("").str.strip()
    blocking = []
    for column in ("close_adjusted", "next_close_adjusted"):
        numeric = pd.to_numeric(frame[column], errors="coerce").to_numpy(dtype="float64")
        bad = selected.to_numpy() & ~(np.isfinite(numeric) & (numeric > 0))
        for row in frame.loc[bad, ["stock_id", "signal_month", "return_month"]].itertuples(index=False):
            blocking.append({
                "stock_id": row.stock_id,
                "signal_month": row.signal_month,
                "return_month": row.return_month,
                "field": column,
                "reason": "selected_price_missing_or_nonpositive",
            })
    counts = selected.groupby(frame["return_month"]).sum()
    return {
        "input_rows": int(len(frame)),
        "months": int(frame["return_month"].nunique()),
        "ineligible_rows": int(frame["eligible"].ne("true").sum()),
        "missing_score_rows": int((frame["eligible"].eq("true") & score.eq("")).sum()),
        "selected_rows": int(selected.sum()),
        "selected_count_min": int(counts.min()) if not counts.empty else 0,
        "selected_count_max": int(counts.max()) if not counts.empty else 0,
        "blocking_rows": blocking,
    }


def _finite(value):
    if value is None:
        return None
    number = float(value)
    if math.isnan(number) or math.isinf(number):
        return None
    return number


def _completed_summary(result: dict) -> dict:
    last = result["nav"].groupby("series").tail(1).set_index("series")["nav"]
    drawdown = result["metrics"].set_index("series")["max_drawdown"]
    ic = pd.to_numeric(result["rank_ic"]["rank_ic"], errors="coerce")
    spread = result["returns"].loc[result["returns"]["series"].eq("Q5_MINUS_Q1"), "return"]
    reasons = result["exclusions"]["reason"].value_counts().to_dict() if not result["exclusions"].empty else {}
    return {
        "status": "completed",
        "months": int(result["coverage"]["return_month"].nunique()),
        "holdings": int(len(result["holdings"])),
        "terminal_nav": {series: _finite(last[series]) for series in last.index},
        "max_drawdown": {series: _finite(drawdown[series]) for series in drawdown.index},
        "mean_monthly_q5_minus_q1": _finite(spread.mean()) if len(spread) else None,
        "mean_rank_ic": _finite(ic.mean()) if ic.notna().any() else None,
        "rank_ic_missing_months": int(ic.isna().sum()),
        "exclusion_reasons": {str(key): int(value) for key, value in reasons.items()},
    }


def _write_details(result: dict, directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for name in ("holdings", "coverage", "exclusions", "returns", "nav", "rank_ic", "metrics"):
        result[name].to_csv(directory / f"{name}.csv", index=False)


def evaluate_window(panel_csv: Path, config: dict, *, detail_dir: Path | None = None,
                    factors: tuple[str, ...] = FACTORS, phases: tuple[str, ...] = ALLOWED_PHASES) -> dict:
    """对真实面板做研究版评价。phases 不能包含 final_test。"""
    if config.get("final_test_released") is not False:
        raise PermissionError("final_test_released 必须保持 false；本命令不评价 2025")
    if not phases or any(phase not in ALLOWED_PHASES for phase in phases):
        raise PermissionError("只允许 development、validation、stability；不读取 final_test")
    panel_csv = Path(panel_csv)
    window_path = (Path(detail_dir) / "input_window.csv") if detail_dir else panel_csv.with_name(".window_2018_2024.csv")
    if detail_dir:
        Path(detail_dir).mkdir(parents=True, exist_ok=True)
    window_meta = write_window_csv(panel_csv, window_path)
    digest = hashlib.sha256(panel_csv.read_bytes()).hexdigest()
    phase_reports = {}
    try:
        for phase in phases:
            frame = read_phase_csv(window_path, phase=phase, config=config, mode="research",
                                   purpose="evaluation", data_kind="REAL")
            if frame.empty:
                raise ValueError(f"{phase} 在 2018–2024 窗口内没有行")
            if frame["return_month"].ge("2025-01").any() or frame["return_month"].lt("2018-01").any():
                raise PermissionError("评价结果出现了 2018–2024 以外的收益月")
            calendar = calendar_from_panel(frame)
            factor_reports = {}
            for factor in factors:
                preview = diagnose(frame, factor)
                try:
                    result = evaluate_research(frame, score_column=factor, calendar=calendar)
                except (ValueError, PermissionError) as exc:
                    factor_reports[factor] = {"status": "blocked", "error": str(exc), "coverage": preview}
                    continue
                if result["returns"]["return_month"].ge("2025-01").any():
                    raise PermissionError("评价器返回了 2025 收益月")
                factor_reports[factor] = {"coverage": preview, **_completed_summary(result)}
                if detail_dir:
                    _write_details(result, Path(detail_dir) / phase / factor)
            phase_reports[phase] = factor_reports
    finally:
        if detail_dir is None and window_path.exists():
            window_path.unlink()
    return {
        "source": "REAL",
        "universe": "p05_ten_stocks",
        "panel": str(panel_csv.relative_to(ROOT)) if panel_csv.is_relative_to(ROOT) else str(panel_csv),
        "panel_sha256": digest,
        "window_return_months": {"start": WINDOW[0], "end": WINDOW[1]},
        "rows_passed_to_reader": window_meta["kept_rows"],
        "rows_not_passed_to_reader_by_phase": window_meta["dropped_rows_by_phase"],
        "final_test_released": False,
        "final_test_requested": False,
        "final_test_performance_computed": False,
        "gate_2025": "closed",
        "gate_universe": "ten_stocks_only",
        "business_acceptance": False,
        "research_not_execution": True,
        "costs_not_applied": True,
        "sort_field": "score ascending, ties by stock_id",
        "sort_direction": "Q1 low score, Q5 high score, spread is Q5-Q1 and has no compounded nav",
        "calendar": {
            "used": "month_ends_already_stored_on_the_factor_panel",
            "daily_snapshot": "W2-20261022T034746Z-development_calendar",
            "daily_file_sha256": DAILY_CALENDAR_SHA256,
            "daily_file_in_git": False,
            "limitation": "评价器只核对价格日是否等于传入日历的当月最后一天。完整新浪日线日历不在 Git，这里用面板已写下的月末复核分组，不能重新证明日历没有漏日。",
        },
        "phases": phase_reports,
    }


def _fmt(value) -> str:
    if value is None:
        return "NA"
    return f"{value:.6f}"


def render_report(summary: dict) -> str:
    lines = [
        "# 十股真实面板研究评价（收益月 2018–2024）",
        "",
        "这不是第二周业务验收，也不是 2025 解封。`final_test_released` 仍是 false。股票池仍是预选十股。",
        "",
        "## 怎么重跑",
        "",
        "在仓库根目录、已安装 `requirements.txt` 的 Python 3.12 环境：",
        "",
        "```bash",
        "python scripts/evaluate_factor_panel.py",
        "```",
        "",
        "输入是已提交的 `reports/W2-factor-panel/factor_panel.csv`，不需要 `data/raw` 里的原始行情。",
        "脚本先丢掉收益月在 2025-01 及以后的行，再交给 `period_reader` 和 `evaluate_research`。",
        "共享摘要是本目录的 `summary.json`。持仓、月收益和净值明细在 `reports/local/panel_eval_2018_2024/`，不进 Git。",
        "",
        "## 输入",
        "",
        f"- 面板 `{summary['panel']}`，sha256 `{summary['panel_sha256']}`。",
        f"- 交给读取器的行数：{summary['rows_passed_to_reader']}。",
        f"- 未交给读取器的行：{json.dumps(summary['rows_not_passed_to_reader_by_phase'], ensure_ascii=False)}。",
        "- 时期按收益月划分：development 2018–2021，validation 2022，stability 2023–2024。三段分开算，没有接成一条 2018–2024 净值。",
        f"- {summary['calendar']['limitation']}",
        "",
        "## 结果",
        "",
        "研究版收益是下月末后复权价 / 本月末后复权价 − 1。Q5−Q1 只是月度差，没有复利净值。没有扣成本，也不是成交回测。",
        "",
        "| 时期 | 因子 | 状态 | Q5 末净值 | Q1 末净值 | 同池基准末净值 | 月均 Q5−Q1 | 平均 Rank IC |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for phase, factors in summary["phases"].items():
        for factor, item in factors.items():
            nav = item.get("terminal_nav") or {}
            lines.append(
                f"| {phase} | {factor} | {item['status']} | {_fmt(nav.get('Q5'))} | {_fmt(nav.get('Q1'))} | "
                f"{_fmt(nav.get('BENCHMARK'))} | {_fmt(item.get('mean_monthly_q5_minus_q1'))} | {_fmt(item.get('mean_rank_ic'))} |"
            )
    lines.extend(["", "## 停住的评价", ""])
    blocked = False
    for phase, factors in summary["phases"].items():
        for factor, item in factors.items():
            if item["status"] != "blocked":
                continue
            blocked = True
            lines.append(f"### {phase} / {factor}")
            lines.append("")
            lines.append(f"评价器停止：{item['error']}")
            lines.append("")
            lines.append("这是按月份顺序遇到的第一处错误。下面的缺价清单覆盖整段已选股票，用来说明后面还有哪些月过不了价格检查。")
            lines.append("")
            rows = item.get("coverage", {}).get("blocking_rows") or []
            if rows:
                lines.append("已选股票里缺价或非正价格的行（没有计算这些行的收益）：")
                lines.append("")
                for row in rows:
                    lines.append(f"- {row['stock_id']} 信号月 {row['signal_month']}，收益月 {row['return_month']}，字段 `{row['field']}`")
                lines.append("")
    if not blocked:
        lines.append("四个因子在三个允许时期内都完成了评价。")
        lines.append("")
    lines.extend([
        "## 限制",
        "",
        "- 十只股票是预先选定的存续样本，不能当成没有幸存者偏差的全市场。",
        "- 开发期只要有一个月的已选股票缺下月价格，这一整个开发期就没有完整净值。这是评价器的既定规则，没有为了出曲线而删掉停牌股票。",
        "- 验证期和稳定性检验期的数字只描述这两段。不能把它们和被停住的开发期拼成全样本结论，也不能据此挑选因子后再把 2025 称为未见过的独立测试。",
        "- A 已于 2026-11-03 记录看过真实 2025 表现。本报告没有读取、计算或写出 2025 业绩。",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    config = load_periods()
    summary = evaluate_window(PANEL, config, detail_dir=DETAIL_DIR)
    SUMMARY_DIR.mkdir(parents=True, exist_ok=True)
    text = json.dumps(summary, ensure_ascii=False, indent=2) + "\n"
    if "2025-" in json.dumps(summary["phases"]):
        raise PermissionError("摘要的评价结果里出现了 2025 收益月")
    (SUMMARY_DIR / "summary.json").write_text(text, encoding="utf-8")
    (SUMMARY_DIR / "REPORT.md").write_text(render_report(summary), encoding="utf-8")
    brief = {
        phase: {factor: item["status"] for factor, item in factors.items()}
        for phase, factors in summary["phases"].items()
    }
    print(json.dumps({
        "summary": str(SUMMARY_DIR / "summary.json"),
        "detail": str(DETAIL_DIR),
        "rows_passed_to_reader": summary["rows_passed_to_reader"],
        "final_test_performance_computed": False,
        "phases": brief,
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
