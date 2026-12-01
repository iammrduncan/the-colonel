# Architecture Decision Records (ADRs)

This directory holds immutable, numbered Architecture Decision Records for **The Colonel**. Every significant decision worked through in [`docs/rubber-ducking.md`](../rubber-ducking.md) (via the `colonel-rubber-duck` skill) graduates here once settled.

## Index

| ADR | Title | Status | Date | Related Decision / Phase |
| :--- | :--- | :--- | :--- | :--- |
| [ADR-0001](./ADR-0001-open-source-and-provenance-policy.md) | Open-Source Licensing (Apache-2.0 / OSAID 1.0) & Data Provenance Policy | `accepted` | 2026-12-01 | Research Directive / All Phases |
| [ADR-0002](./ADR-0002-modular-python-and-zero-dep-core.md) | Modular Python `src/` Layout & Zero-Install Local Control Plane | `accepted` | 2026-12-01 | Phase 02 — Repo Scaffold |

## Upcoming Decisions (From `docs/rubber-ducking.md`)

- `ADR-0003`: `call-for-data-app` Schema Contract & Hugging Face Namespace (`D1`)
- `ADR-0004`: Base Model Track & Parameter Sizes (`D2`)
- `ADR-0005`: Target Kernel DSLs & GPU Hardware Matrix (`D3`)
- `ADR-0006`: Data Scraping Scope, SPDX Allowlist & Synthetic Trace Policy (`D4`)
- `ADR-0007`: Post-Training Framework & RLVR Algorithm (`D5`)
- `ADR-0008`: Disaggregated Execution Sandbox & Anti-Reward-Hacking Judge (`D6`)
- `ADR-0009`: Benchmark & Regression Evaluation Suite (`D7`)
- `ADR-0010`: Technical Paper Target Format & Release Cadence (`D8`)

## Lifecycle & Rules

1. **Filename convention:** `ADR-NNNN-<kebab-case-slug>.md` (four-digit zero-padded sequence).
2. **Valid statuses:** `proposed`, `accepted`, `superseded`, `deprecated`.
3. **Never rewrite history:** If a later phase reverses a decision, add a new ADR that marks the earlier ADR `superseded` and links to its replacement.
4. **Keep configs in sync:** When an ADR becomes `accepted`, update the corresponding YAML file under `configs/` and re-run `bash scripts/check.sh`.
