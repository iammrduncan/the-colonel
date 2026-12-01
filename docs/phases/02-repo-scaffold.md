---
id: phase-02
number: 2
title: Repository Scaffold & Local Control Plane
slug: repo-scaffold
status: completed
depends_on:
  - phase-01
outputs:
  - pyproject.toml
  - README.md
  - CONTRIBUTING.md
  - AGENTS.md
  - CLAUDE.md
  - scripts/check.sh
  - src/the_colonel/cli.py
  - configs/project.yaml
  - schemas/call_for_data_submission.schema.json
  - paper/main.tex
---

# Phase 02: Repository Scaffold & Local Control Plane

## Objective

Stand up a clean, modular, zero-install Python control plane (`src/the_colonel/`), declarative YAML configs (`configs/`), Draft 2020-12 JSON Schemas (`schemas/`), 7 interactive agent skills (`.agents/skills/`), arXiv paper skeleton (`paper/`), and an offline-runnable verification harness (`scripts/check.sh` + `tests/`) that works immediately on CPU-only developer machines and CI runners.

## Scope & Non-Goals

- **In Scope:**
  - Root metadata & rules (`README.md`, `CONTRIBUTING.md`, `pyproject.toml`, `.gitignore`, `.env.example`, `.github/workflows/ci.yml`, `AGENTS.md`, `CLAUDE.md`, `.claude/skills` symlink).
  - 4 JSON Schemas (`call_for_data_submission`, `provenance_record`, `benchmark_result`, `experiment_manifest`) and 8 YAML configs under `configs/`.
  - Pure-Python (`stdlib` + `PyYAML` + `jsonschema`) modules under `src/the_colonel/` implementing the 10-subcommand `colonel` CLI (`status`, `validate`, `doctor`, `scrape`, `ingest`, `prep`, `train`, `bench`, `eval`, `publish`).
  - 7 interactive skills under `.agents/skills/colonel-*/SKILL.md` with progressive-disclosure `references/`.
  - `paper/` LaTeX template + `paper/scripts/export_tables.py`, synthetic example fixtures in `data/examples/` and `results/examples/`, `tests/` (`unittest`), and `scripts/check.sh`.
- **Non-Goals:**
  - Installing CUDA/PyTorch/vLLM/veRL inside the local control plane environment.
  - Executing live web scrapes, downloading model weights, or running GPU workloads.

## Inputs & Dependencies

- [Phase 01: High-Level Plan](./01-high-level-plan.md) *(parallel-track note: Phase 02 completed against Phase 01's published planning docs and seed ADRs while `phase-01` remains `in_progress` pending interactive user rubber-ducking of `D1`–`D8` and local sibling repo sync)*
- [`docs/architecture.md`](../architecture.md) and [`ADR-0002`](../decisions/ADR-0002-modular-python-and-zero-dep-core.md)

## Detailed Workstreams & Checklist

- [x] Define package metadata, optional ML extras (`[data]`, `[train]`, `[eval]`, `[publish]`, `[paper]`, `[dev]`), and `colonel` console script in `pyproject.toml`.
- [x] Author 4 Draft 2020-12 JSON Schemas under `schemas/` and 8 declarative YAML configs under `configs/`.
- [x] Implement modular `src/the_colonel/` package (`config`, `schemas`, `phases`, `skills`, `scraping`, `data_prep`, `sandbox`, `training`, `benchmarks`, `eval`, `publishing`, `cli`).
- [x] Author root `AGENTS.md` (<24 KB, no frontmatter), `CLAUDE.md`, `.claude/skills -> ../.agents/skills`, and all 7 interactive skills in `.agents/skills/`.
- [x] Scaffold `paper/main.tex`, `paper/references.bib`, and `paper/scripts/export_tables.py` plus synthetic fixtures under `data/examples/` and `results/examples/`.
- [x] Implement portable `tests/` (`unittest`) suite and executable `scripts/check.sh` passing `shellcheck`.
- [x] Run end-to-end cross-repo verification (`bash scripts/check.sh`) after docs, skills, and code land together, then inspect `colonel status` and `colonel doctor` output.
- [x] Author and statically verify GitHub Actions CI workflow (`.github/workflows/ci.yml`) aligned with `scripts/check.sh` and `pyproject.toml`.

## Concrete Deliverables & Artifact Paths

- `README.md`, `CONTRIBUTING.md`, `pyproject.toml`, `.gitignore`, `.env.example`, `.github/workflows/ci.yml`
- `AGENTS.md`, `CLAUDE.md`, `.agents/skills/colonel-*/SKILL.md`, `.claude/skills`
- `schemas/*.schema.json` (4 files) and `configs/**/*.yaml` (8 files)
- `src/the_colonel/**/*.py`, `tests/test_*.py`, `scripts/check.sh`
- `data/examples/sample_call_for_data_submission.json`, `results/examples/{baseline_sample,post_trained_sample}.json`
- `paper/{README.md,main.tex,references.bib,scripts/export_tables.py}`

## Verification & Exit Gate

All commands below must exit `0` offline on a CPU-only Python 3.11+ host:
```bash
bash scripts/check.sh
PYTHONPATH=src python3 -m the_colonel status
PYTHONPATH=src python3 -m the_colonel bench \
  --baseline results/examples/baseline_sample.json \
  --candidate results/examples/post_trained_sample.json
PYTHONPATH=src python3 -m the_colonel publish --audit
```
Exit Gate: `scripts/check.sh` passes 100% (`compileall`, `unittest`, `colonel validate`, `colonel doctor`, `shellcheck`) with zero schema/frontmatter errors and `.github/workflows/ci.yml` aligned cleanly with `scripts/check.sh` and `pyproject.toml`. *(Remote note: confirm the GitHub Actions CI run turns green upon first push to `origin/main`.)*

## Risks & Open Questions

- **Remote CI First-Push Verification:** `.github/workflows/ci.yml` has been statically aligned with `scripts/check.sh` and `pyproject.toml` locally; confirm the live GitHub Actions matrix (`3.11`/`3.12`/`3.13` + `ruff`) passes on the initial push to `origin/main`.
- **Minimal Host Constraints:** Development boxes without `uv`/`pip`/`pytest` rely on `PYTHONPATH=src python3 -m ...`; never add unguarded third-party imports to core modules in `src/the_colonel/`.
- **Example vs Real Results:** Keep `results/examples/*.json` unmistakably tagged as synthetic fixtures so they are never mistaken for real evaluation runs in Phase 08 or Phase 10.

## Recommended Interactive Skill(s)

- **`colonel-phase-planner`** — Audit `colonel status` / `validate` output and track downstream handoff from completed `phase-02` into `phase-03`.
