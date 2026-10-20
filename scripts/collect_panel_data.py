"""P05 固定十股试取；真实失败保留，当前名单仅用于核对上市日期。"""

import argparse
from datetime import datetime, timezone
import hashlib
from importlib import metadata
import inspect
import json
from pathlib import Path
import subprocess
import sys
import uuid

import pandas as pd

try:
    from scripts.pilot_data import START, END, audit_frame
except ModuleNotFoundError:
    from pilot_data import START, END, audit_frame

ROOT = Path(__file__).resolve().parents[1]
STOCKS = (("000001", "sz"), ("000002", "sz"), ("603777", "sh"),
          ("600000", "sh"), ("600036", "sh"), ("600519", "sh"),
          ("600030", "sh"), ("601318", "sh"), ("000063", "sz"), ("000333", "sz"))
DOCS = ["https://akshare.akfamily.xyz/data/stock/stock.html",
        "https://akshare.akfamily.xyz/data/tool/tool.html"]
REFERENCE_SCHEMAS = {
    "tool_trade_date_hist_sina": ("trade_date",),
    "stock_info_sz_name_code": ("A股代码", "A股上市日期"),
    "stock_info_sh_name_code": ("证券代码", "上市日期"),
    "stock_info_sz_delist": ("证券代码", "上市日期", "终止上市日期"),
    "stock_info_sh_delist": ("公司代码", "上市日期", "暂停上市日期"),
}


def request_plan():
    """请求前冻结名单；公司熟悉度及交易所分布选样，不查看收益。"""
    plan = [
        {"endpoint": "tool_trade_date_hist_sina", "stock_id": "market", "params": {}},
        {"endpoint": "stock_info_sz_name_code", "stock_id": "sz", "params": {"symbol": "A股列表"}},
        {"endpoint": "stock_info_sh_name_code", "stock_id": "sh", "params": {"symbol": "主板A股"}},
        {"endpoint": "stock_info_sz_delist", "stock_id": "sz", "params": {"symbol": "终止上市公司"}},
        {"endpoint": "stock_info_sh_delist", "stock_id": "sh", "params": {"symbol": "全部"}},
    ]
    for stock_id, exchange in STOCKS:
        for adjust in ("", "hfq"):
            plan.append({"endpoint": "stock_zh_a_daily", "stock_id": stock_id,
                         "params": {"symbol": exchange + stock_id, "start_date": START,
                                    "end_date": END, "adjust": adjust}})
    return plan


def audit_reference(frame, endpoint):
    """参考表字段检查不代表历史股票池完整，也不推断未出现股票的状态。"""
    required = REFERENCE_SCHEMAS[endpoint]
    result = {"rows": len(frame), "columns": list(frame.columns), "issues": []}
    if frame.empty:
        result["issues"].append("empty_response")
    if not set(required).issubset(frame.columns):
        result["issues"].append("schema_mismatch")
        return result
    dates = pd.to_datetime(frame[required[-1]], format="ISO8601", errors="coerce")
    if dates.isna().any():
        result["issues"].append("invalid_dates")
    if endpoint == "tool_trade_date_hist_sina":
        if dates.duplicated().any():
            result["issues"].append("duplicate_dates")
        selected = dates[(dates >= pd.Timestamp(START)) & (dates <= pd.Timestamp(END))]
        result["period_rows"] = len(selected)
        result["month_ends"] = {str(k): v.strftime("%Y-%m-%d") for k, v in
                                selected.groupby(selected.dt.to_period("M")).max().items()}
        if len(result["month_ends"]) != 4:
            result["issues"].append("missing_months")
    else:
        codes = frame[required[0]].astype(str)
        if not codes.str.fullmatch(r"[0-9]{6}").all() or codes.duplicated().any():
            result["issues"].append("invalid_or_duplicate_stock_codes")
        result["historical_pool_complete"] = False
        result["current_shares_usable_for_history"] = False
        if endpoint == "stock_info_sh_delist":
            result["date_semantics"] = "upstream_DELIST_DATE_named_暂停上市日期_by_adapter_requires_review"
    return result


def worker(request, path):
    import akshare as ak
    endpoint = request["endpoint"]
    if endpoint not in {*REFERENCE_SCHEMAS, "stock_zh_a_daily"}:
        raise ValueError("不支持的接口")
    function = getattr(ak, endpoint)
    frame = function(**request["params"])
    frame.to_csv(path, index=False, encoding="utf-8")
    if endpoint in REFERENCE_SCHEMAS:
        audit = audit_reference(frame, endpoint)
    else:
        audit = audit_frame(frame, endpoint)
        # 停牌/缺月是面板要披露的覆盖问题；不能据此丢弃整个股票。
        audit["warnings"] = [x for x in audit["issues"] if x == "missing_months"]
        audit["issues"] = [x for x in audit["issues"] if x != "missing_months"]
    print(json.dumps({"audit": audit, "akshare_version": metadata.version("akshare"),
                      "adapter_sha256": hashlib.sha256(inspect.getsource(function).encode()).hexdigest(),
                      "raw_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}, ensure_ascii=False))


def collect(request, path, timeout):
    try:
        result = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--worker",
                                 json.dumps(request), "--raw-file", str(path)],
                                capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"status": "timeout", "error": f"request exceeded {timeout} seconds"}
    if result.returncode:
        return {"status": "failed", "returncode": result.returncode, "error": result.stderr[-2500:]}
    try:
        value = json.loads(result.stdout.strip().splitlines()[-1])
        value["status"] = "passed_checks" if not value["audit"]["issues"] else "audit_failed"
        return value
    except (ValueError, KeyError, IndexError):
        return {"status": "failed", "error": "worker result is not valid audit JSON"}


def snapshot_dirs(snapshot):
    if not snapshot.startswith("P05-") or Path(snapshot).name != snapshot or "\\" in snapshot:
        raise ValueError("需要单层 P05- 快照编号")
    return ROOT / "data/raw" / snapshot, ROOT / "reports" / snapshot


def load_verified(snapshot):
    """仅使用通过字段检查且摘要一致的实际返回，不信任日志中的任意路径。"""
    raw, report = snapshot_dirs(snapshot)
    plan = json.loads((report / "request_plan.json").read_text(encoding="utf-8"))
    if plan["snapshot_id"] != snapshot or plan["requests"] != request_plan():
        raise ValueError("快照计划与固定请求不一致")
    records = [json.loads(s) for s in (report / "requests.jsonl").read_text(encoding="utf-8").splitlines()]
    if len(records) != len(plan["requests"]):
        raise ValueError("请求日志不完整")
    frames = {}
    for i, (request, record) in enumerate(zip(plan["requests"], records)):
        if any(record.get(k) != v for k, v in request.items()) or record.get("snapshot_id") != snapshot:
            raise ValueError("请求日志与计划不一致")
        if record["status"] != "passed_checks":
            continue
        path = raw / f"{i:02d}_{request['stock_id']}_{request['endpoint']}.csv"
        if hashlib.sha256(path.read_bytes()).hexdigest() != record["raw_sha256"]:
            raise ValueError(f"原始文件摘要不符：{path.name}")
        frames[(record["endpoint"], record["stock_id"], record["params"].get("adjust", ""))] = pd.read_csv(
            path, dtype={"A股代码": str, "证券代码": str, "公司代码": str})
    return frames, records


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeout", type=float, default=20)
    parser.add_argument("--worker", help=argparse.SUPPRESS)
    parser.add_argument("--raw-file", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if not 1 <= args.timeout <= 60:
        parser.error("timeout 必须介于 1 和 60 秒")
    if args.worker:
        worker(json.loads(args.worker), Path(args.raw_file))
        return 0
    snapshot = "P05-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]
    raw, report = snapshot_dirs(snapshot)
    raw.mkdir(parents=True)
    report.mkdir(parents=True)
    plan = {"snapshot_id": snapshot, "stock_ids": [s for s, _ in STOCKS], "doc_urls": DOCS,
            "sample_scope": "fixed_process_development_current_survivors_not_historical_universe",
            "start_date": START, "end_date": END, "requests": request_plan()}
    (report / "request_plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    records = []
    for i, request in enumerate(plan["requests"]):
        path = raw / f"{i:02d}_{request['stock_id']}_{request['endpoint']}.csv"
        record = {**request, "snapshot_id": snapshot, "requested_at": datetime.now(timezone.utc).isoformat(),
                  **collect(request, path, args.timeout)}
        records.append(record)
        with (report / "requests.jsonl").open("a", encoding="utf-8") as file:
            file.write(json.dumps(record, ensure_ascii=False) + "\n")
        print(f"{i+1}/25 {request['stock_id']} {request['endpoint']} {request['params'].get('adjust', '')!r}: {record['status']}", flush=True)
    summary = {"snapshot_id": snapshot, "requests": len(records),
               "passed_checks": sum(r["status"] == "passed_checks" for r in records),
               "formal_research_ready": False, "historical_st": "not_obtained"}
    (report / "collection_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if summary["passed_checks"] == len(records) else 1


if __name__ == "__main__":
    raise SystemExit(main())
