# ADR-0003: `call-for-data-app` JSONL Batch Contract & `iamMrDuncan` Hugging Face Namespace

- **Status**: `accepted`
- **Date**: `2026-12-01`
- **Decision ID**: `D1`
- **Affected Phases**: `phase-01`, `phase-04`, `phase-05`, `phase-11`
- **Affected Files**: `configs/project.yaml`, `configs/publishing/huggingface.yaml`, `schemas/call_for_data_submission.schema.json`, `src/the_colonel/scraping/call_for_data.py`

## Context

The Colonel (`github.com/iammrduncan/the-colonel`) is the companion implementation repository to `~/github/call-for-data-app`, which collects community-contributed GPU kernel pairs, optimization diffs, profiler traces, and quantization/inference recipes. We need (1) one permanent Hugging Face namespace so dataset URLs, Croissant JSON-LD metadata, and paper citations never break after publication, and (2) a clean, versioned ingestion boundary that enforces mandatory SPDX license attestation while tolerating schema evolution as `call-for-data-app` matures.

## Options Considered

| Option | Summary | Pros | Cons / Failure Modes |
| :--- | :--- | :--- | :--- |
| **Option A (Chosen — Namespace)** | **`iamMrDuncan`** personal HF namespace + public `the-colonel` HF Collection | Zero setup friction; immediate continuity with existing `iamMrDuncan` (`tensorless`) releases; already matches scaffold defaults. | Single-owner ACLs; less community-neutral if external co-maintainers need direct push access later. |
| **Option B (Namespace)** | `Hackers-in-the-Loop` HF org | Multi-maintainer org ACLs and community-neutral branding. | Requires org setup/migration and splits visibility from existing `iamMrDuncan` releases. |
| **Option C (Namespace)** | Dedicated `the-colonel` HF org | Clean standalone slugs (`the-colonel/colonel-32b`). | Extra org administration and fragmented lab discovery. |
| **Option 1 (Chosen — Intake)** | **Versioned JSONL batch export** (`schema_version` + mandatory SPDX attestation at intake) | Offline-reproducible; decoupled from `call-for-data-app` backend DB; validates cleanly via `colonel ingest` against `schemas/call_for_data_submission.schema.json`. | Requires reconciling `v0.1-draft` field names against `~/github/call-for-data-app` before Phase 04 ingestion. |
| **Option 2 (Intake)** | GitHub PR-backed submission repo | Native git review trail. | Higher friction for non-git community contributors submitting profiler bundles. |
| **Option 3 (Intake)** | Live HTTP/DB pull adapter | Real-time ingestion. | Tight runtime coupling to backend credentials, schema migrations, and network availability. |

## Decision

1. **Hugging Face Namespace**: Publish all public raw manifests, community datasets, curated/decontaminated datasets, synthetic traces, and trained model checkpoints under the **`iamMrDuncan`** Hugging Face namespace, organized into a single public **`the-colonel` HF Collection** linked from `call-for-data-app` and `paper/main.tex`. Explicitly defer creating a separate Hugging Face organization.
2. **`call-for-data-app` Contract**: Ingest community drops via **versioned JSONL batch exports** carrying `schema_version` and a **mandatory SPDX license attestation** captured at intake time (`Apache-2.0`, `MIT`, `BSD-2-Clause`, `BSD-3-Clause`, `CC-BY-4.0`, or `NCSA`), validated by `colonel ingest` against `schemas/call_for_data_submission.schema.json`. Explicitly reject live DB/API coupling in v1 and reject any submission lacking verifiable SPDX metadata.

## Consequences & Tradeoffs

- **Positive**: `configs/project.yaml` and `configs/publishing/huggingface.yaml` already use `iamMrDuncan` with zero namespace churn; offline batch JSONL preserves deterministic dataset hashing and provenance auditing.
- **Negative / Accepted Cost**: Maintainer permissions remain centralized under `iamMrDuncan` in v1; a pre-Phase-04 sync pass is still required once `~/github/call-for-data-app` is mounted alongside this workspace to freeze `call_for_data_submission.schema.json` from `v0.1-draft` to `v1.0`.
- **Follow-Up Work**:
  - [ ] Reconcile `schemas/call_for_data_submission.schema.json` (`v0.1-draft` → `v1.0`) against `~/github/call-for-data-app` export fields before Phase 04.
  - [ ] Create the public `the-colonel` HF Collection under `huggingface.co/iamMrDuncan` when publishing the first Phase 04/05 dataset drop.

## Revisit Trigger

Reopen this ADR if (a) three or more external maintainers require direct Hugging Face write permissions to `the-colonel` repos, or (b) `~/github/call-for-data-app` adopts a storage/export mechanism incompatible with versioned JSONL batch snapshots.
