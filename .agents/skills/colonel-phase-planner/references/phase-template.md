# Phase Document Schema & Lifecycle Reference

Canonical contract for `docs/phases/NN-<slug>.md` parsed by `src/the_colonel/phases.py` and verified by `PYTHONPATH=src python3 -m the_colonel validate`.

---

## 1. Strict YAML Frontmatter Contract

Every file in `docs/phases/` MUST start with valid YAML frontmatter:

```yaml
---
id: phase-04
number: 4
title: Data Scraping & Community Intake
slug: data-scraping
status: planned
depends_on:
  - phase-02
  - phase-03
outputs:
  - configs/scraping/sources.yaml
  - schemas/call_for_data_submission.schema.json
  - schemas/provenance_record.schema.json
---
```

### Field Rules
- `id`: `phase-NN` zero-padded string (`phase-01` .. `phase-11`).
- `number`: integer matching filename prefix (`1` .. `11`).
- `title`: concise human-readable phase title.
- `slug`: lowercase hyphenated string matching the filename suffix (`NN-<slug>.md`).
- `status`: strictly one of:
  - `planned` — not started yet
  - `in_progress` — actively being executed
  - `completed` — all exit-gate deliverables verified
  - `blocked` — waiting on an explicit external dependency, hardware pool, or open ADR
- `depends_on`: list of prerequisite phase IDs (`[]` for `phase-01`).
- `outputs`: list of concrete repo paths or published artifact identifiers required to satisfy the exit gate.

---

## 2. Standard Phase Section Structure

Keep phase docs calm, scannable, and agent-sized:

1. **Objective** — 2–4 sentences stating the concrete outcome and why it matters.
2. **Scope & Non-Goals** — Explicit boundary so phases do not bloat.
3. **Inputs & Dependencies** — Prerequisite phases, ADRs (`docs/decisions/`), and configs/schemas.
4. **Actionable Checklist** — Machine-counted markdown checkboxes (`- [ ]` / `- [x]`) that `colonel status` summarizes.
5. **Concrete Deliverables & Artifact Paths** — Exact repo files and/or Hugging Face repos produced.
6. **Verification & Exit Gate** — Exact CLI commands (`PYTHONPATH=src python3 -m the_colonel ...` / `bash scripts/check.sh`) and measurable gate criteria required before marking `completed`.
7. **Risks & Open Questions** — Links to unresolved items in `docs/rubber-ducking.md`.
8. **Recommended Interactive Skill(s)** — Exact `colonel-*` skill name(s).

---

## 3. Complete 11-Phase Map & Skill Routing

| Phase | File | Primary Skill(s) |
| :--- | :--- | :--- |
| 01 | `docs/phases/01-high-level-plan.md` | `colonel-rubber-duck`, `colonel-phase-planner` |
| 02 | `docs/phases/02-repo-scaffold.md` | `colonel-phase-planner` |
| 03 | `docs/phases/03-implementation-research.md` | `colonel-research-scout`, `colonel-rubber-duck` |
| 04 | `docs/phases/04-data-scraping.md` | `colonel-data-curator`, `colonel-research-scout` |
| 05 | `docs/phases/05-data-prep.md` | `colonel-data-curator` |
| 06 | `docs/phases/06-post-training-pipeline.md` | `colonel-training-ops`, `colonel-rubber-duck` |
| 07 | `docs/phases/07-post-training-runs.md` | `colonel-training-ops` |
| 08 | `docs/phases/08-benchmarking.md` | `colonel-eval-harness` |
| 09 | `docs/phases/09-evaluation.md` | `colonel-eval-harness` |
| 10 | `docs/phases/10-paper-writeup.md` | `colonel-release-paper` |
| 11 | `docs/phases/11-huggingface-publish.md` | `colonel-release-paper` |

---

## 4. Phase Transition Gate Rules

Before changing `status` to `completed`:
- All `depends_on` phases are `completed` (or an explicit parallel-track note is recorded).
- Every item under `outputs:` exists and passes `PYTHONPATH=src python3 -m the_colonel validate`.
- Zero unchecked mandatory items remain in the phase's Verification & Exit Gate section.
- If a phase becomes `blocked`, record the exact blocker, owner, and unblock condition directly beneath the Objective heading.
