"""2018–2025 覆盖矩阵：离线空表与十股窗口种子，不宣称正式研究就绪。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

# P05 预选十股（当前存续偏差须在审计中披露）。
P05_TEN_STOCKS: tuple[tuple[str, str], ...] = (
    ("000001", "sz"),
    ("000002", "sz"),
    ("000063", "sz"),
    ("000333", "sz"),
    ("600000", "sh"),
    ("600030", "sh"),
    ("600036", "sh"),
    ("600519", "sh"),
    ("601318", "sh"),
    ("603777", "sh"),
)

# 深市在 P06 窗口已取得带日期简称覆盖的股票。
P06_SZ_ST_COVERED: frozenset[str] = frozenset({"000001", "000002", "000063"})

# 覆盖状态取值（与 WEEK2_COVERAGE_PLAN 一致）。
COVERAGE_STATUSES = frozenset({"acquired", "partial", "missing", "not_applicable", "blocked"})

FIELDS: tuple[str, ...] = (
    "trade_calendar",
    "raw_adjusted_prices",
    "historical_float_shares",
    "listing_date",
    "historical_st_interval",
    "historical_delisting_pool",
    "independent_corp_actions",
    "historical_total_market_cap",
)

# 研究时期名与 research_periods.json 对齐；pilot_window 为 P05/P06 试取窗。
PERIODS: tuple[str, ...] = (
    "pilot_window_2017_12_2018_03",
    "development",
    "validation",
    "stability",
    "final_test",
)


def _pilot_field_status(stock_id: str, exchange: str, field: str) -> dict[str, Any]:
    """十股 2017-12–2018-03 窗口结论；未知不写成合格。"""
    evidence_p05 = "reports/P05_DELIVERY.md"
    evidence_p06 = "reports/P06-20261019T061500Z-status"
    survey = "reports/P06-source-survey"

    if field == "trade_calendar":
        return {
            "status": "acquired",
            "blocks_formal_research": False,
            "evidence": evidence_p05,
            "note": "window_calendar_matched_exchange_holidays",
        }
    if field == "raw_adjusted_prices":
        return {
            "status": "acquired",
            "blocks_formal_research": False,
            "evidence": evidence_p05,
            "note": "em_sina_daily_in_window",
        }
    if field == "historical_float_shares":
        return {
            "status": "partial",
            "blocks_formal_research": True,
            "evidence": evidence_p06,
            "note": "adapter_ffill_and_unmatched_jumps_remain",
        }
    if field == "listing_date":
        return {
            "status": "acquired",
            "blocks_formal_research": False,
            "evidence": evidence_p05,
            "note": "exchange_basic_tables",
        }
    if field == "historical_st_interval":
        if exchange == "sh":
            return {
                "status": "blocked",
                "blocks_formal_research": True,
                "evidence": survey,
                "note": "no_dated_shanghai_short_name_change_in_akshare_1_19_1",
                "reason_code": "no_dated_shanghai_short_name_change_source_in_akshare_1_19_1",
            }
        if stock_id in P06_SZ_ST_COVERED:
            return {
                "status": "acquired",
                "blocks_formal_research": False,
                "evidence": evidence_p06,
                "note": "sz_rename_asof_normal_at_four_month_ends",
                "reason_code": "last_sz_short_name_rename_on_or_before_asof",
            }
        return {
            "status": "missing",
            "blocks_formal_research": True,
            "evidence": evidence_p06,
            "note": "sz_rename_table_empty_before_asof_keep_unknown",
            "reason_code": "no_rename_on_or_before_asof",
        }
    if field == "historical_delisting_pool":
        return {
            "status": "blocked",
            "blocks_formal_research": True,
            "evidence": evidence_p06,
            "note": "sh_delist_codes_not_unique_current_table_not_history",
        }
    if field == "independent_corp_actions":
        return {
            "status": "partial",
            "blocks_formal_research": True,
            "evidence": evidence_p06,
            "note": "window_dividends_zero_unmatched_share_jumps_000002_000333",
        }
    if field == "historical_total_market_cap":
        return {
            "status": "missing",
            "blocks_formal_research": True,
            "evidence": evidence_p05,
            "note": "no_historical_total_shares_or_total_cap",
        }
    raise ValueError(f"unknown field: {field}")


def _pending_research_period(field: str, period: str = "") -> dict[str, Any]:
    """扩期字段默认待取；ST/退市/公司行动/总市值仍阻断。"""
    if field == "listing_date":
        return {
            "status": "acquired",
            "blocks_formal_research": False,
            "evidence": "reports/P05_DELIVERY.md",
            "note": "reuse_listing_dates_pending_period_recheck",
        }
    # development 已取段（2026-10-22）
    if period == "development" and field == "trade_calendar":
        return {
            "status": "acquired",
            "blocks_formal_research": False,
            "evidence": "reports/W2-20261022T034746Z-development_calendar",
            "note": "sina_trade_calendar_fetched_covers_development_range",
        }
    if period == "development" and field in {"raw_adjusted_prices", "historical_float_shares"}:
        return {
            "status": "acquired",
            "blocks_formal_research": field == "historical_float_shares",
            "evidence": "reports/W2-*-development_ten_stock_daily_2018..2021",
            "note": "ten_stock_daily_2018_2021_fetched_adapter_share_limits_remain",
        }
    if period == "development" and field == "historical_total_market_cap":
        return {
            "status": "partial",
            "blocks_formal_research": True,
            "evidence": "reports/W2-20261022T145336Z-total-market-cap",
            "note": "baidu_total_mv_approx_monthly_unit_cross_check_pending",
        }
    blockers = {
        "historical_st_interval",
        "historical_delisting_pool",
        "independent_corp_actions",
        "historical_total_market_cap",
    }
    if field in blockers:
        return {
            "status": "blocked",
            "blocks_formal_research": True,
            "evidence": "docs/WEEK2_COVERAGE_PLAN.md",
            "note": "not_acquired_for_research_period_same_gates_as_pilot",
        }
    return {
        "status": "missing",
        "blocks_formal_research": field in {"trade_calendar", "raw_adjusted_prices", "historical_float_shares"},
        "evidence": "docs/WEEK2_COVERAGE_PLAN.md",
        "note": "pending_segmented_fetch",
    }


def build_coverage_matrix(
    stocks: tuple[tuple[str, str], ...] | None = None,
    periods: tuple[str, ...] | None = None,
) -> dict[str, Any]:
    """
    生成可重放的覆盖矩阵 JSON 结构。

    不连接网络；pilot 窗填入 P05/P06 已知结论，研究时期保持待取/阻断。
    """
    stocks = stocks or P05_TEN_STOCKS
    periods = periods or PERIODS
    rows: list[dict[str, Any]] = []
    for stock_id, exchange in stocks:
        for period in periods:
            for field in FIELDS:
                if period == "pilot_window_2017_12_2018_03":
                    cell = _pilot_field_status(stock_id, exchange, field)
                else:
                    cell = _pending_research_period(field, period)
                rows.append({
                    "stock_id": stock_id,
                    "exchange": exchange,
                    "period": period,
                    "field": field,
                    **cell,
                })
    formal_blocked = any(r["blocks_formal_research"] for r in rows)
    return {
        "schema": "coverage_matrix_v1",
        "formal_research_ready": False,
        "formal_blocked_by_any_cell": formal_blocked,
        "stocks": [{"stock_id": s, "exchange": e} for s, e in stocks],
        "periods": list(periods),
        "fields": list(FIELDS),
        "row_count": len(rows),
        "rows": rows,
        "notes": [
            "unknown_is_not_eligible",
            "empty_cninfo_keyword_result_is_not_proof_of_non_st",
            "current_st_list_forbidden_for_historical_backfill",
        ],
    }


def write_coverage_matrix(path: Path, matrix: dict[str, Any] | None = None) -> Path:
    """写入覆盖矩阵 JSON；父目录不存在则创建。"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = matrix if matrix is not None else build_coverage_matrix()
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def load_research_periods(config_path: Path) -> list[dict[str, str]]:
    """读取 configs/research_periods.json 的 phases；缺文件则报错。"""
    data = json.loads(Path(config_path).read_text(encoding="utf-8"))
    phases = data.get("phases")
    if not isinstance(phases, list) or not phases:
        raise ValueError("research_periods.json missing phases")
    return phases
