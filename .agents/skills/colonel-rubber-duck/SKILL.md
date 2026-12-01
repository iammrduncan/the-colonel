---
name: colonel-rubber-duck
description: >-
  Guides interactive Socratic rubber-ducking sessions for The Colonel architecture,
  data sourcing, GPU topology, SFT/RLVR training, sandbox verification, evaluation,
  and release decisions, updating docs/rubber-ducking.md and minting numbered ADRs
  in docs/decisions/. Use when the user wants to talk through tradeoffs, challenge
  assumptions, resolve open decisions D1-D8, or lock in an ADR.
---

# Colonel Rubber Duck

Run structured, opinionated, **one-decision-at-a-time** Socratic rubber-ducking sessions that sharpen assumptions, expose failure modes (reward hacking, contamination, hardware bottlenecks, licensing), and convert discussions into durable decisions in `docs/rubber-ducking.md` and `docs/decisions/ADR-NNNN-<slug>.md`.

## When to Use (and When to Hand Off)

- **Use this skill** when the user asks to rubber-duck, brainstorm tradeoffs, pressure-test a design, resolve open decisions `D1`–`D8` in `docs/rubber-ducking.md`, or graduate a decision into an ADR.
- **Hand off instead** when the user needs deep external scouting (`colonel-research-scout`), phase checklist transitions (`colonel-phase-planner`), or hands-on editing of data/training/eval/release pipelines (`colonel-data-curator`, `colonel-training-ops`, `colonel-eval-harness`, `colonel-release-paper`).

## Interactive Protocol

Follow this loop strictly. **Never dump all 8 decisions at once and never silently edit an ADR without user sign-off.**

### Step 1 — Ground in Current Decision State
1. Read `docs/rubber-ducking.md` and list existing ADRs in `docs/decisions/` (e.g., `ADR-0001`, `ADR-0002`).
2. Check current phase context via:
   ```bash
   PYTHONPATH=src python3 -m the_colonel status
   ```
3. Load [references/decision-domains.md](./references/decision-domains.md) only when inspecting domain-specific failure modes or adversarial probes for the chosen decision.

### Step 2 — Scope the Session (Check-In #1)
- Present a concise status table of open decisions (`D1`–`D8` or any custom topic the user raised) with current status (`open`, `leaning`, `decided`).
- **Ask the user** which single decision (or custom question) to tackle first, plus any hard constraints (budget, target GPUs, timeline, sibling-repo constraints from `~/github/call-for-data-app`).
- **Wait for the user's reply** before drilling in.

### Step 3 — Socratic Tradeoff & Stress-Test Loop (One Question at a Time)
For the selected decision:
1. State the core tension in 2–3 sentences and present a tight 2–4 option comparison table (Option | Upside | Failure Mode / Cost | Reversible?).
2. Ask **1–2 sharp Socratic questions** targeting the highest-risk assumption for that domain (see [references/decision-domains.md](./references/decision-domains.md)):
   - **Data / Licensing (`D1`, `D4`)**: SPDX taint, `call-for-data-app` schema drift, contamination risk, synthetic trace cost vs execution-filter yield.
   - **Models & Hardware (`D2`, `D3`)**: 8B vs 32B compute budget, SM90a/SM100 vs SM60 (P100) kernel divergence, KV/VRAM bottlenecks.
   - **RLVR & Sandbox (`D5`, `D6`)**: Sticky CUDA errors on training GPUs, silent reward hacking (timing cheats, `torch.compile` fallback, reference aliasing), long-CoT length collapse.
   - **Eval & Release (`D7`, `D8`)**: Constant-harness drift, general coding regression, OSAID 1.0 gaps, synthetic vs measured table discipline.
3. Wait for the user's response. If the user's answer reveals an unexamined risk, push back respectfully with one concrete counter-scenario ("What happens if X fails under Y?"). Stop probing once the decision and its fallback/revisit trigger are crisp.

### Step 4 — Synthesize & Confirm Commitment (Check-In #2)
Before touching any file, summarize in <= 12 lines:
- **Decision statement** (what we are choosing and explicitly NOT choosing)
- **Key rationale & accepted tradeoffs**
- **Revisit trigger** (exact metric or blocker that invalidates this choice)
- **Proposed file updates** (`docs/rubber-ducking.md` update, optional new `docs/decisions/ADR-NNNN-<slug>.md`, optional downstream config/phase follow-up)

**Ask the user**: *"Lock this in as an ADR now, keep it as a working leaning in `docs/rubber-ducking.md`, or explore one more option?"*

### Step 5 — Persist the Outcome
- **If working leaning**: Update the matching section in `docs/rubber-ducking.md` with the leaning, answered questions, and remaining open trigger.
- **If locking in an ADR**:
  1. Determine the next zero-padded 4-digit ADR number in `docs/decisions/` (e.g., `ADR-0003-<slug>.md`).
  2. Read [resources/adr-template.md](./resources/adr-template.md) and write the ADR cleanly — concise, concrete, citing exact configs/schemas/phases affected.
  3. Add the new ADR row to `docs/decisions/README.md`.
  4. Mark the decision as `decided` (linking the ADR) in `docs/rubber-ducking.md`.
- Note any config or phase doc updates needed (do not silently rewrite training/data configs unless the user explicitly asks to execute those changes next).

### Step 6 — Offer Next Step
Ask whether to move to the next open decision in `docs/rubber-ducking.md` or hand off to the corresponding execution skill (`colonel-research-scout`, `colonel-data-curator`, `colonel-training-ops`, `colonel-eval-harness`, `colonel-release-paper`).

## Concrete Repo Touchpoints

- **Workbook**: `docs/rubber-ducking.md` (`D1`–`D8`)
- **ADR Directory & Index**: `docs/decisions/README.md`, `docs/decisions/ADR-0001-open-source-and-provenance-policy.md`, `docs/decisions/ADR-0002-modular-python-and-zero-dep-core.md`
- **Strategic Context**: `docs/research-directive.md`, `docs/high-level-plan.md`, `docs/architecture.md`
- **Progressive Disclosure Assets**:
  - [references/decision-domains.md](./references/decision-domains.md) — Adversarial Socratic probes for `D1`–`D8`
  - [resources/adr-template.md](./resources/adr-template.md) — Canonical ADR markdown template

## Verification & Exit Criteria

1. `docs/rubber-ducking.md` reflects the updated decision state, rationale, and link to any minted ADR.
2. Any new `docs/decisions/ADR-NNNN-<slug>.md` follows [resources/adr-template.md](./resources/adr-template.md) and is indexed in `docs/decisions/README.md`.
3. Repo validation passes cleanly:
   ```bash
   PYTHONPATH=src python3 -m the_colonel validate
   bash scripts/check.sh
   ```
4. Every unresolved assumption has an explicit owner or revisit trigger (never silently papered over).
