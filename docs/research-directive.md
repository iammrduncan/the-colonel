# Research Directive: The Colonel

> **Sync Notice (Sibling Repos Outside Sandbox):** This directive follows a lean, local-first, agent-sized convention designed for `iammrduncan/the-colonel`. Exact verbatim section alignment with `~/github/fxbot/docs/research-directive.md` and wire-level contract reconciliation with `~/github/call-for-data-app` are **flagged for local sync** once those sibling repositories are mounted alongside this repo.

- **Project:** The Colonel (`github.com/iammrduncan/the-colonel`)
- **Companion Ingestion App:** `call-for-data-app` (`~/github/call-for-data-app`)
- **Author / Maintainer:** Shannon Duncan (`iammrduncan`) / Hackers in the Loop
- **License & Openness Target:** Apache-2.0 (code & weights) · OSAID 1.0 compliant · Public Hugging Face datasets at every stage
- **Status:** Active (`Phase 01` — High-Level Plan & Architecture Rubber-Ducking)

---

## 1. Mission & Open-Source Ethos

**The Colonel** is an open-source, post-trained coding and systems model specialized in **GPU kernel engineering and inference optimization**. Rather than treating performance engineering as opaque magic or proprietary recipes, The Colonel treats kernel optimization as a reproducible, verifiable scientific workflow:

1. **Radical Openness (OSAID 1.0):** Every artifact required to understand, reproduce, audit, and improve the model is released openly under permissive terms:
   - Source code, evaluation harnesses, sandbox policies, and paper generation scripts under **Apache-2.0**.
   - Model weights (base-compatible checkpoints, SFT adapters/merges, final RLVR weights, and quantized GGUF/FP8 exports) under **Apache-2.0**.
   - Every dataset stage—raw scraped source manifests, `call-for-data-app` community drops, cleaned & decontaminated corpora, verified SFT pairs, and multi-turn RLVR execution trajectories—published publicly on **Hugging Face** in ZSTD-compressed Parquet with complete provenance metadata and MLCommons Croissant descriptors.
2. **Local-First & Pragmatic Engineering:** Lean core, minimal runtime dependencies, plain Markdown and YAML/JSON contracts, and reproducible CLI commands (`PYTHONPATH=src python3 -m the_colonel ...`). Heavy ML frameworks live behind optional extras and dedicated training/verification nodes, never bloating the control plane.
3. **Verifiable Execution Over Vibes:** Kernel claims are meaningless without compiled binaries, numerical correctness across randomized inputs, and wall-clock/hardware-counter measurements taken under an untouchable judge. Inspired by `Thermite`'s independent code-based judge and `benchmarks.iammrduncan.com`'s constant-harness discipline, **no candidate kernel or model checkpoint advances without automated verification**.

---

## 2. Relationship to `call-for-data-app`

`call-for-data-app` is the community-facing companion application where GPU hackers, systems engineers, and inference tinkerers contribute real-world optimization data to The Colonel. This repository (`the-colonel`) is the **implementation, curation, post-training, benchmarking, and publishing engine** that consumes those submissions.

- **Boundary:** `call-for-data-app` owns community UX, submission intake, contributor attestation, and export generation. `the-colonel` owns schema validation (`schemas/call_for_data_submission.schema.json`, currently `v0.1-draft`), SPDX license gating, execution verification, deduplication, decontamination, dataset packaging, training, evaluation, and release.
- **Accepted Community Artifacts:**
  - Paired reference-vs-optimized kernels (`kernel_pair`)
  - Real-world optimization pull requests / commit diffs (`optimization_pr`)
  - Hardware profiler traces (`ncu`, `nsys`, CUDA event timelines — `profiler_trace`)
  - Quantization formats and custom engine recipes (e.g., `llama.cpp`/GGUF, `tensorless`/PN3-style formats — `quantization_recipe`)
  - Serving & runtime tuning configs (`vLLM`, `SGLang`, `llama.cpp`, `FlashInfer` — `inference_config`)
- **Mandatory Provenance & Attestation:** Every ingested submission must declare an allowlisted SPDX license (`Apache-2.0`, `MIT`, `BSD-2-Clause`, `BSD-3-Clause`, `CC-BY-4.0`, `NCSA`), contributor attribution, source provenance, and target hardware/DSL metadata before entering `data/curated/` or public Hugging Face datasets.
- **Pending Reconciliation:** Exact wire format, export endpoint/file layout, and license attestation fields will be reconciled directly against `~/github/call-for-data-app` in [Phase 04](./phases/04-data-scraping.md) and tracked in [Decision D1](./rubber-ducking.md#d1-call-for-data-app-schema-contract--hugging-face-namespace).

---

## 3. Target Problem Space

General-purpose coding LLMs frequently emit syntactically plausible GPU kernels that fail to compile, silently produce NaNs/wrong reductions, miss coalesced memory access, stall on shared-memory bank conflicts, or lose to `torch.compile` and vendor libraries. Moreover, mainstream benchmarks fixate exclusively on flagship datacenter GPUs while ignoring local clusters and legacy/budget hardware.

The Colonel targets **three hardware tiers** across **modern kernel DSLs and inference engines**:

| Hardware Tier | Representative Targets | Compute Capability / Traits | Optimization Focus |
| :--- | :--- | :--- | :--- |
| **Tier 1 — Datacenter Flagship** | NVIDIA H100, H200, B200 | SM90a / SM100; TMA, WGMMA/TCGen05, FP8/MXFP8/NVFP4, high HBM3/3e bandwidth | Warp specialization, persistent kernels, fused attention/MoE, async copy overlap |
| **Tier 2 — Compact Desktop / Local Cluster** | NVIDIA DGX Spark (single & 3× cluster), RTX 4090/5090, L40S | SM89 / SM100-class / unified-memory Grace-Blackwell | Memory-bandwidth efficiency, multi-node/NVLink-free communication overlap, local serving latency |
| **Tier 3 — Legacy & Budget GPUs** | NVIDIA Tesla P100 16GB (SM60), V100 (SM70), A100 (SM80), consumer Turing/Ampere | No Tensor Cores on SM60; limited SRAM; bandwidth- and ALU-bound regimes | Custom low-bit dequantization (e.g., `tensorless`/PN3-style 3-bit/4-bit kernels), FP16/FP32 vectorization, `llama.cpp` CUDA/MMQ kernels |

**Target Kernel DSLs & Inference Stack:**
- **Low-Level Kernels:** CUDA C++ / PTX, CUTLASS / CuTe (C++ & Python CuTeDSL), ThunderKittens 2.0
- **Compiler & Tile DSLs:** OpenAI Triton, PyTorch Inductor (`torch.compile`), TileLang, PyTorch Helion, MLIR/TVM
- **Inference & Serving Engines:** vLLM, SGLang, FlashInfer, FlashAttention-2/3/4, Liger-Kernel, `llama.cpp` (CUDA/GGUF quantized inference)

---

## 4. Core Research Questions & Falsifiable Hypotheses

Every engineering phase maps to concrete questions we can test and falsify:

| ID | Stage | Research Question | Falsifiable Hypothesis |
| :--- | :--- | :--- | :--- |
| **RQ1** | Data Sourcing | Does combining permissively licensed repo mining (PR diffs, kernels) with `call-for-data-app` community recipes outperform scraped static kernels alone? | **H1:** Adding real optimization diffs + community recipes improves Level-2/3 KernelBench `fast_1` by $\ge 5$ percentage points over static kernel files alone at matched token budget. |
| **RQ2** | Synthetic Traces | Does execution-verified multi-turn debugging/profiling trajectory synthesis improve cold-start SFT over single-shot PyTorch→kernel pairs? | **H2:** Rejection-sampled multi-turn traces (code → compile error/profiler readout → patch) raise baseline compile rate by $\ge 15$ pts and prevent RLVR cold-start collapse. |
| **RQ3** | Base Model | What is the capability-vs-iteration frontier between an 8B fast-iteration model and a 32B flagship Apache-2.0 base (Qwen3 / Qwen3-Coder / QwQ-32B)? | **H3:** An 8B model validates data/reward pipelines at $<25\%$ compute cost, while scaling the validated recipe to 32B yields statistically significant `fast_1.5` and `fast_2` gains on fused/multi-op kernels. |
| **RQ4** | SFT vs RLVR | How much of kernel speedup comes from SFT imitation versus multi-turn Reinforcement Learning with Verifiable Rewards (GRPO / Dr. GRPO / DAPO)? | **H4:** Multi-turn RLVR with compiler + timing feedback beats SFT-only on `fast_1` and geometric mean speedup vs `torch.compile`, with Dr. GRPO/DAPO reducing length collapse vs vanilla GRPO. |
| **RQ5** | Judge & Anti-Hacking | Can a disaggregated, untouchable execution judge (Thermite-style isolation + AST banlist + multi-shape/dtype/seed fuzzing) prevent reward hacking without killing throughput? | **H5:** Combining static AST screening, rootless `--network=none` worker containers, L2 cache flush, and randomized shape/dtype validation catches $>99\%$ of synthetic cheat patterns (reference delegation, timing bypass, hardcoded outputs) with $<15\%$ verification overhead. |
| **RQ6** | Cross-Tier Transfer | Do optimization priors learned on datacenter GPUs transfer to compact (DGX Spark) and legacy/quantized targets (`llama.cpp` / P100 SM60)? | **H6:** Hardware-conditioned prompting (`sm_arch`, SRAM size, tensor-core availability) plus Tier 2/3 training mixtures improves target-specific speedup without regressing SM90/SM100 metrics. |
| **RQ7** | Regression Guardrails | Can we achieve large kernel & serving gains without degrading general software engineering capability? | **H7:** Retaining a small replay mix of general coding/reasoning data keeps LiveCodeBench and EvalPlus (`HumanEval+`/`MBPP+`) within $\le 2.0$ percentage points of the base checkpoint. |

---

## 5. Non-Negotiable Engineering & Scientific Constraints

These invariants apply across all 11 phases and cannot be waived for convenience:

1. **Strict SPDX License Allowlist:** Only `Apache-2.0`, `MIT`, `BSD-2-Clause`, `BSD-3-Clause`, `CC-BY-4.0`, and `NCSA` content enters training corpora. Every row carries verifiable provenance (`schemas/provenance_record.schema.json`). Copyleft (`GPL`/`AGPL`), non-commercial (`CC-BY-NC`), and unlicensed scrapes are rejected at ingestion.
2. **Zero Benchmark Contamination:** Every training and synthetic corpus undergoes exact SHA-256, normalized 13-gram/MinHash, and AST structural decontamination against KernelBench, TritonBench, FlashInfer-Bench, MultiKernelBench, EvalPlus, and LiveCodeBench before any training run starts. Decontamination reports are archived and published.
3. **Disaggregated, Untouchable Verification:** Untrusted candidate kernels **never** execute on training GPUs. Verification runs on dedicated, isolated worker GPUs inside ephemeral rootless containers (`--network=none`, strict cgroup memory/CPU limits, hard wall-clock timeouts) where the model has zero read/write access to judge code, reference tensors, or timing harnesses.
4. **Constant-Harness Pre-vs-Post Evaluation:** Baseline (untrained base model), SFT checkpoint, and RLVR checkpoint are evaluated on the **exact same** hardware, driver/CUDA version, runtime flags, warmups, and seed sets, logged as schema-validated `schemas/benchmark_result.schema.json` artifacts with `config_sha256` digests.
5. **Reproducible Paper & Release Artifacts:** Every table and plot in `paper/main.tex` is programmatically generated from versioned `results/` JSON artifacts via `paper/scripts/export_tables.py`. No hand-transcribed benchmark numbers.
6. **Zero-Install Local Control Plane:** Core repo tooling (`src/the_colonel/`) runs on Python 3.11+ stdlib + `PyYAML` + `jsonschema` (`bash scripts/check.sh`) so planning, validation, schema checks, and reporting work cleanly on CPU-only developer laptops and CI runners.

---

## 6. Stage Gates & Governance

Progress across the [11-phase lifecycle](./high-level-plan.md) is gated by concrete evidence rather than calendar dates:

- **Gate A — Architecture & Contracts (`Phases 01–02`):** High-level plan, rubber-ducking workbook, ADRs, schemas, configs, CLI, and `bash scripts/check.sh` green.
- **Gate B — Research & Data Purity (`Phases 03–05`):** Literature/stack decisions locked via ADRs (`docs/decisions/`), SPDX audit passes with 0 violations, decontamination report shows 0 leaks, and raw/community/curated/trace datasets are published publicly on Hugging Face.
- **Gate C — Safe Sandbox & Verified Training (`Phases 06–07`):** Red-team anti-reward-hacking suite achieves 100% cheat rejection, SFT cold-start lifts compile/correctness rates cleanly, and RLVR runs converge with logged `experiment_manifest` records and reproducible checkpoints.
- **Gate D — Constant-Harness Proof (`Phases 08–09`):** Baseline vs SFT vs RLVR benchmarks confirm statistically meaningful `fast_p` / speedup / serving gains while passing general coding regression gates (`colonel eval`).
- **Gate E — Open Science Release (`Phases 10–11`):** Reproducible arXiv paper builds directly from `results/` JSON, OSAID 1.0 audit (`colonel publish --audit`) passes, and all datasets, weights, and cards are live on Hugging Face.

Major architectural or scope pivots are decided interactively via [`docs/rubber-ducking.md`](./rubber-ducking.md) (paired with the `colonel-rubber-duck` skill) and recorded as immutable ADRs in [`docs/decisions/`](./decisions/README.md).

---

*Sync Reminder: Once `~/github/fxbot/docs/research-directive.md` and `~/github/call-for-data-app` are available in the workspace, reconcile heading conventions and the `v0.1-draft` ingestion schema against those sibling repositories and record any changes in a new ADR.*
