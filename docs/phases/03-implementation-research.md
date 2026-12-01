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

- [ ] Reconcile `~/github/call-for-data-app` export schema and lock HF namespace (`D1` → `ADR-0003`); update `schemas/call_for_data_submission.schema.json` and `configs/publishing/huggingface.yaml`.
- [ ] Compare candidate Apache-2.0 base models (8B pilot + 30B-A3B/32B flagship) on compile/correctness priors, context length, and vLLM rollout tok/s (`D2` → `ADR-0004`).
- [ ] Finalize target DSL weights and hardware tier prompt format across H100/B200, DGX Spark, and P100/consumer `llama.cpp` (`D3` → `ADR-0005`).
- [ ] Audit every repo/dataset in `configs/scraping/sources.yaml` via GitHub API `licenseInfo` and confirm open-weights synthetic trace teacher policy (`D4` → `ADR-0006`).
- [ ] Evaluate SFT (`Axolotl` vs `LLaMA-Factory`) and multi-turn RLVR (`veRL` vs `Prime-RL`) on a 1-node prototype; lock trainer + Dr. GRPO/DAPO recipe (`D5` → `ADR-0007`).
- [ ] Specify disaggregated execution sandbox architecture, worker protocol, timeouts, and red-team exploit test list (`D6` → `ADR-0008`).
- [ ] Lock benchmark suites, sample counts (`k`, turns `T`), and regression gate tolerances (`D7` → `ADR-0009`) plus paper/release cadence (`D8` → `ADR-0010`).
- [ ] Update `configs/project.yaml`, `configs/scraping/sources.yaml`, `configs/training/*.yaml`, `configs/sandbox/verifier.yaml`, and `configs/eval/suite.yaml` to reflect all accepted ADRs.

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
