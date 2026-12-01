---
name: colonel-release-paper
description: >-
  Guides interactive technical paper preparation and Hugging Face public release
  for Phases 10 and 11 of The Colonel: exporting results/ JSON artifacts into
  LaTeX tables via paper/scripts/export_tables.py, updating paper/main.tex,
  auditing OSAID 1.0 compliance with colonel publish --audit, and verifying HF
  Model Cards (model-index) and Dataset Cards (Croissant) against
  configs/publishing/huggingface.yaml. Use when drafting the paper, regenerating
  tables, running release pre-flight audits, or preparing public HF drops.
---

# Colonel Release & Paper

Orchestrate Phases 10 (`docs/phases/10-paper-writeup.md`) and 11 (`docs/phases/11-huggingface-publish.md`) interactively so every empirical claim in `paper/main.tex` traces mechanically to versioned `results/` JSON artifacts and every public Hugging Face model/dataset release passes **OSAID 1.0** compliance.

## When to Use (and When to Hand Off)

- **Use this skill** when generating LaTeX tables from `results/*.json`, editing `paper/main.tex` or `paper/references.bib`, running `colonel publish --audit`, verifying HF Model Cards (`model-index`, `base_model`, `datasets`, `license: apache-2.0`) and Dataset Cards (`Croissant`), or checking release readiness in `configs/publishing/huggingface.yaml`.
- **Hand off instead** when running raw benchmark comparisons or regression gates (`colonel-eval-harness`), packaging raw/curated dataset shards (`colonel-data-curator`), or transitioning overall project phases (`colonel-phase-planner`).

## Interactive Protocol

Never copy-paste numbers by hand into LaTeX tables, never pass synthetic fixtures from `results/examples/` off as real empirical results, and never push or publish to Hugging Face Hub without explicit user approval.

### Step 1 — Run Release & Artifact Pre-Flight Audit
Inspect publishing config, OSAID readiness, and repo health first:
```bash
PYTHONPATH=src python3 -m the_colonel publish --audit
PYTHONPATH=src python3 -m the_colonel validate
```
Read `configs/publishing/huggingface.yaml`, `paper/README.md`, `paper/main.tex`, and `docs/phases/10-paper-writeup.md` / `11-huggingface-publish.md`.

### Step 2 — Scope the Release / Paper Session (Check-In #1)
Ask the user which deliverable we are working on:
1. **Paper Table & Manuscript Update (Phase 10)**: Export measured `results/*.json` comparisons via `paper/scripts/export_tables.py`, update `paper/main.tex` sections (Method, Data & Provenance, Sandbox/RLVR, Results, Ablations, Limitations), and audit citations in `paper/references.bib`.
2. **OSAID 1.0 & Provenance Pre-Flight Audit (Phase 11)**: Walk through [references/osaid-release-checklist.md](./references/osaid-release-checklist.md) and close every failing check from `colonel publish --audit`.
3. **Hugging Face Model Card & Dataset Card Verification (Phase 11)**: Confirm target HF namespace (`configs/publishing/huggingface.yaml`, reconciled with `D1`), validate YAML frontmatter (`license: apache-2.0`, `base_model`, `datasets`, `model-index`), and verify Dataset Card Croissant readiness.

### Step 3 — Enforce Scientific & Open-Source Integrity Gates
Before writing tables, prose, or cards, verify and challenge any gaps with the user:
- **Zero Synthetic Leakage Gate**: Confirm the input JSON paths passed to `paper/scripts/export_tables.py` are **real measured runs** (NOT `results/examples/baseline_sample.json` / `post_trained_sample.json`), unless explicitly running a pipeline smoke test where the user marks output as `[DRAFT / SYNTHETIC FIXTURE]`.
- **Reproducible Table Pipeline**: Always generate tables via script:
  ```bash
  python3 paper/scripts/export_tables.py \
    --baseline <baseline.json> \
    --candidate <candidate.json> \
    --out paper/tables/benchmark_comparison.tex
  ```
  Verify `paper/main.tex` includes `\input{tables/benchmark_comparison.tex}` rather than hardcoded numbers.
- **OSAID 1.0 Four-Pillar Gate**: Read [references/osaid-release-checklist.md](./references/osaid-release-checklist.md) and confirm all four pillars are satisfied (Apache-2.0 code, Apache-2.0 weights, public HF datasets + provenance/decontamination scripts, full training/eval configs + seeds + experiment manifests).
- **Namespace & Licensing Lock**: Confirm `configs/publishing/huggingface.yaml` has a resolved HF org/namespace (no lingering `TBD` placeholders) and consistent Apache-2.0 + allowlisted SPDX metadata.

### Step 4 — Execute Approved Paper / Card Edits (Check-In #2)
Present a crisp change summary (exact files to write/update, source `results/*.json` hashes, any open OSAID blockers, and local toolchain note if `pdflatex` is absent on this CPU host) and wait for user approval before modifying files:
1. Regenerate LaTeX table(s) via `paper/scripts/export_tables.py`.
2. Update `paper/main.tex` / `paper/references.bib` with honest scope, hardware specs, ablations, and failure modes.
3. Update `configs/publishing/huggingface.yaml` or generate/verify HF Model Card & Dataset Card artifacts via `src/the_colonel/publishing/cards.py`.

### Step 5 — Final Verification & Release Sign-Off
Run full local checks, report any remaining OSAID/upload blockers (e.g., `HF_TOKEN`, external LaTeX build, HF Hub Croissant validation after upload), and recommend updating Phases 10–11 via `colonel-phase-planner`.

## Concrete Repo Touchpoints

- **Paper Workspace**: `paper/README.md`, `paper/main.tex`, `paper/references.bib`, `paper/scripts/export_tables.py`
- **Publishing Config & Modules**: `configs/publishing/huggingface.yaml`, `src/the_colonel/publishing/cards.py`, `src/the_colonel/publishing/osaid.py`, `src/the_colonel/data_prep/dataset_card.py`
- **Result & Experiment Artifacts**: `results/`, `schemas/benchmark_result.schema.json`, `schemas/experiment_manifest.schema.json`
- **Phase Docs**: `docs/phases/10-paper-writeup.md`, `docs/phases/11-huggingface-publish.md`
- **CLI Commands**:
  - `PYTHONPATH=src python3 -m the_colonel publish --audit`
  - `python3 paper/scripts/export_tables.py --baseline <baseline.json> --candidate <candidate.json> --out paper/tables/benchmark_comparison.tex`
  - `PYTHONPATH=src python3 -m the_colonel validate`
- **Progressive Disclosure Reference**: [references/osaid-release-checklist.md](./references/osaid-release-checklist.md)

## Verification & Exit Criteria

1. Every empirical table in `paper/main.tex` is script-generated from validated `schemas/benchmark_result.schema.json` files (zero hand-transcribed metrics, zero unmarked synthetic fixtures).
2. `PYTHONPATH=src python3 -m the_colonel publish --audit` passes with zero unresolved OSAID 1.0 blockers.
3. Every target HF Model Card includes `license: apache-2.0`, `base_model`, `datasets`, and structured `model-index` / `eval_results`; every Dataset Card passes Croissant readiness checks.
4. Full repo checks pass:
   ```bash
   PYTHONPATH=src python3 -m unittest tests/test_benchmarks_and_paper.py tests/test_data_prep_and_publishing.py -v
   PYTHONPATH=src python3 -m the_colonel publish --audit
   bash scripts/check.sh
   ```
