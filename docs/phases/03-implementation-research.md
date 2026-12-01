---
id: phase-03
number: 3
title: Implementation Research & Stack Selection
slug: implementation-research
status: planned
depends_on:
  - phase-01
  - phase-02
outputs:
  - docs/decisions/ADR-0003-call-for-data-and-hf-namespace.md
  - docs/decisions/ADR-0004-base-model-track.md
  - docs/decisions/ADR-0005-target-dsls-and-hardware-matrix.md
  - docs/decisions/ADR-0006-data-sourcing-and-synthetic-policy.md
  - docs/decisions/ADR-0007-post-training-framework-and-rlvr.md
  - docs/decisions/ADR-0008-execution-sandbox-and-judge.md
---

# Phase 03: Implementation Research & Stack Selection

## Objective

Conduct focused, evidence-backed technical research across SOTA kernel post-training literature, base models, open kernel corpora, multi-turn RLVR frameworks, and execution sandboxes—converting every open architectural question (`D1`–`D8` in [`docs/rubber-ducking.md`](../rubber-ducking.md)) into locked ADRs and finalized `configs/`.

## Scope & Non-Goals

- **In Scope:**
  - Reviewing recent kernel post-training papers & recipes (Kevin-32B, KernelBench, TritonBench, FlashInfer-Bench / FlashInfer-Trace, Dr. GRPO, DAPO, Dr. Kernel, CUDA-L1/L2, ThunderKittens 2.0, CuTeDSL, PyTorch Helion, TileLang).
  - Benchmarking candidate Apache-2.0 base models (`Qwen3-8B`, `Qwen3-32B`, `Qwen3-Coder-30B-A3B`, `QwQ-32B`) on a small smoke subset to measure zero-shot compile/correctness priors and rollout throughput.
  - Auditing SPDX licenses and repo structures for all candidate sources in `configs/scraping/sources.yaml` and verifying `~/github/call-for-data-app`'s exact submission schema.
  - Comparing multi-turn RLVR frameworks (`veRL` vs `Prime-RL` + `verifiers` vs `TRL`) and SFT trainers (`Axolotl` vs `LLaMA-Factory` + Liger-Kernel) against our real GPU topology and budget.
  - Evaluating `Thermite`-style untouchable judge isolation (rootless Podman + Landlock / cgroups / remote GPU worker RPC) and `ncu` vs `cuda.Event` profiling cost per rollout.
- **Non-Goals:**
  - Full-scale data scraping (Phase 04) or full SFT/RLVR training runs (Phase 07).
  - Building custom distributed RL frameworks from scratch when `veRL` or `Prime-RL` fits.

## Inputs & Dependencies

- [Phase 01: High-Level Plan](./01-high-level-plan.md) & [`docs/rubber-ducking.md`](../rubber-ducking.md)
- [Phase 02: Repository Scaffold](./02-repo-scaffold.md) (`configs/` and `schemas/` contracts)

## Detailed Workstreams & Checklist

- [ ] Reconcile `~/github/call-for-data-app` export schema (`v0.1-draft` → `v1.0`) per [`ADR-0003`](../decisions/ADR-0003-call-for-data-and-hf-namespace.md) and confirm contributor SPDX attestation & `agent_session_trace` fields.
- [ ] Run empirical zero-shot baseline probes on `nvidia/NVIDIA-Nemotron-3.5-Bolt-E4B-BF16` and `thinkingmachines/Inkling-2-Mini` (`ADR-0004`) across KernelBench L1–L2 + multi-vendor syntax sanity checks to establish starting compile/correctness priors and vLLM tok/s.
- [ ] Prototype GitHub commit/PR/issue evolution mining (`CommitPack` / `R2E-Gym` back-translation pattern, `ADR-0006`) and audit every source repo in `configs/scraping/sources.yaml` (NVIDIA, AMD ROCm, Apple MLX, `llama.cpp`, CPU SIMD) via GitHub API `licenseInfo` + file-header scans.
- [ ] Benchmark OpenRouter open-weights teacher models (DeepSeek, Kimi, Qwen) on commit back-translation & multi-turn trace quality per dollar (`ADR-0006`).
- [ ] Spike **Unsloth + TRL/PEFT** SFT (verifying 16-bit `message_gate.down_proj` stability) and **TRL `AsyncGRPOTrainer`** (attention-only LoRA `r=32` + vLLM `--enable-lora --tool-call-parser inkling`) on `thinkingmachines/Inkling-2-Mini` (`ADR-0007`), documenting fallback triggers for `SkyRL`/`Miles`.
- [ ] Draft the concrete technical specification for the Phase 06 **Thermite v1 RLVR plugin (OpenEnv adapter) & cross-vendor kernel-verification kit**, including canary baseline calibration & community spot-check protocol (`ADR-0008`).
- [ ] Design v1.0 task taxonomy & strict decontamination fingerprints for the open **Colonel Multi-Hardware Holdout Suite** (`iamMrDuncan/the-colonel-multi-hw-bench`, `ADR-0009`).
- [ ] Update `paper/references.bib` and verify `bash scripts/check.sh` + `colonel scrape --dry-run` + `colonel train --dry-run` pass cleanly.

## Concrete Deliverables & Artifact Paths

- Accepted ADRs in [`docs/decisions/`](../decisions/README.md): `ADR-0003` through `ADR-0010`
- Updated [`docs/rubber-ducking.md`](../rubber-ducking.md) (all `D1`–`D8` marked `decided` with ADR links)
- Finalized `configs/project.yaml`, `configs/scraping/sources.yaml`, `configs/training/{sft_baseline,rlvr_grpo}.yaml`, `configs/sandbox/verifier.yaml`, `configs/eval/suite.yaml`, `configs/publishing/huggingface.yaml`
- Updated `paper/references.bib` with verified literature citations collected during scouting

## Verification & Exit Gate

- Every decision `D1`–`D8` in [`docs/rubber-ducking.md`](../rubber-ducking.md) has an accepted ADR in `docs/decisions/`.
- `PYTHONPATH=src python3 -m the_colonel scrape --dry-run` passes with 100% SPDX allowlist compliance across all enabled sources.
- `PYTHONPATH=src python3 -m the_colonel train --config configs/training/rlvr_grpo.yaml --dry-run` validates cleanly with realistic GPU/VRAM sizing.
- `bash scripts/check.sh` exits `0`.

## Risks & Open Questions

- **Moving SOTA Target:** KernelBench v2, FlashInfer-Trace, CuTeDSL, and `veRL`/`Prime-RL` APIs evolve rapidly; pin exact commit SHAs and container tags in ADRs and configs.
- **MoE RL Stability:** If selecting `Qwen3-Coder-30B-A3B` in `D2`, verify router load-balancing stability under multi-turn GRPO before committing flagship compute.

## Recommended Interactive Skill(s)

- **`colonel-research-scout`** — Investigate papers, repos, SPDX licenses, GPU pricing, and framework tradeoffs with evidence-backed notes.
- **`colonel-rubber-duck`** — Turn scouting findings into crisp user decisions and graduate them to `ADR-0003`–`ADR-0010`.
