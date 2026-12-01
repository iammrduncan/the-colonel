"""Baseline vs post-trained benchmark comparison and Markdown table generator."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from the_colonel.schemas import validate_instance


@dataclass(frozen=True)
class MetricSpec:
    """Display and optimization direction metadata for a benchmark metric."""

    key: str
    label: str
    higher_is_better: bool
    fmt: str  # "pct", "ratio", "ms", "tok_s"


METRIC_SPECS: tuple[MetricSpec, ...] = (
    MetricSpec("compile_rate", "Compile Rate", True, "pct"),
    MetricSpec("correct_rate", "Correct Rate", True, "pct"),
    MetricSpec("fast_0", "fast_0", True, "pct"),
    MetricSpec("fast_1", "fast_1", True, "pct"),
    MetricSpec("fast_1_5", "fast_1.5", True, "pct"),
    MetricSpec("fast_2", "fast_2", True, "pct"),
    MetricSpec("geomean_speedup_eager", "Geomean Speedup (Eager)", True, "ratio"),
    MetricSpec("geomean_speedup_compile", "Geomean Speedup (Compile)", True, "ratio"),
    MetricSpec("ttft_ms_p50", "TTFT p50 (ms)", False, "ms"),
    MetricSpec("tpot_ms_p50", "TPOT p50 (ms)", False, "ms"),
    MetricSpec("throughput_tok_s", "Throughput (tok/s)", True, "tok_s"),
    MetricSpec("pass_at_1", "Coding pass@1", True, "pct"),
)


def load_benchmark_result(
    path: Path,
    repo_root: Path | None = None,
) -> tuple[dict[str, Any], list[str]]:
    """Load and schema-validate a ``benchmark_result`` JSON artifact."""
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        return {}, [f"{path}: expected JSON object"]
    errors = validate_instance(data, "benchmark_result", repo_root=repo_root)
    return data, errors


def _format_value(value: float, fmt: str) -> str:
    if fmt == "pct":
        return f"{value * 100:.1f}%"
    if fmt == "ratio":
        return f"{value:.2f}x"
    if fmt == "ms":
        return f"{value:.1f} ms"
    return f"{value:.1f}"


def _format_delta(delta: float, fmt: str) -> str:
    sign = "+" if delta >= 0 else ""
    if fmt == "pct":
        return f"{sign}{delta * 100:.1f} pp"
    if fmt == "ratio":
        return f"{sign}{delta:.2f}x"
    if fmt == "ms":
        return f"{sign}{delta:.1f} ms"
    return f"{sign}{delta:.1f}"


def compare_results(
    baseline: dict[str, Any],
    candidate: dict[str, Any],
) -> list[dict[str, Any]]:
    """Compute metric-by-metric deltas between baseline and candidate results."""
    b_metrics = baseline.get("metrics", {})
    c_metrics = candidate.get("metrics", {})
    rows: list[dict[str, Any]] = []

    for spec in METRIC_SPECS:
        b_val = b_metrics.get(spec.key)
        c_val = c_metrics.get(spec.key)
        if b_val is None or c_val is None:
            continue
        b_f = float(b_val)
        c_f = float(c_val)
        delta = c_f - b_f
        improved = delta > 0 if spec.higher_is_better else delta < 0
        rel_pct = ((delta / b_f) * 100.0) if b_f != 0 else 0.0
        rows.append(
            {
                "key": spec.key,
                "label": spec.label,
                "fmt": spec.fmt,
                "higher_is_better": spec.higher_is_better,
                "baseline": b_f,
                "candidate": c_f,
                "delta": delta,
                "rel_pct": rel_pct,
                "improved": improved,
            }
        )
    return rows


def render_comparison_markdown(
    baseline: dict[str, Any],
    candidate: dict[str, Any],
) -> str:
    """Render a publication-ready Markdown delta table comparing baseline vs candidate."""
    rows = compare_results(baseline, candidate)
    is_synthetic = bool(baseline.get("synthetic_fixture") or candidate.get("synthetic_fixture"))
    hw = candidate.get("hardware", {})

    lines: list[str] = []
    if is_synthetic:
        lines.append("> **NOTE**: Synthetic fixture data — for pipeline & CLI verification only.")
        lines.append("")

    base_line = (
        f"- **Baseline**: `{baseline.get('model_id')}` "
        f"(`{baseline.get('stage')}`, run `{baseline.get('run_id')}`)"
    )
    cand_line = (
        f"- **Candidate**: `{candidate.get('model_id')}` "
        f"(`{candidate.get('stage')}`, run `{candidate.get('run_id')}`)"
    )
    hw_line = (
        f"- **Hardware**: `{hw.get('count', '?')}x {hw.get('gpu_model', '?')}` "
        f"(`{hw.get('sm_arch', '?')}`, CUDA `{hw.get('cuda_version', '?')}`)"
    )
    lines.extend(
        [
            f"### Benchmark Comparison (`{candidate.get('suite')}`)",
            "",
            base_line,
            cand_line,
            hw_line,
            f"- **Tasks Evaluated**: `{candidate.get('tasks_evaluated')}`",
            "",
            "| Metric | Baseline | Candidate | Delta | Status |",
            "|---|---:|---:|---:|---|",
        ]
    )

    for row in rows:
        if row["improved"]:
            status = "improved"
        elif row["delta"] == 0:
            status = "unchanged"
        else:
            status = "regressed"
        lines.append(
            f"| {row['label']} | {_format_value(row['baseline'], row['fmt'])} | "
            f"{_format_value(row['candidate'], row['fmt'])} | "
            f"{_format_delta(row['delta'], row['fmt'])} | {status} |"
        )

    return "\n".join(lines)
