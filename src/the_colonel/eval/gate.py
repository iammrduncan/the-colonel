"""Constant-harness regression gate evaluator for promotion and release decisions."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from the_colonel.config import find_repo_root, load_yaml


@dataclass(frozen=True)
class GateCheck:
    """Single pass/fail gate assertion."""

    name: str
    passed: bool
    detail: str


@dataclass(frozen=True)
class GateReport:
    """Aggregate pass/fail evaluation gate report."""

    passed: bool
    checks: tuple[GateCheck, ...]
    warnings: tuple[str, ...]


def load_eval_suite_config(
    path: Path | None = None,
    repo_root: Path | None = None,
) -> dict[str, Any]:
    """Load ``configs/eval/suite.yaml``."""
    root = repo_root or find_repo_root()
    cfg_path = path if path is not None else (root / "configs" / "eval" / "suite.yaml")
    return load_yaml(cfg_path)


def evaluate_regression_gate(
    baseline: dict[str, Any],
    candidate: dict[str, Any],
    *,
    suite_config: dict[str, Any] | None = None,
    allow_synthetic: bool = True,
) -> GateReport:
    """Evaluate constant-harness invariants, kernel gain targets, and regression bounds."""
    policy = (suite_config or {}).get("gate_policy", {})
    checks: list[GateCheck] = []
    warnings: list[str] = []

    is_synthetic = bool(baseline.get("synthetic_fixture") or candidate.get("synthetic_fixture"))
    if is_synthetic:
        warnings.append(
            "One or both benchmark artifacts are marked synthetic_fixture=true "
            "(not release evidence)."
        )
        if not allow_synthetic:
            checks.append(
                GateCheck(
                    "non_synthetic_evidence",
                    False,
                    "Synthetic fixtures are disallowed under --strict-release.",
                )
            )

    if policy.get("require_matching_suite", True):
        same_suite = baseline.get("suite") == candidate.get("suite")
        checks.append(
            GateCheck(
                "matching_suite",
                same_suite,
                f"baseline={baseline.get('suite')} vs candidate={candidate.get('suite')}",
            )
        )

    if policy.get("require_matching_hardware", True):
        b_hw = baseline.get("hardware", {})
        c_hw = candidate.get("hardware", {})
        hw_fields = ("gpu_model", "sm_arch", "driver", "cuda_version", "count")
        mismatches = [
            f"{k}: {b_hw.get(k)} != {c_hw.get(k)}"
            for k in hw_fields
            if b_hw.get(k) != c_hw.get(k)
        ]
        same_hw = not mismatches
        detail = (
            f"{b_hw.get('count')}x {b_hw.get('gpu_model')} ({b_hw.get('sm_arch')}, "
            f"driver={b_hw.get('driver')}, cuda={b_hw.get('cuda_version')})"
            if same_hw
            else "mismatched hardware fields: " + "; ".join(mismatches)
        )
        checks.append(GateCheck("matching_hardware", same_hw, detail))

    if policy.get("require_matching_tasks_evaluated", True):
        b_tasks = baseline.get("tasks_evaluated")
        c_tasks = candidate.get("tasks_evaluated")
        checks.append(
            GateCheck(
                "matching_tasks_evaluated",
                b_tasks == c_tasks,
                f"baseline={b_tasks} vs candidate={c_tasks}",
            )
        )

    if policy.get("require_matching_config_sha256", True):
        same_cfg = baseline.get("config_sha256") == candidate.get("config_sha256")
        checks.append(
            GateCheck(
                "constant_harness_config_sha256",
                same_cfg,
                f"baseline={str(baseline.get('config_sha256', ''))[:12]} vs "
                f"candidate={str(candidate.get('config_sha256', ''))[:12]}",
            )
        )

    b_m = baseline.get("metrics", {})
    c_m = candidate.get("metrics", {})

    if b_m.get("correct_rate") is not None and c_m.get("correct_rate") is not None:
        max_reg = float(policy.get("max_correctness_regression", 0.0))
        delta = float(c_m["correct_rate"]) - float(b_m["correct_rate"])
        checks.append(
            GateCheck(
                "correctness_non_regression",
                delta >= -max_reg,
                f"delta={delta:+.4f} (max allowed regression={max_reg:.4f})",
            )
        )

    if b_m.get("fast_1") is not None and c_m.get("fast_1") is not None:
        min_gain = float(policy.get("min_fast_1_gain", 0.02))
        delta = float(c_m["fast_1"]) - float(b_m["fast_1"])
        checks.append(
            GateCheck(
                "kernel_fast_1_gain",
                delta >= min_gain,
                f"delta={delta:+.4f} (required >= {min_gain:+.4f})",
            )
        )

    if (
        b_m.get("geomean_speedup_eager") is not None
        and c_m.get("geomean_speedup_eager") is not None
    ):
        min_speedup = float(policy.get("min_geomean_speedup_gain", 0.05))
        delta = float(c_m["geomean_speedup_eager"]) - float(b_m["geomean_speedup_eager"])
        checks.append(
            GateCheck(
                "kernel_geomean_speedup_gain",
                delta >= min_speedup,
                f"delta={delta:+.4f}x (required >= {min_speedup:+.4f}x)",
            )
        )

    if b_m.get("pass_at_1") is not None and c_m.get("pass_at_1") is not None:
        max_coding_reg = float(policy.get("max_pass_at_1_regression", 0.02))
        regression = float(b_m["pass_at_1"]) - float(c_m["pass_at_1"])
        checks.append(
            GateCheck(
                "general_coding_guardrail",
                regression <= max_coding_reg,
                f"pass@1 regression={regression:+.4f} (max allowed={max_coding_reg:.4f})",
            )
        )

    passed = all(c.passed for c in checks)
    return GateReport(passed=passed, checks=tuple(checks), warnings=tuple(warnings))


def format_gate_report(report: GateReport) -> str:
    """Format an evaluation gate report for CLI display."""
    lines = [f"Evaluation Gate Verdict: {'PASS' if report.passed else 'FAIL'}", ""]
    for warn in report.warnings:
        lines.append(f"[WARN] {warn}")
    if report.warnings:
        lines.append("")
    for chk in report.checks:
        marker = "PASS" if chk.passed else "FAIL"
        lines.append(f"- [{marker}] {chk.name}: {chk.detail}")
    return "\n".join(lines)
