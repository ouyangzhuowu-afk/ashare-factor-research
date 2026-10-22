"""用完整简称链判断「上市以来是否出现过 ST」。

东财 F10「曾用简称」对曾 ST 股票会保留 *ST/ST 标记（已用退市样本核对）。
若整条链（含当前简称）都没有 ST 标记，则任意上市后截点都是 normal，
生效区间为 [上市日, 今]。这不是当前 ST 名单回填。
链中出现 ST 但没有生效日期时，仍保持 unknown。
"""

from __future__ import annotations

import re

import pandas as pd

from src.ashare_size.data.status_events import classify_short_name

_SPLIT = re.compile(r"\s*(?:→|->|＞|>)+\s*")


def parse_name_chain(current_name: object, former_names: object) -> list[str]:
    """拆曾用简称链并附上当前简称；空值不产生名字。"""
    parts: list[str] = []
    if former_names is not None and not (isinstance(former_names, float) and pd.isna(former_names)):
        text = str(former_names).strip()
        if text and text.lower() != "none":
            parts.extend(p.strip().replace(" ", "") for p in _SPLIT.split(text) if p.strip())
    if current_name is not None and not (isinstance(current_name, float) and pd.isna(current_name)):
        current = str(current_name).strip().replace(" ", "")
        if current and current.lower() != "none" and current not in parts:
            parts.append(current)
    return parts


def coverage_from_name_chain(
    names: list[str],
    listing_date: str | None,
    asof: str | None = None,
) -> dict:
    """
    无 ST 标记 → covered/normal，区间起点为上市日。
    有 ST 标记但无逐段日期 → uncovered/unknown。
    """
    labels = [(name, classify_short_name(name)) for name in names]
    base = {
        "names": names,
        "labels": [label for _, label in labels],
        "listing_date": listing_date,
        "asof_date": asof,
        "source": "EastmoneyF10:FORMERNAME+current_abbr;listing:exchange_table",
    }
    if not names:
        return {
            **base,
            "st_status": "unknown",
            "coverage": "uncovered",
            "reason": "empty_name_chain",
            "interval_start": None,
            "interval_end": None,
        }
    st_labels = [label for _, label in labels if label != "normal"]
    if st_labels:
        return {
            **base,
            "st_status": "unknown",
            "coverage": "uncovered",
            "reason": "name_chain_contains_st_marker_without_effective_dates",
            "st_markers": st_labels,
            "interval_start": None,
            "interval_end": None,
        }
    if listing_date is None:
        return {
            **base,
            "st_status": "unknown",
            "coverage": "uncovered",
            "reason": "never_st_chain_but_listing_date_missing",
            "interval_start": None,
            "interval_end": None,
        }
    if asof is not None and pd.Timestamp(asof) < pd.Timestamp(listing_date):
        return {
            **base,
            "st_status": "unknown",
            "coverage": "uncovered",
            "reason": "asof_before_listing",
            "interval_start": listing_date,
            "interval_end": None,
        }
    return {
        **base,
        "st_status": "normal",
        "coverage": "covered",
        "reason": "complete_abbreviation_history_has_no_st_marker",
        "interval_start": listing_date,
        "interval_end": None,
        "interval_note": "no_st_marker_anywhere_implies_normal_for_entire_listed_life",
    }
