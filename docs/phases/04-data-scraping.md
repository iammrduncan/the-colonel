---
id: phase-04
number: 4
title: Data Scraping & call-for-data-app Ingestion
slug: data-scraping
status: planned
depends_on:
  - phase-02
  - phase-03
outputs:
  - configs/scraping/sources.yaml
  - data/raw/manifests/
  - data/raw/call_for_data/
  - docs/phases/04-data-scraping.md
---

# Phase 04: Data Scraping & `call-for-data-app` Ingestion

## Objective

Collect high-signal, permissively licensed GPU kernel code, optimization PR/commit diffs, profiler traces, inference serving configs, and `call-for-data-app` community submissions with strict commit-pinned provenance and zero SPDX license violations—and publish raw manifests and community drops publicly on Hugging Face.

## Scope & Non-Goals

- **In Scope:**
  - Mining allowlisted OSS repositories listed in `configs/scraping/sources.yaml` (FlashAttention, FlashInfer, Triton, CUTLASS/CuTe, ThunderKittens, vLLM, SGLang, Liger-Kernel, PyTorch Inductor, `llama.cpp`, `tensorless`-class recipes) at pinned commit SHAs.
  - Ingesting approved `tier4_literature` sources (`CC-BY-4.0` papers, open docs/books, technical articles, interactive courses/puzzles) and any pilot HF datasets promoted after contamination checks in [`docs/research/corpus-source-catalog.md`](../research/corpus-source-catalog.md) *(note: `GPUMODE/KernelBook` and `flashinfer-ai/flashinfer-trace` were quarantined in Phase 03 for Open RAIL-D licensing and FlashInfer-Bench contamination, respectively)*.
  - Pulling and validating batch exports from `~/github/call-for-data-app` via `colonel ingest` against `schemas/call_for_data_submission.schema.json`.
  - Extracting real optimization PR diffs (before/after kernel edits + benchmark tables from PR descriptions where permissively licensed).
  - Emitting normalized `schemas/provenance_record.schema.json` manifests for every collected item and publishing raw manifests + community drops to Hugging Face.
- **Non-Goals:**
  - Fuzzy deduplication, decontamination, synthetic trace generation, or SFT formatting (handled in [Phase 05](./05-data-prep.md)).
  - Scraping copyleft (`GPL`/`AGPL`), unlicensed, or proprietary vendor code.

## Inputs & Dependencies

- [Phase 02: Repository Scaffold](./02-repo-scaffold.md) (`src/the_colonel/scraping/`, `schemas/call_for_data_submission.schema.json`, `schemas/provenance_record.schema.json`)
- [Phase 03: Implementation Research](./03-implementation-research.md) (`ADR-0003` and `ADR-0006` locking `call-for-data-app` schema and source allowlist)
- Environment credentials: `GITHUB_TOKEN`, `CALL_FOR_DATA_EXPORT_PATH`, `HF_TOKEN` (see `.env.example`)

## Detailed Workstreams & Checklist

- [ ] Reconcile `schemas/call_for_data_submission.schema.json` (`v0.1-draft` → `v1.0`) against live `~/github/call-for-data-app` export files and run `colonel ingest` on sample + full snapshots.
- [ ] Audit `configs/scraping/sources.yaml` via `PYTHONPATH=src python3 -m the_colonel scrape --dry-run` to confirm every enabled source passes the 6-license SPDX allowlist.
- [ ] Run pinned-commit repository extraction capturing `.cu`, `.cuh`, `.ptx`, `.py` (Triton/CuTeDSL/Inductor/vLLM/SGLang), `.mlir`, build recipes, and optimization PR diffs with full `provenance_record` metadata.
- [ ] Extract approved `tier4_literature` sources (`arxiv_paper`, `technical_article`, `open_docs_or_book`, `course_or_puzzle`) and any pilot HF datasets cleared from [`docs/research/corpus-source-catalog.md`](../research/corpus-source-catalog.md), mapping every row into `provenance_record.schema.json`.
- [ ] Run automated file-header license scan and secret/PII scanner over scraped files and `call-for-data-app` drops; quarantine and log every rejected record.
- [ ] Snapshot raw manifests (`data/raw/manifests/`) and validated community dataset (`data/raw/call_for_data/`) to Hugging Face (`<org>/the-colonel-raw-manifests` and `<org>/the-colonel-community-call-for-data`) with Dataset Cards.

## Concrete Deliverables & Artifact Paths

- Updated `configs/scraping/sources.yaml` with pinned `commit_sha` / snapshot versions
- `data/raw/manifests/*.jsonl` (gitignored large payloads; summary manifests & stats logged in `results/` or HF)
- `data/raw/call_for_data/*.jsonl` (schema-validated community submissions)
- Quarantine audit report summarizing rejected files by reason (`spdx_rejected`, `schema_error`, `secret_detected`)
- Public HF repos: `<org>/the-colonel-raw-manifests` and `<org>/the-colonel-community-call-for-data`

## Verification & Exit Gate

- `PYTHONPATH=src python3 -m the_colonel scrape --dry-run` reports 0 SPDX violations across enabled sources.
- `PYTHONPATH=src python3 -m the_colonel ingest <call-for-data-export.jsonl>` passes 100% of accepted rows against `schemas/call_for_data_submission.schema.json` and emits valid `provenance_record` rows.
- Every raw record has non-empty `commit_sha` / `source_uri`, `spdx_license`, `content_sha256`, and `collected_at`.
- Raw manifest and community HF repos load cleanly via `datasets.load_dataset(...)` with valid Dataset Cards.

## Risks & Open Questions

- **Mixed-License Repos:** Permissive repos occasionally vendor third-party GPL/proprietary headers in subdirectories; per-file header scanning is mandatory alongside repo-level `licenseInfo`.
- **GitHub API Rate Limits:** Mining optimization PR histories across large repos (`vLLM`, `llama.cpp`, `pytorch`) requires GraphQL batching, caching, and checkpointed resumable scrapes.
- **Noisy PR Diffs:** Many PRs bundle formatting or refactor changes with kernel speedups; preserve PR metadata so Phase 05 can filter for verified perf diffs.

## Recommended Interactive Skill(s)

- **`colonel-data-curator`** — Run SPDX audits, `call-for-data-app` ingestion validation, quarantine triage, and raw HF dataset publication.
- **`colonel-research-scout`** — Vet newly discovered open kernel repos or community datasets before adding them to `configs/scraping/sources.yaml`.
