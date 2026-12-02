---
name: colonel-training-ops
description: >-
  Orchestrates interactive post-training setup and run operations for Phases 6
  and 7 of The Colonel: base model and GPU topology sizing, SFT cold-start
  (configs/training/sft_baseline.yaml), multi-turn RLVR with GRPO/Dr. GRPO/DAPO
  (configs/training/rlvr_grpo.yaml), disaggregated execution sandbox configuration
  (configs/sandbox/verifier.yaml), anti-reward-hacking audits, and experiment
  manifest validation. Use when configuring, dry-running, auditing, or debugging
  SFT or RLVR post-training pipelines.
---

# Colonel Training Ops

Guide Phases 6 (`docs/phases/06-post-training-pipeline.md`) and 7 (`docs/phases/07-post-training-runs.md`) interactively from base-model & GPU sizing through SFT cold-start and multi-turn RLVR, with **zero tolerance for unisolated kernel execution or silent reward hacking**.

## When to Use (and When to Hand Off)

- **Use this skill** when sizing base models and GPU pools (8B fast-iteration vs 32B flagship), configuring or validating `configs/training/sft_baseline.yaml` and `configs/training/rlvr_grpo.yaml`, hardening `configs/sandbox/verifier.yaml`, auditing reward functions/AST banlists, or logging runs with `schemas/experiment_manifest.schema.json`.
- **Hand off instead** when curating/decontaminating training data (`colonel-data-curator`), running formal pre-vs-post benchmark comparisons (`colonel-eval-harness`), or resolving high-level framework/algorithm decisions (`colonel-rubber-duck`).

## Interactive Protocol

Never launch or sign off on a post-training recipe without verifying disaggregated sandbox isolation, anti-reward-hacking rules, and exact GPU/VRAM sizing with the user.

### Step 1 — Inspect Training & Sandbox Readiness
Run dry-run recipe checks and host diagnostics first:
```bash
PYTHONPATH=src python3 -m the_colonel doctor
PYTHONPATH=src python3 -m the_colonel train --config configs/training/sft_baseline.yaml --dry-run
PYTHONPATH=src python3 -m the_colonel train --config configs/training/rlvr_grpo.yaml --dry-run
PYTHONPATH=src python3 -m the_colonel validate
```
Read `configs/training/sft_baseline.yaml`, `configs/training/rlvr_grpo.yaml`, and `configs/sandbox/verifier.yaml`.

### Step 2 — Scope the Training Stage & Hardware Constraints (Check-In #1)
Ask the user to confirm:
1. **Active Stage**: (a) SFT cold-start recipe, (b) Multi-turn RLVR recipe (GRPO / Dr. GRPO / DAPO), (c) Disaggregated execution sandbox & anti-reward-hacking audit, or (d) Experiment manifest & smoke-run launch plan.
2. **Base Model Track**: Confirm Apache-2.0 base checkpoint (e.g., 8B fast-iteration track vs 32B flagship track — Qwen3 / Qwen3-Coder / QwQ-32B).
3. **Available Hardware Pool**: Exact training GPU nodes (e.g., 1–4× 8×H100 80GB / 8×H200 141GB) AND **separate verification GPU pool** matching target SM architectures (H100 SM90a, B200 SM100, DGX Spark, L40S SM89, or legacy P100 SM60).

### Step 3 — Challenge Risky Assumptions & Run Anti-Reward-Hacking Audit
Before modifying any recipe, challenge these failure modes explicitly:
- **Colocation Hazard**: If training GPUs and candidate kernel execution GPUs are shared, **push back hard** — untrusted CUDA kernels trigger sticky context errors, illegal memory access, and OOMs that kill multi-node training jobs. Enforce disaggregated workers (`configs/sandbox/verifier.yaml`).
- **Reward Hacking Audit**: Read [references/reward-hacking-checklist.md](./references/reward-hacking-checklist.md) and walk the user through all 6 attack classes (static AST bypasses, async timing cheats, output caching/aliasing, input mutation, reference leakage, reward shaping collapse). Verify `src/the_colonel/sandbox/policy.py` and `reward.py` match `configs/sandbox/verifier.yaml`. On Phase 06 smoke runs and Phase 07 RLVR rollouts, pair manual top-rollout inspection with an optional offline **`NVIDIA/AutoFA`** sidecar pass (`configs/eval/suite.yaml` → `failure_analysis`) for preflight cheat screening and Model-vs-Harness-vs-Grader triage; graduate newly caught exploit patterns into `policy.py`, and never ingest closed-agent AutoFA prose into training data (`ADR-0006`).
- **Multi-Turn RLVR Stability**: Check `max_turns` (compiler + profiler feedback loop), loss normalization (**Dr. GRPO** constant-length normalization to prevent long-CoT length bias), **DAPO** clip-higher / dynamic sampling, and tiered reward calibration (`hack_penalty (-1.0) < compile_fail (0.0) < compile_pass (0.1) < correct_pass (0.3) + clipped speedup bonus`).
- **Pre-Training Baseline Guard**: Confirm Phase 8 baseline benchmarks (`results/*.json`) are captured for the exact base checkpoint *before* claiming post-training lift!

### Step 4 — Apply Config & Manifest Updates (Check-In #2)
Present a compact diff summary (model, dataset refs + commit SHAs, parallelism FSDP2/ZeRO-3, batch/seq-len, LR/KL/clip knobs, sandbox isolation flags, estimated VRAM & GPU-hours) and ask the user to approve before editing:
1. Update `configs/training/sft_baseline.yaml`, `configs/training/rlvr_grpo.yaml`, and/or `configs/sandbox/verifier.yaml`.
2. Draft or validate the run's `schemas/experiment_manifest.schema.json` record (pinning `run_id`, `stage`, `base_model`, `dataset_refs`, `framework`, `algorithm`, `gpu_topology`, `sandbox_config_ref`, `seed`, `git_commit`, `started_at`, `artifacts`).
3. Define a mandatory **smoke-test gate** (e.g., 50–100 SFT steps or 10–20 RLVR rollout steps with intentional reward-hack adversarial probes injected into the verifier) before approving a full run.

### Step 5 — Validate & Hand Off
Re-run `train --dry-run` and `bash scripts/check.sh`. When a training checkpoint finishes, hand off directly to `colonel-eval-harness` to run constant-harness pre-vs-post evaluation and coding regression gates.

## Concrete Repo Touchpoints

- **Training & Sandbox Configs**: `configs/training/sft_baseline.yaml`, `configs/training/rlvr_grpo.yaml`, `configs/sandbox/verifier.yaml`
- **Schema**: `schemas/experiment_manifest.schema.json`
- **Core Python Modules**: `src/the_colonel/training/recipes.py`, `src/the_colonel/sandbox/policy.py`, `src/the_colonel/sandbox/reward.py`
- **Phase Docs**: `docs/phases/06-post-training-pipeline.md`, `docs/phases/07-post-training-runs.md`
- **CLI Commands**:
  - `PYTHONPATH=src python3 -m the_colonel doctor`
  - `PYTHONPATH=src python3 -m the_colonel train --config configs/training/sft_baseline.yaml --dry-run`
  - `PYTHONPATH=src python3 -m the_colonel train --config configs/training/rlvr_grpo.yaml --dry-run`
  - `PYTHONPATH=src python3 -m the_colonel validate`
- **Progressive Disclosure Reference**: [references/reward-hacking-checklist.md](./references/reward-hacking-checklist.md)

## Verification & Exit Criteria

1. Both SFT and RLVR configs pass `the_colonel train --config <path> --dry-run` with explicit disaggregated sandbox references.
2. Every item in [references/reward-hacking-checklist.md](./references/reward-hacking-checklist.md) is audited against `configs/sandbox/verifier.yaml` and `src/the_colonel/sandbox/policy.py` (with unit tests passing in `tests/test_sandbox_and_rewards.py`).
3. Every launched run has a valid `schemas/experiment_manifest.schema.json` artifact pinning dataset revisions, git commit, seed, and sandbox hash.
4. Full verification gate passes:
   ```bash
   PYTHONPATH=src python3 -m unittest tests/test_sandbox_and_rewards.py -v
   bash scripts/check.sh
   ```
