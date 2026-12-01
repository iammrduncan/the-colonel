# SPDX License Verification & Provenance Reference

Reference guide for `colonel-research-scout` (and shared with `colonel-data-curator`) to keep The Colonel's open-source datasets legally clean, OSAID 1.0 compliant, and fully traceable.

---

## 1. Approved SPDX Allowlist (`configs/project.yaml`)

Only repositories, files, datasets, and community submissions under these exact SPDX identifiers may be ingested into The Colonel's training or public Hugging Face datasets:

| SPDX Identifier | Notes & Verification Requirement |
| :--- | :--- |
| `Apache-2.0` | Preferred. Preserve `NOTICE` / attribution metadata in provenance records. |
| `MIT` | Permissive. Preserve copyright holder in source metadata. |
| `BSD-2-Clause` | Permissive. Verify no extra non-standard advertising clause. |
| `BSD-3-Clause` | Permissive. Common across NVIDIA/CUTLASS/FlashAttention/CUDA repos. |
| `CC-BY-4.0` | Acceptable for datasets, benchmark traces, and documentation; track attribution. |
| `NCSA` | Permissive (LLVM/UIUC lineage). Verify exact SPDX tag. |

### Automatic Rejects (Never Ingest)
- **Copyleft / Reciprocal**: `GPL-2.0`, `GPL-3.0`, `LGPL-*`, `AGPL-3.0`, `MPL-2.0`, `CC-BY-SA-*` (share-alike obligations conflict with clean Apache-2.0 redistribution and mixed training corpora).
- **Non-Commercial / Research-Only**: `CC-BY-NC-*`, custom "academic use only" licenses, proprietary NVIDIA EULA samples without BSD/Apache dual-licensing.
- **Unlicensed / Ambiguous**: GitHub repos with no `LICENSE` file ("All Rights Reserved" by default), `NOASSERTION`, or scraped gists without explicit open license headers.

---

## 2. Two-Level License Verification Protocol

A top-level GitHub `LICENSE` badge is **never sufficient on its own**:

1. **Repository / Dataset Level**:
   - Check the canonical `LICENSE` / `COPYING` file and GitHub API `licenseInfo` (or Hugging Face Dataset Card YAML `license:` field).
   - Reject `NOASSERTION` or `Other` until the raw license text is inspected and confirmed to match an allowlisted SPDX text.
2. **Subdirectory & File-Header Audit**:
   - Kernel and inference repos frequently vendor `third_party/`, `3rdparty/`, `external/`, or C/CUDA headers under stricter licenses (e.g., GPL tools or proprietary benchmark headers).
   - Check for `SPDX-License-Identifier:` headers and nested `LICENSE` files; record explicit exclude globs in `configs/scraping/sources.yaml` notes whenever a repo mixes licenses.

---

## 3. Source Tiers (`configs/scraping/sources.yaml` & `schemas/provenance_record.schema.json`)

Assign every approved source one of the four canonical `source_tier` values:

| Tier | Description | Examples |
| :--- | :--- | :--- |
| `tier1_gold` | Primary verified GPU kernel & inference libraries and canonical compiler/engine codebases. | FlashAttention, FlashInfer, Triton, CUTLASS, ThunderKittens, vLLM, SGLang, Liger-Kernel, PyTorch Inductor, `llama.cpp`. |
| `tier2_community` | Open community kernel corpora, production trace datasets, and validated `call-for-data-app` drops. | `GPUMODE/KernelBook`, `FlashInfer-Trace`, `call-for-data-community` (`call-for-data-app`), verified GitHub optimization PRs, quantization recipes (`tensorless`). |
| `tier3_synthetic` | Execution-verified synthetic PyTorch-to-kernel pairs and multi-turn compiler/profiler reasoning traces (rejection-sampled on real GPUs). | `synthetic_verified` SFT traces and verified RLVR trajectories. |
| `tier4_literature` | Openly licensed systems/MLSys/OSDI/SOSP papers, architecture notes, and technical documentation (`CC-BY-4.0` / `MIT` / `Apache-2.0`). | `arxiv_paper` artifacts and verified profiling/architecture guides. |

---

## 4. Mandatory Row-Level Provenance (`schemas/provenance_record.schema.json`)

Every scouted source must be capable of populating all required provenance fields before it can advance to Phase 4 scraping:

- `record_id` — Stable unique identifier
- `source_type` — One of `github_repo`, `hf_dataset`, `call_for_data`, `arxiv_paper`, `synthetic_verified`
- `source_uri` — Canonical HTTPS URL or HF dataset URI
- `repo` — Repository slug (`owner/name`)
- `commit_sha` — Immutable git commit SHA or HF dataset revision SHA (never floating `main`!)
- `file_path` — Relative path within the source repo/archive
- `spdx_license` — Verified SPDX string from the allowlist
- `source_tier` — One of `tier1_gold`, `tier2_community`, `tier3_synthetic`, `tier4_literature`
- `collected_at` — UTC ISO-8601 timestamp
- `content_sha256` — SHA-256 digest of normalized content
- `decontaminated` — Boolean flag set only after Phase 5 decontamination passes

---

## 5. Contamination Red Flags During Scouting

Flag a candidate source as **HIGH CONTAMINATION RISK** during scouting if it:
- Mirrors or forks **KernelBench**, **TritonBench**, **FlashInfer-Bench**, **MultiKernelBench**, **EvalPlus (`HumanEval+`/`MBPP+`)**, or **LiveCodeBench**.
- Contains test harnesses or solution repositories explicitly authored to solve any of the above evaluation suites.
- Overlaps with production FlashInfer / Triton / vLLM kernel paths used directly as evaluation tasks (must be explicitly excluded or strictly partitioned by commit cutoff and AST/n-gram decontamination in Phase 5).
