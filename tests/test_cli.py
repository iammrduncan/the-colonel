"""CLI integration tests for ``the_colonel.cli``."""

from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from the_colonel.cli import main
from the_colonel.config import find_repo_root


class TestCLI(unittest.TestCase):
    def setUp(self) -> None:
        self.root = find_repo_root()

    def _run_cli(self, argv: list[str]) -> tuple[int, str, str]:
        stdout = io.StringIO()
        stderr = io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = main(argv)
        return code, stdout.getvalue(), stderr.getvalue()

    def test_doctor_command(self) -> None:
        code, out, _ = self._run_cli(["doctor"])
        self.assertEqual(code, 0)
        self.assertIn("Environment Doctor", out)
        self.assertIn("yaml: OK", out)
        self.assertIn("jsonschema: OK", out)

    def test_validate_command(self) -> None:
        code, out, err = self._run_cli(["validate"])
        self.assertEqual(code, 0, msg=f"validate stderr:\n{err}\nstdout:\n{out}")
        self.assertIn("All validation checks passed.", out)

    def test_status_with_temp_phases_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p_dir = Path(tmp)
            (p_dir / "01-high-level-plan.md").write_text(
                "---\n"
                "id: phase-01\n"
                "number: 1\n"
                "title: High-Level Plan\n"
                "slug: high-level-plan\n"
                "status: in_progress\n"
                "depends_on: []\n"
                "outputs:\n"
                "  - docs/high-level-plan.md\n"
                "---\n\n"
                "- [x] Done item\n"
                "- [ ] Open item\n",
                encoding="utf-8",
            )
            code, out, _ = self._run_cli(["status", "--phases-dir", str(p_dir)])
            self.assertEqual(code, 0)
            self.assertIn("phase-01", out)
            self.assertIn("1/2", out)

    def test_scrape_dry_run(self) -> None:
        code, out, err = self._run_cli(["scrape", "--dry-run"])
        self.assertEqual(code, 0, msg=err)
        self.assertIn("flash-attention", out)
        self.assertIn("call-for-data-community", out)
        self.assertIn("SPDX audit passed", out)

    def test_ingest_example_fixture_and_export_jsonl(self) -> None:
        fixture = self.root / "data" / "examples" / "sample_call_for_data_submission.json"
        with tempfile.TemporaryDirectory() as tmp:
            out_jsonl = Path(tmp) / "prov.jsonl"
            code, out, err = self._run_cli(["ingest", str(fixture), "--output", str(out_jsonl)])
            self.assertEqual(code, 0, msg=err)
            self.assertIn("accepted=1, rejected=0", out)
            lines = out_jsonl.read_text(encoding="utf-8").strip().splitlines()
            self.assertEqual(len(lines), 1)
            rec = json.loads(lines[0])
            self.assertEqual(rec["source_type"], "call_for_data")

    def test_prep_dry_run(self) -> None:
        code, out, err = self._run_cli(["prep", "--dry-run"])
        self.assertEqual(code, 0, msg=err)
        self.assertIn("license_gate", out)
        self.assertIn("decontamination", out)

    def test_train_dry_run_sft_and_rlvr(self) -> None:
        for rel in ("configs/training/sft_baseline.yaml", "configs/training/rlvr_grpo.yaml"):
            code, out, err = self._run_cli(["train", "--config", str(self.root / rel), "--dry-run"])
            self.assertEqual(code, 0, msg=err)
            self.assertIn("Training recipe and sandbox policy validated.", out)

    def test_bench_and_eval_commands(self) -> None:
        base = str(self.root / "results" / "examples" / "baseline_sample.json")
        cand = str(self.root / "results" / "examples" / "post_trained_sample.json")

        code_b, out_b, err_b = self._run_cli(["bench", "--baseline", base, "--candidate", cand])
        self.assertEqual(code_b, 0, msg=err_b)
        self.assertIn("SYNTHETIC FIXTURE", out_b.upper())
        self.assertIn("fast_1", out_b)

        code_e, out_e, err_e = self._run_cli(["eval", "--baseline", base, "--candidate", cand])
        self.assertEqual(code_e, 0, msg=err_e)
        self.assertIn("Evaluation Gate Verdict: PASS", out_e)

        code_strict, out_strict, _ = self._run_cli(
            ["eval", "--baseline", base, "--candidate", cand, "--strict-release"]
        )
        self.assertEqual(code_strict, 1)
        self.assertIn("Evaluation Gate Verdict: FAIL", out_strict)

    def test_publish_audit_and_model_card(self) -> None:
        code_a, out_a, err_a = self._run_cli(["publish", "--audit"])
        self.assertEqual(code_a, 0, msg=err_a)
        self.assertIn("OSAID 1.0", out_a)
        self.assertIn("PASS", out_a)

        code_c, out_c, err_c = self._run_cli(["publish", "--render-model-card"])
        self.assertEqual(code_c, 0, msg=err_c)
        self.assertIn("license: apache-2.0", out_c)


if __name__ == "__main__":
    unittest.main()
