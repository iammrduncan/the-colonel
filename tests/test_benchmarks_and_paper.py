"""Tests for kernel benchmark metrics, regression gates, and paper LaTeX export."""

from __future__ import annotations

import copy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from the_colonel.benchmarks.ceiling import (
    compute_ceiling_utilization,
    compute_decode_ceiling,
    compute_kv_stream_gb,
    compute_prefill_ceiling,
    load_roofline_spec,
    render_roofline_markdown,
)
from the_colonel.benchmarks.compare import (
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
from the_colonel.config import find_repo_root
from the_colonel.eval.gate import evaluate_regression_gate, load_eval_suite_config


class TestBenchmarksAndPaper(unittest.TestCase):
    def setUp(self) -> None:
        self.root = find_repo_root()
        self.baseline, _ = load_benchmark_result(
            self.root / "results" / "examples" / "baseline_sample.json", self.root
        )
        self.candidate, _ = load_benchmark_result(
            self.root / "results" / "examples" / "post_trained_sample.json", self.root
        )

    def test_kernel_metrics_math(self) -> None:
        outcomes = [
            KernelTaskOutcome(
                "t1", compiled=True, correct=True, speedup_eager=2.5, speedup_compile=1.6
            ),
            KernelTaskOutcome(
                "t2", compiled=True, correct=True, speedup_eager=1.2, speedup_compile=0.9
            ),
            KernelTaskOutcome(
                "t3", compiled=True, correct=False, speedup_eager=None, speedup_compile=None
            ),
            KernelTaskOutcome(
                "t4", compiled=False, correct=False, speedup_eager=None, speedup_compile=None
            ),
        ]
        self.assertAlmostEqual(compute_fast_p(outcomes, 0.0), 0.5)
        self.assertAlmostEqual(compute_fast_p(outcomes, 1.0), 0.5)
        self.assertAlmostEqual(compute_fast_p(outcomes, 1.5), 0.25)
        self.assertAlmostEqual(compute_fast_p(outcomes, 2.0), 0.25)
        self.assertAlmostEqual(compute_fast_p(outcomes, 1.0, baseline="compile"), 0.25)

        self.assertAlmostEqual(compute_geomean_speedup([1.0, 4.0]), 2.0, places=6)
        self.assertEqual(compute_geomean_speedup([]), 0.0)
        with self.assertRaises(ValueError):
            compute_geomean_speedup([1.2, 0.0])

        self.assertAlmostEqual(compute_correct_at_k(10, 0, 1), 0.0)
        self.assertAlmostEqual(compute_correct_at_k(10, 5, 1), 0.5)
        self.assertAlmostEqual(compute_correct_at_k(10, 10, 5), 1.0)
        self.assertAlmostEqual(compute_correct_at_k(4, 2, 2), 5.0 / 6.0, places=6)

        summary = summarize_kernel_outcomes(outcomes)
        self.assertAlmostEqual(summary["compile_rate"], 0.75)
        self.assertAlmostEqual(summary["correct_rate"], 0.5)
        self.assertGreater(summary["geomean_speedup_eager"], 1.7)

    def test_compare_and_markdown_table(self) -> None:
        rows = compare_results(self.baseline, self.candidate)
        by_key = {r["key"]: r for r in rows}
        self.assertTrue(by_key["fast_1"]["improved"])
        self.assertTrue(by_key["geomean_speedup_eager"]["improved"])
        self.assertFalse(by_key["pass_at_1"]["improved"])

        md = render_comparison_markdown(self.baseline, self.candidate)
        self.assertIn("| Metric | Baseline | Candidate | Delta | Status |", md)
        self.assertIn("fast_1", md)
        self.assertIn("Synthetic fixture data", md)

    def test_regression_gate_pass_and_failures(self) -> None:
        suite_cfg = load_eval_suite_config(repo_root=self.root)
        ok_report = evaluate_regression_gate(self.baseline, self.candidate, suite_config=suite_cfg)
        self.assertTrue(ok_report.passed)
        self.assertTrue(ok_report.warnings)

        # Strict release rejects synthetic fixtures
        strict_report = evaluate_regression_gate(
            self.baseline, self.candidate, suite_config=suite_cfg, allow_synthetic=False
        )
        self.assertFalse(strict_report.passed)

        # Excess coding regression fails guardrail
        regressed = copy.deepcopy(self.candidate)
        regressed["metrics"]["pass_at_1"] = 0.50
        reg_report = evaluate_regression_gate(self.baseline, regressed, suite_config=suite_cfg)
        self.assertFalse(reg_report.passed)
        failed_names = {c.name for c in reg_report.checks if not c.passed}
        self.assertIn("general_coding_guardrail", failed_names)

        # Hardware mismatches across any of the 5 hardware fields fail constant-harness check
        for field, bad_val in (
            ("gpu_model", "NVIDIA Tesla P100 16GB"),
            ("sm_arch", "sm_60"),
            ("driver", "550.90.07"),
            ("cuda_version", "12.4"),
            ("count", 8),
        ):
            with self.subTest(hardware_mismatch=field):
                wrong_hw = copy.deepcopy(self.candidate)
                wrong_hw["hardware"][field] = bad_val
                hw_report = evaluate_regression_gate(
                    self.baseline, wrong_hw, suite_config=suite_cfg
                )
                self.assertFalse(hw_report.passed)
                failed_hw = {c.name for c in hw_report.checks if not c.passed}
                self.assertIn("matching_hardware", failed_hw)

        # Mismatched tasks_evaluated count fails constant-harness check
        wrong_tasks = copy.deepcopy(self.candidate)
        wrong_tasks["tasks_evaluated"] = 200
        tasks_report = evaluate_regression_gate(
            self.baseline, wrong_tasks, suite_config=suite_cfg
        )
        self.assertFalse(tasks_report.passed)
        failed_tasks = {c.name for c in tasks_report.checks if not c.passed}
        self.assertIn("matching_tasks_evaluated", failed_tasks)

    def test_export_tables_script(self) -> None:
        script = self.root / "paper" / "scripts" / "export_tables.py"
        base_path = self.root / "results" / "examples" / "baseline_sample.json"
        cand_path = self.root / "results" / "examples" / "post_trained_sample.json"

        with tempfile.TemporaryDirectory() as tmp:
            out_tex = Path(tmp) / "tables" / "benchmark_comparison.tex"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(script),
                    "--baseline",
                    str(base_path),
                    "--candidate",
                    str(cand_path),
                    "--out",
                    str(out_tex),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            tex = out_tex.read_text(encoding="utf-8")
            self.assertIn(r"\begin{table}[t]", tex)
            self.assertIn(r"\toprule", tex)
            self.assertIn(r"\midrule", tex)
            self.assertIn(r"\bottomrule", tex)
            self.assertIn(r"fast\_1", tex)
            self.assertIn("SYNTHETIC FIXTURE", tex)

    def test_roofline_ceiling_calculator(self) -> None:
        example_path = (
            self.root
            / ".agents"
            / "skills"
            / "colonel-inference-hillclimb"
            / "examples"
            / "ceiling-ornith-b390.json"
        )
        spec = load_roofline_spec(example_path)
        # Worked example: Ornith-1.5-35B-A3B EXL3 4bpw on Arc B390 (~115 GB/s)
        c1_no_spec = compute_decode_ceiling(spec, drafts=0, accept=1.0, context_len=4096, concurrency=1)
        self.assertGreater(c1_no_spec, 65.0)
        self.assertLess(c1_no_spec, 72.0)

        c1_spec1 = compute_decode_ceiling(spec, drafts=1, accept=1.85, context_len=4096, concurrency=1)
        self.assertGreater(c1_spec1, c1_no_spec)

        prefill_256k = compute_prefill_ceiling(spec, context_len=262_144)
        self.assertGreater(prefill_256k, 500.0)
        self.assertLess(prefill_256k, 900.0)

        self.assertAlmostEqual(compute_kv_stream_gb(spec, context_len=262_144), 2.68435456, places=4)
        self.assertAlmostEqual(compute_ceiling_utilization(53.0, 97.0), 0.5464, places=4)

        md = render_roofline_markdown(spec)
        self.assertIn("Decode Ceiling", md)
        self.assertIn("Prefill Ceiling", md)
        self.assertIn("2.68 GB", md)


if __name__ == "__main__":
    unittest.main()
