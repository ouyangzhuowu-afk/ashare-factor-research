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

# 深市在 P06 窗口曾只用更名表覆盖的股票。简称链闭合后十股都覆盖，此集合只保留对照。
P06_SZ_ST_COVERED: frozenset[str] = frozenset({"000001", "000002", "000063"})

# 十股样本已闭合的证据。全市场 formal_research_ready 仍为 false。
TEN_STOCK_EVIDENCE = {
    "trade_calendar": "reports/W2-20261022T034746Z-development_calendar",
    "historical_st_interval": "reports/P06-name-chains/summary.json",
    "historical_delisting_pool": "reports/WEEK2-historical-pool/summary.json",
    "independent_corp_actions": "reports/WEEK2-corp-actions/ex_date_residuals.json",
    "historical_total_market_cap": "reports/WEEK2-total-mv/unit_crosscheck.json",
    "prices": {
        "pilot_window_2017_12_2018_03": "reports/P05_DELIVERY.md",
        "development": "reports/W2-20261022T034753Z-development_ten_stock_daily_2018",
        "validation": "reports/W2-20261022T190952Z-validation_ten_stock_daily_2022",
        "stability": "reports/W2-20261022T191051Z-stability_ten_stock_daily_2023",
        "final_test": "reports/W2-20261022T191230Z-final_test_ten_stock_daily_2025",
        "exit_buffer_2026_01": "reports/W2-20261022T191324Z-buffer_ten_stock_daily_202601",
    },
}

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
    "exit_buffer_2026_01",
)


def _sample_field_status(field: str, period: str) -> dict[str, Any]:
    """十股约定范围内的字段状态。全市场研究不因这些单元格放行。"""
    if field == "trade_calendar":
        return {
            "status": "acquired",
            "blocks_formal_research": False,
            "evidence": TEN_STOCK_EVIDENCE["trade_calendar"],
            "note": "sina_trade_calendar_1990_12_19_through_2026_12_31",
        }
    if field in {"raw_adjusted_prices", "historical_float_shares"}:
        return {
            "status": "acquired",
            "blocks_formal_research": False,
            "evidence": TEN_STOCK_EVIDENCE["prices"][period],
            "note": "sina_stock_zh_a_daily_raw_and_hfq_ten_stocks",
        }
    if field == "listing_date":
        return {
            "status": "acquired",
            "blocks_formal_research": False,
            "evidence": "reports/P05_DELIVERY.md",
            "note": "exchange_listing_dates",
        }
    if field == "historical_st_interval":
        return {
            "status": "acquired",
            "blocks_formal_research": False,
            "evidence": TEN_STOCK_EVIDENCE["historical_st_interval"],
            "note": "formername_chain_has_no_st_marker_interval_from_listing",
            "reason_code": "complete_abbreviation_history_has_no_st_marker",
        }
    if field == "historical_delisting_pool":
        return {
            "status": "acquired",
            "blocks_formal_research": False,
            "evidence": TEN_STOCK_EVIDENCE["historical_delisting_pool"],
            "note": "pool_rebuilt_ten_names_active_in_pilot_not_a_claim_that_ten_names_are_the_market",
        }
    if field == "independent_corp_actions":
        return {
            "status": "acquired",
            "blocks_formal_research": False,
            "evidence": TEN_STOCK_EVIDENCE["independent_corp_actions"],
            "note": "92_ex_dates_max_abs_gap_0.00317_share_jumps_in_pilot_matched",
        }
    if field == "historical_total_market_cap":
        return {
            "status": "acquired",
            "blocks_formal_research": False,
            "evidence": TEN_STOCK_EVIDENCE["historical_total_market_cap"],
            "note": "baidu_monthly_total_mv_unit_yi_cny_confirmed_not_daily_full_market",
        }
    raise ValueError(f"unknown field: {field}")


def _pilot_field_status(stock_id: str, exchange: str, field: str) -> dict[str, Any]:
    """十股 2017-12–2018-03。签名保留 stock_id/exchange，状态已对十股一视同仁。"""
    del stock_id, exchange
    return _sample_field_status(field, "pilot_window_2017_12_2018_03")


def _pending_research_period(field: str, period: str = "") -> dict[str, Any]:
    """研究时期与退出缓冲：十股样本已取到的字段不再标缺失。"""
    if period not in TEN_STOCK_EVIDENCE["prices"]:
        raise ValueError(f"unknown period: {period}")
    return _sample_field_status(field, period)


def build_coverage_matrix(
    stocks: tuple[tuple[str, str], ...] | None = None,
    periods: tuple[str, ...] | None = None,
) -> dict[str, Any]:
    """
    生成可重放的覆盖矩阵 JSON 结构。

    不连接网络。十股样本的 §4.2 字段标为已取得；
    formal_research_ready 仍表示全市场研究未放行。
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
        "full_market_formal_research_ready": False,
        "ten_stock_section_4_2_clear": not formal_blocked,
        "formal_blocked_by_any_cell": formal_blocked,
        "stocks": [{"stock_id": s, "exchange": e} for s, e in stocks],
        "periods": list(periods),
        "fields": list(FIELDS),
        "row_count": len(rows),
        "rows": rows,
        "notes": [
            "unknown_is_not_eligible",
            "ten_stock_sample_is_not_the_full_market",
            "name_chain_containing_st_marker_stays_unknown",
            "empty_cninfo_keyword_result_is_not_proof_of_non_st",
            "current_st_list_forbidden_for_historical_backfill",
            "final_test_released_remains_false_until_b_freezes_spec",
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
