"""显式按收益月份读取单个时期；最终测试失败关闭，过滤前不计算收益或分数。"""

import hashlib
import json
from pathlib import Path
import re

import pandas as pd


PHASES = ("development", "validation", "stability", "final_test")


def spec_digest(spec):
    return hashlib.sha256(json.dumps(spec, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()


def validate_periods(config):
    phases = config.get("phases", [])
    if [p.get("name") for p in phases] != list(PHASES):
        raise ValueError("必须显式配置四个有序研究时期")
    previous = None
    for phase in phases:
        if not all(isinstance(phase.get(x), str) and re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", phase[x])
                   for x in ("start", "end")):
            raise ValueError("时期边界必须为YYYY-MM")
        start, end = pd.Period(phase["start"], "M"), pd.Period(phase["end"], "M")
        if start > end or (previous is not None and start != previous + 1):
            raise ValueError("时期边界重叠、倒序或不连续")
        previous = end
    return {p["name"]: p for p in phases}


def check_final_release(config, freeze):
    """配置开关不足以解封；还需冻结内容校验、代码版本和双方确认。"""
    if config.get("final_test_released") is not True:
        raise PermissionError("2025最终测试尚未解封，不读取文件")
    if config.get("final_test_data_coverage_audited") is not True:
        raise PermissionError("最终测试数据覆盖尚未审计")
    if config.get("reader_enforcement_implemented") is not True:
        raise PermissionError("共享配置尚未确认读取器隔离已实现")
    if not isinstance(freeze, dict) or freeze.get("status") != "frozen":
        raise PermissionError("没有冻结清单")
    spec = freeze.get("specification")
    if not isinstance(spec, dict) or not all(spec.get(k) for k in ("factors", "universe", "costs")):
        raise PermissionError("冻结清单缺因子、股票池或成本")
    if freeze.get("specification_sha256") != spec_digest(spec):
        raise PermissionError("冻结后研究设定发生变化")
    if not re.fullmatch(r"[a-f0-9]{40}", str(freeze.get("code_commit", ""))):
        raise PermissionError("缺冻结代码commit")
    if not freeze.get("data_snapshot") or not freeze.get("frozen_at"):
        raise PermissionError("缺数据快照或冻结时间")
    exposure = freeze.get("exposure", {})
    approvals = freeze.get("approvals", {})
    for role in ("A", "B"):
        item = exposure.get(role, {})
        if approvals.get(role) is not True:
            raise PermissionError("需要A和B双方明确确认解封")
        if type(item.get("seen_performance")) is not bool or item.get("used_for_selection") is not False:
            raise PermissionError("接触记录未知或测试表现已参与选择")
        if not item.get("recorded_at") or not item.get("statement"):
            raise PermissionError("接触记录缺日期或本人说明")


def read_phase_csv(path, *, phase, config, mode="research", purpose="evaluation",
                   freeze=None, data_kind="SIMULATED", chunksize=256):
    """研究版可适配A因子表；执行版必须提供独立entry/exit日期。

    会顺序扫描单个混合CSV的文本并只返回指定期，不提供已扫描内容的物理加密隔离。
    不转数值、不画图、不汇总未选时期的标签。真实数据来源需调用方明确声明。
    """
    phases = validate_periods(config)
    if phase not in phases or mode not in ("research", "execution"):
        raise ValueError("未知时期或收益模式")
    if purpose not in ("evaluation", "fit", "selection") or data_kind not in ("SIMULATED", "REAL"):
        raise ValueError("未知使用目的或数据类型")
    if type(chunksize) is not int or chunksize <= 0:
        raise ValueError("chunksize必须为正整数")
    if purpose != "evaluation" and phase in ("stability", "final_test"):
        raise PermissionError("稳定性与最终测试期不能用于拟合或选择")
    if phase == "final_test":
        check_final_release(config, freeze)  # 发生在任何文件读取之前。
    bounds = phases[phase]
    next_start = None
    number = PHASES.index(phase)
    if number + 1 < len(PHASES):
        next_start = pd.Timestamp(phases[PHASES[number + 1]]["start"] + "-01")
    parts = []
    with pd.read_csv(Path(path), dtype="string", keep_default_na=False, chunksize=chunksize) as reader:
        for chunk in reader:
            month_col = "research_return_month" if mode == "research" and "research_return_month" in chunk else "return_month"
            if month_col not in chunk or "stock_id" not in chunk:
                raise ValueError("缺少股票代码或收益月份；不允许按signal_month代替")
            valid_months = chunk[month_col].str.fullmatch(r"\d{4}-(0[1-9]|1[0-2])").fillna(False)
            if not valid_months.all():
                raise ValueError("收益月份格式无效")
            selected = chunk[chunk[month_col].between(bounds["start"], bounds["end"])].copy()
            if selected.empty:
                continue
            if "return_month" in selected and not selected.return_month.eq(selected[month_col]).all():
                raise ValueError("收益月份字段冲突")
            selected["return_month"] = selected[month_col]
            if data_kind == "SIMULATED" and ("source" not in selected or not selected.source.eq("SIMULATED").all()):
                raise ValueError("教学输入必须明确标注SIMULATED")
            if "eligible" in selected and not selected.eligible.isin(["true", "false", "unknown"]).all():
                raise ValueError("资格状态不是约定的字符串")
            if not selected.stock_id.ne("").all() or "signal_month" not in selected:
                raise ValueError("缺股票标识或信号月份")
            entry_col = "asof_date" if mode == "research" and "asof_date" in selected else "entry_date"
            exit_col = "next_asof_date" if mode == "research" and "next_asof_date" in selected else "exit_date"
            if not {entry_col, exit_col}.issubset(selected):
                raise ValueError("缺独立的收益区间日期")
            dates = {}
            for name in (entry_col, exit_col):
                if not selected[name].str.fullmatch(r"\d{4}-\d{2}-\d{2}").fillna(False).all():
                    raise ValueError("日期必须为YYYY-MM-DD且不能为空")
                dates[name] = pd.to_datetime(selected[name], format="%Y-%m-%d", errors="raise")
            entry, exit = dates[entry_col], dates[exit_col]
            if not entry.lt(exit).all():
                raise ValueError("入场必须早于退出")
            labels = pd.PeriodIndex(selected.return_month, freq="M")
            signals = pd.PeriodIndex(selected.signal_month, freq="M")
            if not (labels.asi8 - signals.asi8 == 1).all():
                raise ValueError("信号到收益必须相邻一个日历月")
            if mode == "research":
                if not entry.dt.strftime("%Y-%m").eq(selected.signal_month).all() or not exit.dt.strftime("%Y-%m").eq(selected.return_month).all():
                    raise ValueError("研究区间与月份不匹配")
            else:
                exits = pd.PeriodIndex(exit.dt.strftime("%Y-%m"), freq="M")
                if not entry.dt.strftime("%Y-%m").eq(selected.return_month).all() or not (exits.asi8-labels.asi8 == 1).all():
                    raise ValueError("执行区间与入场月份标签不匹配")
                if "signal_date" not in selected:
                    raise ValueError("执行版必须有signal_date")
                signal_dates = pd.to_datetime(selected.signal_date, format="%Y-%m-%d", errors="raise")
                if not signal_dates.dt.strftime("%Y-%m").eq(selected.signal_month).all() or not signal_dates.lt(entry).all():
                    raise ValueError("执行必须在信号之后")
            if purpose != "evaluation" and next_start is not None:
                selected = selected[exit.lt(next_start)]
            parts.append(selected)
    if not parts:
        return pd.DataFrame()
    result = pd.concat(parts, ignore_index=True)
    if result.duplicated(["stock_id", "signal_month"]).any():
        raise ValueError("选定时期存在重复主键")
    return result.sort_values(["return_month", "stock_id"]).reset_index(drop=True)
