"""历史 ST/风险警示状态：仅用带生效日期的证据，禁止当前名单回填。"""

from __future__ import annotations

import re
from typing import Iterable

import pandas as pd

# 覆盖原因码：写入审计行与覆盖矩阵，禁止把空结果写成非 ST。
COVERAGE_REASON_CODES = {
    "last_sz_short_name_rename_on_or_before_asof": (
        "深市简称变更表有截至截点的最后一次变更；可分类，非公告全文。"
    ),
    "no_rename_on_or_before_asof": (
        "深市表中无截至截点更名；保持 unknown，不把当前简称回填。"
    ),
    "no_dated_shanghai_short_name_change_source_in_akshare_1_19_1": (
        "AKShare 1.19.1 无带日期沪市简称变更；源探查见 reports/P06-source-survey。"
    ),
    "cninfo_keyword_empty_not_proof_of_non_st": (
        "巨潮关键词检索空结果≠非 ST；不得据此放行历史状态。"
    ),
    "current_st_list_forbidden_for_backfill": (
        "stock_zh_a_st_em 等仅当日名单，禁止回填历史截点。"
    ),
}

# 简称前缀判定顺序：更具体的标记优先。
_ST_PATTERNS = (
    ("S*ST", re.compile(r"^S\*ST", re.I)),
    ("*ST", re.compile(r"^\*ST", re.I)),
    ("SST", re.compile(r"^SST", re.I)),
    ("ST", re.compile(r"^ST", re.I)),
)


def classify_short_name(name: object) -> str:
    """将证券简称归为 normal / ST / *ST / SST / S*ST / unknown。"""
    if name is None or (isinstance(name, float) and pd.isna(name)):
        return "unknown"
    text = str(name).strip().replace(" ", "")
    if not text:
        return "unknown"
    for label, pattern in _ST_PATTERNS:
        if pattern.search(text):
            return label
    return "normal"


def normalize_sz_rename_table(frame: pd.DataFrame) -> pd.DataFrame:
    """规范化深交所简称变更表；缺关键列则报错，不静默填空。"""
    required = {"变更日期", "证券代码", "变更前简称", "变更后简称"}
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"深交所简称变更表缺列: {sorted(missing)}")
    out = frame.copy()
    out["证券代码"] = out["证券代码"].astype(str).str.zfill(6)
    out["变更日期"] = pd.to_datetime(out["变更日期"], format="ISO8601", errors="coerce")
    if out["变更日期"].isna().any():
        raise ValueError("深交所简称变更表存在无法解析的变更日期")
    out = out.sort_values(["证券代码", "变更日期", "变更后简称"]).reset_index(drop=True)
    out["变更后状态"] = out["变更后简称"].map(classify_short_name)
    out["变更前状态"] = out["变更前简称"].map(classify_short_name)
    return out


def status_asof(renames: pd.DataFrame, stock_id: str, asof: pd.Timestamp) -> dict:
    """
    用截至 asof（含当日）的最后一次简称变更推断当日状态。

    若该代码在表中没有任何不晚于 asof 的变更，返回 coverage=uncovered。
    不把“表中无记录”自动解释为从未 ST。
    """
    stock_id = str(stock_id).zfill(6)
    asof = pd.Timestamp(asof).normalize()
    subset = renames[renames["证券代码"].eq(stock_id) & renames["变更日期"].le(asof)]
    if subset.empty:
        return {
            "stock_id": stock_id,
            "asof_date": asof.strftime("%Y-%m-%d"),
            "st_status": "unknown",
            "short_name": None,
            "evidence_date": None,
            "coverage": "uncovered",
            "reason": "no_rename_on_or_before_asof",
            "source": "AKShare:stock_info_sz_change_name:简称变更",
        }
    last = subset.iloc[-1]
    return {
        "stock_id": stock_id,
        "asof_date": asof.strftime("%Y-%m-%d"),
        "st_status": last["变更后状态"],
        "short_name": last["变更后简称"],
        "evidence_date": last["变更日期"].strftime("%Y-%m-%d"),
        "coverage": "covered",
        "reason": "last_sz_short_name_rename_on_or_before_asof",
        "source": "AKShare:stock_info_sz_change_name:简称变更",
    }


def evaluate_universe(
    renames: pd.DataFrame,
    stocks: Iterable[tuple[str, str]],
    asof_dates: Iterable[pd.Timestamp],
) -> pd.DataFrame:
    """
    对预选股票×截点输出状态行。

    仅深市且 rename 表覆盖时为 covered；沪市明确标记无带日期来源。
    """
    rows = []
    asof_list = [pd.Timestamp(d).normalize() for d in asof_dates]
    for stock_id, exchange in stocks:
        for asof in asof_list:
            if exchange != "sz":
                rows.append({
                    "stock_id": str(stock_id).zfill(6),
                    "exchange": exchange,
                    "asof_date": asof.strftime("%Y-%m-%d"),
                    "st_status": "unknown",
                    "short_name": None,
                    "evidence_date": None,
                    "coverage": "uncovered",
                    "reason": "no_dated_shanghai_short_name_change_source_in_akshare_1_19_1",
                    "source": "none",
                })
                continue
            row = status_asof(renames, stock_id, asof)
            row["exchange"] = exchange
            rows.append(row)
    return pd.DataFrame(rows)


def uniquify_sh_delist_for_join(sh_delist: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """
    沪市终止表同码多行多为 A/B 股不同上市日；按公司代码保留最早上市日与暂停上市日期。

    返回去重表与审计。仍**不能**证明未出现在表中的股票历史上未退市。
    """
    if sh_delist is None or sh_delist.empty:
        return pd.DataFrame(), {"rows_in": 0, "rows_out": 0, "duplicate_codes_resolved": 0}
    frame = sh_delist.copy()
    frame["公司代码"] = frame["公司代码"].astype(str).str.zfill(6)
    if "上市日期" in frame.columns:
        frame["_list"] = pd.to_datetime(frame["上市日期"], errors="coerce")
    else:
        frame["_list"] = pd.NaT
    pause_col = "暂停上市日期" if "暂停上市日期" in frame.columns else None
    if pause_col is None:
        raise ValueError("沪市终止表缺暂停上市日期列")
    frame["_pause"] = pd.to_datetime(frame[pause_col], errors="coerce")
    before = int(frame["公司代码"].duplicated().sum())
    # 每个代码取最早上市日；暂停日取非空最大（通常相同）
    agg = {"_list": "min", "_pause": "max"}
    if "公司简称" in frame.columns:
        agg["公司简称"] = "first"
    grouped = (
        frame.sort_values(["公司代码", "_list"])
        .groupby("公司代码", as_index=False)
        .agg(agg)
    )
    grouped = grouped.rename(columns={"_list": "上市日期", "_pause": "暂停上市日期"})
    grouped["上市日期"] = grouped["上市日期"].dt.strftime("%Y-%m-%d")
    grouped["暂停上市日期"] = grouped["暂停上市日期"].dt.strftime("%Y-%m-%d")
    audit = {
        "rows_in": int(len(frame)),
        "rows_out": int(len(grouped)),
        "duplicate_codes_resolved": before,
        "join_key_unique": bool(not grouped["公司代码"].duplicated().any()),
        "usable_for_unique_code_join": True,
        "proves_historical_non_delisting": False,
        "note": "dedupe_does_not_create_historical_universe_coverage",
    }
    return grouped, audit


def audit_delist_tables(sz_delist: pd.DataFrame | None, sh_delist: pd.DataFrame | None) -> dict:
    """检查终止/暂停上市表主键唯一性与字段语义；不推断未出现股票为正常。"""
    result = {
        "sz": {"acquired": sz_delist is not None},
        "sh": {"acquired": sh_delist is not None},
        "usable_for_unique_historical_join": False,
        "notes": [],
    }
    if sz_delist is not None and not sz_delist.empty:
        codes = sz_delist["证券代码"].astype(str).str.zfill(6)
        result["sz"].update({
            "rows": int(len(sz_delist)),
            "duplicate_codes": int(codes.duplicated().sum()),
            "code_unique": bool(not codes.duplicated().any()),
        })
    if sh_delist is not None and not sh_delist.empty:
        codes = sh_delist["公司代码"].astype(str).str.zfill(6)
        result["sh"].update({
            "rows": int(len(sh_delist)),
            "duplicate_codes": int(codes.duplicated().sum()),
            "code_unique": bool(not codes.duplicated().any()),
            "date_column": "暂停上市日期",
            "date_semantics": "upstream_adapter_names_DELIST_DATE_as_暂停上市日期_requires_review",
        })
        if codes.duplicated().any():
            result["notes"].append("shanghai_delist_company_code_not_unique")
            _, dedupe_audit = uniquify_sh_delist_for_join(sh_delist)
            result["sh"]["dedupe"] = dedupe_audit
            result["notes"].append("shanghai_delist_deduped_for_code_join_but_not_historical_universe")
    sh_unique = result["sh"].get("code_unique") or bool(
        result["sh"].get("dedupe", {}).get("join_key_unique")
    )
    if result["sz"].get("code_unique") and sh_unique:
        result["usable_for_unique_historical_join"] = True
        result["notes"].append("unique_codes_only_prove_current_table_structure_not_full_history")
    else:
        result["notes"].append("cannot_join_historical_delisting_status_for_full_universe")
    result["notes"].append("absence_from_current_delist_table_is_not_proof_of_normal_status_at_past_cutoff")
    result["proves_historical_non_delisting"] = False
    return result
