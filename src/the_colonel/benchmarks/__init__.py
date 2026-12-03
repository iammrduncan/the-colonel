"""Kernel and inference benchmark metrics, roofline ceilings, and result comparisons."""

from __future__ import annotations

from the_colonel.benchmarks.ceiling import (
    RooflineSpec,
    SpeculativeMode,
    compute_ceiling_utilization,
    compute_decode_ceiling,
    compute_kv_stream_gb,
    compute_prefill_ceiling,
    load_roofline_spec,
    render_roofline_markdown,
)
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
    "RooflineSpec",
    "SpeculativeMode",
    "compare_results",
    "compute_ceiling_utilization",
    "compute_correct_at_k",
    "compute_decode_ceiling",
    "compute_fast_p",
    "compute_geomean_speedup",
    "compute_kv_stream_gb",
    "compute_prefill_ceiling",
    "load_benchmark_result",
    "load_roofline_spec",
    "render_comparison_markdown",
    "render_roofline_markdown",
    "summarize_kernel_outcomes",
]
