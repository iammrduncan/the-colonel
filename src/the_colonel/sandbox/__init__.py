"""Execution sandbox static anti-reward-hacking policy and RLVR reward shaping."""

from __future__ import annotations

from the_colonel.sandbox.policy import (
    StaticAnalysisReport,
    Violation,
    load_verifier_policy,
    scan_python_kernel,
)
from the_colonel.sandbox.reward import RewardBreakdown, compute_kernel_reward

__all__ = [
    "RewardBreakdown",
    "StaticAnalysisReport",
    "Violation",
    "compute_kernel_reward",
    "load_verifier_policy",
    "scan_python_kernel",
]
