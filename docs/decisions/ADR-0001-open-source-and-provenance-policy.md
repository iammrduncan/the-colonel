# ADR-0001: Open-Source Licensing (Apache-2.0 / OSAID 1.0) & Data Provenance Policy

- **Status:** `accepted`
- **Date:** 2026-12-01
- **Deciders:** Shannon Duncan (`iammrduncan`) / The Colonel Core Setup
- **Related:** [`docs/research-directive.md`](../research-directive.md), [`docs/rubber-ducking.md`](../rubber-ducking.md)

---

## Context

Many "open-weight" coding and kernel optimization models release final checkpoints under restrictive licenses or withhold their training data, scraping scripts, synthetic trace pipelines, and benchmark harnesses. That blocks external verification, prevents community contributions (such as `call-for-data-app`), and creates legal uncertainty around copyleft or proprietary code scraped from the web.

The Colonel is explicitly chartered as a **fully open-source** kernel and inference optimization project under Apache-2.0 and the Open Source AI Definition (OSAID 1.0).

## Decision

1. **Uniform Permissive License:** All repository source code, evaluation harnesses, sandbox policies, paper generation scripts, and released model weights are licensed under **Apache License 2.0**.
2. **Public Hugging Face Datasets at Every Stage:** All scraped source manifests, validated `call-for-data-app` community drops, curated/decontaminated kernel corpora, execution-verified SFT traces, and sanitized RLVR trajectory datasets will be published publicly on Hugging Face in Parquet format with complete Dataset Cards and MLCommons Croissant (JSON-LD) metadata.
3. **Hard SPDX Allowlist (Fail-Closed):** Only artifacts carrying a verified allowlisted SPDX identifier may enter curated training datasets:
   - `Apache-2.0`
   - `MIT`
   - `BSD-2-Clause`
   - `BSD-3-Clause`
   - `CC-BY-4.0`
   - `NCSA`
   Artifacts with copyleft (`GPL-*`, `AGPL-*`, `LGPL-*`), non-commercial (`CC-BY-NC-*`), proprietary EULAs, or missing license metadata are rejected automatically by `src/the_colonel/scraping/spdx.py`.
4. **Row-Level Provenance:** Every curated record must validate against `schemas/provenance_record.schema.json` (recording source URI/repo, pinned commit SHA, file path, SPDX license, collection timestamp, SHA-256 content hash, and decontamination flag).
5. **Mandatory Decontamination Audit:** No dataset may enter training without passing multi-stage decontamination against KernelBench, TritonBench, FlashInfer-Bench, MultiKernelBench, EvalPlus, and LiveCodeBench.

## Consequences

- **Positive:** Clear legal standing for commercial and academic adopters; verifiable OSAID 1.0 readiness (`colonel publish --audit`); trustworthy community intake pipeline for `call-for-data-app`.
- **Tradeoffs:** Excludes some high-value GPL/AGPL repositories and proprietary vendor sample code unless separately re-implemented from first principles; requires extra engineering discipline in Phase 04 and Phase 05 to preserve commit-level provenance.
- **Follow-ups:** Lock synthetic teacher model open-weights policy in `ADR-0006` (`D4`) and reconcile `call-for-data-app` contributor license attestation fields in `ADR-0003` (`D1`).
