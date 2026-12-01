"""Kernel and inference benchmark metrics and baseline-vs-candidate comparisons."""

from __future__ import annotations

from the_colonel.benchmarks.compare import (
    METRIC_SPECS,
    compare_results,
    load_benchmark_result,
    render_comparison_markdown,
)
from the_colonel.benchmarks.metrics import (
    KernelTaskOutcome,
    compute_correct_at_k,
    compute_fast_p,
    compute_geomean_speedup,
    summarize_kernel_outcomes,
)

__all__ = [
    "KernelTaskOutcome",
    "METRIC_SPECS",
    "compare_results",
    "compute_correct_at_k",
    "compute_fast_p",
    "compute_geomean_speedup",
    "load_benchmark_result",
    "render_comparison_markdown",
    "summarize_kernel_outcomes",
]
