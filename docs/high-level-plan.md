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
| 01 | `phase-01` | [High-Level Plan & Architecture Rubber-Ducking](./phases/01-high-level-plan.md) | `in_progress` | — | `docs/research-directive.md`, `docs/high-level-plan.md`, `docs/rubber-ducking.md`, seed ADRs | `colonel-rubber-duck`, `colonel-phase-planner` |
| 02 | `phase-02` | [Repository Scaffold & Local Control Plane](./phases/02-repo-scaffold.md) | `completed` | `phase-01` | `src/the_colonel/`, `configs/`, `schemas/`, `.agents/skills/`, `scripts/check.sh`, `tests/`, `paper/` | `colonel-phase-planner` |
| 03 | `phase-03` | [Implementation Research & Stack Selection](./phases/03-implementation-research.md) | `planned` | `phase-01`, `phase-02` | Literature/tooling memos, finalized ADRs (`D1`–`D8`), locked base model & RLVR framework | `colonel-research-scout`, `colonel-rubber-duck` |
| 04 | `phase-04` | [Data Scraping & `call-for-data-app` Ingestion](./phases/04-data-scraping.md) | `planned` | `phase-02`, `phase-03` | SPDX-audited scraped corpora, `call-for-data-app` ingestion snapshots, raw HF manifests | `colonel-data-curator`, `colonel-research-scout` |
| 05 | `phase-05` | [Data Prep, Synthetic Traces & HF Datasets](./phases/05-data-prep.md) | `planned` | `phase-04` | Deduped/decontaminated Parquet datasets, execution-verified SFT traces, Croissant Dataset Cards | `colonel-data-curator` |
| 06 | `phase-06` | [Post-Training Pipeline & Disaggregated Sandbox](./phases/06-post-training-pipeline.md) | `planned` | `phase-03`, `phase-05` | SFT & multi-turn RLVR configs, isolated GPU verifier pool, red-teamed anti-reward-hacking judge | `colonel-training-ops` |
| 07 | `phase-07` | [Post-Training Runs (SFT + Multi-Turn RLVR)](./phases/07-post-training-runs.md) | `planned` | `phase-05`, `phase-06` | 8B pilot + 32B flagship SFT/RLVR checkpoints, `experiment_manifest` records, trajectory logs | `colonel-training-ops` |
| 08 | `phase-08` | [Pre- vs Post-Training Benchmarking](./phases/08-benchmarking.md) | `planned` | `phase-06`, `phase-07` | Constant-harness `benchmark_result` JSONs across KernelBench, TritonBench, FlashInfer-Bench, serving | `colonel-eval-harness` |
| 09 | `phase-09` | [Evaluation, Ablations & Regression Guardrails](./phases/09-evaluation.md) | `planned` | `phase-08` | Statistical significance analysis, failure taxonomy, LiveCodeBench/EvalPlus gate sign-off | `colonel-eval-harness` |
| 10 | `phase-10` | [Technical Paper Write-Up & Artifact Export](./phases/10-paper-writeup.md) | `planned` | `phase-08`, `phase-09` | Reproducible `paper/main.tex`, auto-generated LaTeX tables/plots from `results/`, arXiv bundle | `colonel-release-paper` |
| 11 | `phase-11` | [Hugging Face Publishing & OSAID 1.0 Release](./phases/11-huggingface-publish.md) | `planned` | `phase-05`, `phase-09`, `phase-10` | Public HF Model & Dataset repos, GGUF/FP8 exports, `model-index`, OSAID 1.0 audit report | `colonel-release-paper` |

---

## 3. Open Data & Hugging Face Publishing Matrix

Every dataset artifact generated during The Colonel's lifecycle is designed to be published publicly on Hugging Face under the selected namespace (see [Decision D1](./rubber-ducking.md#d1-call-for-data-app-schema-contract--hugging-face-namespace), configured in `configs/publishing/huggingface.yaml`).

| HF Artifact Slug (Template) | Produced In | Contents & Format | License / Provenance | Quality & Hygiene Gate |
| :--- | :--- | :--- | :--- | :--- |
| `<org>/the-colonel-raw-manifests` | Phase 04 | Source repo URLs, pinned commit SHAs, SPDX metadata, file paths (`Parquet` + `JSONL`) | Apache-2.0 / per-row SPDX allowlist | 100% SPDX allowlist pass (`colonel scrape`) |
| `<org>/the-colonel-community-call-for-data` | Phase 04 | Validated community submissions from `call-for-data-app` (kernel pairs, PR diffs, profiler traces, quant/serving recipes) | Per-submission SPDX (`Apache-2.0`/`MIT`/`BSD`/`CC-BY-4.0`) | Schema + license + PII/secret scan (`colonel ingest`) |
| `<org>/the-colonel-curated-kernels` | Phase 05 | AST-parsed, exact+MinHash deduped, benchmark-decontaminated kernels across CUDA, Triton, CUTLASS, ThunderKittens, `llama.cpp` | Permissive SPDX + `provenance_record` columns | Zero benchmark leaks; valid Croissant JSON-LD |
| `<org>/the-colonel-sft-traces` | Phase 05 | Execution-verified PyTorch→kernel pairs and multi-turn compiler/profiler repair traces (`Parquet`) | Apache-2.0 (synthetic) + upstream attribution | 100% compile + numerical correctness pass in sandbox |
| `<org>/the-colonel-rlvr-trajectories` | Phase 07 | Rollout trajectories, compiler diagnostics, timing rewards, and anti-hacking audit flags (`Parquet`) | Apache-2.0 | Sanitized logs; reproducible against pinned `experiment_manifest` |
| `<org>/the-colonel-8b` & `<org>/the-colonel-32b` | Phase 11 | Final BF16 safetensors, SFT intermediate checkpoints, FP8/GGUF quantized variants (incl. legacy/desktop targets) | Apache-2.0 | OSAID 1.0 audit pass + `model-index` synced from `results/` |

---

## 4. Compute & Hardware Topology Strategy

Post-training kernel models fails catastrophically when training and untrusted GPU code execution share the same devices (illegal memory accesses trigger sticky CUDA context faults that crash FSDP/NCCL collectives). Our compute topology separates concerns cleanly:

1. **Dual-Track Model Sizing (Fast-Iterate + Flagship):**
   - **Pilot Track (`~8B`, e.g., Qwen3-8B):** Validates data mixtures, SFT sequence packing, multi-turn RLVR reward shaping, and sandbox stability quickly on `1× (8×H100/H200)` or rented spot nodes at $<25\%$ of flagship cost.
   - **Flagship Track (`~30B–32B`, e.g., Qwen3-32B / Qwen3-Coder-30B-A3B / QwQ-32B):** Runs only after the 8B track clears compile-rate, speedup, and anti-reward-hacking gates on `2–4× (8×H100 80GB or 8×H200 141GB)` nodes.
2. **Disaggregated Execution Verification Pool:**
   - Dedicated verification GPUs physically separated from training nodes, serving an RPC/queue verification endpoint (inspired by `Thermite`'s independent judge and `Prime-RL`'s async verifier).
   - **Tier 1 Verifiers:** H100 (SM90a) / B200 (SM100) / L40S (SM89) worker pool for datacenter CUDA/Triton/CUTLASS/ThunderKittens rollouts.
   - **Tier 2 & 3 Local Lab Verifiers ("HACK Lab"):** 3× NVIDIA DGX Spark and legacy Tesla P100 (SM60) / consumer GPUs for constant-harness benchmarking of desktop serving and `llama.cpp`/quantized kernels.
3. **Local CPU Control Plane:**
   - Planning, schema checks, static AST screening, decontamination prototyping, metric aggregation, and LaTeX table export run locally with zero GPU cost (`bash scripts/check.sh`).

---

## 5. Risk Register & Mitigations

| Risk | Severity | Failure Mode | Mitigation |
| :--- | :--- | :--- | :--- |
| **Reward Hacking** | Critical | Model monkey-patches `torch`, calls reference ops, caches outputs, skips CUDA sync, or exploits lazy evaluation to score fake speedups. | Independent untouchable judge (`src/the_colonel/sandbox/policy.py`), AST banlist, rootless `--network=none` containers, randomized multi-shape/multi-dtype/multi-seed tensors, explicit `torch.cuda.synchronize()`, L2 cache flush, and red-team exploit tests in Phase 06. |
| **CUDA Sticky Errors & OOMs** | High | Illegal memory access or kernel hang crashes training workers or corrupts GPU memory across rollouts. | Strict physical disaggregation of training and verification GPUs; ephemeral per-candidate subprocess/container with hard cgroup RAM limits and wall-clock timeouts; automatic worker health probes and recycle. |
| **Benchmark Contamination** | High | Scraped GitHub repos or synthetic seeds leak KernelBench/TritonBench/FlashInfer-Bench/EvalPlus problems, invalidating paper claims. | Multi-stage decontamination (exact SHA-256 + 13-gram/MinHash + AST canonical hashing) prior to SFT/RLVR; publish decontamination audit reports alongside datasets. |
| **License Taint** | High | GPL/AGPL, non-commercial, or proprietary NVIDIA EULA code slips into scraped or community corpora. | Hard SPDX allowlist enforced in `configs/project.yaml` and `src/the_colonel/scraping/spdx.py`; GitHub API license check + file-header audit + mandatory attestation in `call-for-data-app`. |
| **Compute Cost Overruns** | Medium | Unstable RLVR runs burn H100/H200 hours without improving `fast_1`. | Mandatory 8B pilot gate before 32B scale-up; Dr. GRPO / DAPO stability knobs; early-stopping checkpoints every $N$ steps evaluated on held-out validation kernels; budget cap in `experiment_manifest`. |
| **General Coding Regression** | Medium | Narrow kernel RL degrades general Python/C++ reasoning or instruction following. | Replay mixture of clean general coding traces in SFT; hard regression gates on LiveCodeBench and EvalPlus (`<= 2.0` pt drop max in `configs/eval/suite.yaml` via `colonel eval`). |
| **Sibling Repo Drift (`call-for-data-app` / `fxbot`)** | Low–Med | Draft ingestion schema or doc structure diverges from local sibling repositories. | Clearly versioned `v0.1-draft` contract in `schemas/call_for_data_submission.schema.json`; explicit reconciliation task in Phase 01 & Phase 04 checklists. |

---

## 6. Immediate Zero-to-Hero Next Actions

1. **Run Local Sanity Checks:** Verify the repository control plane passes offline:
   ```bash
   bash scripts/check.sh
   PYTHONPATH=src python3 -m the_colonel status
   ```
2. **Rubber-Duck Open Decisions (`D1`–`D8`):** Work through [`docs/rubber-ducking.md`](./rubber-ducking.md) interactively using the `colonel-rubber-duck` skill to lock in HF namespace, base model track, GPU matrix, RLVR framework, and paper target, minting ADRs in [`docs/decisions/`](./decisions/README.md).
3. **Sync Local Sibling Contracts:** Reconcile `schemas/call_for_data_submission.schema.json` against `~/github/call-for-data-app` and check any desired style sync against `~/github/fxbot/docs/research-directive.md`.
4. **Close Phase 01 and Enter Phase 03:** Once ADRs (`D1`–`D8`) are logged and sibling repo sync is complete (Phase 02 is already `completed` with `bash scripts/check.sh` green), mark `phase-01` `completed` via `colonel-phase-planner` and launch [Phase 03: Implementation Research](./phases/03-implementation-research.md).
