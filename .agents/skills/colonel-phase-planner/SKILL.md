---
name: colonel-phase-planner
description: >-
  Orchestrates The Colonel's 11-phase lifecycle across docs/phases/01-*.md through
  docs/phases/11-*.md and docs/research-directive.md by inspecting CLI status and
  validation, auditing phase exit gates, decomposing next tasks interactively,
  updating phase frontmatter and checklists, and handing off to domain skills.
  Use when asking "what's next?", reviewing progress, updating phase statuses,
  or planning the next sprint.
---

# Colonel Phase Planner

Act as the interactive pipeline orchestrator across all 11 phases of The Colonel (`docs/phases/01-high-level-plan.md` through `docs/phases/11-huggingface-publish.md`). Keep phase frontmatter, checklists, dependencies, and exit gates honest and synchronized with repo reality.

## When to Use (and When to Hand Off)

- **Use this skill** when the user asks "where are we?", "what's next?", wants to review phase exit gates, break a phase into actionable sub-tasks, mark tasks/phases `in_progress` / `completed` / `blocked`, or add/refine phase checklists.
- **Hand off instead** once a specific phase's execution begins:
  - Phase 1 / open tradeoffs -> `colonel-rubber-duck`
  - Phase 3 research -> `colonel-research-scout`
  - Phases 4–5 scraping, `call-for-data-app` intake, prep, HF datasets -> `colonel-data-curator`
  - Phases 6–7 SFT/RLVR pipeline & training runs -> `colonel-training-ops`
  - Phases 8–9 benchmarking & evaluation -> `colonel-eval-harness`
  - Phases 10–11 paper write-up & HF public release -> `colonel-release-paper`

## Interactive Protocol

### Step 1 — Inspect Live Repo & Phase State
Always ground the conversation in actual repo state before proposing changes:
```bash
PYTHONPATH=src python3 -m the_colonel status
PYTHONPATH=src python3 -m the_colonel validate
PYTHONPATH=src python3 -m the_colonel doctor
```
Read `docs/high-level-plan.md` and the currently active (`in_progress`) or next `planned` phase file(s) in `docs/phases/`.

### Step 2 — Present Pipeline Snapshot & Blocker Diagnosis (Check-In #1)
Show the user a compact summary:
- Current phase(s) in `in_progress`, checklist completion ratio (`done / total`), and any `blocked` or dependency-unmet phases.
- Open exit-gate items or missing artifacts listed in the phase frontmatter `outputs:`.
- Unresolved decisions in `docs/rubber-ducking.md` that block downstream phases (e.g., `D1` blocking Phase 4, `D5`/`D6` blocking Phase 6).

**Ask the user**:
*"Which action do you want to take: (1) audit & close an exit gate for the active phase, (2) decompose the next phase into concrete tasks, (3) mark a phase blocked/unblocked, or (4) jump straight into a domain skill for execution?"*

### Step 3 — Audit Exit Gates & Decompose Work Interactively
- **When checking an exit gate before marking `completed`**:
  1. Verify every file listed in frontmatter `outputs:` exists and is non-stub.
  2. Verify every `- [ ]` checklist item in the phase doc is genuinely complete (or explicitly deferred with user approval into a later phase).
  3. Confirm `depends_on:` phases are `completed` (or explicitly flag why a parallel track is intentional).
  4. **Never mark a phase `completed` silently** — present any failing gate items and ask the user whether to finish them now, narrow scope, or keep status `in_progress`.
- **When decomposing a `planned` or `in_progress` phase**:
  1. Read the phase doc and its referenced configs/schemas/skills.
  2. Propose 3–7 concrete, verifiable checklist items with explicit file paths and CLI verification commands (referencing [references/phase-template.md](./references/phase-template.md) if restructuring or creating a phase doc).
  3. **Check-In #2**: Ask the user to approve, reorder, or trim the proposed checklist and confirm any `status` transition (`planned` -> `in_progress` -> `completed` / `blocked`).

### Step 4 — Apply Approved Phase Updates
Only after user confirmation:
1. Edit the target `docs/phases/NN-<slug>.md` YAML frontmatter (`status`, `outputs`, `depends_on`) and markdown checklists (`- [x]` / `- [ ]`).
2. Keep YAML frontmatter strictly compliant with `src/the_colonel/phases.py` (see [references/phase-template.md](./references/phase-template.md)).
3. If phase milestones changed materially, sync the roadmap table in `docs/high-level-plan.md` (and note any new risks in its Risk Register).

### Step 5 — Validate & Recommend Clean Handoff
Re-run `status` and `validate`, show the updated phase progress table, and explicitly name the recommended next domain skill (`colonel-*`) and exact first command to run.

## Concrete Repo Touchpoints

- **Phase Files**: `docs/phases/01-high-level-plan.md` through `docs/phases/11-huggingface-publish.md`
- **Master Plans**: `docs/high-level-plan.md`, `docs/research-directive.md`, `docs/rubber-ducking.md`
- **Phase Parser**: `src/the_colonel/phases.py`
- **CLI Commands**:
  - `PYTHONPATH=src python3 -m the_colonel status`
  - `PYTHONPATH=src python3 -m the_colonel validate`
  - `PYTHONPATH=src python3 -m the_colonel doctor`
- **Progressive Disclosure Reference**: [references/phase-template.md](./references/phase-template.md)

## Verification & Exit Criteria

1. Every modified `docs/phases/NN-*.md` parses cleanly with valid YAML frontmatter (`id`, `number`, `title`, `slug`, `status` in `{planned, in_progress, completed, blocked}`, `depends_on`, `outputs`).
2. Every phase marked `completed` has all exit-gate outputs verified and no unchecked critical blockers.
3. All repo checks pass:
   ```bash
   PYTHONPATH=src python3 -m the_colonel status
   PYTHONPATH=src python3 -m the_colonel validate
   bash scripts/check.sh
   ```
