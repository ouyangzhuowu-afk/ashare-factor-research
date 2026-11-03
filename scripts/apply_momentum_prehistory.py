"""用 2017 年前置后复权价补动量 score。不缩短 120 日窗口，不改其他列。

只填「t−120 早于 2017-12-01、原先因历史不够而缺失」的动量。
停牌日没有价格就继续缺失，不用相邻交易日，也不填 0。
桥接行情若与面板已有月末后复权价对不上，整表不改。
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from ashare_size.factors.scores import momentum_score, price_on, session_lag  # noqa: E402

PANEL = ROOT / "reports" / "W2-factor-panel" / "factor_panel.csv"
SUMMARY = ROOT / "reports" / "W2-factor-panel" / "summary.json"
GAPS = ROOT / "reports" / "WEEK2-coverage-audit" / "price_calendar_gaps.json"
HISTORY_START = pd.Timestamp("2017-12-01")
NOTE = "momentum_120_20:missing_hfq_on_calendar_lag"
CHECK_START = "2017-12"
CHECK_END = "2018-05"


def load_calendar(path: Path) -> pd.DatetimeIndex:
    frame = pd.read_csv(path)
    dates = pd.to_datetime(frame["trade_date"], format="ISO8601", errors="coerce")
    if dates.isna().any() or dates.empty:
        raise ValueError("交易日历无效")
    return pd.DatetimeIndex(dates.dt.normalize().unique()).sort_values()


def load_hfq_dir(directory: Path) -> dict[str, pd.Series]:
    found: dict[str, pd.Series] = {}
    for path in sorted(directory.glob("*_stock_zh_a_daily_hfq.csv")):
        stock_id = path.name.split("_")[1]
        frame = pd.read_csv(path)
        if "date" not in frame.columns or "close" not in frame.columns:
            raise ValueError(f"{path.name} 缺少 date 或 close")
        out = frame[["date", "close"]].dropna()
        out["date"] = pd.to_datetime(out["date"]).dt.normalize()
        if out["date"].duplicated().any():
            raise ValueError(f"{stock_id} 后复权日期重复")
        found[stock_id] = out.set_index("date")["close"].astype(float).sort_index()
    if len(found) != 10:
        raise ValueError(f"{directory} 应有 10 只后复权，实际 {len(found)}")
    return found


def load_gaps(path: Path) -> dict[str, list[tuple[pd.Timestamp, pd.Timestamp]]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    grouped: dict[str, list[tuple[pd.Timestamp, pd.Timestamp]]] = {}
    for gap in payload["gaps"]:
        grouped.setdefault(gap["stock_id"], []).append(
            (pd.Timestamp(gap["start"]), pd.Timestamp(gap["end"]))
        )
    return grouped


def in_gap(stock_id: str, day: pd.Timestamp, gaps: dict) -> bool:
    for start, end in gaps.get(stock_id, []):
        if start <= day <= end:
            return True
    return False


def combine_prices(
    prehistory: dict[str, pd.Series],
    bridge: dict[str, pd.Series],
    gaps: dict,
) -> dict[str, pd.Series]:
    combined = {}
    for stock_id in prehistory:
        if stock_id not in bridge:
            raise ValueError(f"{stock_id} 缺少桥接行情")
        left = prehistory[stock_id]
        right = bridge[stock_id]
        overlap = left.index.intersection(right.index)
        if len(overlap):
            diff = (left.loc[overlap] - right.loc[overlap]).abs()
            if diff.max() > 1e-6:
                raise ValueError(f"{stock_id} 前置与桥接在重叠日价格不一致")
        series = pd.concat([left, right])
        series = series[~series.index.duplicated(keep="last")].sort_index()
        keep = [day for day in series.index if not in_gap(stock_id, pd.Timestamp(day), gaps)]
        combined[stock_id] = series.loc[keep]
    return combined


def format_score(value: float) -> str:
    return format(value, ".16g")


def drop_note(notes: str) -> str:
    parts = [part for part in notes.split(";") if part and part != NOTE]
    return ";".join(parts)


def month_end_mismatches(rows: list[dict], prices: dict[str, pd.Series]) -> list[str]:
    problems = []
    for row in rows:
        if not CHECK_START <= row["signal_month"] <= CHECK_END:
            continue
        close = row["close_adjusted"].strip()
        day = pd.Timestamp(row["asof_date"])
        series = prices[row["stock_id"]]
        if not close:
            if day in series.index:
                problems.append(f"{row['stock_id']} {row['asof_date']} 面板无收盘价，但桥接文件有价")
            continue
        if day not in series.index:
            problems.append(f"{row['stock_id']} {row['asof_date']} 面板有收盘价，桥接文件没有这一天")
            continue
        left = float(close)
        right = float(series.loc[day])
        if abs(left - right) > max(1e-4, 1e-8 * abs(left)):
            problems.append(f"{row['stock_id']} {row['asof_date']} 面板 {left} 与桥接 {right} 不一致")
    return problems


def apply_rows(rows: list[dict], calendar: pd.DatetimeIndex, prices: dict[str, pd.Series], gaps: dict) -> dict:
    filled = []
    left_blank = []
    for row in rows:
        if row["momentum_120_20"].strip():
            continue
        if NOTE not in row["score_notes"]:
            left_blank.append({**_where(row), "reason": "note_absent"})
            continue
        asof = pd.Timestamp(row["asof_date"])
        lag20 = session_lag(calendar, asof, 20)
        lag120 = session_lag(calendar, asof, 120)
        if lag120 is None or lag120 >= HISTORY_START:
            left_blank.append({**_where(row), "reason": "not_prehistory_gap"})
            continue
        if lag20 is None or in_gap(row["stock_id"], lag20, gaps) or in_gap(row["stock_id"], lag120, gaps):
            left_blank.append({**_where(row), "reason": "lag_inside_known_halt"})
            continue
        score = momentum_score(price_on(prices[row["stock_id"]], lag20), price_on(prices[row["stock_id"]], lag120))
        if score is None:
            left_blank.append({
                **_where(row),
                "reason": "exact_session_missing",
                "lag_20": None if lag20 is None else lag20.strftime("%Y-%m-%d"),
                "lag_120": lag120.strftime("%Y-%m-%d"),
            })
            continue
        row["momentum_120_20"] = format_score(score)
        row["score_notes"] = drop_note(row["score_notes"])
        filled.append({
            **_where(row),
            "lag_20": lag20.strftime("%Y-%m-%d"),
            "lag_120": lag120.strftime("%Y-%m-%d"),
        })
    return {"filled": filled, "left_blank": left_blank}


def _where(row: dict) -> dict:
    return {
        "stock_id": row["stock_id"],
        "signal_month": row["signal_month"],
        "research_return_month": row["research_return_month"],
    }


def read_panel(path: Path) -> tuple[list[str], list[dict]]:
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise ValueError("因子面板没有表头")
        return list(reader.fieldnames), list(reader)


def write_panel(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def refresh_summary(path: Path, rows: list[dict], report: dict) -> None:
    summary = json.loads(path.read_text(encoding="utf-8"))
    counts: dict[str, int] = {}
    for row in rows:
        if row["momentum_120_20"].strip():
            phase = row["research_return_phase"]
            counts[phase] = counts.get(phase, 0) + 1
    for phase, block in summary["by_research_return_phase"].items():
        block["momentum_present"] = counts.get(phase, 0)
    summary["momentum_history"] = (
        "2017-01-03至2017-11-30的十股新浪后复权已补上，120日窗口没有缩短。"
        "t-120早于2017-12-01且两端价格都在的动量已写入；停牌日或2017年无行情的日子仍缺失，不填0。"
        f"本次写入{len(report['filled'])}行，仍缺{len(report['left_blank'])}行。"
    )
    path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel", type=Path, default=PANEL)
    parser.add_argument("--summary", type=Path, default=SUMMARY)
    parser.add_argument("--calendar", type=Path, required=True)
    parser.add_argument("--prehistory", type=Path, required=True)
    parser.add_argument("--bridge", type=Path, required=True)
    parser.add_argument("--gaps", type=Path, default=GAPS)
    parser.add_argument("--report", type=Path, default=ROOT / "reports" / "W2-momentum-prehistory" / "apply_report.json")
    args = parser.parse_args(argv)

    fieldnames, rows = read_panel(args.panel)
    original = json.dumps(rows, ensure_ascii=False)
    calendar = load_calendar(args.calendar)
    prices = combine_prices(load_hfq_dir(args.prehistory), load_hfq_dir(args.bridge), load_gaps(args.gaps))
    mismatches = month_end_mismatches(rows, prices)
    if mismatches:
        print(json.dumps({"status": "unchanged", "reason": "month_end_mismatch", "mismatches": mismatches[:20], "mismatch_count": len(mismatches)}, ensure_ascii=False, indent=2))
        return 2
    report = apply_rows(rows, calendar, prices, load_gaps(args.gaps))
    changed = json.dumps(rows, ensure_ascii=False) != original
    if not changed:
        print(json.dumps({"status": "unchanged", "filled": 0, "left_blank": len(report["left_blank"])}, ensure_ascii=False, indent=2))
        return 0
    for before, after in zip(json.loads(original), rows):
        for key, value in before.items():
            if key in {"momentum_120_20", "score_notes"}:
                continue
            if after[key] != value:
                raise ValueError(f"非动量列被改动: {key}")
    write_panel(args.panel, fieldnames, rows)
    if args.summary.exists():
        refresh_summary(args.summary, rows, report)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "filled_count": len(report["filled"]),
        "left_blank_count": len(report["left_blank"]),
        "filled": report["filled"],
        "left_blank": report["left_blank"],
        "window_not_shortened": True,
        "halt_prices_not_filled": True,
        "final_test_performance_computed": False,
    }
    args.report.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "updated", "filled": payload["filled_count"], "left_blank": payload["left_blank_count"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
