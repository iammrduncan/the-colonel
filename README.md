# The Colonel

**Open-source kernel and inference optimization post-trained model, data engine, verifier sandbox, and evaluation harness.**

[![License](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE) [![Discord](https://img.shields.io/badge/Discord-Join%20Community-5865F2?logo=discord&logoColor=white)](https://discord.gg/3Qs2uejUf9)

The Colonel is a fully open-source (**OSAID 1.0 / Apache-2.0**) research and engineering repository for post-training language models to synthesize, optimize, and verify GPU kernels and LLM inference engines across modern datacenter GPUs (H100/H200/B200), compact clusters (DGX Spark), and legacy/budget GPUs (e.g., Tesla P100 SM60, L40S, consumer GPUs).

## Mission & Open-Source Ethos

- **100% Open Artifacts**: Apache-2.0 code, Apache-2.0 model weights, reproducible training configs/seeds, and **public Hugging Face datasets** for every scraped manifest, community drop, curated corpus, SFT trace set, and RLVR trajectory log.
- **Strict Provenance & Licensing**: Every data source and submission must carry an SPDX license in [`configs/project.yaml`](configs/project.yaml) (`Apache-2.0`, `MIT`, `BSD-2-Clause`, `BSD-3-Clause`, `CC-BY-4.0`, `NCSA`) and row-level provenance matching [`schemas/provenance_record.schema.json`](schemas/provenance_record.schema.json).
- **Companion to `call-for-data-app`**: Community-contributed kernel pairs, optimization PRs, profiler traces, quantization recipes, and inference configs flow from `~/github/call-for-data-app` through the versioned ingestion contract [`schemas/call_for_data_submission.schema.json`](schemas/call_for_data_submission.schema.json) (`v0.1-draft`, pending schema reconciliation with the sibling repo).
- **Untouchable Verifier & Constant Harness**: Disaggregated execution verification prevents reward hacking and GPU state contamination; baseline and post-trained checkpoints are measured under an identical, hashed evaluation harness.

## 11-Phase Roadmap & Current Progress

> **Current Stage:** Phases **01–02 Completed** · **Phase 03 In Progress** (Wave 1–4 + `v0.7.2` Corpus Catalog complete with **704 SPDX-verified enabled sources**; Phase 04 scraping engine & KeiroLabs client built and tested). Run `PYTHONPATH=src python3 -m the_colonel status` for live checklist counts from `docs/phases/*.md`.

Start with the master planning documents:

- [Research Directive](docs/research-directive.md)
- [High-Level Master Plan](docs/high-level-plan.md)
- [Interactive Rubber-Ducking Workbook](docs/rubber-ducking.md)
- [Technical Architecture](docs/architecture.md)
- [Corpus Source Discovery Catalog (`v0.7.2`)](docs/research/corpus-source-catalog.md)

| # | Phase | Status | Checklist | Highlights / Next Milestone | Spec |
|---:|---|---|:---:|---|---|
| 01 | High-Level Plan & Architecture Rubber-Ducking | ✅ `completed` | `8/8` | `D1`–`D7` locked in [`ADR-0001`](docs/decisions/ADR-0001-open-source-and-provenance-policy.md)–[`ADR-0009`](docs/decisions/ADR-0009-benchmark-and-eval-suite.md) (`D8` deferred to Phase 09/10) | [`01-high-level-plan.md`](docs/phases/01-high-level-plan.md) |
| 02 | Repository Scaffold & Local Control Plane | ✅ `completed` | `8/8` | Zero-dep core CLI, 4 JSON Schemas, 8 YAML configs, 8 skills, tests & paper skeleton | [`02-repo-scaffold.md`](docs/phases/02-repo-scaffold.md) |
| 03 | Implementation Research & Stack Selection | 🚧 `in_progress` | `1/8` | Corpus catalog `v0.7.2` done (704 enabled, 100% SPDX allowlisted); Thermite/holdout specs, bib & GPU/Inkling spikes next | [`03-implementation-research.md`](docs/phases/03-implementation-research.md) |
| 04 | Data Scraping & `call-for-data-app` Ingestion | 🗓️ `planned` | `0/6` | Resumable git evolution miner & KeiroLabs (`/api/v2/extract`) engine built; live capture & `call-for-data-app` schema freeze next | [`04-data-scraping.md`](docs/phases/04-data-scraping.md) |
| 05 | Data Prep, Synthetic Traces & HF Datasets | 🗓️ `planned` | `0/7` | AST/dedup, 7-suite decontamination, multi-step hillclimbing SFT traces & public ZSTD Parquet | [`05-data-prep.md`](docs/phases/05-data-prep.md) |
| 06 | Post-Training Pipeline & Disaggregated Sandbox | 🗓️ `planned` | `0/8` | Unsloth/TRL SFT + `AsyncGRPOTrainer`, Thermite v1 RLVR plugin & red-teamed anti-cheat judge | [`06-post-training-pipeline.md`](docs/phases/06-post-training-pipeline.md) |
| 07 | Post-Training Runs (SFT + Multi-Turn RLVR) | 🗓️ `planned` | `0/7` | `Nemotron-3.5-Bolt-E4B` pilot → `Inkling-2-Mini` flagship SFT + 6-turn live RLVR | [`07-post-training-runs.md`](docs/phases/07-post-training-runs.md) |
| 08 | Pre- vs Post-Training Benchmarking | 🗓️ `planned` | `0/7` | Constant-harness KernelBench, TritonBench, FlashInfer-Bench, multi-HW & serving suites | [`08-benchmarking.md`](docs/phases/08-benchmarking.md) |
| 09 | Evaluation, Ablations & Regression Guardrails | 🗓️ `planned` | `0/7` | Statistical significance, offline `NVIDIA/AutoFA` failure taxonomy & LiveCodeBench/EvalPlus gate | [`09-evaluation.md`](docs/phases/09-evaluation.md) |
| 10 | Technical Paper Write-Up & Artifact Export | 🗓️ `planned` | `0/7` | Reproducible arXiv LaTeX paper with auto-exported `results/` tables & plots | [`10-paper-writeup.md`](docs/phases/10-paper-writeup.md) |
| 11 | Hugging Face Publishing & OSAID 1.0 Release | 🗓️ `planned` | `0/7` | Public Apache-2.0 weights/datasets, GGUF/FP8 exports, Croissant & OSAID 1.0 audit | [`11-huggingface-publish.md`](docs/phases/11-huggingface-publish.md) |

## Interactive Agent Skills

The repository ships 8 interactive agent skills under [`.agents/skills/`](.agents/skills/) (shared with Claude Code via `.claude/skills`):

| Skill | Role | Guide |
|---|---|---|
| `colonel-rubber-duck` | Interactive Socratic architecture/experiment rubber-ducking & ADR minting | [`.agents/skills/colonel-rubber-duck/SKILL.md`](.agents/skills/colonel-rubber-duck/SKILL.md) |
| `colonel-research-scout` | Literature, repo, dataset, GPU & framework scouting with SPDX provenance | [`.agents/skills/colonel-research-scout/SKILL.md`](.agents/skills/colonel-research-scout/SKILL.md) |
| `colonel-phase-planner` | Phase lifecycle orchestration, exit gates & checklist tracking | [`.agents/skills/colonel-phase-planner/SKILL.md`](.agents/skills/colonel-phase-planner/SKILL.md) |
| `colonel-data-curator` | Scraping, `call-for-data-app` ingest, dedup, decontamination & HF datasets | [`.agents/skills/colonel-data-curator/SKILL.md`](.agents/skills/colonel-data-curator/SKILL.md) |
| `colonel-training-ops` | GPU sizing, SFT/RLVR recipes, sandboxed verifier & anti-hacking audits | [`.agents/skills/colonel-training-ops/SKILL.md`](.agents/skills/colonel-training-ops/SKILL.md) |
| `colonel-eval-harness` | Constant-harness kernel/serving benchmarking & coding regression gates | [`.agents/skills/colonel-eval-harness/SKILL.md`](.agents/skills/colonel-eval-harness/SKILL.md) |
| `colonel-inference-hillclimb` | Roofline-first local LLM server hill-climbing (`vLLM`, `SGLang`, `BARE`, `llama.cpp`, `MLX`) with interleaved A/B controls | [`.agents/skills/colonel-inference-hillclimb/SKILL.md`](.agents/skills/colonel-inference-hillclimb/SKILL.md) |
| `colonel-release-paper` | arXiv LaTeX table export, OSAID 1.0 audit & HF Model/Dataset Cards | [`.agents/skills/colonel-release-paper/SKILL.md`](.agents/skills/colonel-release-paper/SKILL.md) |

## Quickstart (Zero-Install Core)

Core tooling runs on **Python 3.11+ (tested on 3.13.5)** with only `PyYAML` and `jsonschema`:

```bash
# Run full local verification suite (compileall, unittest, schema/config validation, doctor, shellcheck)
bash scripts/check.sh

# Inspect phase roadmap status
PYTHONPATH=src python3 -m the_colonel status

# Validate all schemas, configs, example fixtures, phases, and skills
PYTHONPATH=src python3 -m the_colonel validate

# Check local toolchain & GPU environment
PYTHONPATH=src python3 -m the_colonel doctor

# Dry-run scraping source registry & SPDX allowlist audit
PYTHONPATH=src python3 -m the_colonel scrape --dry-run

# Validate a call-for-data-app submission fixture
PYTHONPATH=src python3 -m the_colonel ingest data/examples/sample_call_for_data_submission.json

# Inspect data-prep stages and training recipes
PYTHONPATH=src python3 -m the_colonel prep --dry-run
PYTHONPATH=src python3 -m the_colonel train --config configs/training/sft_baseline.yaml --dry-run
PYTHONPATH=src python3 -m the_colonel train --config configs/training/rlvr_grpo.yaml --dry-run

# Compare synthetic baseline vs candidate benchmark fixtures & run regression gate
PYTHONPATH=src python3 -m the_colonel bench \
  --baseline results/examples/baseline_sample.json \
  --candidate results/examples/post_trained_sample.json
PYTHONPATH=src python3 -m the_colonel eval \
  --baseline results/examples/baseline_sample.json \
  --candidate results/examples/post_trained_sample.json

# Run OSAID 1.0 & Hugging Face publishing pre-flight audit
PYTHONPATH=src python3 -m the_colonel publish --audit
```

On GPU/dev workstations with `pip` or `uv`, install editable extras as needed:

```bash
pip install -e ".[dev,data,eval,publish]"
colonel status
```

## Architecture Overview

```text
the-colonel/
├── .agents/skills/        # 8 interactive Antigravity / agentskills.io workflows
├── configs/               # Declarative YAML configs (project, scraping, prep, train, sandbox, eval, publishing)
├── schemas/               # Draft 2020-12 JSON Schemas (call-for-data, provenance, benchmarks, manifests)
├── src/the_colonel/       # Lean Python package + CLI (scraping, data_prep, sandbox, training, benchmarks, eval, publishing)
├── docs/                  # Research directive, master plan, rubber-ducking workbook, ADRs, 11 phase docs
├── data/                  # Example call-for-data fixture (raw/curated/parquet ignored in Git, published on HF)
├── results/               # Constant-harness benchmark JSON artifacts & synthetic CI fixtures
├── paper/                 # arXiv-ready LaTeX skeleton, references.bib & booktabs table exporter
├── scripts/check.sh       # Portable end-to-end verification script
└── tests/                 # Stdlib unittest suite
```

## Community, Contributing & License

Join the community on **[Discord](https://discord.gg/3Qs2uejUf9)** to discuss kernel & inference optimization, share benchmarks or hardware workers, and coordinate on open datasets.

See [CONTRIBUTING.md](CONTRIBUTING.md) for code guidelines, `call-for-data-app` data submission standards, and our Architecture Decision Record (ADR) workflow.

Licensed under the **Apache License, Version 2.0** — see [LICENSE](LICENSE).
