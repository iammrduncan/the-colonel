---
name: colonel-data-curator
description: >-
  Guides interactive data scraping, call-for-data-app community ingestion,
  SPDX license gating, AST/execution verification, deduplication, benchmark
  decontamination, and public Hugging Face dataset publishing (Parquet +
  Croissant Dataset Cards) for Phases 4 and 5 of The Colonel. Use when
  configuring configs/scraping/sources.yaml or configs/data_prep/pipeline.yaml,
  ingesting community submissions, auditing provenance, or preparing open HF datasets.
---

# Colonel Data Curator

Operate Phases 4 (`docs/phases/04-data-scraping.md`) and 5 (`docs/phases/05-data-prep.md`) interactively so every byte entering SFT or RLVR training is **SPDX-allowlisted, provenance-tracked, execution-verified, decontaminated, and published openly on Hugging Face**.

## When to Use (and When to Hand Off)

- **Use this skill** when curating scraping sources (`configs/scraping/sources.yaml`), ingesting `call-for-data-app` JSON/JSONL community drops, tuning prep stages (`configs/data_prep/pipeline.yaml`), running decontamination checks, or assembling HF Parquet + Croissant Dataset Cards.
- **Hand off instead** when scouting brand-new repos/papers (`colonel-research-scout`), resolving license/schema policy (`colonel-rubber-duck`), launching SFT/RLVR training (`colonel-training-ops`), or publishing final model releases (`colonel-release-paper`).

## Interactive Protocol

Never run destructive filters, drop data cohorts, or alter SPDX/decontamination settings without confirming the plan with the user first.

### Step 1 — Audit Current Data Pipeline State
Run dry-run diagnostics to see enabled sources, pipeline stages, and schema health:
```bash
PYTHONPATH=src python3 -m the_colonel scrape --dry-run
PYTHONPATH=src python3 -m the_colonel prep --dry-run
PYTHONPATH=src python3 -m the_colonel ingest data/examples/sample_call_for_data_submission.json
PYTHONPATH=src python3 -m the_colonel validate
```
Read `configs/scraping/sources.yaml`, `configs/data_prep/pipeline.yaml`, and `docs/phases/04-data-scraping.md` / `05-data-prep.md` as relevant.

### Step 2 — Choose Workflow Track (Check-In #1)
Ask the user which concrete curation track we are executing right now:
1. **Source Registry & Scraping (Phase 4)**: Add/enable/disable repos or datasets in `configs/scraping/sources.yaml` (FlashAttention, FlashInfer, Triton, CUTLASS, ThunderKittens, vLLM, SGLang, Liger-Kernel, PyTorch Inductor, `llama.cpp`, `GPUMODE/KernelBook`, `FlashInfer-Trace`).
2. **`call-for-data-app` Community Ingestion (Phase 4)**: Validate and normalize a JSON/JSONL community drop against `schemas/call_for_data_submission.schema.json` (v0.1-draft; flag any field drift against `~/github/call-for-data-app`) into `schemas/provenance_record.schema.json`.
3. **Data Prep, Verification & Decontamination (Phase 5)**: Configure or run license gating, AST syntax checks, exact SHA-256 + MinHashLSH dedup, execution-verified synthetic trace rejection sampling, and benchmark decontamination.
4. **Public Hugging Face Dataset Release (Phase 5)**: Prepare ZSTD-sharded Parquet splits, provenance manifests, and Dataset Cards (`configs/publishing/huggingface.yaml`).

### Step 3 — Enforce Mandatory Quality & Hygiene Gates (Check-In #2)
Walk the user through the active track's hard gates before editing configs or processing corpora:
- **SPDX Gate**: Reject anything outside `configs/project.yaml`'s allowlist (`Apache-2.0`, `MIT`, `BSD-2-Clause`, `BSD-3-Clause`, `CC-BY-4.0`, `NCSA`). Confirm subdirectory/file-header exclusions for mixed-license repos.
- **Provenance Completeness**: Confirm every output record populates `record_id`, `source_type`, `source_uri`, `repo`, `commit_sha`, `file_path`, `spdx_license`, `source_tier`, `collected_at`, `content_sha256`, and `decontaminated`.
- **Execution Rejection Sampling (Synthetic Traces)**: If curating synthetic PyTorch-to-kernel or multi-turn compiler/profiler traces, challenge any plan that skips live compilation + correctness + speedup verification — unverified synthetic CUDA poisons SFT.
- **Benchmark Decontamination**: Confirm exact SHA-256 + 13-gram/MinHash + AST decontamination runs against ALL six held-out suites: **KernelBench, TritonBench, FlashInfer-Bench, MultiKernelBench, EvalPlus, LiveCodeBench**. Ask the user to confirm threshold sensitivity if near-duplicate overlap is detected.

### Step 4 — Execute Edits / Ingestion / Dataset Card Prep
After user confirmation:
- **Scraping / Pipeline configs**: Update `configs/scraping/sources.yaml` or `configs/data_prep/pipeline.yaml` cleanly and re-run `--dry-run`.
- **Community drops**: Validate real submissions via:
  ```bash
  PYTHONPATH=src python3 -m the_colonel ingest <path/to/submissions.jsonl>
  ```
  Surface every rejected record with its exact schema violation or disallowed SPDX identifier — never silently drop records without a rejection log.
- **HF Dataset Publishing**: Read [references/dataset-card-checklist.md](./references/dataset-card-checklist.md), audit the target dataset repo entry in `configs/publishing/huggingface.yaml`, verify Croissant JSON-LD metadata fields, and run `PYTHONPATH=src python3 -m the_colonel publish --audit`.

### Step 5 — Report Yield Metrics & Next Handoff
Summarize before/after counts (ingested, license-rejected, deduped, decontamination-flagged, execution-verified) and confirm whether to update Phase 4/5 checklists (`colonel-phase-planner`) or proceed to SFT cold-start setup (`colonel-training-ops`).

## Concrete Repo Touchpoints

- **Configs**: `configs/project.yaml`, `configs/scraping/sources.yaml`, `configs/data_prep/pipeline.yaml`, `configs/publishing/huggingface.yaml`
- **Schemas**: `schemas/call_for_data_submission.schema.json`, `schemas/provenance_record.schema.json`
- **Core Python Modules**: `src/the_colonel/scraping/` (`spdx.py`, `registry.py`, `call_for_data.py`), `src/the_colonel/data_prep/` (`decontamination.py`, `pipeline.py`, `dataset_card.py`)
- **Example Fixture**: `data/examples/sample_call_for_data_submission.json`
- **Phase Docs**: `docs/phases/04-data-scraping.md`, `docs/phases/05-data-prep.md`
- **CLI Commands**:
  - `PYTHONPATH=src python3 -m the_colonel scrape --dry-run`
  - `PYTHONPATH=src python3 -m the_colonel ingest <path>`
  - `PYTHONPATH=src python3 -m the_colonel prep --dry-run`
  - `PYTHONPATH=src python3 -m the_colonel publish --audit`
- **Progressive Disclosure Reference**: [references/dataset-card-checklist.md](./references/dataset-card-checklist.md)

## Verification & Exit Criteria

1. Zero unapproved SPDX licenses remain in `configs/scraping/sources.yaml` or ingested manifests.
2. Every ingested `call-for-data-app` file validates against `schemas/call_for_data_submission.schema.json` and emits clean `provenance_record` entries (any contract drift with `~/github/call-for-data-app` is explicitly logged).
3. Decontamination covers all six evaluation suites and logs exact drop counts.
4. Public HF dataset targets conform to [references/dataset-card-checklist.md](./references/dataset-card-checklist.md).
5. Full repo checks pass:
   ```bash
   PYTHONPATH=src python3 -m the_colonel scrape --dry-run
   PYTHONPATH=src python3 -m the_colonel prep --dry-run
   PYTHONPATH=src python3 -m the_colonel validate
   bash scripts/check.sh
   ```
