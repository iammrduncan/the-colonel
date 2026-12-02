# SPDX License Verification & Provenance Reference

Reference guide for `colonel-research-scout` (and shared with `colonel-data-curator`) to keep The Colonel's open-source datasets legally clean, OSAID 1.0 compliant, and fully traceable across code repos, datasets, papers, articles, and open books/docs.

---

## 1. Approved SPDX Allowlist (`configs/project.yaml`)

Only repositories, files, datasets, papers, articles, books/docs, and community submissions under these exact SPDX identifiers may be ingested into The Colonel's training or public Hugging Face datasets:

| SPDX Identifier | Notes & Verification Requirement |
| :--- | :--- |
| `Apache-2.0` | Preferred. Preserve `NOTICE` / attribution metadata in provenance records. |
| `MIT` | Permissive. Preserve copyright holder in source metadata. |
| `BSD-2-Clause` | Permissive. Verify no extra non-standard advertising clause. |
| `BSD-3-Clause` | Permissive. Common across NVIDIA/CUTLASS/FlashAttention/CUDA repos. |
| `CC-BY-4.0` | Acceptable for datasets, benchmark traces, arXiv papers, articles, and open books/documentation; track attribution. |
| `NCSA` | Permissive (LLVM/UIUC lineage). Verify exact SPDX tag. |

### Automatic Rejects (Never Ingest — Log as Reference-Only)
- **Copyleft / Reciprocal**: `GPL-2.0`, `GPL-3.0`, `LGPL-*`, `AGPL-3.0`, `MPL-2.0`, `CC-BY-SA-*` (share-alike obligations conflict with clean Apache-2.0 redistribution and mixed training corpora).
- **Non-Commercial / Research-Only**: `CC-BY-NC-*`, custom "academic use only" licenses, proprietary NVIDIA EULA samples without BSD/Apache dual-licensing.
- **Unlicensed / Ambiguous / Copyrighted**: GitHub repos with no `LICENSE` file ("All Rights Reserved" by default), `NOASSERTION`, commercial textbooks (e.g., *Programming Massively Parallel Processors*), personal blogs with no explicit open license, and arXiv preprints under arXiv's default non-exclusive perpetual license rather than `CC-BY-4.0`.

---

## 2. Two-Level License Verification Protocol

A top-level GitHub `LICENSE` badge or blog footer is **never sufficient on its own**:

1. **Repository / Dataset / Publication Level**:
   - Check the canonical `LICENSE` / `COPYING` file and GitHub API `licenseInfo`, Hugging Face Dataset Card YAML `license:` field, or arXiv submission license link (`creativecommons.org/licenses/by/4.0/`).
   - Reject `NOASSERTION`, `Other`, or missing license declarations until raw license text is inspected and confirmed to match an allowlisted SPDX text.
2. **Subdirectory & File-Header Audit**:
   - Kernel and inference repos frequently vendor `third_party/`, `3rdparty/`, `external/`, or C/CUDA headers under stricter licenses (e.g., GPL tools or proprietary benchmark headers).
   - Check for `SPDX-License-Identifier:` headers and nested `LICENSE` files; record explicit exclude globs in `configs/scraping/sources.yaml` notes whenever a repo mixes licenses.

---

## 3. Source Tiers & Corpus Contribution Roles

### Source Tiers (`configs/scraping/sources.yaml` & `schemas/provenance_record.schema.json`)

Assign every approved source one of the four canonical `source_tier` values:

| Tier | Description | Examples |
| :--- | :--- | :--- |
| `tier1_gold` | Primary verified GPU/CPU kernel & inference libraries and canonical compiler/engine codebases. | FlashAttention, FlashInfer, Triton, CUTLASS, ThunderKittens, vLLM, SGLang, Liger-Kernel, PyTorch Inductor, `llama.cpp`, Composable Kernel, MLX, oneDNN. |
| `tier2_community` | Open community kernel corpora, production trace datasets, and validated `call-for-data-app` drops. | `call-for-data-community` (`call-for-data-app`), verified GitHub optimization PRs, community engines & quantization recipes (`tensorless`, `Scream-P100`, `TensorFold`), permissive HF datasets (`nvidia/Nemotron-SFT-CUDA-v1`). |
| `tier3_synthetic` | Execution-verified synthetic PyTorch-to-kernel pairs and multi-turn compiler/profiler reasoning traces (rejection-sampled on real hardware). | `synthetic_verified` SFT traces and verified RLVR trajectories. |
| `tier4_literature` | Openly licensed systems/MLSys/OSDI/SOSP papers, technical engineering articles, open books/docs, formal ISA/hardware specs, and interactive GPU/Triton courses & puzzles (`CC-BY-4.0` / `MIT` / `Apache-2.0` / `BSD-*`). | `arxiv_paper`, `open_access_paper`, `technical_article`, `open_docs_or_book`, `isa_or_hw_spec`, `course_or_puzzle` artifacts and verified profiling/architecture guides. |

### Corpus Contribution Roles (`corpus_role`)

Categorize every source by what capability it teaches the model in `docs/research/corpus-source-catalog.md` and `configs/scraping/sources.yaml`:

| `corpus_role` | What It Contributes to Training |
| :--- | :--- |
| `production_kernels` | Canonical high-performance CUDA, Triton, CUTLASS/CuTe, HIP/CK, Metal/MLX, and fused operator implementations. |
| `optimization_evolution_diffs` | Real git commit/PR before→after kernel diffs, code-review critiques, and measured speedup rationales (`ADR-0006`). |
| `compiler_dsl_lowering` | Compiler passes, MLIR/Triton/Inductor lowering templates, and autotuning heuristics. |
| `serving_and_quantization` | End-to-end inference engine kernels (`vLLM`, `SGLang`, `FlashInfer`, KV-cache, speculative decoding, FP8/FP4/GGUF/low-bit quantization). |
| `hw_architecture_theory` | Hardware memory hierarchy, warp/wavefront scheduling, TMA/WGMMA/MFMA, roofline modeling, and performance engineering explanations (open papers, articles, books/docs). |
| `legacy_gpu_and_cpu_simd` | Legacy/budget GPUs (SM60 P100, Vulkan, OpenCL) and CPU SIMD (`AVX2`, `AVX-512`, `AMX`, `NEON`, `SVE`) microkernels. |
| `debugging_and_agent_traces` | Consented community agent trajectories (`call-for-data-app`), profiler traces, and execution-verified multi-turn compile/debug loops. |

---

## 4. Mandatory Row-Level Provenance & Extensible Source Types (`schemas/provenance_record.schema.json`)

Every scouted source must be capable of populating all required provenance fields before it can advance to Phase 4 scraping:

- `record_id` — Stable unique identifier
- `source_type` — Currently one of:
  - `github_repo` — Pinned-commit open-source code repository or commit/PR evolution stream
  - `hf_dataset` — Pinned-revision Hugging Face dataset
  - `call_for_data` — Consented community drop from `call-for-data-app`
  - `arxiv_paper` — Explicitly `CC-BY-4.0` licensed paper hosted on arXiv (`arxiv.org/abs/<id>`)
  - `open_access_paper` — Explicitly allowlisted (primarily `CC-BY-4.0`) peer-reviewed conference/journal paper outside arXiv (e.g., ACM DL Crossref-verified CC-BY-4.0, ACL Anthology post-2016 CC-BY-4.0, OUP/PMC, PeerJ, or authenticated OpenReview API v2 `license: "CC BY 4.0"` proceedings); never infer from OpenAlex alone or generic "Open Access" banners (`commit_sha: "n/a"`, pinned via DOI / ACL slug / immutable PDF SHA-1)
  - `technical_article` — Explicitly open-licensed engineering blog post, deep dive, or optimization write-up
  - `open_docs_or_book` — Explicitly open-licensed textbook, hardware glossary, or official narrative documentation/guide
  - `isa_or_hw_spec` — Formal normative hardware ISA, binary-IR grammar, or low-level GPU/accelerator specification source (e.g., RISC-V Vector/ISA manuals, oneAPI/Level Zero specs, SPIR-V JSON grammars, Khronos AsciiDoc/XML spec sources; strictly exclude proprietary rendered PDFs)
  - `course_or_puzzle` — Explicitly open-licensed interactive GPU/Triton puzzles, notebooks, or university/community lecture code & materials
  - `synthetic_verified` — Open-weights teacher / RLVR artifact verified on a Thermite worker
- `source_uri` — Canonical HTTPS URL or HF dataset URI
- `repo` — Repository slug (`owner/name`) or publisher/publication identifier
- `commit_sha` — Immutable git commit SHA, HF revision SHA, or `n/a` when non-git (never floating `main`!)
- `file_path` — Relative path within the source repo/archive or canonical document slug
- `spdx_license` — Verified SPDX string from the allowlist
- `source_tier` — One of `tier1_gold`, `tier2_community`, `tier3_synthetic`, `tier4_literature`
- `collected_at` — UTC ISO-8601 timestamp
- `content_sha256` — SHA-256 digest of normalized content
- `decontaminated` — Boolean flag set only after Phase 5 decontamination passes
- `corpus_role` *(optional in schema, required in catalog & `sources.yaml`)* — Contribution role from Section 3

### Protocol for Adding a Newly Discovered Source Type

`colonel-research-scout` is explicitly authorized to propose and—upon user approval—extend `source_type` when scouting uncovers a legitimately new SPDX-compliant medium (e.g., `conference_talk_transcript`, `compiler_spec_or_isa_doc`, `course_notebook`):

1. Propose the lowercase `snake_case` name, SPDX eligibility rule, and exact mapping to required provenance fields (`source_uri`, `repo`, `commit_sha`, `file_path`, `content_sha256`) in Check-In #2.
2. After user confirmation, update all four synchronized files together:
   - `schemas/provenance_record.schema.json` (`properties.source_type.enum`)
   - `.agents/skills/colonel-research-scout/references/spdx-and-provenance.md` (this list)
   - `configs/scraping/sources.yaml` (entries using the new `kind`)
   - `tests/test_schemas_and_configs.py` (schema validation test for the new `source_type`)
3. Run `PYTHONPATH=src python3 -m the_colonel validate`, `PYTHONPATH=src python3 -m the_colonel scrape --dry-run`, and `bash scripts/check.sh`.

---

## 5. Contamination Red Flags During Scouting

Flag a candidate source as **HIGH CONTAMINATION RISK** during scouting if it:
- Mirrors or forks **KernelBench**, **TritonBench**, **FlashInfer-Bench**, **MultiKernelBench**, **Colonel-Multi-HW-Bench**, **EvalPlus (`HumanEval+`/`MBPP+`)**, or **LiveCodeBench**.
- Contains test harnesses or solution repositories explicitly authored to solve any of the above evaluation suites.
- Overlaps with production FlashInfer / Triton / vLLM kernel paths used directly as evaluation tasks (must be explicitly excluded or strictly partitioned by commit cutoff and AST/n-gram decontamination in Phase 5).
