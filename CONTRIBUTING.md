# Contributing to The Colonel

Thank you for helping build **The Colonel** in the open! We welcome code contributions, kernel & inference optimization datasets, benchmark harnesses, sandbox hardening, and technical paper improvements.

## Core Principles

1. **Apache-2.0 & OSAID 1.0**: All code, configs, evaluation scripts, and model weights are Apache-2.0. Never submit proprietary, leaked, or copyleft-tainted code into the repo or training datasets.
2. **SPDX Allowlist**: Training data sources and community submissions must declare an SPDX license in [`configs/project.yaml`](configs/project.yaml): `Apache-2.0`, `MIT`, `BSD-2-Clause`, `BSD-3-Clause`, `CC-BY-4.0`, or `NCSA`.
3. **Zero Benchmark Contamination**: Never add KernelBench, TritonBench, FlashInfer-Bench, MultiKernelBench, EvalPlus, or LiveCodeBench test problems into scraped or synthetic training sets.
4. **Lean, Local-First Core**: Keep `src/the_colonel/` runnable with Python 3.11+ stdlib + `PyYAML` + `jsonschema`. Heavy GPU/ML frameworks belong under optional extras in [`pyproject.toml`](pyproject.toml).

## Code Contributions

1. Fork the repository and create a focused feature branch.
2. Keep changes scoped and add unit tests under `tests/` using Python's `unittest` module.
3. Run the portable verification suite before opening a PR:

```bash
bash scripts/check.sh
```

4. Ensure all YAML configs, JSON Schemas, phase frontmatters, and skill packages pass `PYTHONPATH=src python3 -m the_colonel validate`.

## Community Data Contributions (`call-for-data-app`)

Kernel pairs, optimization PR diffs, profiler traces (`ncu`/timing), quantization recipes, and serving configs should be submitted through our companion **Call for Data** application (`call-for-data-app`) with contributor license attestation enabled.

To validate an exported submission locally before proposing it:

```bash
PYTHONPATH=src python3 -m the_colonel ingest path/to/submissions.jsonl
```

Every accepted record must conform to [`schemas/call_for_data_submission.schema.json`](schemas/call_for_data_submission.schema.json) (`v0.1-draft`) and normalize cleanly to [`schemas/provenance_record.schema.json`](schemas/provenance_record.schema.json).

## Architecture Decision Records (ADRs)

Non-trivial architectural choices (base models, RLVR frameworks, sandbox isolation boundaries, HF namespaces, evaluation thresholds) are discussed using [`docs/rubber-ducking.md`](docs/rubber-ducking.md) (or the `colonel-rubber-duck` interactive skill) and recorded as numbered ADRs under `docs/decisions/ADR-NNNN-<slug>.md`.
