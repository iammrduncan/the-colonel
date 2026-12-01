# Hugging Face Parquet & Croissant Dataset Card Checklist

Use this checklist in Step 4 of `colonel-data-curator` before publishing ANY dataset tier listed in `configs/publishing/huggingface.yaml`.

---

## 1. The Colonel Public Dataset Portfolio

All five dataset tiers are published openly under permissive licenses (OSAID 1.0):

| Dataset Tier | Contents | Format |
| :--- | :--- | :--- |
| `raw-manifests` | Immutable commit SHAs, file paths, SPDX metadata, and scrape timestamps (no unlicensed blobs). | ZSTD Parquet + JSONL manifest |
| `community-call-for-data` | Schema-validated `call-for-data-app` community kernel pairs, PR diffs, profiling traces, and quant/engine recipes. | ZSTD Parquet |
| `curated-kernels` | SPDX-gated, AST-validated, deduplicated, and decontaminated kernel & inference optimization corpus. | ZSTD Parquet |
| `sft-traces` | Execution-verified multi-turn PyTorch-to-kernel & compiler/profiler reasoning traces (rejection-sampled on real GPUs). | ZSTD Parquet |
| `rlvr-trajectories` | Verified multi-turn RLVR rollout trajectories with reward breakdowns, compiler logs, and sandbox config hashes. | ZSTD Parquet |

---

## 2. Parquet Packaging Requirements

- [ ] Sharded cleanly (~250–500 MB per shard) with `ZSTD` compression under `data/train-00000-of-NNNNN.parquet` (and `validation` / `manifest` splits where applicable).
- [ ] Explicit PyArrow schema matches `schemas/provenance_record.schema.json` fields (`record_id`, `source_type`, `source_uri`, `repo`, `commit_sha`, `file_path`, `spdx_license`, `source_tier`, `collected_at`, `content_sha256`, `decontaminated`).
- [ ] Deterministic sort order (e.g., by `record_id` or `content_sha256`) so rebuilds are reproducible.
- [ ] No raw secrets, API keys, local host paths, or contributor PII outside explicit opted-in attribution handles.

---

## 3. Hugging Face Dataset Card YAML Frontmatter

Verify the generated `README.md` Dataset Card (from `src/the_colonel/data_prep/dataset_card.py`) includes:

- [ ] `license:` — Permissive SPDX tag (`apache-2.0` or explicit `other` / multi-license breakdown matching only allowlisted SPDX tags).
- [ ] `language:` — `en` (and `code` noted in tags).
- [ ] `task_categories:` — e.g., `text-generation` (code/kernel synthesis & optimization).
- [ ] `tags:` — `cuda`, `triton`, `gpu-kernels`, `inference-optimization`, `rlvr`, `open-source`, `the-colonel`.
- [ ] `pretty_name:` — Human-readable dataset title matching `configs/publishing/huggingface.yaml`.
- [ ] `configs:` / `data_files:` — Explicit split paths so Hugging Face Dataset Viewer & Croissant auto-index cleanly.
- [ ] `size_categories:` — Accurate row-count bracket.

---

## 4. Mandatory Narrative Sections & Croissant Verification

- [ ] **Dataset Summary & Scope**: Target DSLs (`cuda`, `ptx`, `triton`, `cutlass`, `cute`, `thunderkittens`, `vllm`, `sglang`, `llama_cpp`) and target GPU architectures (H100/H200/B200, DGX Spark, P100/consumer).
- [ ] **Data Sources & License Breakdown**: Exact table of source repos/feeds, commit SHAs, row counts, and verified SPDX licenses (including `call-for-data-app` attribution).
- [ ] **Curation & Filtering Funnel**: Exact row counts retained/dropped at each stage (`license_gate` -> `ast_syntax_check` -> `exact_dedup` -> `minhash_dedup` -> `execution_filter` -> `decontamination`).
- [ ] **Decontamination Statement**: Exact method (SHA-256 + 13-gram/MinHash + AST) and explicit list of held-out benchmarks excluded (KernelBench, TritonBench, FlashInfer-Bench, MultiKernelBench, EvalPlus, LiveCodeBench).
- [ ] **MLCommons Croissant (`JSON-LD`) Check**: After upload to Hugging Face Hub, verify the `/croissant` endpoint returns valid JSON-LD metadata with `recordSet`, `field` types, `license`, and `distribution` entries (no schema warnings).
- [ ] **Reproducibility & Citation**: Link exact `the-colonel` git commit SHA, `configs/scraping/sources.yaml`, `configs/data_prep/pipeline.yaml`, and BibTeX citation.
