"""Draw draft report figures from the committed research summary only."""
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "reports/W2-panel-eval-2018-2024/summary.json"
OUT = ROOT / "reports/B_WEEK4_FIGURES"
FACTORS = ("reversal_20", "momentum_120_20", "low_vol_20", "size_score_float")
LABELS = ("Reversal", "Momentum", "Low volatility", "Float size")
PHASES = (("validation", "2022 validation", 12),
          ("stability", "2023-2024 stability", 24))
FOOTER = ("DRAFT | Ten preselected surviving stocks | Descriptive, before costs\n"
          "Research month-end returns; not execution results. No 2025 evaluation.")


def main():
    # Normalize text newlines so Windows and Linux share one source checksum.
    raw = SOURCE.read_text(encoding="utf-8").encode("utf-8")
    summary = json.loads(raw)
    if (summary.get("source") != "REAL"
            or summary.get("final_test_performance_computed") is not False
            or summary.get("research_not_execution") is not True
            or summary.get("costs_not_applied") is not True
            or summary.get("window_return_months") != {"start": "2018-01", "end": "2024-12"}
            or set(summary["phases"]) != {"development", "validation", "stability"}):
        raise ValueError("Unexpected input scope: use the approved 2018-2024 research summary")
    for factor in FACTORS:
        if summary["phases"]["development"][factor]["status"] != "blocked":
            raise ValueError("Development status changed; review the report before drawing")
    points = []
    for phase, _, months in PHASES:
        for factor in FACTORS:
            row = summary["phases"][phase][factor]
            if row["status"] != "completed" or row["months"] != months:
                raise ValueError(f"Unexpected sample coverage: {phase}/{factor}")
            point = dict(phase=phase, factor=factor, months=months,
                         q5_terminal_nav=row["terminal_nav"]["Q5"],
                         benchmark_terminal_nav=row["terminal_nav"]["BENCHMARK"],
                         mean_monthly_spread=row["mean_monthly_q5_minus_q1"],
                         mean_rank_ic=row["mean_rank_ic"])
            if not all(np.isfinite(point[k]) for k in
                       ("q5_terminal_nav", "benchmark_terminal_nav",
                        "mean_monthly_spread", "mean_rank_ic")):
                raise ValueError("Missing metrics must not be drawn as zero")
            points.append(point)
    OUT.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "svg.hashsalt": "quant-draft-report-v1", "svg.fonttype": "none"})
    fig, axes = plt.subplots(1, 2, figsize=(12, 5), sharey=True)
    x = np.arange(len(FACTORS))
    for ax, (phase, label, months) in zip(axes, PHASES):
        rows = [p for p in points if p["phase"] == phase]
        for shift, key, legend, color in (
                (-.19, "q5_terminal_nav", "Q5", "#236192"),
                (.19, "benchmark_terminal_nav", "Same-pool benchmark", "#b2b9bf")):
            bars = ax.bar(x + shift, [p[key] for p in rows], width=.36,
                          label=legend, color=color)
            ax.bar_label(bars, fmt="%.3f", fontsize=8, padding=3)
        ax.axhline(1, color="#555555", linestyle="--", linewidth=.8)
        ax.set(title=f"{label} ({months} months)", xticks=x, xticklabels=LABELS,
               ylim=(0, 1.8))
        ax.tick_params(axis="x", labelrotation=12)
        ax.legend(fontsize=8)
    axes[0].set_ylabel("Terminal NAV (each phase starts at 1)")
    fig.suptitle("Research Q5 and factor-specific same-pool benchmark")
    fig.text(.5, .025, FOOTER, ha="center", fontsize=9)
    fig.tight_layout(rect=(0, .13, 1, .93))
    save(fig, "terminal_nav")

    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    for ax, key, title, multiplier in (
            (axes[0], "mean_monthly_spread", "Mean monthly Q5 - Q1 (percentage points)", 100),
            (axes[1], "mean_rank_ic", "Mean monthly Rank IC (correlation)", 1)):
        for shift, color, (phase, label, _) in zip(
                (-.19, .19), ("#236192", "#d17c35"), PHASES):
            rows = [p for p in points if p["phase"] == phase]
            bars = ax.bar(x + shift, [p[key] * multiplier for p in rows],
                          width=.36, label=label, color=color)
            ax.bar_label(bars, fmt="%.3f", fontsize=8, padding=3)
        ax.axhline(0, color="#555555", linewidth=.8)
        ax.set(title=title, xticks=x, xticklabels=LABELS)
        ax.tick_params(axis="x", labelrotation=12)
        ax.margins(y=.25)
        ax.legend(fontsize=8)
    fig.suptitle("All four factors retained; phase comparisons are descriptive")
    fig.text(.5, .025, FOOTER + "\nSpread is not a traded long-short NAV; no significance tests.",
             ha="center", fontsize=9)
    fig.tight_layout(rect=(0, .17, 1, .93))
    save(fig, "spread_and_ic")
    manifest = {"source": SOURCE.relative_to(ROOT).as_posix(),
                "source_sha256": hashlib.sha256(raw).hexdigest(),
                "source_hash_semantics": "UTF-8 text with LF newlines",
                "panel_sha256": summary["panel_sha256"],
                "status": "draft_pending_peer_review_and_joint_display_scope",
                "source_kind": "REAL_RESEARCH_NOT_EXECUTION",
                "development": "blocked_not_plotted",
                "final_test_performance_computed": False,
                "costs_applied": False, "formal_inference_run": False,
                "points": points}
    (OUT / "figure_values.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Draft figures: {OUT}; eight phase/factor rows copied from source")


def save(fig, name):
    fig.savefig(OUT / f"{name}.svg", metadata={"Date": None})
    fig.savefig(OUT / f"{name}.png", dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    main()
