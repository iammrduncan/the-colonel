---
id: phase-06
number: 6
title: Post-Training Pipeline & Disaggregated Sandbox
slug: post-training-pipeline
status: planned
depends_on:
  - phase-03
  - phase-05
outputs:
  - configs/training/sft_baseline.yaml
  - configs/training/rlvr_grpo.yaml
  - configs/sandbox/verifier.yaml
  - docs/phases/06-post-training-pipeline.md
---

# Phase 06: Post-Training Pipeline & Disaggregated Sandbox

## Objective

Engineer and stress-test the complete SFT cold-start pipeline, multi-turn RLVR loop (GRPO / Dr. GRPO / DAPO), and **disaggregated, untouchable GPU execution sandbox**—proving zero cheat bypasses and zero training-pool crashes before launching expensive multi-node runs in [Phase 07](./07-post-training-runs.md).

## Scope & Non-Goals

- **In Scope:**
  - Wiring the SFT cold-start pipeline (`Axolotl` or `LLaMA-Factory` + FlashAttention + Liger-Kernel + sequence packing + FSDP2/ZeRO-3) against `configs/training/sft_baseline.yaml`.
  - Wiring the multi-turn RLVR orchestrator (`veRL` or `Prime-RL` + `verifiers`) against `configs/training/rlvr_grpo.yaml` with Dr. GRPO length-normalization / DAPO clip-higher + dynamic sampling and multi-turn compiler/timing feedback (`T = 4..8`).
  - Deploying the **disaggregated verification GPU worker pool** (`configs/sandbox/verifier.yaml`): rootless Podman (`--network=none`, strict cgroup RAM/CPU limits, hard compile/run timeouts), Thermite-style untouchable judge boundary, `src/the_colonel/sandbox/policy.py` static AST banlist, randomized multi-shape/multi-dtype/multi-seed validation, L2 cache flush, explicit `torch.cuda.synchronize()`, and `torch.cuda.Event` median timing.
  - Implementing and red-teaming the tiered reward function (`src/the_colonel/sandbox/reward.py`): `hack_penalty` (`-1.0`) < compile fail (`0.0`) < compiles-only (`0.1`) < correct (`0.3`) + clipped speedup bonus vs Eager & `torch.compile`, discounted by turn.
  - Running an end-to-end 1-node smoke training loop (10–50 steps) logging a schema-valid `schemas/experiment_manifest.schema.json` and exporting sanitized multi-turn rollout traces in an `NVIDIA/AutoFA`-compatible JSONL layout (run strictly as an optional external sidecar per `ADR-0002`, never as an online verifier or core dependency) to catch harness/parser/grader bugs before Phase 07.
- **Non-Goals:**
  - Full-convergence 8B or 32B training runs (Phase 07).
  - Final paper benchmarking (Phase 08).

## Inputs & Dependencies

- [Phase 03: Implementation Research](./03-implementation-research.md) (`ADR-0004`, `ADR-0007`, `ADR-0008`)
- [Phase 05: Data Prep, Synthetic Traces & HF Datasets](./05-data-prep.md) (verified SFT traces & RLVR prompt pools)
- `src/the_colonel/sandbox/{policy.py,reward.py}`, `src/the_colonel/training/recipes.py`, `schemas/experiment_manifest.schema.json`

## Detailed Workstreams & Checklist

- [ ] Validate training and sandbox configs via `PYTHONPATH=src python3 -m the_colonel train --config configs/training/sft_baseline.yaml --dry-run` and `configs/training/rlvr_grpo.yaml --dry-run`.
- [ ] Build and verify the rootless Podman verification worker image (`CUDA`/`Triton`/`PyTorch`/`llama.cpp` toolchain) with `--network=none`, read-only judge harness mount, and non-root execution user.
- [ ] Stand up the disaggregated verifier queue/RPC service on dedicated verification GPUs with automatic worker health checks and sticky-CUDA-error recycling.
- [ ] Execute an adversarial **Anti-Reward-Hacking Red-Team Suite** covering at least 12 exploit classes (monkey-patching `torch`, calling reference ops, output caching, async un-synchronized returns, hardcoded shapes, NaN/Inf masking, file/network exfiltration, infinite loops, OOM bombs, illegal memory access) and verify **100% rejection / containment**.
- [ ] Run an SFT smoke test (100 steps on 8B track) confirming loss decrease, Liger-Kernel + packing throughput, and clean checkpoint resume.
- [ ] Run a multi-turn RLVR smoke test (20 rollout steps on 8B track) verifying async/batched verifier throughput, reward curve stability, KL/entropy telemetry, and automatic emission of `schemas/experiment_manifest.schema.json`.
- [ ] Export smoke-run multi-turn RLVR trajectories in the `NVIDIA/AutoFA`-compatible JSONL adapter format and run an offline `AutoFA` preflight + Model-vs-Harness-vs-Grader triage pass (external `uv` sidecar) to catch Thermite verifier, parser, or reward-harness bugs before Phase 07 compute starts (never feed closed-agent AutoFA prose into training corpora per `ADR-0006`).
- [ ] Capture baseline (untrained base model) reference runs on the exact constant evaluation harness so Phase 07 checkpoints have a live comparison anchor.

## Concrete Deliverables & Artifact Paths

- Finalized `configs/training/sft_baseline.yaml`, `configs/training/rlvr_grpo.yaml`, and `configs/sandbox/verifier.yaml`
- Verifier container recipe and disaggregated worker deployment config (tested on real GPU node)
- Red-team anti-reward-hacking audit log (100% pass)
- Smoke-run `experiment_manifest` JSON validated against `schemas/experiment_manifest.schema.json`

## Verification & Exit Gate

- `colonel train --config ... --dry-run` passes for both SFT and RLVR configs.
- Adversarial red-team exploit suite yields **0 reward hacks** and **0 uncaught training-node crashes** when deliberate CUDA illegal memory access / infinite loops are injected into verifier workers.
- Verifier pool sustains target rollout throughput without stalling training GPUs past configured timeout thresholds.
- Smoke SFT and RLVR runs resume cleanly from checkpoints and produce valid `experiment_manifest` artifacts.

## Risks & Open Questions

- **Verifier Bottleneck:** Long `nvcc` compilation tails can starve synchronous RLVR trainers; tune compile cache (content-addressed), compile timeout caps, and worker pool ratio (`verifier GPUs : training GPUs`) during smoke runs.
- **Noisy Micro-Benchmarks:** GPU clock boost variance or thermal throttling corrupts speedup rewards; lock GPU application clocks on verifier nodes where supported and enforce warmup + L2 flush + median timing.

## Recommended Interactive Skill(s)

- **`colonel-training-ops`** — Validate recipes, wire disaggregated sandbox verification, run the anti-reward-hacking checklist, and audit smoke-run manifests.
