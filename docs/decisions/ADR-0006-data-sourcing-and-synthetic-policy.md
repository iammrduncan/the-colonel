# ADR-0006: GitHub Evolution Mining, Open-Weights Teacher Distillation, Consented Community Traces & Tiered Quality Gate

- **Status**: `accepted`
- **Date**: `2026-12-01`
- **Decision ID**: `D4`
- **Affected Phases**: `phase-01`, `phase-03`, `phase-04`, `phase-05`, `phase-10`, `phase-11`
- **Affected Files**: `configs/scraping/sources.yaml`, `configs/data_prep/pipeline.yaml`, `schemas/provenance_record.schema.json`, `schemas/call_for_data_submission.schema.json`, `docs/phases/04-data-scraping.md`, `docs/phases/05-data-prep.md`

## Context

The Colonel commits to an SFT-heavy, multi-vendor + legacy GPU + CPU foundation (`ADR-0005`) while publishing **all scraped, curated, and synthetic datasets publicly on Hugging Face** under OSAID 1.0 (`ADR-0001`). Scraping only HEAD snapshots of open-source repositories yields final kernels without optimization rationale or error-recovery trajectories, whereas blind synthetic generation risks both hallucinated low-level kernels and proprietary API ToS taint.

## Options Considered

| Option | Summary | Pros | Cons / Failure Modes |
| :--- | :--- | :--- | :--- |
| **Option A (Chosen)** | **GitHub evolution mining** (commits, PR diffs, issues, reviews, docs) + **open-weights teacher distillation** (OpenRouter/self-hosted) + **consented community agent traces** (`call-for-data-app`) + **tiered quality gate** | High-volume, authentic real-world optimization diffs across all hardware tiers; legally clean for public HF redistribution; zero unexecuted synthetic hallucinations. | Requires building git-history/PR miners, PII/secret scrubbing for community sessions, and Thermite rejection-sampling pipelines for synthetic kernels. |
| **Option B** | Real OSS & community drops only (zero synthetic teacher traces) | Zero OpenRouter/teacher inference spend. | Sparser multi-turn compiler/profiler debugging traces and terse commit messages with weak explanations. |
| **Option C** | Direct distillation from closed proprietary model APIs | Strong frontier teacher priors. | **Rejected:** violates closed-vendor ToS restrictions on training competing models and compromises OSAID 1.0 public dataset redistribution. |

## Decision

1. **GitHub Evolution Mining (Beyond HEAD Files)**: Mine full git commit histories, optimization PR diffs (`parent_sha` → `commit_sha`), PR review threads, issues, RFCs, and docs from SPDX-allowed multi-vendor/legacy/CPU repositories (following `CommitPack`, `R2E-Gym`, and `SWE-smith` patterns), alongside curated open corpora (`GPUMODE/KernelBook`, `FlashInfer-Trace`).
2. **Open-Weights Teacher Distillation**: Permit synthetic problem back-translation (reconstructing crisp problem specs and bottleneck explanations from real git optimization diffs) and multi-turn trajectory generation using **open-weights teacher/supervisor models** (e.g., DeepSeek, Kimi, Qwen, GLM via OpenRouter credits or self-hosted inference).
3. **Consented Community Agent Traces (`call-for-data-app`)**: Accept user-submitted agent/coding session transcripts (from any coding agent the contributor uses, such as Claude Code, Codex, Antigravity, or Thermite) **only when explicitly submitted by the contributor with open-license consent** (`call-for-data-app` intake attestation), followed by mandatory secret/PII scrubbing.
4. **Hard Red Lines (Explicitly Rejected)**:
   - **Never** run direct distillation pipelines against closed proprietary model vendor APIs.
   - **Never** capture, scrape, or retain proprietary closed/encrypted thinking traces.
   - **Never** ingest GPL/AGPL, unlicensed, or non-allowlisted code (enforce file-level SPDX header audit against the 6-license allowlist in `ADR-0001`).
   - **Never** bypass benchmark decontamination (exact SHA-256 + n-gram/AST checks against KernelBench, TritonBench, FlashInfer-Bench, MultiKernelBench, EvalPlus, and LiveCodeBench).
5. **Tiered SFT Quality & Verification Gate**:
   - **Tier A — Real OSS Evolution & Consented Community Drops**: Must pass file-level SPDX verification, AST/syntax checks, secret/PII scrubbing (for sessions), exact+MinHash dedup, benchmark decontamination, and PR-diff quality scoring (allowing broad multi-vendor/legacy/CPU SFT coverage even when offline hardware lacks a live verifier).
   - **Tier B — Synthetic Teacher-Generated Kernels**: **Must pass live execution-based rejection sampling** (compile + randomized correctness + speedup verification) on a matching Thermite worker before entering SFT. Never distill unexecuted synthetic kernels.

## Consequences & Tradeoffs

- **Positive**: Combines massive SFT breadth (real multi-vendor/legacy/CPU commit evolution + community sessions) with high precision (execution-verified synthetic kernels) while keeping every published Hugging Face dataset ethically and legally clean under OSAID 1.0.
- **Negative / Accepted Cost**: Git history mining + PR/issue hydration requires GitHub API rate-limit hygiene and richer provenance fields (`commit_sha`, `parent_sha`, `pr_number`, `teacher_model_id`); synthetic kernel volume is bounded by available Thermite worker throughput for execution rejection sampling.
- **Follow-Up Work**:
  - [ ] Expand `configs/scraping/sources.yaml` to include AMD ROCm/CK, Apple MLX/Metal, `llama.cpp` multi-backend, Vulkan/OpenCL, and CPU SIMD repos plus git-history mining flags.
  - [ ] Add `parent_sha`, `pr_url`, `teacher_model_id`, and `execution_verified` metadata fields to `schemas/provenance_record.schema.json` and `configs/data_prep/pipeline.yaml`.
  - [ ] Add PII/secret scrubber and contributor-trace category (`agent_session_trace`) to `schemas/call_for_data_submission.schema.json` during `call-for-data-app` reconciliation.

## Revisit Trigger

Reopen this ADR if (a) OpenRouter open-weights teacher spend exceeds budget without beating real commit-diff back-translation in Phase 07 SFT ablations, (b) an upstream repo or teacher model license changes incompatibly with OSAID 1.0, or (c) community trace PII/secret scrubbing catches recurring redaction edge cases.
