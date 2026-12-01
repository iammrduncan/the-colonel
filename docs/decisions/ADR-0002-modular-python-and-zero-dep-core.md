# ADR-0002: Modular Python `src/` Layout & Zero-Install Local Control Plane

- **Status:** `accepted`
- **Date:** 2026-12-01
- **Deciders:** Shannon Duncan (`iammrduncan`) / The Colonel Core Setup
- **Related:** [`docs/architecture.md`](../architecture.md), [`docs/phases/02-repo-scaffold.md`](../phases/02-repo-scaffold.md)

---

## Context

Post-training research repositories frequently collapse into fragile Jupyter notebooks or monolithic scripts coupled tightly to PyTorch, CUDA, FlashAttention, and specific distributed training libraries. As a result, basic tasks—validating YAML configs, auditing SPDX licenses, inspecting phase checklists, running schema validation, checking static AST anti-hacking policies, or exporting benchmark comparison tables—break on CPU-only laptops, CI runners, or minimal Linux environments without `nvcc`, `uv`, or `pip`.

This also violates the project's local-first, lean-core engineering philosophy (modeled on `fxbot` and `thermite`).

## Decision

1. **Standard Python `src/` Package Layout:** Organize all reusable control-plane logic under `src/the_colonel/` with clean domain modules (`scraping/`, `data_prep/`, `sandbox/`, `training/`, `benchmarks/`, `eval/`, `publishing/`, plus `cli.py`, `config.py`, `schemas.py`, `phases.py`, `skills.py`) and PEP 621 packaging in `pyproject.toml`.
2. **Minimal Core Runtime Dependencies:** The core package and CLI (`PYTHONPATH=src python3 -m the_colonel ...`) must run using only **Python 3.11+ stdlib + `PyYAML` + `jsonschema`**. Heavy GPU/ML stacks (`torch`, `datasets`, `pyarrow`, `datatrove`, `vllm`, `verl`, `axolotl`, `huggingface_hub`) are strictly isolated inside optional extras (`[data]`, `[train]`, `[eval]`, `[publish]`, `[paper]`, `[dev]`).
3. **Portable Verification (`scripts/check.sh` + `unittest`):** All core tests use Python's stdlib `unittest` (which `pytest` also discovers seamlessly on GPU/dev workstations) and execute via `bash scripts/check.sh` alongside `compileall`, `colonel validate`, `colonel doctor`, and `shellcheck` with zero network or GPU requirement.
4. **Declarative Contracts Separate from Code:** Keep declarative YAML configs in `configs/` and Draft 2020-12 JSON Schemas in `schemas/` so both humans and interactive agent skills (`.agents/skills/`) inspect and validate a single source of truth.

## Consequences

- **Positive:** Instant offline verification on CPU-only hosts and CI runners; clear module boundaries for future GPU execution adapters; easy onboarding for external contributors and agent skills.
- **Tradeoffs:** Pure-Python stdlib implementations in `src/the_colonel/` (e.g., n-gram decontamination, AST screening, metric aggregation) serve as canonical reference logic and validators, while large-scale Phase 05–08 jobs invoke optional distributed backends (`DataTrove`, `veRL`/`Prime-RL`, `vLLM`) behind config-driven boundaries.
- **Follow-ups:** Add GPU worker adapter packages under optional extras during Phase 06 (`docs/phases/06-post-training-pipeline.md`) without adding required dependencies to the base `the-colonel` package.
