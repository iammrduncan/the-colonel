---
id: phase-05
number: 5
title: Data Prep, Synthetic Traces & HF Datasets
slug: data-prep
status: planned
depends_on:
  - phase-04
outputs:
  - configs/data_prep/pipeline.yaml
  - data/curated/
  - data/traces/
  - results/decontamination_report.json
---

# Phase 05: Data Prep, Synthetic Traces & HF Datasets

## Objective

Transform raw scraped kernels and `call-for-data-app` drops into clean, AST-validated, deduplicated, benchmark-decontaminated corpora and execution-verified multi-turn SFT/RLVR task datasets—published openly on Hugging Face in ZSTD-compressed Parquet with Croissant metadata.

## Scope & Non-Goals

- **In Scope:**
  - Running the ordered data prep pipeline in `configs/data_prep/pipeline.yaml`: `license_gate` → `ast_syntax_check` (Tree-sitter for CUDA/C++/Python/MLIR) → `exact_dedup` (SHA-256) → `minhash_dedup` (MinHashLSH) → `execution_filter` → `decontamination` → `hf_parquet_export`.
  - Decontaminating every split (exact + normalized 13-gram/MinHash + AST canonical hashes) against **KernelBench**, **TritonBench**, **FlashInfer-Bench**, **MultiKernelBench**, **EvalPlus**, and **LiveCodeBench**.
  - Synthesizing hardware-conditioned PyTorch→kernel pairs and **multi-turn compiler/profiler repair & hill-climbing trajectories** (physics ceiling → cheapest-first lever selection → `nvcc`/Triton/SYCL error or `ncu`/event-timing readout → interleaved A/B verdict + negative-result log → optimized patch) using open-weights teachers + **real sandbox execution rejection sampling**, explicitly upsampling and expanding high-density playbooks (`sybil-inference-optimisation-skill` `ceilings.md`/`levers.md`/`gotchas.md`/`methodology.md`, `sybil-trellis-serve`, `sybil-local-ai-registry`, `sybil-qwen-serve-b70-offload`) so multi-step hill-climbing discipline is never diluted in multi-GB code dumps.
  - Constructing clean train/validation RLVR prompt pools (including Tier 1 H100/B200, Tier 2 DGX Spark, and Tier 3 P100/`llama.cpp` held-out validation splits).
  - Publishing ZSTD-sharded Parquet datasets + YAML Dataset Cards + verified MLCommons Croissant JSON-LD to Hugging Face (`<org>/the-colonel-curated-kernels` and `<org>/the-colonel-sft-traces`).
- **Non-Goals:**
  - Running full SFT or RLVR weight updates (Phase 07).
  - Distilling from proprietary API models whose Terms of Service restrict Apache-2.0 / OSAID 1.0 dataset redistribution.

## Inputs & Dependencies

- [Phase 04: Data Scraping & `call-for-data-app` Ingestion](./04-data-scraping.md)
- `configs/data_prep/pipeline.yaml`, `src/the_colonel/data_prep/{decontamination.py,pipeline.py,dataset_card.py}`
- Decontamination reference benchmark corpora (read-only index, never mixed into training data)

## Detailed Workstreams & Checklist

- [ ] Validate stage configuration via `PYTHONPATH=src python3 -m the_colonel prep --dry-run`.
- [ ] Run Tree-sitter syntax & structural filtering across CUDA C++/PTX, Triton, CUTLASS/CuTe, ThunderKittens, and `llama.cpp` sources; drop malformed snippets and boilerplate wrappers.
- [ ] Run exact SHA-256 and MinHashLSH fuzzy deduplication (`DataTrove` / `PyArrow` / `Polars`), recording drop-rate waterfall stats per source tier.
- [ ] Execute multi-stage decontamination (exact + 13-gram + AST structural match) against KernelBench, TritonBench, FlashInfer-Bench, MultiKernelBench, EvalPlus, and LiveCodeBench; write `results/decontamination_report.json`.
- [ ] Generate hardware-conditioned SFT pairs and **6-step Physics-First hill-climbing trajectories** (`THEORY.md` roofline ceilings → cheapest-first lever order → one change per turn → interleaved A/B verdict & negative-result rationale → compiler/profiler repair → stability gates) using open-weights teachers, upsampling/expanding `sybil-inference-optimisation-skill` roofline & gotcha case studies and retaining **only** synthetic kernel traces verified by sandbox compilation + numerical correctness (`atol`/`rtol`) + non-cheating AST policy.
- [ ] Assemble balanced SFT mix (curated kernels + verified multi-turn traces + `call-for-data-app` recipes + small general-coding replay mix to prevent EvalPlus/LiveCodeBench regression) and RLVR prompt/reference-test splits.
- [ ] Export ZSTD-sharded Parquet files, generate Dataset Cards via `src/the_colonel/data_prep/dataset_card.py`, verify MLCommons Croissant JSON-LD, and publish `<org>/the-colonel-curated-kernels` and `<org>/the-colonel-sft-traces` publicly on Hugging Face.

## Concrete Deliverables & Artifact Paths

- Updated `configs/data_prep/pipeline.yaml` (pinned dedup/decontamination thresholds & mixture ratios)
- `results/decontamination_report.json` (zero-leak audit artifact cited in Phase 10 paper)
- `data/curated/*.parquet` and `data/traces/*.parquet` (local cache, gitignored)
- Public HF repos: `<org>/the-colonel-curated-kernels` and `<org>/the-colonel-sft-traces` (with Croissant JSON-LD and row-level `provenance_record` columns)

## Verification & Exit Gate

- `results/decontamination_report.json` confirms **0 exact and 0 fuzzy/AST benchmark leaks** across all held-out evaluation suites.
- 100% of rows in `<org>/the-colonel-sft-traces` pass static AST anti-hacking screening (`src/the_colonel/sandbox/policy.py`), compilation, and numerical equivalence checks.
- Every row preserves valid `provenance_record` metadata (`spdx_license` in allowlist, `decontaminated: true`).
- Both Hugging Face dataset repos load cleanly with `datasets.load_dataset(...)` and pass Croissant validation.

## Risks & Open Questions

- **Over-Aggressive Filtering:** Strict execution filtering can discard valuable real-world `vLLM`/`SGLang`/`llama.cpp` optimization PR diffs that need full-engine context to compile; keep a dedicated, clearly labeled `diff-reasoning` subset alongside standalone executable kernels.
- **Synthetic Mode Collapse:** Repeated teacher generations on narrow op families (e.g., matmul/softmax only) can overfit SFT; enforce operator-family and hardware-tier stratification quotas.

## Recommended Interactive Skill(s)

- **`colonel-data-curator`** — Drive pipeline execution, decontamination verification, Dataset Card generation, and Hugging Face dataset publishing.
