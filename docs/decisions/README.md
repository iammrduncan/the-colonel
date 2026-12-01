# Architecture Decision Records (ADRs)

This directory holds immutable, numbered Architecture Decision Records for **The Colonel**. Every significant decision worked through in [`docs/rubber-ducking.md`](../rubber-ducking.md) (via the `colonel-rubber-duck` skill) graduates here once settled.

## Index

| ADR | Title | Status | Date | Related Decision / Phase |
| :--- | :--- | :--- | :--- | :--- |
| [ADR-0001](./ADR-0001-open-source-and-provenance-policy.md) | Open-Source Licensing (Apache-2.0 / OSAID 1.0) & Data Provenance Policy | `accepted` | 2026-12-01 | Research Directive / All Phases |
| [ADR-0002](./ADR-0002-modular-python-and-zero-dep-core.md) | Modular Python `src/` Layout & Zero-Install Local Control Plane | `accepted` | 2026-12-01 | Phase 02 — Repo Scaffold |
| [ADR-0003](./ADR-0003-call-for-data-and-hf-namespace.md) | `call-for-data-app` JSONL Batch Contract & `iamMrDuncan` HF Namespace | `accepted` | 2026-12-01 | D1 / Phases 01, 04, 05, 11 |
| [ADR-0004](./ADR-0004-base-model-track.md) | Dual-Track Base Models (`Nemotron-3.5-Bolt-E4B` Pilot + `Inkling 2 Mini` Flagship) | `accepted` | 2026-12-01 | D2 / Phases 01, 03, 06–08, 10–11 |
| [ADR-0005](./ADR-0005-target-dsls-and-hardware-matrix.md) | Multi-Vendor, Legacy GPU & CPU Target Surface (No Custom DSL, Heavy SFT + Capability-Routed RLVR) | `accepted` | 2026-12-01 | D3 / Phases 01, 03–08 |
| [ADR-0006](./ADR-0006-data-sourcing-and-synthetic-policy.md) | GitHub Evolution Mining, Open-Weights Teachers, Consented Traces & Tiered Quality Gate | `accepted` | 2026-12-01 | D4 / Phases 01, 03–05, 10–11 |

## Upcoming Decisions (From `docs/rubber-ducking.md`)

- `ADR-0007`: Post-Training Framework & RLVR Algorithm (`D5`)
- `ADR-0008`: Disaggregated Execution Sandbox & Anti-Reward-Hacking Judge (`D6`)
- `ADR-0009`: Benchmark & Regression Evaluation Suite (`D7`)
- `ADR-0010`: Technical Paper Target Format & Release Cadence (`D8`)

## Lifecycle & Rules

1. **Filename convention:** `ADR-NNNN-<kebab-case-slug>.md` (four-digit zero-padded sequence).
2. **Valid statuses:** `proposed`, `accepted`, `superseded`, `deprecated`.
3. **Never rewrite history:** If a later phase reverses a decision, add a new ADR that marks the earlier ADR `superseded` and links to its replacement.
4. **Keep configs in sync:** When an ADR becomes `accepted`, update the corresponding YAML file under `configs/` and re-run `bash scripts/check.sh`.
