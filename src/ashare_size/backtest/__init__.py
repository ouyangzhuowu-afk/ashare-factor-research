"""离线教学回测、时期隔离读取器、研究版评价与模拟成本账本。"""

from .cost_ledger import RebalanceResult, rebalance
from .demo import DemoResult, read_calendar, read_panel, run_demo
from .period_reader import PHASES, check_final_release, read_phase_csv, spec_digest, validate_periods
from .pipeline import (
    ALLOWED_PHASES,
    FACTORS,
    WINDOW,
    calendar_from_panel,
    diagnose,
    evaluate_window,
    lf_sha256,
    load_periods,
    render_report,
    write_window_csv,
)
from .research import evaluate_research

__all__ = [
    "ALLOWED_PHASES",
    "DemoResult",
    "FACTORS",
    "PHASES",
    "RebalanceResult",
    "WINDOW",
    "calendar_from_panel",
    "check_final_release",
    "diagnose",
    "evaluate_research",
    "evaluate_window",
    "lf_sha256",
    "load_periods",
    "read_calendar",
    "read_panel",
    "read_phase_csv",
    "rebalance",
    "render_report",
    "run_demo",
    "spec_digest",
    "validate_periods",
    "write_window_csv",
]
