---
id: phase-07
number: 7
title: Post-Training Runs (SFT + Multi-Turn RLVR)
slug: post-training-runs
status: planned
depends_on:
  - phase-05
  - phase-06
outputs:
  - results/manifests/
  - docs/phases/07-post-training-runs.md
---

# Phase 07: Post-Training Runs (SFT + Multi-Turn RLVR)

## Objective

Execute disciplined, reproducible SFT cold-start and multi-turn RLVR training campaigns—starting with the **8B fast-iteration pilot** to validate learning dynamics and reward shaping before scaling to the **32B/30B-A3B flagship**—while logging complete `experiment_manifest` records and publishing sanitized RLVR trajectory logs.

## Scope & Non-Goals

- **In Scope:**
  - **Stage 1 (8B Pilot SFT → RLVR):** Full SFT cold-start followed by multi-turn RLVR (Dr. GRPO / DAPO) on the pilot model to validate compile-rate lift, speedup progression, turn-efficiency, and anti-reward-hacking integrity.
  - **Stage 2 (Ablations on 8B):** Controlled comparisons answering [`RQ1`–`RQ5`](../research-directive.md#4-core-research-questions--falsifiable-hypotheses) (e.g., SFT-only vs SFT+RLVR, single-turn vs multi-turn RLVR, static-only vs community+diff data mix).
  - **Stage 3 (Flagship 32B/30B-A3B SFT → RLVR):** Scaling the winning pilot recipe to the flagship Apache-2.0 base model with checkpoint saves at regular intervals.
  - Exporting sanitized RLVR rollout trajectories (`<org>/the-colonel-rlvr-trajectories`) and schema-validated `experiment_manifest` files for every official run.
- **Non-Goals:**
  - Changing benchmark definitions mid-run or peeking at held-out test benchmarks for hyperparameter selection (use strictly held-out validation splits only!).
  - Public model weight release before Phase 08/09 gates pass.

## Inputs & Dependencies

- [Phase 05: Data Prep, Synthetic Traces & HF Datasets](./05-data-prep.md) (pinned HF dataset revisions)
- [Phase 06: Post-Training Pipeline & Disaggregated Sandbox](./06-post-training-pipeline.md) (red-teamed verifier pool & smoke-tested recipes)
- GPU compute allocation (pilot `1×8 H100/H200`, flagship `2–4×8 H100/H200` + dedicated verification GPUs)

## Detailed Workstreams & Checklist

- [ ] Pin exact dataset revisions, git commit SHA, random seeds, and config hashes in `results/manifests/` before launching any run.
- [ ] Run **8B Pilot SFT cold-start**; verify validation loss, compile rate, and correctness lift over untrained 8B base on the internal validation split.
- [ ] Run **8B Pilot Multi-Turn RLVR** (Stage A compile/correctness curriculum → Stage B speedup vs Eager & `torch.compile`); monitor reward curves, mean turns-to-solution, response length, KL divergence, and AST banlist trigger rate.
- [ ] Audit random samples of top-scoring and failed RLVR rollouts via manual inspection plus an offline `NVIDIA/AutoFA` sidecar pass (preflight cheat scan + bottom-up detector discovery) to confirm genuine algorithmic optimizations (memory coalescing, shared-memory tiling, fusion, vectorization), diagnose turn/token collapse, and graduate any newly discovered exploit patterns into `src/the_colonel/sandbox/policy.py` (never ingest closed-agent AutoFA outputs into training data per `ADR-0006`).
- [ ] Run key 8B ablation experiments (`SFT-only`, `single-turn RLVR`, `multi-turn Dr. GRPO/DAPO`) to inform the flagship recipe and Phase 10 paper.
- [ ] Clear the **Pilot-to-Flagship Go/No-Go Gate**, then execute **Flagship 32B/30B-A3B SFT cold-start** and **Multi-Turn RLVR**, archiving checkpoints and complete `experiment_manifest` JSONs.
- [ ] Sanitize and package RLVR rollout trajectories (prompts, turns, compiler errors, timing rewards, judge flags) for public release (`<org>/the-colonel-rlvr-trajectories`).

## Concrete Deliverables & Artifact Paths

- `results/manifests/<run_id>.json` (one schema-valid `schemas/experiment_manifest.schema.json` per pilot, ablation, and flagship run)
- Saved BF16 checkpoints (SFT + best RLVR checkpoints for 8B and flagship tracks in object storage / cluster staging)
- Manual + offline `NVIDIA/AutoFA` top-rollout kernel inspection report (verifying zero undetected reward hacks and documenting any new `policy.py` detectors)
- Packaged `<org>/the-colonel-rlvr-trajectories` Parquet dataset ready for Hugging Face upload

## Verification & Exit Gate

- Every official run has a valid `schemas/experiment_manifest.schema.json` with pinned `git_commit`, `dataset_refs`, `seed`, `gpu_topology`, and `sandbox_config_ref`.
- Manual audit of the top 25 highest-speedup RLVR kernels confirms **0 reward hacks** and authentic kernel optimization techniques.
- 8B pilot demonstrates positive held-out validation `fast_1` and compile-rate improvements over both base and SFT-only before flagship GPU hours are spent.
- Flagship SFT and RLVR checkpoints load cleanly into `vLLM`/`SGLang` and pass basic inference sanity checks.

## Risks & Open Questions

- **Entropy Collapse / Length Explosion:** Multi-turn RLVR can drift into repetitive verbose reasoning or repetitive trivial edits; watch entropy and length metrics continuously and trigger early checkpoint rollback if collapse appears.
- **Preemptible / Spot Node Interruptions:** Ensure automated checkpoint resumption and deterministic dataloader state across node restarts.

## Recommended Interactive Skill(s)

- **`colonel-training-ops`** — Monitor training telemetry, enforce pilot-to-flagship gates, audit top rollouts for reward hacking, and log `experiment_manifest` artifacts.
