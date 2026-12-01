"""Tests for Draft 2020-12 JSON Schemas, YAML configs, and training recipe validation."""

from __future__ import annotations

import copy
import unittest

from the_colonel.config import find_repo_root, load_yaml, validate_all_configs
from the_colonel.schemas import validate_all_schemas, validate_instance, validate_json_file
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
            "run_id": "run-sft-qwen3-8b-001",
            "stage": "sft",
            "base_model": "Qwen/Qwen3-8B",
            "dataset_refs": ["iamMrDuncan/the-colonel-curated-kernels@v0.1"],
            "framework": "axolotl",
            "algorithm": "sft",
            "gpu_topology": {
                "gpu_model": "NVIDIA H100 80GB SXM",
                "num_nodes": 1,
                "gpus_per_node": 8,
                "verifier_gpus": 0,
            },
            "sandbox_config_ref": "configs/sandbox/verifier.yaml",
            "seed": 42,
            "git_commit": "16e7ce2",
            "started_at": "2026-12-01T02:00:00Z",
            "artifacts": {
                "checkpoint_uri": "hf://iamMrDuncan/the-colonel-8b-sft",
            },
        }
        self.assertEqual(validate_instance(valid_manifest, "experiment_manifest", self.root), [])

        invalid = copy.deepcopy(valid_manifest)
        invalid["stage"] = "invalid_stage"
        invalid["seed"] = -5
        errs = validate_instance(invalid, "experiment_manifest", self.root)
        self.assertGreaterEqual(len(errs), 2)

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

        est_8b = estimate_gpu_requirements(sft_cfg)
        est_32b = estimate_gpu_requirements(rlvr_cfg, param_billions=32.0)
        self.assertEqual(est_8b["estimated_params_b"], 8.0)
        self.assertGreater(
            est_32b["estimated_cluster_vram_gb"],
            est_8b["estimated_cluster_vram_gb"],
        )
        self.assertEqual(est_32b["verifier_gpus"], 8)


if __name__ == "__main__":
    unittest.main()
