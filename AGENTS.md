# The Colonel — Project Agent Rules

The Colonel (`github.com/iammrduncan/the-colonel`) is an **Apache-2.0 open-source post-trained model** for **GPU kernel engineering and LLM inference optimization**. It is the companion implementation repository to `~/github/call-for-data-app` (community data intake) and part of Shannon Duncan's (`iammrduncan` / Hackers in the Loop) open-source hardware & inference ecosystem alongside `thermite`, `tensorless`, and `fxbot`.

Target optimization surface: **CUDA C++/PTX, Triton, CUTLASS/CuTe, ThunderKittens, vLLM, SGLang, FlashInfer, PyTorch Inductor, and `llama.cpp`/GGUF** across datacenter GPUs (**H100/H200/B200**), compact clusters (**DGX Spark**), and legacy/budget GPUs (**Tesla P100 SM60**, consumer cards).

---

## Non-Negotiable Invariants

1. **Open-Source & OSAID 1.0 First**: All code and released weights are **Apache-2.0**. Every raw scraped manifest, ingested `call-for-data-app` corpus, curated/decontaminated dataset, SFT/RLVR synthetic trace set, and model checkpoint is published openly on Hugging Face with full configs, seeds, and provenance.
2. **Strict SPDX License Gate**: Only ingest, scrape, or retain records under the allowlist in `configs/project.yaml`: `Apache-2.0`, `MIT`, `BSD-2-Clause`, `BSD-3-Clause`, `CC-BY-4.0`, `NCSA`. Every dataset row must carry verifiable provenance conforming to `schemas/provenance_record.schema.json`. Never ingest unlicensed, GPL/AGPL, or proprietary benchmark/code dumps.
3. **Zero Benchmark Contamination**: All training corpora (scraped, community, and synthetic) must pass exact SHA-256 + n-gram/AST decontamination against **KernelBench, TritonBench, FlashInfer-Bench, MultiKernelBench, EvalPlus, and LiveCodeBench** before any SFT or RLVR run.
4. **Disaggregated Execution Sandbox & Untouchable Judge**: Never execute untrusted model-generated kernels on training GPUs (risk of illegal memory access, sticky CUDA errors, OOMs). Route execution verification to isolated ephemeral workers (`configs/sandbox/verifier.yaml`) with static AST anti-reward-hacking scans, randomized multi-shape/dtype/seed inputs, `torch.cuda.synchronize()`, L2 cache flush, and an independent judge (Thermite pattern).
5. **Constant-Harness Evaluation**: Pre-training baselines and post-trained checkpoints must be evaluated under identical hardware, driver, CUDA version, runtime flags, and suite config (`configs/eval/suite.yaml`), logged as `schemas/benchmark_result.schema.json`, and gated against general coding regression bounds (LiveCodeBench, EvalPlus).
6. **Lean, Local-First Engineering**: Keep `src/the_colonel/` runnable on **Python 3.13 stdlib + `PyYAML` + `jsonschema`** with zero unfulfilled dependencies. Heavy ML/GPU dependencies belong strictly in `pyproject.toml` optional extras (`[data]`, `[train]`, `[eval]`, `[publish]`, `[paper]`, `[dev]`).
7. **Sibling Repo Sync Awareness**: Contracts referencing `~/github/call-for-data-app` (`schemas/call_for_data_submission.schema.json` v0.1-draft) and `~/github/fxbot/docs/` doc style are explicitly marked as draft/syncable when sibling repos are mounted locally; do not fabricate unverified wire details.

---

## Repository Map

| Path | Role |
| :--- | :--- |
| `docs/research-directive.md` | Master research charter, hypotheses, constraints, and stage gates. |
| `docs/high-level-plan.md` | End-to-end 11-phase roadmap, HF publishing matrix, compute strategy, risk register. |
| `docs/rubber-ducking.md` | Active architectural & experimental decision workbook (`D1`–`D8`). |
| `docs/architecture.md` | System architecture, CLI/schema/config map, and sandbox topology. |
| `docs/decisions/` | Numbered Architecture Decision Records (`ADR-NNNN-<slug>.md`). |
| `docs/phases/01-*.md`..`11-*.md` | Machine-readable phase plans with YAML frontmatter and markdown checklists. |
| `.agents/skills/` | Canonical interactive skills (`colonel-*`); mirrored at `.claude/skills`. |
| `src/the_colonel/` | Core Python package (`cli`, `config`, `schemas`, `phases`, `skills`, `scraping`, `data_prep`, `sandbox`, `training`, `benchmarks`, `eval`, `publishing`). |
| `configs/` | Declarative YAML configs (`project.yaml`, `scraping/`, `data_prep/`, `training/`, `sandbox/`, `eval/`, `publishing/`). |
| `schemas/` | Draft 2020-12 JSON Schemas (`call_for_data_submission`, `provenance_record`, `benchmark_result`, `experiment_manifest`). |
| `paper/` | Reproducible arXiv LaTeX manuscript (`main.tex`, `references.bib`, `scripts/export_tables.py`). |
| `data/` & `results/` | Tracked READMEs and schema-valid synthetic example fixtures (`data/examples/`, `results/examples/`); large artifacts gitignored. |
| `scripts/check.sh` | Canonical local & CI verification gate. |
| `tests/` | Stdlib `unittest` suite (`python3 -m unittest discover -s tests -v`). |

---

## Local Toolchain & CLI Conventions

- **Always invoke `python3`** (do not assume `python`, `pip`, `uv`, `pytest`, `ruff`, `make`, `nvcc`, or `pdflatex` exist on CPU-only dev hosts).
- **Zero-install CLI invocation**: prefix with `PYTHONPATH=src` unless installed in editable mode (`colonel` console script).
- **Testing**: write all unit tests with stdlib `unittest` so they run both offline here and under `pytest` on GPU boxes.

### Core CLI Commands

```bash
# Project & repo health
PYTHONPATH=src python3 -m the_colonel status
PYTHONPATH=src python3 -m the_colonel validate
PYTHONPATH=src python3 -m the_colonel doctor

# Data scraping, community intake & preparation
PYTHONPATH=src python3 -m the_colonel scrape --dry-run
PYTHONPATH=src python3 -m the_colonel ingest data/examples/sample_call_for_data_submission.json
PYTHONPATH=src python3 -m the_colonel prep --dry-run

# Post-training recipe & sandbox validation
PYTHONPATH=src python3 -m the_colonel train --config configs/training/sft_baseline.yaml --dry-run
PYTHONPATH=src python3 -m the_colonel train --config configs/training/rlvr_grpo.yaml --dry-run

# Benchmarking, regression gates, paper tables & release audit
PYTHONPATH=src python3 -m the_colonel bench --baseline results/examples/baseline_sample.json --candidate results/examples/post_trained_sample.json
PYTHONPATH=src python3 -m the_colonel eval --baseline results/examples/baseline_sample.json --candidate results/examples/post_trained_sample.json
python3 paper/scripts/export_tables.py --baseline results/examples/baseline_sample.json --candidate results/examples/post_trained_sample.json --out paper/tables/benchmark_comparison.tex
PYTHONPATH=src python3 -m the_colonel publish --audit
```

---

## Interactive Agent Skills Roster

All project workflows live as progressive-disclosure skills under `.agents/skills/` (symlinked at `.claude/skills/`). Activate the matching skill instead of improvising ad-hoc procedures:

| Skill | Activate When | Primary Files |
| :--- | :--- | :--- |
| `colonel-rubber-duck` | Exploring tradeoffs, challenging assumptions, resolving `D1`–`D8`, or minting an ADR. | `docs/rubber-ducking.md`, `docs/decisions/` |
| `colonel-research-scout` | Running Phase 3 research, evaluating repos/papers/datasets/GPUs/frameworks, verifying SPDX licenses. | `docs/phases/03-implementation-research.md`, `docs/research-directive.md`, `configs/scraping/sources.yaml` |
| `colonel-phase-planner` | Checking phase status, inspecting exit gates, planning next steps, or transitioning phase statuses. | `docs/phases/01-*.md`..`11-*.md`, `docs/high-level-plan.md` |
| `colonel-data-curator` | Configuring scrapers, ingesting `call-for-data-app` drops, running dedup/decontamination, prepping HF datasets. | `configs/scraping/sources.yaml`, `configs/data_prep/pipeline.yaml`, `schemas/` |
| `colonel-training-ops` | Sizing GPUs/base models, editing SFT/RLVR recipes, configuring sandbox verifiers, auditing reward hacking. | `configs/training/*.yaml`, `configs/sandbox/verifier.yaml`, `schemas/experiment_manifest.schema.json` |
| `colonel-eval-harness` | Running or comparing baseline vs post-trained kernel/serving benchmarks and checking regression gates. | `configs/eval/suite.yaml`, `schemas/benchmark_result.schema.json`, `results/` |
| `colonel-inference-hillclimb` | Hill-climbing live local LLM serving speed (`vLLM`, `SGLang`, `BARE`, `llama.cpp`, `MLX`) using roofline ceilings, interleaved A/B controls, and memory/needle gates. | `configs/eval/suite.yaml`, `src/the_colonel/benchmarks/ceiling.py` |
| `colonel-release-paper` | Generating LaTeX tables, drafting `paper/main.tex`, auditing OSAID 1.0 compliance, and prepping HF Model/Dataset Cards. | `paper/`, `configs/publishing/huggingface.yaml` |

---

## Verification Before Finishing Any Change

Run the full verification gate after editing code, configs, schemas, docs frontmatter, or skills:

```bash
bash scripts/check.sh
```

`scripts/check.sh` compiles all Python modules, runs the full `unittest` suite, executes `the_colonel validate` (checking YAML configs, JSON Schemas, examples, phase frontmatter, and skill frontmatter), runs `the_colonel doctor`, and lints `scripts/check.sh` with `shellcheck`. Never report a task complete while `bash scripts/check.sh` fails.

### File Hygiene Rules

- **Phase docs (`docs/phases/NN-*.md`)**: Keep YAML frontmatter valid (`id`, `number`, `title`, `slug`, `status` in `{planned, in_progress, completed, blocked}`, `depends_on`, `outputs`).
- **Skills (`.agents/skills/<name>/SKILL.md`)**: Minimal YAML frontmatter (`name`, `description` only), `name` matches folder (`^[a-z0-9-]+$`), `description` <= 1024 chars, file < 500 lines.
- **Decisions**: Record durable architectural choices as numbered ADRs in `docs/decisions/ADR-NNNN-<slug>.md` rather than burying them in chat or PR comments.
- **Synthetic vs real results**: Clearly label synthetic fixtures in `data/examples/` and `results/examples/`; never mix synthetic numbers into `paper/main.tex` empirical claims.
