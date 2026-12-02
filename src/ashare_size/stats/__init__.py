"""研究版描述统计与逐季敏感性诊断模块（正式显著性推断因样本门槛保持未实现）。"""

from .sensitivity import (
    DEFAULT_FACTORS,
    DEFAULT_WINDOWS,
    describe_series,
    monthly_series,
    omit_quarters,
    summarize_sensitivity_dir,
)

__all__ = [
    "DEFAULT_FACTORS",
    "DEFAULT_WINDOWS",
    "describe_series",
    "monthly_series",
    "omit_quarters",
    "summarize_sensitivity_dir",
]
