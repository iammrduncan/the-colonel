"""Kernel benchmark metrics: ``fast_p``, ``correct@k``, and geometric mean speedup."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class KernelTaskOutcome:
    """Single task evaluation outcome from a kernel benchmark harness."""

    task_id: str
    compiled: bool
    correct: bool
    speedup_eager: float | None = None
    speedup_compile: float | None = None


def compute_fast_p(
    outcomes: Sequence[KernelTaskOutcome],
    threshold: float,
    *,
    baseline: str = "eager",
) -> float:
    """Compute KernelBench ``fast_p``: fraction of tasks correct AND strictly faster than ``p``.

    For ``threshold == 0.0``, any correct task with positive speedup (or missing timing) counts,
    matching the convention that ``fast_0`` equals correctness rate.
    """
    if not outcomes:
        return 0.0
    if baseline not in {"eager", "compile"}:
        raise ValueError("baseline must be 'eager' or 'compile'")

    hits = 0
    for item in outcomes:
        if not (item.compiled and item.correct):
            continue
        speedup = item.speedup_eager if baseline == "eager" else item.speedup_compile
        if threshold == 0.0:
            if speedup is None or speedup > 0.0:
                hits += 1
        elif speedup is not None and speedup > threshold:
            hits += 1
    return hits / len(outcomes)


def compute_correct_at_k(n: int, c: int, k: int) -> float:
    """Unbiased ``correct@k`` / ``pass@k`` estimator: ``1 - C(n-c, k) / C(n, k)``."""
    if n < 1 or k < 1 or k > n:
        raise ValueError(f"Invalid parameters for correct@k: n={n}, c={c}, k={k}")
    if c < 0 or c > n:
        raise ValueError(f"Correct count c={c} must be in [0, {n}]")
    if n - c < k:
        return 1.0
    return 1.0 - (math.comb(n - c, k) / math.comb(n, k))


def compute_geomean_speedup(speedups: Sequence[float]) -> float:
    """Compute geometric mean over strictly positive speedup ratios."""
    if not speedups:
        return 0.0
    log_sum = 0.0
    for val in speedups:
        if val <= 0.0:
            raise ValueError(f"Speedup ratios must be strictly positive, got {val}")
        log_sum += math.log(val)
    return math.exp(log_sum / len(speedups))


def summarize_kernel_outcomes(outcomes: Sequence[KernelTaskOutcome]) -> dict[str, float]:
    """Aggregate task outcomes into standard ``benchmark_result.schema.json`` kernel metrics."""
    total = len(outcomes)
    if total == 0:
        return {
            "compile_rate": 0.0,
            "correct_rate": 0.0,
            "fast_0": 0.0,
            "fast_1": 0.0,
            "fast_1_5": 0.0,
            "fast_2": 0.0,
        }

    compiled_count = sum(1 for o in outcomes if o.compiled)
    correct_count = sum(1 for o in outcomes if o.compiled and o.correct)

    eager_speedups = [
        o.speedup_eager
        for o in outcomes
        if o.compiled and o.correct and o.speedup_eager is not None and o.speedup_eager > 0
    ]
    compile_speedups = [
        o.speedup_compile
        for o in outcomes
        if o.compiled and o.correct and o.speedup_compile is not None and o.speedup_compile > 0
    ]

    summary: dict[str, float] = {
        "compile_rate": round(compiled_count / total, 4),
        "correct_rate": round(correct_count / total, 4),
        "fast_0": round(compute_fast_p(outcomes, 0.0), 4),
        "fast_1": round(compute_fast_p(outcomes, 1.0), 4),
        "fast_1_5": round(compute_fast_p(outcomes, 1.5), 4),
        "fast_2": round(compute_fast_p(outcomes, 2.0), 4),
    }
    if eager_speedups:
        summary["geomean_speedup_eager"] = round(compute_geomean_speedup(eager_speedups), 4)
    if compile_speedups:
        summary["geomean_speedup_compile"] = round(compute_geomean_speedup(compile_speedups), 4)
    return summary
