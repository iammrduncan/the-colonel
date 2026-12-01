"""Tests for SPDX gating, call-for-data ingest, decontamination, cards, and OSAID audit."""

from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path

import yaml

from the_colonel.config import find_repo_root, get_spdx_allowlist
from the_colonel.data_prep.dataset_card import render_dataset_card
from the_colonel.data_prep.decontamination import DecontaminationIndex, exact_deduplicate
from the_colonel.data_prep.pipeline import load_pipeline_plan, validate_pipeline_plan
from the_colonel.phases import parse_frontmatter
from the_colonel.publishing.cards import render_model_card
from the_colonel.publishing.osaid import audit_osaid_readiness
from the_colonel.scraping.call_for_data import ingest_file
from the_colonel.scraping.registry import audit_sources, filter_sources, load_sources
from the_colonel.scraping.spdx import audit_licenses, is_allowed_spdx


class TestDataPrepAndPublishing(unittest.TestCase):
    def setUp(self) -> None:
        self.root = find_repo_root()

    def test_spdx_allowlist_and_source_registry(self) -> None:
        allowlist = get_spdx_allowlist(self.root)
        self.assertTrue(is_allowed_spdx("Apache-2.0", allowlist))
        self.assertTrue(is_allowed_spdx("MIT", allowlist))
        self.assertFalse(is_allowed_spdx("GPL-3.0-only", allowlist))
        self.assertFalse(is_allowed_spdx("Proprietary", allowlist))
        self.assertFalse(is_allowed_spdx(None, allowlist))

        summary = audit_licenses(
            [
                {"id": "ok-1", "spdx_license": "Apache-2.0"},
                {"id": "bad-1", "spdx_license": "GPL-3.0-only"},
            ],
            allowlist=allowlist,
        )
        self.assertEqual(summary["accepted"], 1)
        self.assertEqual(summary["rejected_count"], 1)

        sources = load_sources(repo_root=self.root)
        self.assertGreaterEqual(len(sources), 10)
        self.assertEqual(audit_sources(sources, allowlist=allowlist), [])
        triton_sources = filter_sources(sources, dsl="triton")
        self.assertGreaterEqual(len(triton_sources), 3)

    def test_call_for_data_jsonl_ingest_accepts_valid_and_rejects_bad_spdx(self) -> None:
        sample_path = self.root / "data" / "examples" / "sample_call_for_data_submission.json"
        valid_obj = json.loads(sample_path.read_text(encoding="utf-8"))
        bad_obj = copy.deepcopy(valid_obj)
        bad_obj["id"] = "cfd-2026-9999-gpl-reject"
        bad_obj["spdx_license"] = "GPL-3.0-only"

        with tempfile.TemporaryDirectory() as tmp:
            jsonl_path = Path(tmp) / "batch.jsonl"
            jsonl_path.write_text(
                json.dumps(valid_obj) + "\n" + json.dumps(bad_obj) + "\n",
                encoding="utf-8",
            )
            result = ingest_file(jsonl_path, repo_root=self.root)
            self.assertEqual(result["total"], 2)
            self.assertEqual(result["accepted"], 1)
            self.assertEqual(result["rejected"], 1)
            self.assertEqual(result["provenance_records"][0]["record_id"], f"cfd:{valid_obj['id']}")
            self.assertEqual(result["errors"][0]["id"], "cfd-2026-9999-gpl-reject")

    def test_exact_dedup_and_ngram_decontamination(self) -> None:
        records = [
            {"id": "r1", "code": "def foo(x):\n    return x * 2\n"},
            {"id": "r2", "code": "def foo(x):   return x * 2"},  # whitespace duplicate
            {"id": "r3", "code": "def bar(y):\n    return y + 1\n"},
        ]
        deduped, dropped = exact_deduplicate(records)
        self.assertEqual(dropped, 1)
        self.assertEqual([r["id"] for r in deduped], ["r1", "r3"])

        bench_snippet = (
            "def fused_flash_attention_reference_impl(q, k, v, scale_factor, causal_mask): "
            "scores = torch.matmul(q, k.transpose(-2, -1)) * scale_factor; "
            "probs = torch.softmax(scores, dim=-1); return torch.matmul(probs, v)"
        )
        index = DecontaminationIndex(ngram_size=8, min_overlap_ratio=0.2)
        index.add_benchmark_item("KernelBench", bench_snippet)

        exact_hit = index.check(bench_snippet)
        self.assertTrue(exact_hit.contaminated)
        self.assertEqual(exact_hit.reason, "exact_hash_match")

        partial_leak = (
            "# wrapped candidate\n"
            "def custom_attn(q, k, v, scale_factor, causal_mask): "
            "scores = torch.matmul(q, k.transpose(-2, -1)) * scale_factor; "
            "probs = torch.softmax(scores, dim=-1); return torch.matmul(probs, v)\n"
        )
        ngram_hit = index.check(partial_leak)
        self.assertTrue(ngram_hit.contaminated)
        self.assertIn("KernelBench", ngram_hit.matched_benchmarks)

        clean_kernel = (
            "import triton\n"
            "@triton.jit\n"
            "def vector_scale(ptr, alpha, n, BLOCK: tl.constexpr):\n"
            "    idx = tl.program_id(0) * BLOCK + tl.arange(0, BLOCK)\n"
            "    tl.store(ptr + idx, tl.load(ptr + idx) * alpha, mask=idx < n)\n"
        )
        clean_res = index.check(clean_kernel)
        self.assertFalse(clean_res.contaminated)

    def test_pipeline_validation(self) -> None:
        plan = load_pipeline_plan(repo_root=self.root)
        self.assertEqual(validate_pipeline_plan(plan, repo_root=self.root), [])

        bad_plan = copy.deepcopy(plan)
        bad_plan["stages"] = list(reversed(bad_plan["stages"]))
        errs = validate_pipeline_plan(bad_plan, repo_root=self.root)
        self.assertTrue(any("license_gate" in e for e in errs))

    def test_dataset_card_model_card_and_osaid_audit(self) -> None:
        ds_card = render_dataset_card(
            "iamMrDuncan/the-colonel-curated-kernels",
            "Curated GPU kernels.",
            source_repos=["Dao-AILab/flash-attention"],
            decontaminated_against=["KernelBench", "TritonBench"],
            row_count=42000,
        )
        ds_meta, _ = parse_frontmatter(ds_card)
        assert ds_meta is not None
        self.assertEqual(ds_meta["license"], "apache-2.0")
        self.assertIn("KernelBench", ds_card)

        bench_fixture = json.loads(
            (self.root / "results" / "examples" / "post_trained_sample.json").read_text(
                encoding="utf-8"
            )
        )
        mdl_card = render_model_card(
            "iamMrDuncan/the-colonel-8b",
            "Qwen/Qwen3-8B",
            datasets=["iamMrDuncan/the-colonel-curated-kernels"],
            benchmark_results=[bench_fixture],
        )
        mdl_meta, _ = parse_frontmatter(mdl_card)
        assert mdl_meta is not None
        self.assertEqual(mdl_meta["license"], "apache-2.0")
        self.assertIn("model-index", mdl_meta)
        # Ensure YAML round-trips cleanly
        self.assertIsInstance(yaml.safe_load(yaml.safe_dump(mdl_meta)), dict)

        audit = audit_osaid_readiness(self.root)
        self.assertTrue(audit["passed"], msg=str(audit["checks"]))


if __name__ == "__main__":
    unittest.main()
