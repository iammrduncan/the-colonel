---
id: phase-03
number: 3
title: Implementation Research & Stack Selection
slug: implementation-research
status: in_progress
depends_on:
  - phase-01
  - phase-02
outputs:
  - docs/research/corpus-source-catalog.md
  - docs/research/thermite-v1-rlvr-plugin-spec.md
  - docs/research/multi-hw-holdout-suite-spec.md
  - docs/research/github-evolution-and-spdx-audit.md
  - docs/research/base-model-and-teacher-spikes.md
  - docs/research/inkling-training-stack-spike.md
  - schemas/call_for_data_submission.schema.json
  - configs/scraping/sources.yaml
  - paper/references.bib
---

# Phase 03: Implementation Research & Stack Selection

## Objective

With architectural decisions `D1`–`D7` locked in [`ADR-0003`](../decisions/ADR-0003-call-for-data-and-hf-namespace.md)–[`ADR-0009`](../decisions/ADR-0009-benchmark-and-eval-suite.md) (`D8` deferred to the Phase 09 exit gate), execute focused corpus source discovery, technical specification, and empirical GPU/teacher spikes—producing a human-reviewed scraping catalog, frozen ingestion and verification specs, and verified baseline numbers before committing Phase 04 scraping and Phase 06/07 GPU compute.

## Scope & Non-Goals

- **In Scope:**
  - Discovering, vetting (SPDX + contamination risk), and categorizing **all candidate training corpus sources**—GitHub repos, Hugging Face datasets, `CC-BY-4.0` papers, open-licensed technical articles/blogs, and open books/course notes/docs—in `docs/research/corpus-source-catalog.md` (with an explicit Rejected / Reference-Only Ledger) for maintainer review before updating `configs/scraping/sources.yaml`.
  - Extending `schemas/provenance_record.schema.json` (`source_type`) if scouting uncovers new SPDX-compliant source media kinds.
  - Drafting the Phase 06 technical specification for the **Thermite v1 RLVR plugin (OpenEnv adapter) & cross-vendor kernel-verification kit** (`ADR-0008`) and the **Colonel Multi-Hardware Holdout Suite v1.0** taxonomy & decontamination contract (`ADR-0009`).
  - Prototyping GitHub commit/PR/issue evolution mining (`ADR-0006`) and auditing every enabled source in `configs/scraping/sources.yaml` via GitHub API `licenseInfo` + file-header scans.
  - Reconciling `schemas/call_for_data_submission.schema.json` (`v0.1-draft` → `v1.0`) against `~/github/call-for-data-app` (`ADR-0003`).
  - Running empirical zero-shot baseline probes on `nvidia/NVIDIA-Nemotron-3.5-Bolt-E4B-BF16` and `thinkingmachines/Inkling-2-Mini` (`ADR-0004`), benchmarking OpenRouter open-weights teachers (`ADR-0006`), and spiking Unsloth/TRL SFT + TRL `AsyncGRPOTrainer` + vLLM on `Inkling-2-Mini` (`ADR-0007`).
- **Non-Goals:**
  - Full-scale data scraping (Phase 04), full decontamination/Parquet builds (Phase 05), or full SFT/RLVR training runs (Phase 07).
  - Re-litigating accepted `ADR-0003`–`ADR-0009` unless a documented revisit trigger fires during empirical spikes.

## Inputs & Dependencies

- [Phase 01: High-Level Plan](./01-high-level-plan.md) & accepted [`ADR-0003`](../decisions/ADR-0003-call-for-data-and-hf-namespace.md)–[`ADR-0009`](../decisions/ADR-0009-benchmark-and-eval-suite.md)
- [Phase 02: Repository Scaffold](./02-repo-scaffold.md) (`configs/`, `schemas/`, `src/the_colonel/`)
- [`docs/research-directive.md`](../research-directive.md) & [`docs/rubber-ducking.md`](../rubber-ducking.md)

## Detailed Workstreams & Checklist

### Track A — CPU-Local (Ready Immediately)

- [x] **Corpus Source Discovery & Review Catalog (`ADR-0005`, `ADR-0006`):** *(Completed `2026-12-02`, updated `2026-12-03` — Waves 1–4 + `v0.7.2` live-verified & independently audited across [`docs/research/corpus-source-catalog.md`](../research/corpus-source-catalog.md), [`configs/scraping/sources.yaml`](../../configs/scraping/sources.yaml) (`v0.7.2`, 846 registered: **704 enabled** [360 `github_repo`, 151 `arxiv_paper`, 54 `open_access_paper`, 36 `open_docs_or_book`, 35 `technical_article`, 33 `course_or_puzzle`, 24 `hf_dataset`, 10 `isa_or_hw_spec`, 1 `call_for_data`], **136 pilot** [incl. 18 OpenReview SDK verification queue + 118 subdir/scope/wheel/ADR-0006/decontamination audits, with `axera-pulsar2-wheels` rescoped to `Apache-2.0` `sglang_axera` and proprietary/unlicensed wheels quarantined], **6 quarantined** [`gpumode-kernelbook`, `flashinfer-trace`, `makora-triton-gpu-latency`, `hf-hpc-gpt`, `hf-gpumode-triton-permissive`, `edwixx-triton-code-dataset`], and 403 rejected/reference-only ledger rows [182 Waves 1–3 + 218 net unique Wave 4 + 3 newly quarantined pilots]), [`configs/project.yaml`](../../configs/project.yaml) [added V100 `sm_70`, Intel Arc Pro B70 `xe2_xpu`, Axera AX8860 NPU `ax8860_axdsl`], and synced `course_or_puzzle`, `isa_or_hw_spec`, and `open_access_paper` across `schemas/provenance_record.schema.json`, skill docs, and unit tests.)*
- [ ] **Thermite v1 RLVR Plugin & Cross-Vendor Verification Kit Spec (`ADR-0008`):** Draft `docs/research/thermite-v1-rlvr-plugin-spec.md` defining the Phase 06 OpenEnv/TRL `AsyncGRPOTrainer` async reward interface, capability-tag routing (`nvidia-sm60..sm121`, `amd-rocm`, `apple-metal`, `cpu-simd`), vendor timing harnesses (`cuda_event`, `hip_event`, `metal_gpu_timestamp`, `cpu_perf_counter`), canary calibration kernel suite (`<=5%` drift), 4-level lossless kernel verification across every served row count `M` (`weights bit-exact -> layer vs fp64 -> graph vs eager -> model KL`, plus unified-memory residency watchdogs & drain-before-stop server guards adapted from `sybil-solutions/inference-optimisation-skill`), Tier-2 community spot-check protocol, C++/HIP/Metal static banlist extensions for `src/the_colonel/sandbox/policy.py`, and an offline `NVIDIA/AutoFA`-compatible (NeMo-Gym/Harbor-aligned) JSONL multi-turn trajectory export layout (syncing any refined keys in `configs/sandbox/verifier.yaml`).
- [ ] **Colonel Multi-Hardware Holdout Suite v1.0 Spec & Decontamination Contract (`ADR-0009`):** Draft `docs/research/multi-hw-holdout-suite-spec.md` defining task taxonomy, per-target quotas (`llama.cpp`, `vLLM`, `SGLang`, AMD ROCm/HIP, Apple Metal/MLX, legacy P100 SM60, DGX Spark, CPU SIMD), mandatory hardware-conditioned prompt headers (`ADR-0005`), per-task trace export fields for offline `NVIDIA/AutoFA` Model-vs-Harness-vs-Grader defect checks, and SHA-256 / 13-gram / AST decontamination fingerprints for `iamMrDuncan/the-colonel-multi-hw-bench`.
- [ ] **GitHub Evolution Mining Prototype & Source SPDX Audit (`ADR-0006`):** Build and unit-test a local commit/PR diff & file-header SPDX prototype (`src/the_colonel/scraping/git_evolution.py`, `tests/test_git_evolution.py`, `docs/research/github-evolution-and-spdx-audit.md`), and *(once `GITHUB_TOKEN` + network are available)* audit every enabled source in `configs/scraping/sources.yaml` via GitHub API `licenseInfo` + file-header scans and record pinned commit SHAs / HF revisions.
- [ ] **Literature Bibliography & Local Gate Sync (`ADR-0004`–`ADR-0009`):** Populate `paper/references.bib` with verified citations (`Inkling-2-Mini`, `Nemotron-3.5-Bolt`, `Dr. GRPO`, `DAPO`, `RLTT`, `LoopRPT`, `Kevin-32B`, `TritonBench`, `FlashInfer-Bench`, `CommitPack`, `R2E-Gym`, `SWE-smith`, `ThunderKittens`, `Liger-Kernel`, `LiveCodeBench`, `EvalPlus`, `NVIDIA/AutoFA`) and confirm `bash scripts/check.sh`, `colonel scrape --dry-run`, `colonel prep --dry-run`, and `colonel train --dry-run` pass cleanly.

### Track B — Requires Sibling Repo, External API, or GPU Host

- [ ] **`call-for-data-app` Export Schema Freeze (`v0.1-draft` → `v1.0`, `ADR-0003`, `ADR-0006`):** Mount `~/github/call-for-data-app`, reconcile `schemas/call_for_data_submission.schema.json`, `data/examples/sample_call_for_data_submission.json`, and `src/the_colonel/scraping/call_for_data.py` (confirming contributor SPDX attestation and `agent_session_trace` PII/secret scrubbing fields).
- [ ] **Zero-Shot Base Model Probes & OpenRouter Teacher Benchmark (`ADR-0004`, `ADR-0006`):** Log `docs/research/base-model-and-teacher-spikes.md` (and schema-valid baseline probe JSONs under `results/`) measuring unmodified `nvidia/NVIDIA-Nemotron-3.5-Bolt-E4B-BF16` and `thinkingmachines/Inkling-2-Mini` compile/correctness priors & vLLM tok/s on KernelBench L1–L2 + multi-vendor syntax sanity checks (recording the `Qwen3-Coder-30B-A3B` fallback decision), preserving raw probe traces for optional offline `NVIDIA/AutoFA` preflight & harness triage, plus DeepSeek / Kimi / Qwen / GLM quality-per-dollar scores on commit back-translation & multi-turn traces.
- [ ] **Unsloth + TRL SFT & `AsyncGRPOTrainer` + vLLM Technical Spike on `Inkling-2-Mini` (`ADR-0004`, `ADR-0007`):** Log `docs/research/inkling-training-stack-spike.md` verifying 16-bit `message_gate.down_proj` SFT stability and `TRL AsyncGRPOTrainer` (attention-only LoRA `r=32`, vLLM `--enable-lora --tool-call-parser inkling --reasoning-parser inkling`), pinning versions/VRAM measurements in `configs/training/{sft_baseline,rlvr_grpo}.yaml` and documenting concrete `SkyRL` / `Miles` fallback triggers. Include a **10-minute zero-shot Coda (L18–23) logit-lens probe** across passes 1–3 ($P^{(1)}, P^{(2)}, P^{(3)}$ perplexity & KL on 50 kernel prompts) to decide whether **RLTT-adapted Coda-pass Dr. GRPO** enters Phase 07 ablations (keeping **LoopRPT** mid-training out of flagship `v1.0` and reserved only for the optional `v0.1-loop` E4B ablation).

## Concrete Deliverables & Artifact Paths

- `docs/research/corpus-source-catalog.md` (categorized source review matrix + Rejected / Reference-Only Ledger)
- `docs/research/thermite-v1-rlvr-plugin-spec.md`
- `docs/research/multi-hw-holdout-suite-spec.md`
- `docs/research/github-evolution-and-spdx-audit.md` (+ `src/the_colonel/scraping/git_evolution.py` & tests)
- `docs/research/base-model-and-teacher-spikes.md`
- `docs/research/inkling-training-stack-spike.md`
- Reconciled `schemas/call_for_data_submission.schema.json` (`v1.0`), `schemas/provenance_record.schema.json` (extensible `source_type`), and audited `configs/scraping/sources.yaml`
- Updated `configs/training/{sft_baseline,rlvr_grpo}.yaml`, `configs/sandbox/verifier.yaml`, `configs/eval/suite.yaml`, and `paper/references.bib`

## Verification & Exit Gate

- Maintainer has reviewed and approved `docs/research/corpus-source-catalog.md`; every promoted entry in `configs/scraping/sources.yaml` carries `corpus_role`, `why_included`, verified allowlisted SPDX, and a pinned commit/revision.
- `PYTHONPATH=src python3 -m the_colonel scrape --dry-run` passes with 0 SPDX violations across all enabled sources.
- `PYTHONPATH=src python3 -m the_colonel ingest data/examples/sample_call_for_data_submission.json` validates cleanly against frozen `v1.0` schema.
- `PYTHONPATH=src python3 -m the_colonel train --config configs/training/sft_baseline.yaml --dry-run` and `configs/training/rlvr_grpo.yaml --dry-run` pass with measured GPU/VRAM sizing.
- `bash scripts/check.sh` exits `0`.

## Risks & Open Questions

- **Literature & Blog License Traps:** Many arXiv preprints use arXiv's default non-exclusive license rather than `CC-BY-4.0`, and most textbooks/blogs are All Rights Reserved; strictly log non-allowlisted references in the catalog's Rejected / Reference-Only Ledger and never scrape them.
- **`Inkling-2-Mini` Looped-MoE RL Stability (`ADR-0004`, `ADR-0007`):** Monitor router load-balancing and loop-gate gradients closely during the technical spike; trigger documented fallback to `SkyRL` / `Miles` or `Qwen3-Coder-30B-A3B` if instability persists.
- **Sibling Repo Availability:** Reconciling `schemas/call_for_data_submission.schema.json` (`v0.1-draft` → `v1.0`) requires `~/github/call-for-data-app` mounted locally before Phase 04 community ingestion starts.

## Recommended Interactive Skill(s)

- **`colonel-research-scout`** — Discover and categorize repos, datasets, `CC-BY-4.0` papers, open articles, and books/docs in `docs/research/corpus-source-catalog.md`, extend `source_type` if needed, and execute empirical spikes.
- **`colonel-rubber-duck`** — Reopen an ADR or mint a new ADR only if an empirical spike hits a revisit trigger in `ADR-0003`–`ADR-0009`.
- **`colonel-phase-planner`** — Audit Phase 03 checklist progress and exit gates before handing off to Phase 04 (`colonel-data-curator`).
