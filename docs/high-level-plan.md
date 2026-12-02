# High-Level Plan: Zero-to-Hero Roadmap

This document is the end-to-end execution map for **The Colonel**—from an empty Apache-2.0 repository to an open-source, execution-verified, post-trained GPU kernel and inference optimization model with public Hugging Face datasets, constant-harness benchmarks, and a reproducible technical paper.

For scientific invariants and falsifiable hypotheses, see [Research Directive](./research-directive.md). For interactive decision sheets, see [Rubber-Ducking Workbook](./rubber-ducking.md). For system design, see [Technical Architecture](./architecture.md).

---

## 1. End-to-End 11-Phase Lifecycle

```mermaid
flowchart TD
    P1["Phase 01: High-Level Plan & Rubber-Ducking"] --> P2["Phase 02: Repo Scaffold & Validation Harness"]
    P1 --> P3["Phase 03: Implementation Research & Stack Lock"]
    P2 --> P3
    P3 --> P4["Phase 04: Data Scraping & call-for-data-app Ingestion"]
    P4 --> P5["Phase 05: Data Prep, Decontamination & HF Datasets"]
    P5 --> HF_DATA["Public HF Datasets (Raw / Community / Curated / Traces)"]
    P3 --> P6["Phase 06: Post-Training Pipeline & Disaggregated Sandbox"]
    P5 --> P6
    P6 --> P7["Phase 07: SFT Cold-Start & Multi-Turn RLVR Runs"]
    P6 --> P8["Phase 08: Baseline vs Post-Trained Benchmarking"]
    P7 --> P8
    P8 --> P9["Phase 09: Evaluation, Ablations & Regression Gates"]
    P8 --> P10["Phase 10: Technical Paper Write-Up (LaTeX + Auto-Tables)"]
    P9 --> P10
    HF_DATA --> P11["Phase 11: OSAID 1.0 Audit & HF Model/Weight Release"]
    P9 --> P11
    P10 --> P11
```

---

## 2. Complete 11-Phase Roadmap

Every phase has its own machine-readable planning document under `docs/phases/` tracked live by `PYTHONPATH=src python3 -m the_colonel status`.

| # | Phase ID | Phase Document | Status | Depends On | Primary Outputs | Recommended Skill(s) |
| :-: | :--- | :--- | :--- | :--- | :--- | :--- |
| 01 | `phase-01` | [High-Level Plan & Architecture Rubber-Ducking](./phases/01-high-level-plan.md) | `completed` | — | `docs/research-directive.md`, `docs/high-level-plan.md`, `docs/rubber-ducking.md`, `ADR-0001`–`ADR-0009` | `colonel-rubber-duck`, `colonel-phase-planner` |
| 02 | `phase-02` | [Repository Scaffold & Local Control Plane](./phases/02-repo-scaffold.md) | `completed` | `phase-01` | `src/the_colonel/`, `configs/`, `schemas/`, `.agents/skills/`, `scripts/check.sh`, `tests/`, `paper/` | `colonel-phase-planner` |
| 03 | `phase-03` | [Implementation Research & Stack Selection](./phases/03-implementation-research.md) | `in_progress` | `phase-01`, `phase-02` | Categorized Corpus Source Catalog (`docs/research/corpus-source-catalog.md`), Thermite v1 plugin & Multi-HW holdout specs, empirical baseline/stack spikes, SPDX audit | `colonel-research-scout`, `colonel-rubber-duck` |
| 04 | `phase-04` | [Data Scraping & `call-for-data-app` Ingestion](./phases/04-data-scraping.md) | `planned` | `phase-02`, `phase-03` | SPDX-audited scraped corpora, `call-for-data-app` ingestion snapshots, raw HF manifests | `colonel-data-curator`, `colonel-research-scout` |
| 05 | `phase-05` | [Data Prep, Synthetic Traces & HF Datasets](./phases/05-data-prep.md) | `planned` | `phase-04` | Deduped/decontaminated Parquet datasets, execution-verified SFT traces, Croissant Dataset Cards | `colonel-data-curator` |
| 06 | `phase-06` | [Post-Training Pipeline & Disaggregated Sandbox](./phases/06-post-training-pipeline.md) | `planned` | `phase-03`, `phase-05` | SFT & multi-turn RLVR configs, isolated GPU verifier pool, red-teamed anti-reward-hacking judge | `colonel-training-ops` |
| 07 | `phase-07` | [Post-Training Runs (SFT + Multi-Turn RLVR)](./phases/07-post-training-runs.md) | `planned` | `phase-05`, `phase-06` | 8B pilot + 32B flagship SFT/RLVR checkpoints, `experiment_manifest` records, trajectory logs | `colonel-training-ops` |
| 08 | `phase-08` | [Pre- vs Post-Training Benchmarking](./phases/08-benchmarking.md) | `planned` | `phase-06`, `phase-07` | Constant-harness `benchmark_result` JSONs across KernelBench, TritonBench, FlashInfer-Bench, serving | `colonel-eval-harness` |
| 09 | `phase-09` | [Evaluation, Ablations & Regression Guardrails](./phases/09-evaluation.md) | `planned` | `phase-08` | Statistical significance analysis, offline `NVIDIA/AutoFA` failure taxonomy & detector library, LiveCodeBench/EvalPlus gate sign-off | `colonel-eval-harness` |
| 10 | `phase-10` | [Technical Paper Write-Up & Artifact Export](./phases/10-paper-writeup.md) | `planned` | `phase-08`, `phase-09` | Reproducible `paper/main.tex`, auto-generated LaTeX tables/plots from `results/`, arXiv bundle | `colonel-release-paper` |
| 11 | `phase-11` | [Hugging Face Publishing & OSAID 1.0 Release](./phases/11-huggingface-publish.md) | `planned` | `phase-05`, `phase-09`, `phase-10` | Public HF Model & Dataset repos, GGUF/FP8 exports, `model-index`, OSAID 1.0 audit report | `colonel-release-paper` |

---

## 3. Open Data & Hugging Face Publishing Matrix

Every dataset artifact generated during The Colonel's lifecycle is published publicly on Hugging Face under **`iamMrDuncan`** in the **`the-colonel` HF Collection** (locked in [`ADR-0003`](./decisions/ADR-0003-call-for-data-and-hf-namespace.md), configured in `configs/publishing/huggingface.yaml`).

| HF Artifact Slug | Produced In | Contents & Format | License / Provenance | Quality & Hygiene Gate |
| :--- | :--- | :--- | :--- | :--- |
| `iamMrDuncan/the-colonel-raw-manifests` | Phase 04 | Source repo URLs, pinned commit SHAs, optimization PR/commit metadata, SPDX headers (`Parquet` + `JSONL`) | Apache-2.0 / per-row SPDX allowlist | 100% SPDX allowlist pass (`colonel scrape`) |
| `iamMrDuncan/the-colonel-community-call-for-data` | Phase 04 | Validated community submissions & consented agent traces from `call-for-data-app` | Per-submission SPDX (`Apache-2.0`/`MIT`/`BSD`/`CC-BY-4.0`) | Schema + license + PII/secret scan (`colonel ingest`) |
| `iamMrDuncan/the-colonel-curated-kernels` | Phase 05 | AST-validated, deduped, decontaminated multi-vendor, legacy GPU & CPU SIMD kernels | Permissive SPDX + `provenance_record` columns | Zero benchmark leaks; valid Croissant JSON-LD |
| `iamMrDuncan/the-colonel-sft-traces` | Phase 05 | Back-translated GitHub optimization diffs, consented community traces, & execution-verified open-weights teacher traces | Apache-2.0 (synthetic) + upstream attribution | Tiered gate (`ADR-0006`): synthetic kernels 100% Thermite verified |
| `iamMrDuncan/the-colonel-rlvr-trajectories` | Phase 07 | Rollout trajectories, compiler diagnostics, timing rewards, and anti-hacking audit flags (`Parquet`) | Apache-2.0 | Sanitized logs; reproducible against pinned `experiment_manifest` |
| `iamMrDuncan/the-colonel-multi-hw-bench` | Phase 08 | Strictly held-out multi-vendor, legacy GPU, serving (`llama.cpp`/vLLM/SGLang), & CPU SIMD benchmark suite | Apache-2.0 | Decontaminated (`ADR-0009`), constant-harness verified |
| `iamMrDuncan/the-colonel-inkling-2-mini` (& `-sft`) | Phases 07 & 11 | Flagship `thinkingmachines/Inkling-2-Mini` SFT + RLVR weights & LoRA adapters (pilot `Nemotron-3.5-Bolt-E4B` internal or explicitly `OpenMDW-1.1`) | Apache-2.0 (flagship) | OSAID 1.0 audit pass + `model-index` synced from `results/` |

---

## 4. Compute & Hardware Topology Strategy

Post-training kernel models fails catastrophically when training and untrusted GPU code execution share the same devices (illegal memory accesses trigger sticky CUDA/HIP context faults that crash training). Our compute topology (locked in [`ADR-0004`](./decisions/ADR-0004-base-model-track.md), [`ADR-0005`](./decisions/ADR-0005-target-dsls-and-hardware-matrix.md), [`ADR-0007`](./decisions/ADR-0007-post-training-framework-and-rlvr.md), and [`ADR-0008`](./decisions/ADR-0008-execution-sandbox-and-judge.md)) separates concerns cleanly:

1. **Dual-Track Compact Looped-Transformer Sizing (Pilot + Flagship):**
   - **Pilot Track (`v0.1`):** `nvidia/NVIDIA-Nemotron-3.5-Bolt-E4B-BF16` (8B total / 4B effective, `OpenMDW-1.1`) validates data prep, Thermite verification, reward shaping, and benchmarks cheaply—plus an optional controlled residual-gated looped-E4B ablation (`v0.1-loop`).
   - **Flagship Track (`v1.0`):** Thinking Machines Lab's **`thinkingmachines/Inkling-2-Mini`** (**Apache-2.0**, ~26.4B total / ~3.4B active / ~5.4B effective 3× looped MoE, 1M context) trained via **Unsloth + TRL** heavy SFT (16-bit loop message gates) → **TRL `AsyncGRPOTrainer`** (attention-only LoRA `r=32`, Dr. GRPO/DAPO, 4–6 turns, decoupled async vLLM rollout worker), scaling down to 2 GPUs or compact DGX Spark clusters.
2. **Disaggregated Multi-Hardware Execution Pool (Thermite v1 Plugin):**
   - A dedicated Phase 06 **Thermite v1 RLVR plugin / OpenEnv adapter & kernel-verification kit** routes untrusted candidate kernels by capability tag across physically separated hardware pools—spanning **NVIDIA** (H100/H200/B200, DGX Spark, legacy P100 SM60/consumer), **AMD ROCm**, **Apple Silicon (Metal/MLX)**, and **CPU SIMD** (`AVX2`/`AVX-512`/`NEON`).
   - **Tiered Worker Trust (`ADR-0008`):** Trusted lab/cloud Thermite workers drive primary live RLVR; community workers enforce canary baseline calibration, clamped speedups, and redundant spot-checks.
3. **Local CPU Control Plane:**
   - Planning, schema checks, static AST screening, decontamination prototyping, metric aggregation, and LaTeX table export run locally with zero GPU cost (`bash scripts/check.sh`).

---

## 5. Risk Register & Mitigations

| Risk | Severity | Failure Mode | Mitigation |
| :--- | :--- | :--- | :--- |
| **Reward Hacking** | Critical | Model monkey-patches `torch`, calls reference ops, caches outputs, skips CUDA sync, or exploits lazy evaluation to score fake speedups. | Independent untouchable judge (`src/the_colonel/sandbox/policy.py`), AST banlist, rootless `--network=none` containers, randomized multi-shape/multi-dtype/multi-seed tensors, explicit `torch.cuda.synchronize()`, L2 cache flush, Phase 06 red-team exploit tests, and offline `NVIDIA/AutoFA` preflight/detector audits across Phases 06–09. |
| **CUDA Sticky Errors & OOMs** | High | Illegal memory access or kernel hang crashes training workers or corrupts GPU memory across rollouts. | Strict physical disaggregation of training and verification GPUs; ephemeral per-candidate subprocess/container with hard cgroup RAM limits and wall-clock timeouts; automatic worker health probes and recycle. |
| **Benchmark Contamination** | High | Scraped GitHub repos or synthetic seeds leak KernelBench/TritonBench/FlashInfer-Bench/EvalPlus problems, invalidating paper claims. | Multi-stage decontamination (exact SHA-256 + 13-gram/MinHash + AST canonical hashing) prior to SFT/RLVR; publish decontamination audit reports alongside datasets. |
| **License Taint** | High | GPL/AGPL, non-commercial, or proprietary NVIDIA EULA code slips into scraped or community corpora. | Hard SPDX allowlist enforced in `configs/project.yaml` and `src/the_colonel/scraping/spdx.py`; GitHub API license check + file-header audit + mandatory attestation in `call-for-data-app`. |
| **Compute Cost Overruns** | Medium | Unstable RLVR runs burn H100/H200 hours without improving `fast_1`. | Mandatory 8B pilot gate before 32B scale-up; Dr. GRPO / DAPO stability knobs; early-stopping checkpoints every $N$ steps evaluated on held-out validation kernels; budget cap in `experiment_manifest`. |
| **General Coding Regression** | Medium | Narrow kernel RL degrades general Python/C++ reasoning or instruction following. | Replay mixture of clean general coding traces in SFT; hard regression gates on LiveCodeBench and EvalPlus (`<= 2.0` pt drop max in `configs/eval/suite.yaml` via `colonel eval`). |
| **Sibling Repo Drift (`call-for-data-app` / `fxbot`)** | Low–Med | Draft ingestion schema or doc structure diverges from local sibling repositories. | Clearly versioned `v0.1-draft` contract in `schemas/call_for_data_submission.schema.json`; explicit reconciliation task in Phase 01 & Phase 04 checklists. |

---

## 6. Immediate Zero-to-Hero Next Actions

1. **Phase 01 & Phase 02 Complete:** Architectural decisions `D1`–`D7` are locked in [`ADR-0003`](./decisions/ADR-0003-call-for-data-and-hf-namespace.md)–[`ADR-0009`](./decisions/ADR-0009-benchmark-and-eval-suite.md) (`D8` deferred to Phase 09/10), `configs/` & `schemas/` are synced, and `bash scripts/check.sh` passes.
2. **Active (`Phase 03` — Implementation Research & Empirical Spikes):** Use `colonel-research-scout` against [Phase 03](./phases/03-implementation-research.md) starting with the categorized **Corpus Source Discovery & Review Catalog** (`docs/research/corpus-source-catalog.md`), followed by the Phase 06 **Thermite v1 RLVR plugin** & **Colonel Multi-Hardware Holdout Suite** specs, GitHub commit/PR evolution mining prototype, SPDX audits, and empirical `Nemotron-3.5-Bolt-E4B` / `Inkling-2-Mini` spikes.
3. **Reconcile `call-for-data-app` Contract Before Phase 04:** Mount `~/github/call-for-data-app` and freeze `schemas/call_for_data_submission.schema.json` (`v0.1-draft` → `v1.0`) before launching Phase 04 community ingestion.
