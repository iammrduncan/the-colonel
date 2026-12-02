"""Tests for Draft 2020-12 JSON Schemas, YAML configs, and training recipe validation."""

from __future__ import annotations

import copy
import unittest

from the_colonel.config import find_repo_root, load_yaml, validate_all_configs
from the_colonel.schemas import validate_all_schemas, validate_instance, validate_json_file
from the_colonel.scraping.registry import filter_sources, load_sources
from the_colonel.training.recipes import estimate_gpu_requirements, validate_training_recipe


class TestSchemasAndConfigs(unittest.TestCase):
    def setUp(self) -> None:
        self.root = find_repo_root()

    def test_all_schemas_valid_draft_2020_12(self) -> None:
        errors = validate_all_schemas(self.root)
        self.assertEqual(errors, [])

    def test_all_yaml_configs_valid(self) -> None:
        errors = validate_all_configs(self.root)
        self.assertEqual(errors, [])

    def test_example_fixtures_conform_to_schemas(self) -> None:
        sub_path = self.root / "data" / "examples" / "sample_call_for_data_submission.json"
        self.assertEqual(validate_json_file(sub_path, "call_for_data_submission", self.root), [])

        for fname in ("baseline_sample.json", "post_trained_sample.json"):
            res_path = self.root / "results" / "examples" / fname
            self.assertEqual(validate_json_file(res_path, "benchmark_result", self.root), [])

    def test_experiment_manifest_schema_valid_and_invalid(self) -> None:
        valid_manifest = {
            "run_id": "run-sft-inkling-2-mini-001",
            "stage": "sft",
            "base_model": "thinkingmachines/Inkling-2-Mini",
            "dataset_refs": ["iamMrDuncan/the-colonel-curated-kernels@v0.1"],
            "framework": "unsloth",
            "algorithm": "sft",
            "gpu_topology": {
                "gpu_model": "NVIDIA H100 80GB SXM",
                "num_nodes": 1,
                "gpus_per_node": 2,
                "verifier_gpus": 0,
            },
            "sandbox_config_ref": "configs/sandbox/verifier.yaml",
            "seed": 42,
            "git_commit": "71c898d",
            "started_at": "2026-12-01T02:00:00Z",
            "artifacts": {
                "checkpoint_uri": "hf://iamMrDuncan/the-colonel-inkling-2-mini-sft",
            },
        }
        self.assertEqual(validate_instance(valid_manifest, "experiment_manifest", self.root), [])

        invalid = copy.deepcopy(valid_manifest)
        invalid["stage"] = "invalid_stage"
        invalid["seed"] = -5
        errs = validate_instance(invalid, "experiment_manifest", self.root)
        self.assertGreaterEqual(len(errs), 2)

    def test_multi_vendor_submission_and_benchmark_schemas(self) -> None:
        submission = {
            "schema_version": "v0.1-draft",
            "id": "cfd-2026-0042-apple-metal",
            "submitted_at": "2026-12-01T05:00:00Z",
            "contributor": {"handle": "hacker1", "license_attestation": True},
            "spdx_license": "MIT",
            "category": "agent_session_trace",
            "target_dsl": "metal",
            "target_hardware": {
                "vendor": "apple",
                "gpu_model": "Apple M4 Max",
                "sm_arch": "apple_m4",
            },
            "payload": {
                "title": "Metal RMSNorm optimization trace",
                "session_trace": "Turn 1: profiled simdgroup reductions...",
            },
            "provenance": {"source_uri": "https://example.org/session/42"},
        }
        self.assertEqual(
            validate_instance(submission, "call_for_data_submission", self.root), []
        )

        bench = {
            "run_id": "multi-hw-apple-m4-001",
            "timestamp": "2026-12-01T05:10:00Z",
            "stage": "rlvr",
            "model_id": "iamMrDuncan/the-colonel-inkling-2-mini",
            "base_model": "thinkingmachines/Inkling-2-Mini",
            "suite": "colonel_multi_hw_bench",
            "hardware": {
                "gpu_model": "Apple M4 Max",
                "sm_arch": "apple_m4",
                "driver": "macOS-15.2",
                "cuda_version": "metal-3.2",
                "count": 1,
            },
            "eval_protocol": {
                "max_turns": 6,
                "samples_k": 1,
                "sampling_mode": "multi_turn",
            },
            "tasks_evaluated": 40,
            "metrics": {"compile_rate": 0.9, "correct_rate": 0.8, "fast_1": 0.6},
            "config_sha256": "a" * 64,
        }
        self.assertEqual(validate_instance(bench, "benchmark_result", self.root), [])

    def test_training_recipe_validation_and_gpu_estimation(self) -> None:
        sft_cfg = load_yaml(self.root / "configs" / "training" / "sft_baseline.yaml")
        rlvr_cfg = load_yaml(self.root / "configs" / "training" / "rlvr_grpo.yaml")

        self.assertEqual(validate_training_recipe(sft_cfg, self.root), [])
        self.assertEqual(validate_training_recipe(rlvr_cfg, self.root), [])

        broken_rlvr = copy.deepcopy(rlvr_cfg)
        broken_rlvr["distributed"]["disaggregated_verifier"] = False
        broken_rlvr["reward"]["hack_penalty"] = 0.0
        broken_errs = validate_training_recipe(broken_rlvr, self.root)
        self.assertTrue(any("disaggregated_verifier" in e for e in broken_errs))
        self.assertTrue(any("hack_penalty" in e for e in broken_errs))

        est_sft = estimate_gpu_requirements(sft_cfg)
        est_rlvr = estimate_gpu_requirements(rlvr_cfg)
        self.assertEqual(est_sft["estimated_params_b"], 26.4)
        self.assertGreater(
            est_rlvr["estimated_cluster_vram_gb"],
            est_sft["estimated_cluster_vram_gb"],
        )
        self.assertEqual(est_rlvr["verifier_gpus"], 4)

    def test_provenance_source_types_and_source_catalog_metadata(self) -> None:
        for src_type in (
            "technical_article",
            "open_docs_or_book",
            "isa_or_hw_spec",
            "course_or_puzzle",
            "arxiv_paper",
            "open_access_paper",
        ):
            rec = {
                "record_id": f"lit-{src_type}-001",
                "source_type": src_type,
                "source_uri": "https://example.org/gpu-optimization-guide",
                "repo": "open-gpu-docs/guide",
                "commit_sha": "a1b2c3d" if src_type != "open_access_paper" else "n/a",
                "file_path": "chapters/tiling.md",
                "spdx_license": "CC-BY-4.0",
                "source_tier": "tier4_literature",
                "collected_at": "2026-12-01T21:40:00Z",
                "content_sha256": "b" * 64,
                "decontaminated": False,
                "corpus_role": "hw_architecture_theory",
            }
            self.assertEqual(validate_instance(rec, "provenance_record", self.root), [])

        bad_rec = {
            "record_id": "lit-invalid-001",
            "source_type": "unregistered_kind",
            "source_uri": "https://example.org/unknown",
            "repo": "example/unknown",
            "commit_sha": "n/a",
            "file_path": "index.txt",
            "spdx_license": "MIT",
            "source_tier": "tier4_literature",
            "collected_at": "2026-12-01T21:40:00Z",
            "content_sha256": "c" * 64,
            "decontaminated": False,
        }
        self.assertTrue(validate_instance(bad_rec, "provenance_record", self.root))

        sources = load_sources(repo_root=self.root)
        by_id = {src.id: src for src in sources}
        self.assertEqual(len(sources), 517)
        self.assertEqual(len(by_id), len(sources), msg="Duplicate source IDs in sources.yaml")
        norm_urls = [src.url.rstrip("/").lower() for src in sources]
        self.assertEqual(len(set(norm_urls)), len(norm_urls), msg="Duplicate URLs in sources.yaml")
        enabled_sources = [src for src in sources if src.enabled]
        self.assertEqual(len(enabled_sources), 417)
        for src in sources:
            self.assertTrue(src.corpus_role, msg=f"Source '{src.id}' missing corpus_role")
            self.assertTrue(src.why_included, msg=f"Source '{src.id}' missing why_included")
        self.assertEqual(by_id["triton-puzzles"].spdx_license, "Apache-2.0")
        for quarantined_id in (
            "gpumode-kernelbook",
            "flashinfer-trace",
            "makora-triton-gpu-latency",
        ):
            self.assertFalse(
                by_id[quarantined_id].enabled,
                msg=f"Quarantined source '{quarantined_id}' must stay disabled",
            )
        self.assertFalse(by_id["axera-pulsar2-wheels"].enabled)
        self.assertFalse(by_id["intel-llvm-sycl"].enabled)
        openreview_sources = [src for src in sources if "openreview.net" in src.url.lower()]
        self.assertEqual(len(openreview_sources), 17)
        for src in openreview_sources:
            self.assertFalse(
                src.enabled,
                msg=f"OpenReview source '{src.id}' must stay enabled: false pending SDK verification",
            )
        for promoted_id in (
            "axdsl-community-tutorial",
            "pulsar2-docs",
            "pulsar2-docs-en",
            "scream-p100",
            "inkwell",
            "tensorfold",
            "project-maya",
            "strata",
            "nvidia-tensorrt-edge-llm",
            "nvidia-hyperflare-inference",
            "prime-rl",
            "flash-attention-v100",
            "xformers",
            "nvidia-fastertransformer",
            "vllm-xpu-kernels",
            "intel-torch-xpu-ops",
            "intel-xpu-backend-for-triton",
            "exllamav3",
            "fla-flash-linear-attention",
            "jax-scaling-book",
            "hf-ultrascale-playbook",
            "riscv-v-spec",
            "paper-mooncake-tos",
        ):
            self.assertTrue(by_id[promoted_id].enabled, msg=f"Expected '{promoted_id}' enabled")
        raw_cfg = load_yaml(self.root / "configs" / "scraping" / "sources.yaml")
        self.assertEqual(raw_cfg["version"], "0.6")
        raw_sources = raw_cfg["sources"]
        for item in raw_sources:
            url = item["url"]
            if item["kind"] in ("github_repo", "hf_dataset") or url.startswith(
                ("https://github.com/", "https://gitlab.com/", "https://huggingface.co/")
            ):
                sha = item.get("commit_sha", "")
                self.assertRegex(
                    sha,
                    r"^[0-9a-f]{40}$",
                    msg=f"Source '{item['id']}' missing valid 40-char pinned commit_sha",
                )
        project_cfg = load_yaml(self.root / "configs" / "project.yaml")
        hw_tiers = project_cfg["target_hardware_tiers"]
        self.assertTrue(
            any(t["sm_arch"] == "sm_70" for t in hw_tiers["nvidia_compact_and_legacy"])
        )
        self.assertTrue(any(t["sm_arch"] == "xe2_xpu" for t in hw_tiers["intel_xpu"]))
        self.assertTrue(any(t["sm_arch"] == "ax8860_axdsl" for t in hw_tiers["edge_npu"]))
        prod_kernels = filter_sources(sources, corpus_role="production_kernels")
        self.assertTrue(any(s.id == "flash-attention" for s in prod_kernels))
        courses = filter_sources(sources, kind="course_or_puzzle")
        self.assertTrue(any(s.id == "gpu-puzzles" for s in courses))
        isa_specs = filter_sources(sources, kind="isa_or_hw_spec")
        self.assertEqual(len(isa_specs), 5)
        self.assertEqual(by_id["khronos-vulkan-docs"].kind, "isa_or_hw_spec")
        oa_papers = filter_sources(sources, kind="open_access_paper")
        self.assertEqual(len(oa_papers), 23)

    def test_eval_suite_failure_analysis_guardrails(self) -> None:
        suite_cfg = load_yaml(self.root / "configs" / "eval" / "suite.yaml")
        fa = suite_cfg.get("failure_analysis", {})
        self.assertEqual(fa.get("tool"), "nvidia/autofa")
        self.assertEqual(fa.get("execution_mode"), "external_sidecar")
        self.assertIs(fa.get("online_verifier"), False)
        self.assertIs(fa.get("allow_agent_outputs_in_training_data"), False)


if __name__ == "__main__":
    unittest.main()
