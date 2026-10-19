"""P03 小样本真实试取；原始返回入 data/raw，失败与审计入 reports。"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import uuid

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
STOCKS = (("000001", "sz"), ("000002", "sz"), ("603777", "sh"))
START, END = "20171201", "20180331"
DOC_URL = "https://akshare.akfamily.xyz/data/stock/stock.html"
SCHEMAS = {
    "stock_zh_a_hist": {
        "columns": ["日期", "股票代码", "开盘", "收盘", "最高", "最低", "成交量", "成交额", "振幅", "涨跌幅", "涨跌额", "换手率"],
        "date": "日期", "close": "收盘", "volume": "成交量", "amount": "成交额",
        "units": {"收盘": "元/股或复权尺度", "成交量": "手", "成交额": "元", "换手率": "%"},
    },
    "stock_zh_a_daily": {
        "columns": ["date", "open", "high", "low", "close", "volume", "amount", "outstanding_share", "turnover"],
        "date": "date", "close": "close", "volume": "volume", "amount": "amount",
        "units": {"close": "元/股或复权尺度", "volume": "股", "amount": "元", "outstanding_share": "股（流动股本）", "turnover": "比例"},
    },
}


def request_plan():
    """名单与期间预先固定，不按试取结果或收益选择股票。"""
    plan = []
    for stock_id, exchange in STOCKS:
        for endpoint in SCHEMAS:
            for adjust in ("", "hfq"):
                params = {"symbol": stock_id if endpoint.endswith("hist") else exchange + stock_id,
                          "start_date": START, "end_date": END, "adjust": adjust}
                if endpoint == "stock_zh_a_hist":
                    params.update(period="daily", timeout=10)
                plan.append({"endpoint": endpoint, "stock_id": stock_id, "params": params})
        plan.append({"endpoint": "stock_individual_info_em", "stock_id": stock_id,
                     "params": {"symbol": stock_id, "timeout": 10}})
    return plan


def audit_frame(frame, endpoint):
    """只审计实际返回；字段未知、缺失或非正数不自动补齐。"""
    result = {"rows": len(frame), "columns": list(frame.columns),
              "dtypes": {str(k): str(v) for k, v in frame.dtypes.items()}, "issues": []}
    if frame.empty:
        result["issues"].append("empty_response")
        return result
    if endpoint == "stock_individual_info_em":
        if not {"item", "value"}.issubset(frame.columns):
            result["issues"].append("missing_info_fields")
            return result
        items = frame.set_index("item")["value"]
        raw = str(items.get("上市时间", ""))
        date = pd.to_datetime(raw, format="%Y%m%d", errors="coerce")
        result["listing_date"] = None if pd.isna(date) else date.strftime("%Y-%m-%d")
        if result["listing_date"] is None:
            result["issues"].append("listing_date_missing_or_invalid")
        result["current_cap_usable_for_history"] = False
        return result
    schema = SCHEMAS[endpoint]
    result["missing_columns"] = sorted(set(schema["columns"]) - set(frame.columns))
    result["extra_columns"] = sorted(set(frame.columns) - set(schema["columns"]))
    result["documented_units"] = schema["units"]
    result["historical_market_cap_columns"] = [str(c) for c in frame.columns if "市值" in str(c) or "market_cap" in str(c).lower()]
    if result["missing_columns"]:
        result["issues"].append("schema_mismatch")
        return result
    dates = pd.to_datetime(frame[schema["date"]], format="ISO8601", errors="coerce")
    result["invalid_dates"] = int(dates.isna().sum())
    result["duplicate_dates"] = int(dates.duplicated().sum())
    result["out_of_range_dates"] = int(((dates < pd.Timestamp(START)) | (dates > pd.Timestamp(END))).sum())
    result["first_date"], result["last_date"] = str(dates.min().date()), str(dates.max().date())
    result["month_rows"] = {str(k): int(v) for k, v in dates.dt.to_period("M").value_counts().sort_index().items()}
    result["missing_months"] = sorted(set(str(m) for m in pd.period_range(START, END, freq="M")) - set(result["month_rows"]))
    if result["missing_months"]:
        result["issues"].append("missing_months")
    for field in (schema["close"], schema["volume"], schema["amount"]):
        values = pd.to_numeric(frame[field], errors="coerce")
        bad = ~np.isfinite(values) | (values <= 0 if field == schema["close"] else values < 0)
        if bad.any():
            result["issues"].append(f"invalid_numeric:{field}:{int(bad.sum())}")
    if "股票代码" in frame:
        result["stock_codes"] = sorted(frame["股票代码"].astype(str).unique().tolist())
    if endpoint == "stock_zh_a_daily":
        shares = pd.to_numeric(frame["outstanding_share"], errors="coerce")
        volume = pd.to_numeric(frame["volume"], errors="coerce")
        turnover = pd.to_numeric(frame["turnover"], errors="coerce")
        valid = np.isfinite(shares) & (shares > 0) & np.isfinite(volume) & np.isfinite(turnover)
        result["invalid_shares"] = int((~np.isfinite(shares) | (shares <= 0)).sum())
        ordered = pd.DataFrame({"date": dates, "shares": shares}).sort_values("date")
        result["share_changes"] = int((ordered["shares"].diff().notna() & ordered["shares"].diff().ne(0)).sum())
        result["turnover_identity_bad"] = int((~np.isclose(volume[valid] / shares[valid], turnover[valid], rtol=1e-6, atol=1e-10)).sum())
        result["cap_type_candidate"] = "float"
        if result["invalid_shares"] or result["turnover_identity_bad"]:
            result["issues"].append("share_or_turnover_invalid")
    for name in ("invalid_dates", "duplicate_dates", "out_of_range_dates"):
        if result[name]:
            result["issues"].append(name)
    return result


def worker(request, path):
    """独立子进程调用 AKShare，原样保存返回列，禁止虚构补位。"""
    import akshare as ak
    from importlib import metadata
    endpoint = request["endpoint"]
    if endpoint not in {*SCHEMAS, "stock_individual_info_em"}:
        raise ValueError("不支持的试取接口")
    frame = getattr(ak, endpoint)(**request["params"])
    if not isinstance(frame, pd.DataFrame):
        raise TypeError("接口未返回 DataFrame")
    frame.to_csv(path, index=False, encoding="utf-8")
    audit = audit_frame(frame, endpoint)
    if endpoint == "stock_zh_a_hist" and audit.get("stock_codes") != [request["stock_id"]]:
        audit["issues"].append("stock_code_mismatch")
    result = {"audit": audit, "akshare_version": metadata.version("akshare"),
              "raw_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    print(json.dumps(result, ensure_ascii=False))


def collect(request, path, timeout):
    """每次请求有硬超时；崩溃、空表、字段异常与网络失败分开记录。"""
    try:
        probe = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--worker",
                                json.dumps(request), "--raw-file", str(path)],
                               capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"status": "timeout", "error": f"request exceeded {timeout} seconds"}
    if probe.returncode:
        return {"status": "failed", "returncode": probe.returncode, "error": probe.stderr[-3000:]}
    try:
        result = json.loads(probe.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {"status": "failed", "error": "worker result is not valid JSON"}
    result["status"] = "passed_checks" if not result["audit"]["issues"] else "audit_failed"
    return result


def audit_pair(raw, adjusted, eastmoney=None):
    """同日比对原价/复权价与股本，跨来源量价差异只记录，不填补。"""
    left, right = raw.copy(), adjusted.copy()
    for frame in (left, right):
        frame["date"] = pd.to_datetime(frame["date"], format="ISO8601", errors="raise")
        if frame["date"].duplicated().any():
            raise ValueError("重复日期不能配对")
    joined = left.merge(right, on="date", how="outer", suffixes=("_raw", "_hfq"), indicator=True)
    common = joined[joined["_merge"] == "both"]
    if common.empty:
        raise ValueError("原价与调整价没有共同日期")
    shares_equal = np.isclose(common["outstanding_share_raw"], common["outstanding_share_hfq"], rtol=0, atol=1e-6)
    cap = common["close_raw"] * common["outstanding_share_raw"]
    if not (np.isfinite(cap) & (cap > 0)).all():
        raise ValueError("非正或缺失的流通市值候选值")
    inverse_ok = np.allclose(cap / common["close_raw"], common["outstanding_share_raw"])
    result = {"common_dates": len(common), "unpaired_dates": int((joined["_merge"] != "both").sum()),
              "shares_mismatch_dates": int((~shares_equal).sum()), "cap_type": "float",
              "cap_inverse_check": bool(inverse_ok), "formal_panel_ready": False}
    if eastmoney is not None:
        east = eastmoney.rename(columns={"日期": "date", "收盘": "east_close", "成交量": "east_volume"}).copy()
        east["date"] = pd.to_datetime(east["date"], format="ISO8601", errors="raise")
        if east["date"].duplicated().any():
            raise ValueError("跨来源重复日期")
        comparison = left.merge(east, on="date", how="inner")
        result["cross_source"] = {"common_dates": len(comparison),
            "raw_close_mismatch": int((~np.isclose(comparison["close"], comparison["east_close"], rtol=0, atol=0.011)).sum()),
            "volume_hands_to_shares_mismatch": int((~np.isclose(comparison["volume"], comparison["east_volume"] * 100, rtol=1e-4, atol=100)).sum())}
    return result


def audit_snapshot(raw_dir, records):
    """从本次真实返回重放配对审计，同时核对原始文件摘要。"""
    frames, changes = {}, {}
    for index, record in enumerate(records):
        if record["status"] != "passed_checks":
            continue
        path = raw_dir / f"{index:02d}_{record['stock_id']}_{record['endpoint']}.csv"
        if hashlib.sha256(path.read_bytes()).hexdigest() != record["raw_sha256"]:
            raise ValueError(f"原始文件摘要不符：{path.name}")
        key = (record["stock_id"], record["endpoint"], record["params"].get("adjust", ""))
        frames[key] = pd.read_csv(path, dtype={"股票代码": str})
        changes[key] = record["audit"].get("share_changes")
    pairs = {}
    for stock_id, _ in STOCKS:
        raw = frames.get((stock_id, "stock_zh_a_daily", ""))
        adjusted = frames.get((stock_id, "stock_zh_a_daily", "hfq"))
        if raw is None or adjusted is None:
            pairs[stock_id] = {"status": "not_acquired"}
            continue
        pairs[stock_id] = audit_pair(raw, adjusted, frames.get((stock_id, "stock_zh_a_hist", "")))
        pairs[stock_id]["share_changes"] = changes[(stock_id, "stock_zh_a_daily", "")]
    return {"pairs": pairs, "formal_panel_ready": False,
            "listing_dates": "requires_separate_evidence", "historical_st": "not_obtained",
            "delisted_coverage": "not_obtained", "calendar": "not_obtained"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeout", type=float, default=20)
    parser.add_argument("--audit-only", help="仅重放已有快照，不再请求网络")
    parser.add_argument("--worker", help=argparse.SUPPRESS)
    parser.add_argument("--raw-file", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        worker(json.loads(args.worker), args.raw_file)
        return 0
    if args.audit_only:
        if Path(args.audit_only).name != args.audit_only or not args.audit_only.startswith("P03-"):
            parser.error("audit-only 必须使用本项目生成的快照编号")
        directory = ROOT / "reports" / args.audit_only
        records = [json.loads(line) for line in (directory / "requests.jsonl").read_text(encoding="utf-8").splitlines()]
        result = audit_snapshot(ROOT / "data/raw" / args.audit_only, records)
        (directory / "pair_audit.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    if not 1 <= args.timeout <= 60:
        parser.error("timeout 必须在 1 至 60 秒之间")
    snapshot = "P03-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]
    raw_dir, report_dir = ROOT / "data/raw" / snapshot, ROOT / "reports" / snapshot
    raw_dir.mkdir(parents=True)
    report_dir.mkdir(parents=True)
    plan, records = request_plan(), []
    (report_dir / "request_plan.json").write_text(json.dumps({"snapshot_id": snapshot, "doc_url": DOC_URL, "requests": plan}, ensure_ascii=False, indent=2), encoding="utf-8")
    for index, request in enumerate(plan):
        path = raw_dir / f"{index:02d}_{request['stock_id']}_{request['endpoint']}.csv"
        record = {**request, "snapshot_id": snapshot, "requested_at": datetime.now(timezone.utc).isoformat(),
                  **collect(request, path, args.timeout)}
        records.append(record)
        with (report_dir / "requests.jsonl").open("a", encoding="utf-8") as file:
            file.write(json.dumps(record, ensure_ascii=False) + "\n")
        print(f"{index+1}/{len(plan)} {request['stock_id']} {request['endpoint']} {request['params'].get('adjust', 'info')!r}: {record['status']}", flush=True)
    summary = {"snapshot_id": snapshot, "requests": len(records),
               "passed_checks": sum(r["status"] == "passed_checks" for r in records),
               "data_ready_for_panel": False, "historical_st": "not_obtained", "delisted_coverage": "not_obtained",
               "decision": "P03 人工核验完成前不生成正式面板；当前市值不得用于历史。"}
    (report_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    paired = audit_snapshot(raw_dir, records)
    (report_dir / "pair_audit.json").write_text(json.dumps(paired, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if summary["passed_checks"] == len(records) else 1


if __name__ == "__main__":
    raise SystemExit(main())
