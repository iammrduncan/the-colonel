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
        self.assertEqual(len(sources), 846)
        self.assertEqual(len(by_id), len(sources), msg="Duplicate source IDs in sources.yaml")
        norm_urls = [src.url.rstrip("/").lower() for src in sources]
        self.assertEqual(len(set(norm_urls)), len(norm_urls), msg="Duplicate URLs in sources.yaml")
        enabled_sources = [src for src in sources if src.enabled]
        self.assertEqual(len(enabled_sources), 704)
        quarantined_ids = (
            "gpumode-kernelbook",
            "flashinfer-trace",
            "makora-triton-gpu-latency",
            "hf-hpc-gpt",
            "hf-gpumode-triton-permissive",
            "edwixx-triton-code-dataset",
        )
        pilot_sources = [
            src for src in sources if not src.enabled and src.id not in quarantined_ids
        ]
        self.assertEqual(len(pilot_sources), 136)
        project_cfg = load_yaml(self.root / "configs" / "project.yaml")
        allowlist = set(project_cfg["spdx_allowlist"])
        for src in sources:
            self.assertTrue(src.corpus_role, msg=f"Source '{src.id}' missing corpus_role")
            self.assertTrue(src.why_included, msg=f"Source '{src.id}' missing why_included")
            if src.id not in quarantined_ids:
                self.assertIn(
                    src.spdx_license,
                    allowlist,
                    msg=f"Non-quarantined source '{src.id}' has non-allowlisted SPDX '{src.spdx_license}'",
                )
        self.assertEqual(by_id["triton-puzzles"].spdx_license, "Apache-2.0")
        for quarantined_id in quarantined_ids:
            self.assertFalse(
                by_id[quarantined_id].enabled,
                msg=f"Quarantined source '{quarantined_id}' must stay disabled",
            )
        self.assertFalse(by_id["axera-pulsar2-wheels"].enabled)
        self.assertEqual(by_id["axera-pulsar2-wheels"].spdx_license, "Apache-2.0")
        self.assertFalse(by_id["rocm-rocwmma-retired"].enabled)
        openreview_sources = [src for src in sources if "openreview.net" in src.url.lower()]
        self.assertEqual(len(openreview_sources), 18)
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
            # Wave 4 promoted existing pilots (6)
            "intel-llvm-sycl",
            "khronos-sycl-docs",
            "rocm-libraries",
            "axera-ax-samples",
            "amd-geak",
            "amd-apex",
            # Wave 4 + Post-Wave-4 flagship adopt additions
            "blake-snc-sm121-kernels",
            "neroued-ninfer",
            "thefullctx-bare-engine",
            "sybil-inference-optimisation-skill",
            "sybil-trellis-serve",
            "sybil-local-ai-registry",
            "sybil-qwen-serve-b70-offload",
            "metalworking-book",
            "rigel-metal4-tensor-kernels",
            "amd-gpu-mr-isa-xml",
            "intel-sycl-tla",
            "intel-syclkittens",
            "book-data-parallel-cpp-2e",
            "axera-axdiffusion-cpp",
            "cuassembler",
            "v100-skinny",
            "hf-guychuk-kernel-opt-rl",
            "hf-kernix-ncu-dataset",
            "apple-metal-perf",
            "intel-pti-gpu",
        ):
            self.assertTrue(by_id[promoted_id].enabled, msg=f"Expected '{promoted_id}' enabled")
        raw_cfg = load_yaml(self.root / "configs" / "scraping" / "sources.yaml")
        self.assertEqual(raw_cfg["version"], "0.7.2")
        raw_sources = raw_cfg["sources"]
        raw_by_id = {item["id"]: item for item in raw_sources}
        for item in raw_sources:
            url = item["url"]
            if item["kind"] in ("github_repo", "hf_dataset") or url.startswith(
                (
                    "https://github.com/",
                    "https://gitlab.com/",
                    "https://gitlab.freedesktop.org/",
                    "https://huggingface.co/",
                )
            ):
                sha = item.get("commit_sha", "")
                self.assertRegex(
                    sha,
                    r"^[0-9a-f]{40}$",
                    msg=f"Source '{item['id']}' missing valid 40-char pinned commit_sha",
                )
        # Wave 4 promoted pilot glob & SHA regression gates
        self.assertEqual(
            raw_by_id["intel-llvm-sycl"]["commit_sha"],
            "f6ba891684dc55cbcf664ca9bcdb9ced3d137f85",
        )
        self.assertIn("sycl/test-e2e/ESIMD/**/*.cpp", raw_by_id["intel-llvm-sycl"]["include_globs"])
        self.assertIn("third-party/**", raw_by_id["intel-llvm-sycl"]["exclude_globs"])

        self.assertEqual(
            raw_by_id["khronos-sycl-docs"]["commit_sha"],
            "5a5d02217eb6a55fea4472a9397ad6c570f8d528",
        )
        self.assertIn("adoc/**/*.adoc", raw_by_id["khronos-sycl-docs"]["include_globs"])
        for req_excl in (
            "COPYRIGHT.txt",
            "adoc/chapters/copyright-spec.adoc",
            "adoc/fonts/**",
            "**/*.pdf",
        ):
            self.assertIn(req_excl, raw_by_id["khronos-sycl-docs"]["exclude_globs"])

        self.assertEqual(
            raw_by_id["rocm-libraries"]["commit_sha"],
            "63f2afbb81349c1040505c293d03eb51eb137490",
        )
        self.assertEqual(raw_by_id["rocm-libraries"]["spdx_license"], "MIT")
        for req_incl in (
            "projects/rocwmma/library/**",
            "projects/hipblaslt/library/**",
            "projects/rocprim/rocprim/**",
        ):
            self.assertIn(req_incl, raw_by_id["rocm-libraries"]["include_globs"])
        self.assertIn("projects/hipblaslt/deps/**", raw_by_id["rocm-libraries"]["exclude_globs"])

        self.assertEqual(
            raw_by_id["axera-ax-samples"]["commit_sha"],
            "fb48e229fe481901a7b0440aae3565ea8b63ad7d",
        )
        for img_glob in ("**/*.jpg", "**/*.jpeg", "**/*.png"):
            self.assertIn(img_glob, raw_by_id["axera-ax-samples"]["exclude_globs"])

        self.assertIn("**/*.pt", raw_by_id["amd-geak"]["exclude_globs"])
        self.assertIn(
            "prompts/claude_code_gptoss20b_full_pipeline.txt",
            raw_by_id["amd-apex"]["exclude_globs"],
        )

        # Wave 4 critical wheel-level quarantine & pilot rescope gate
        pulsar_wheels = raw_by_id["axera-pulsar2-wheels"]
        self.assertFalse(pulsar_wheels["enabled"])
        self.assertEqual(pulsar_wheels["spdx_license"], "Apache-2.0")
        self.assertIn("9.0/ax_kernels-0.1.0-py3-none-any.whl", pulsar_wheels["exclude_globs"])
        self.assertIn(
            "9.0/sgl_kernel_axera-0.1.0-py3-none-any.whl", pulsar_wheels["exclude_globs"]
        )
        self.assertTrue(
            any("sglang_axera-0.5.18-py3-none-any.whl" in g for g in pulsar_wheels["include_globs"])
        )

        # Wave 4 pilot contamination/SPDX/dedup gates
        self.assertFalse(raw_by_id["exo-cluster"]["enabled"])
        self.assertIn("bench/vendor/**", raw_by_id["exo-cluster"]["exclude_globs"])
        self.assertIn("lgpl-2.1", raw_by_id["bigcode-commitpackft"]["notes"])
        self.assertIn("KernelBench", raw_by_id["hf-bytedance-cudallm-data"]["notes"])
        self.assertIn("transformers", raw_by_id["hf-cuda-agent-ops-6k"]["notes"])
        self.assertIn("b12x", raw_by_id["nvidia-hyperflare-inference"]["notes"])

        hw_tiers = project_cfg["target_hardware_tiers"]
        self.assertTrue(
            any(t["sm_arch"] == "sm_70" for t in hw_tiers["nvidia_compact_and_legacy"])
        )
        self.assertTrue(any(t["sm_arch"] == "xe2_xpu" for t in hw_tiers["intel_xpu"]))
        self.assertTrue(any(t["sm_arch"] == "ax8860_axdsl" for t in hw_tiers["edge_npu"]))
        prod_kernels = filter_sources(sources, corpus_role="production_kernels")
        self.assertTrue(any(s.id == "flash-attention" for s in prod_kernels))
        self.assertEqual(len(filter_sources(sources, corpus_role="debugging_and_agent_traces")), 41)
        self.assertEqual(len(filter_sources(sources, corpus_role="optimization_evolution_diffs")), 28)
        # Strict SPDX / contamination scoping gates for sybil-solutions companion repos
        self.assertIn("qwen3.8-flash-next/b70-offload/**", raw_by_id["sybil-qwen-serve-b70-offload"]["include_globs"])
        self.assertIn("qwen3.8/**", raw_by_id["sybil-qwen-serve-b70-offload"]["exclude_globs"])
        self.assertIn("data/registry/**", raw_by_id["sybil-local-ai-registry"]["exclude_globs"])
        self.assertIn("data/reported/**", raw_by_id["sybil-local-ai-registry"]["exclude_globs"])
        self.assertIn("cuda/csrc/third_party/**", raw_by_id["sybil-trellis-serve"]["exclude_globs"])
        courses = filter_sources(sources, kind="course_or_puzzle")
        self.assertTrue(any(s.id == "gpu-puzzles" for s in courses))
        isa_specs = filter_sources(sources, kind="isa_or_hw_spec")
        self.assertEqual(len(isa_specs), 10)
        self.assertEqual(by_id["khronos-vulkan-docs"].kind, "isa_or_hw_spec")
        oa_papers = filter_sources(sources, kind="open_access_paper")
        self.assertEqual(len(oa_papers), 54)

    def test_eval_suite_failure_analysis_guardrails(self) -> None:
        suite_cfg = load_yaml(self.root / "configs" / "eval" / "suite.yaml")
        fa = suite_cfg.get("failure_analysis", {})
        self.assertEqual(fa.get("tool"), "nvidia/autofa")
        self.assertEqual(fa.get("execution_mode"), "external_sidecar")
        self.assertIs(fa.get("online_verifier"), False)
        self.assertIs(fa.get("allow_agent_outputs_in_training_data"), False)

        hc = suite_cfg.get("serving_hillclimb_protocol", {})
        self.assertIs(hc.get("compute_roofline_ceiling_first"), True)
        self.assertIs(hc.get("interleaved_ab_controls"), True)
        self.assertGreaterEqual(hc.get("min_decode_reps", 0), 6)
        self.assertIs(hc.get("count_tokens_from_usage_stats"), True)
        self.assertIs(hc.get("unified_memory_residency_watchdog"), True)
        self.assertEqual(len(hc.get("lossless_verification_levels", [])), 4)


if __name__ == "__main__":
    unittest.main()
