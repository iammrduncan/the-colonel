# Technical System Architecture

This document maps the repository layout, Python control plane, CLI surface, data schemas, configuration layers, `call-for-data-app` ingestion boundary, and disaggregated execution sandbox topology for **The Colonel**.

For scientific goals and invariants, see [Research Directive](./research-directive.md). For phase sequencing, see [High-Level Plan](./high-level-plan.md).

---

## 1. Repository Layout

The repository separates a **zero-install local control plane** (Python 3.11+ stdlib + `PyYAML` + `jsonschema`) from optional heavy GPU dependencies (`[data]`, `[train]`, `[eval]`, `[publish]`, `[paper]` extras in `pyproject.toml`).

```text
the-colonel/
├── AGENTS.md                  # Canonical project rules for Antigravity / Codex (<24 KB, no frontmatter)
├── CLAUDE.md                  # Thin pointer mirroring AGENTS.md and .claude/skills/
├── README.md                  # Public project entry point, roadmap, and quickstart
├── CONTRIBUTING.md            # Code + call-for-data-app contribution rules & SPDX policy
├── LICENSE                    # Apache License 2.0
├── pyproject.toml             # PEP 621 package (the-colonel), optional extras, colonel entrypoint
├── .env.example               # Template environment variables (HF_TOKEN, GITHUB_TOKEN, etc.)
├── .agents/skills/            # 8 interactive agent skills (agentskills.io + Antigravity standard)
│   ├── colonel-rubber-duck/
│   ├── colonel-research-scout/
│   ├── colonel-phase-planner/
│   ├── colonel-data-curator/
│   ├── colonel-training-ops/
│   ├── colonel-eval-harness/
│   ├── colonel-inference-hillclimb/
│   └── colonel-release-paper/
├── .claude/skills -> ../.agents/skills
├── docs/                      # Living architecture, directive, rubber-ducking, ADRs, and 11 phases
│   ├── research-directive.md
│   ├── high-level-plan.md
│   ├── rubber-ducking.md
│   ├── architecture.md
│   ├── decisions/             # Immutable numbered ADRs (ADR-0001..NNNN)
│   └── phases/                # 11 YAML-frontmatter phase specs (01-.. through 11-..)
├── configs/                   # 8 declarative YAML configuration files
│   ├── project.yaml
│   ├── scraping/sources.yaml
│   ├── data_prep/pipeline.yaml
│   ├── training/sft_baseline.yaml
│   ├── training/rlvr_grpo.yaml
│   ├── sandbox/verifier.yaml
│   ├── eval/suite.yaml
│   └── publishing/huggingface.yaml
├── schemas/                   # 4 JSON Schema Draft 2020-12 contracts
│   ├── call_for_data_submission.schema.json
│   ├── provenance_record.schema.json
│   ├── benchmark_result.schema.json
│   └── experiment_manifest.schema.json
├── src/the_colonel/           # Modular Python package (stdlib + PyYAML + jsonschema core)
│   ├── cli.py                 # argparse CLI (`colonel` / `python3 -m the_colonel`)
│   ├── config.py              # Repo root discovery, YAML loader, SPDX helpers
│   ├── schemas.py             # Draft 2020-12 JSON Schema validator
│   ├── phases.py              # YAML frontmatter + checklist parser for docs/phases/*.md
│   ├── skills.py              # Frontmatter & size validator for .agents/skills/*/SKILL.md
│   ├── scraping/              # spdx.py, registry.py, call_for_data.py
│   ├── data_prep/             # decontamination.py, pipeline.py, dataset_card.py
│   ├── sandbox/               # policy.py (AST anti-hack scanner), reward.py (tiered RLVR reward)
│   ├── training/              # recipes.py (SFT/RLVR validation & GPU memory/topology estimator)
│   ├── benchmarks/            # metrics.py (fast_p, correct@k, geomean), compare.py
│   ├── eval/                  # gate.py (kernel gain vs coding regression gate)
│   └── publishing/            # cards.py (HF Model Card + model-index), osaid.py (OSAID 1.0 audit)
├── data/                      # Local data workspace (large artifacts gitignored; examples tracked)
│   ├── README.md
│   └── examples/sample_call_for_data_submission.json
├── results/                   # Schema-validated benchmark JSONs (examples tracked)
│   ├── README.md
│   └── examples/{baseline_sample.json,post_trained_sample.json}
├── paper/                     # Reproducible arXiv LaTeX paper & table generator
│   ├── README.md
│   ├── main.tex
│   ├── references.bib
│   └── scripts/export_tables.py
├── scripts/
│   └── check.sh               # Portable CI/local verification runner
└── tests/                     # stdlib unittest suite (pytest-compatible)
```

---

## 2. CLI Surface (`colonel`)

The CLI runs locally without installing anything via `PYTHONPATH=src python3 -m the_colonel <subcommand>` or as `colonel <subcommand>` after `pip install -e .`.

| Subcommand | Purpose | Primary Inputs / Modules |
| :--- | :--- | :--- |
| `status` | Renders the 11-phase progress table (frontmatter `status` + `- [x]`/`- [ ]` checklist counts) | `docs/phases/*.md` via `phases.py` |
| `validate` | Validates all YAML configs, JSON schemas, example payloads, `docs/phases/*.md` frontmatter, and `.agents/skills/*/SKILL.md`; exits non-zero on any error | `config.py`, `schemas.py`, `phases.py`, `skills.py` |
| `doctor` | Audits local runtime: Python 3.11+, `PyYAML`, `jsonschema`, `git`, `podman`, GPU/`nvcc`, optional ML packages, and `.env` variables | System & environment checks |
| `scrape --dry-run` | Lists enabled sources from `configs/scraping/sources.yaml` and audits every source against the SPDX allowlist | `scraping/registry.py`, `scraping/spdx.py` |
| `ingest <path>` | Validates a `call-for-data-app` JSON/JSONL drop against `call_for_data_submission.schema.json` & SPDX policy, normalizing into `provenance_record` form | `scraping/call_for_data.py` |
| `prep --dry-run` | Validates `configs/data_prep/pipeline.yaml` and prints the ordered data preparation, dedup, decontamination, and Parquet export plan | `data_prep/pipeline.py`, `data_prep/decontamination.py` |
| `train --config <path> --dry-run` | Validates an SFT or RLVR training config together with `configs/sandbox/verifier.yaml` and prints GPU/memory estimates | `training/recipes.py`, `sandbox/policy.py` |
| `bench --baseline <json> --candidate <json>` | Validates both result files against `benchmark_result.schema.json` and renders a Markdown comparison delta table (`fast_p`, geomean speedup, serving metrics) | `benchmarks/metrics.py`, `benchmarks/compare.py` |
| `eval --baseline <json> --candidate <json>` | Runs the configured regression gate checking kernel improvements against LiveCodeBench/EvalPlus regression bounds | `eval/gate.py`, `configs/eval/suite.yaml` |
| `publish --audit` | Runs an OSAID 1.0 pre-flight compliance audit and prints the Hugging Face dataset & model publishing readiness matrix | `publishing/osaid.py`, `publishing/cards.py`, `configs/publishing/huggingface.yaml` |

---

## 3. Core Contracts: Schemas & Configuration Layers

### 3.1 Four JSON Schemas (`schemas/`, Draft 2020-12)

| Schema File | Contract Role | Key Fields |
| :--- | :--- | :--- |
| `schemas/call_for_data_submission.schema.json` | **`v0.1-draft` ingestion contract** for community drops from `call-for-data-app` (flagged for local sync with `~/github/call-for-data-app`) | `id`, `submitted_at`, `contributor`, `spdx_license`, `category` (`kernel_pair`, `optimization_pr`, `profiler_trace`, `quantization_recipe`, `inference_config`), `target_dsl`, `target_hardware`, payload, `verification_metadata`, `provenance` |
| `schemas/provenance_record.schema.json` | Row-level open-source lineage required for every training record before HF export | `record_id`, `source_type`, `source_uri`, `repo`, `commit_sha`, `file_path`, `spdx_license`, `source_tier`, `collected_at`, `content_sha256`, `decontaminated` |
| `schemas/benchmark_result.schema.json` | Constant-harness evaluation snapshot shared by `colonel bench`, `colonel eval`, HF `model-index`, and `paper/scripts/export_tables.py` | `run_id`, `timestamp`, `stage` (`baseline`/`sft`/`rlvr`/`post_trained`), `model_id`, `base_model`, `suite`, `hardware` (`gpu_model`, `sm_arch`, `driver`, `cuda_version`, `count`), `tasks_evaluated`, `metrics` (`compile_rate`, `correct_rate`, `fast_0..2`, `geomean_speedup_*`, serving latencies/throughput, `pass_at_1`), `config_sha256` |
| `schemas/experiment_manifest.schema.json` | Reproducible training run ledger for SFT and RLVR checkpoints | `run_id`, `stage`, `base_model`, `dataset_refs`, `framework`, `algorithm`, `gpu_topology`, `sandbox_config_ref`, `seed`, `git_commit`, `started_at`, `artifacts` |

### 3.2 Eight Declarative YAML Configs (`configs/`)

| Config File | Responsibility |
| :--- | :--- |
| `configs/project.yaml` | Project identity, companion `call-for-data-app` ref, HF namespace, global SPDX allowlist (`Apache-2.0`, `MIT`, `BSD-2-Clause`, `BSD-3-Clause`, `CC-BY-4.0`, `NCSA`), hardware tiers, decontamination benchmark names. |
| `configs/scraping/sources.yaml` | Tiered open-source registry (`FlashAttention`, `FlashInfer`, `Triton`, `CUTLASS`, `ThunderKittens`, `vLLM`, `SGLang`, `Liger-Kernel`, `PyTorch Inductor`, `llama.cpp`, `GPUMODE/KernelBook`, `FlashInfer-Trace`, and `call-for-data-app` feed). |
| `configs/data_prep/pipeline.yaml` | Ordered preparation pipeline: `license_gate` → `ast_syntax_check` → `exact_dedup` → `minhash_dedup` → `execution_filter` → `decontamination` → `hf_parquet_export`. |
| `configs/training/sft_baseline.yaml` | SFT cold-start recipe (Qwen3 / Qwen3-Coder track, Axolotl/LLaMA-Factory knobs, sequence packing, Liger-Kernel, FSDP2). |
| `configs/training/rlvr_grpo.yaml` | Multi-turn RLVR recipe (veRL / Prime-RL knobs, Dr. GRPO / DAPO settings, `max_turns`, tiered reward weights, disaggregated verifier ref). |
| `configs/sandbox/verifier.yaml` | Isolation policy (rootless Podman / remote worker, `--network=none`, timeouts, memory caps), static AST banlist, multi-shape/dtype/seed fuzzing, tolerances (`atol`/`rtol`), L2 cache flush, and warmup/repeat timing counts. |
| `configs/eval/suite.yaml` | Kernel benchmark suites, inference serving suites (`vLLM`, `SGLang`, `llama.cpp`), coding regression guardrails with maximum allowed regression thresholds, and optional offline `NVIDIA/AutoFA` failure-analysis sidecar settings. |
| `configs/publishing/huggingface.yaml` | Public HF dataset repo definitions, model repo targets, Croissant metadata flags, and OSAID 1.0 audit requirements. |

---

## 4. `call-for-data-app` Integration Boundary

```mermaid
flowchart LR
    CFD["call-for-data-app (Companion App)"] -->|"JSONL / JSON Export (v0.1-draft)"| ING["colonel ingest"]
    OSS["Public OSS Repos & Open Corpora"] -->|"Pinned Commit Scraping"| SCR["colonel scrape"]
    ING --> GATE["Schema + SPDX Gate (spdx.py)"]
    SCR --> GATE
    GATE -->|"Normalized provenance_record"| PREP["Data Prep & Decontamination (colonel prep)"]
    PREP -->|"Execution Filter"| SBX["Disaggregated Sandbox Verifier"]
    SBX -->|"Verified Parquet + Croissant"| HF["Public Hugging Face Datasets"]
```

- **Strict Decoupling:** `the-colonel` never reads directly from `call-for-data-app`'s private database; it ingests explicit, versioned export bundles validated against `schemas/call_for_data_submission.schema.json`.
- **Fail-Closed Validation:** Any record missing an allowlisted SPDX identifier, failing JSON Schema validation, or containing banned secrets/unverified provenance is quarantined and excluded from `data/curated/`.

---

## 5. Disaggregated Execution Sandbox & Anti-Reward-Hacking Topology

```mermaid
flowchart LR
    subgraph TrainPool["Training GPU Pool (FSDP2 / vLLM Rollouts)"]
        POL["Policy Model (SFT / RLVR)"]
        ORCH["Multi-Turn Rollout Orchestrator"]
        POL <--> ORCH
    end

    subgraph JudgeLayer["Untouchable Verification Boundary (Thermite-Style)"]
        AST["Static AST Banlist (sandbox/policy.py)"]
        Q["Verification Queue / RPC"]
        ORCH -->|"Candidate Kernel"| AST
        AST -->|"Pass"| Q
        AST -->|"Blocked Cheat -> Penalty -1.0"| ORCH
    end

    subgraph VerifyPool["Disaggregated Verifier GPU Pool (H100 / B200 / DGX Spark / P100)"]
        POD["Ephemeral Rootless Container (--network=none, cgroups, timeout)"]
        FUZZ["Randomized Multi-Shape / Dtype / Seed Harness + L2 Flush + cuda.Event"]
        RWD["Tiered Reward Engine (sandbox/reward.py)"]
        Q --> POD --> FUZZ --> RWD
    end

    RWD -->|"Scalar Reward + Compiler / Timing Feedback"| ORCH
```

### Defense-in-Depth Layers
1. **Static Screening (`src/the_colonel/sandbox/policy.py`):** Python AST inspection blocks banned imports (`subprocess`, `socket`, `urllib`, `ctypes` hooks), filesystem writes, monkey-patching of `torch`/reference modules, and shortcut calls to reference operators before code touches a GPU.
2. **Physical & OS Isolation (`configs/sandbox/verifier.yaml`):** Training GPUs never execute candidate code. Every candidate runs in an ephemeral subprocess inside a rootless Podman container (`--network=none`, read-only reference mount, strict RAM/CPU cgroup caps, hard compile/run timeouts) on dedicated verifier GPUs so sticky CUDA faults cannot poison training collectives.
3. **Numerical & Timing Integrity:** Candidates are verified across randomized tensor shapes, dtypes (`fp16`, `bf16`, `fp32`, `fp8`), and seeds with explicit `torch.cuda.synchronize()`, L2 cache flushes between timed runs, output cloning/aliasing checks, NaN/Inf rejection, and median `torch.cuda.Event` latency.
4. **Tiered Multi-Turn Reward (`src/the_colonel/sandbox/reward.py`):** Structured gradient from `hack_penalty` (`-1.0`) < compile failure (`0.0`) < compiles-only (`0.1`) < numerically correct (`0.3`) + clipped speedup bonus vs PyTorch Eager and `torch.compile`, discounted across turns to incentivize faster convergence without degenerate reward hacking.
5. **Offline Failure-Analysis Sidecar (`NVIDIA/AutoFA`, Phases 06–09):** Completed multi-turn RLVR and benchmark trajectories are optionally exported as JSONL for offline analysis with [`NVIDIA/AutoFA`](https://github.com/NVIDIA/AutoFA) (external `uv` sidecar, `Apache-2.0` + `CC-BY-4.0`, zero core dependency per `ADR-0002`). AutoFA separates **Model vs. Harness vs. Grader** defects, runs preflight anti-cheat scans, and produces reusable Python failure detectors (`results/autofa_library/`) that feed `results/failure_taxonomy.md` and harden `src/the_colonel/sandbox/policy.py`—strictly post-hoc (never online verification per `ADR-0008`, and closed-agent AutoFA prose never enters training datasets per `ADR-0006`).
