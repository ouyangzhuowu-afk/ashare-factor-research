"""统一离线命令行入口：查看项目闸门状态、一键离线验收教学闭环与 2018–2024 研究摘要。"""

from __future__ import annotations

import argparse
import json
import math
import tempfile
from pathlib import Path
from typing import Any

from .backtest.demo import read_calendar, read_panel, run_demo
from .backtest.pipeline import evaluate_window, load_periods
from .stats.sensitivity import summarize_sensitivity_dir


def find_repo_root(start: Path | None = None) -> Path:
    """从包目录向上定位仓库根目录（含 configs/research_periods.json）。"""
    candidate = (start or Path(__file__)).resolve()
    for base in (candidate, *candidate.parents):
        if (base / "configs" / "research_periods.json").is_file():
            return base
    raise FileNotFoundError("未找到仓库根目录（缺少 configs/research_periods.json）")


def project_info(root: Path | None = None) -> dict[str, Any]:
    repo = find_repo_root(root)
    periods = json.loads((repo / "configs" / "research_periods.json").read_text(encoding="utf-8"))
    return {
        "project": "ashare-size",
        "scope": "ten_preselected_stocks_research_prototype",
        "factors": ["reversal_20", "momentum_120_20", "low_vol_20", "size_score_float"],
        "phases": periods["phases"],
        "gate_2025": periods.get("gate_2025"),
        "final_test_released": periods.get("final_test_released"),
        "final_test_prior_exposure": periods.get("final_test_prior_exposure"),
        "reader_enforcement_implemented": periods.get("reader_enforcement_implemented"),
    }


def run_offline_verify(root: Path | None = None) -> dict[str, Any]:
    """端到端离线核验：教学回测闭环 + 2018–2024 真实因子面板摘要与逐季敏感性一致性。"""
    repo = find_repo_root(root)
    config = load_periods(repo / "configs" / "research_periods.json")

    # 1. 教学离线回测核对（Q1 1.157625 / Q5 0.941192）
    demo_panel = read_panel(repo / "tests" / "fixtures" / "demo_monthly.csv")
    demo_cal = read_calendar(repo / "tests" / "fixtures" / "demo_calendar.csv")
    demo_res = run_demo(demo_panel, demo_cal)
    last_nav = demo_res.nav.groupby("group").tail(1).set_index("group")["nav"].to_dict()
    if not (
        math.isclose(last_nav["Q1"], 1.157625, rel_tol=0, abs_tol=1e-9)
        and math.isclose(last_nav["Q5"], 0.941192, rel_tol=0, abs_tol=1e-9)
    ):
        raise AssertionError(f"教学回测末净值偏离预期: {last_nav}")

    # 2. 十股真实因子面板 2018–2024 评价与提交摘要核对（不触碰 2025，不改写仓库文件）
    panel_csv = repo / "reports" / "W2-factor-panel" / "factor_panel.csv"
    committed_summary = json.loads(
        (repo / "reports" / "W2-panel-eval-2018-2024" / "summary.json").read_text(encoding="utf-8")
    )
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        fresh = evaluate_window(panel_csv, config, detail_dir=tmp, repo_root=repo)
        if fresh["phases"] != committed_summary["phases"]:
            raise AssertionError("2018–2024 真实研究评价摘要与已提交 summary.json 不一致")
        if fresh["panel_sha256"] != committed_summary["panel_sha256"]:
            raise AssertionError("LF 归一化后的因子面板哈希与已提交 summary.json 不一致")
        sensitivity = summarize_sensitivity_dir(tmp)

    return {
        "status": "PASS",
        "gate_2025": "closed",
        "final_test_released": False,
        "demo_terminal_nav": {k: round(float(v), 6) for k, v in last_nav.items()},
        "panel_sha256_lf": fresh["panel_sha256"],
        "real_eval_phases": {
            phase: {factor: item["status"] for factor, item in factors.items()}
            for phase, factors in fresh["phases"].items()
        },
        "sensitivity_phases_verified": sorted(sensitivity["phases"].keys()),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="ashare-size",
        description="A股量价因子十股研究原型统一离线 CLI",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("info", help="查看当前研究范围、因子与闸门状态")
    sub.add_parser("verify", help="运行纯离线教学回测、2018–2024 研究摘要与逐季敏感性一致性核验")
    args = parser.parse_args(argv)

    if args.command == "info":
        payload = project_info()
    else:
        payload = run_offline_verify()
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
