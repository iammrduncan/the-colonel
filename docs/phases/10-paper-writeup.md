---
id: phase-10
number: 10
title: Technical Paper Write-Up & Artifact Export
slug: paper-writeup
status: planned
depends_on:
  - phase-08
  - phase-09
outputs:
  - paper/main.tex
  - paper/references.bib
  - paper/tables/benchmark_comparison.tex
  - docs/phases/10-paper-writeup.md
---

# Phase 10: Technical Paper Write-Up & Artifact Export

## Objective

Author a rigorous, reproducible technical paper (*"The Colonel: Open-Source Post-Training for GPU Kernel and Inference Optimization"*) in `paper/main.tex` whose every table, metric, and plot is generated programmatically from versioned `results/` JSON artifacts—ready for arXiv submission and an accompanying practitioner release write-up.

## Scope & Non-Goals

- **In Scope:**
  - Exporting all main benchmark and ablation tables directly from `results/baseline/*.json` and `results/post_trained/*.json` via `paper/scripts/export_tables.py` into `paper/tables/*.tex`.
  - Writing complete, clear manuscript sections in `paper/main.tex`: Abstract, Introduction, Open Data & `call-for-data-app` Provenance Pipeline, Disaggregated Untouchable Execution Judge & Anti-Reward-Hacking, SFT + Multi-Turn RLVR Training Recipe, Constant-Harness Benchmarks (Tier 1–3 GPUs), Ablations & Failure Taxonomy, Limitations & Broader Open-Science Impact, and Reproducibility Statement.
  - Verifying every citation in `paper/references.bib` (no hallucinated BibTeX keys or unverified numbers).
  - Compiling the PDF cleanly on a TeX-equipped workstation/container (`pdflatex` + `bibtex` / `latexmk`) and packaging an arXiv source tarball.
  - Drafting a companion practitioner summary/blog post linking directly to the paper, GitHub repo, `call-for-data-app`, and Hugging Face collection.
- **Non-Goals:**
  - Hand-typing or manually rounding benchmark numbers directly into `paper/main.tex` without script regeneration.
  - Running new training experiments mid-drafting (any new run must flow through Phases 07–09 first).

## Inputs & Dependencies

- [Phase 08: Pre- vs Post-Training Benchmarking](./08-benchmarking.md) (`results/baseline/`, `results/post_trained/`)
- [Phase 09: Evaluation, Ablations & Regression Guardrails](./09-evaluation.md) (`results/eval_summary.md`, `results/failure_taxonomy.md`)
- `paper/main.tex`, `paper/references.bib`, `paper/scripts/export_tables.py`, `results/decontamination_report.json`, `results/manifests/`

## Detailed Workstreams & Checklist

- [ ] Run `python3 paper/scripts/export_tables.py --baseline <base.json> --candidate <post.json> --out paper/tables/benchmark_comparison.tex` (and additional suite/ablation exports) to regenerate all LaTeX booktabs tables directly from `results/` JSONs.
- [ ] Generate vector figures (learning curves, `fast_p` vs `p` curves, multi-turn convergence, Tier 1/2/3 hardware speedup bars) from logged manifests and benchmark JSONs via reproducible scripts under `paper/scripts/`.
- [ ] Draft complete sections of `paper/main.tex`, incorporating honest reporting of both confirmed and refuted hypotheses (`H1`–`H7`), decontamination stats (`results/decontamination_report.json`), and verified kernel case studies from `results/failure_taxonomy.md`.
- [ ] Audit `paper/references.bib` against all cited papers, frameworks, datasets, and benchmarks (KernelBench, Triton, FlashAttention-2/3/4, FlashInfer, CUTLASS, ThunderKittens, vLLM, SGLang, DeepSeekMath/GRPO, Dr. GRPO, DAPO, Kevin-32B, LiveCodeBench, EvalPlus).
- [ ] Compile `paper/main.tex` to PDF (`latexmk -pdf` or `pdflatex` + `bibtex`) with zero undefined references, zero missing citations, and zero overfull hbox warnings on tables.
- [ ] Verify end-to-end artifact reproducibility: re-running `paper/scripts/export_tables.py` yields a byte-identical `paper/tables/*.tex` diff (`git diff --exit-code paper/tables/`).
- [ ] Prepare arXiv submission source bundle (`tar.gz`) and companion Hackers in the Loop / `iammrduncan.com` technical release post.

## Concrete Deliverables & Artifact Paths

- `paper/main.tex` (complete manuscript)
- `paper/references.bib` (verified BibTeX entries)
- `paper/tables/benchmark_comparison.tex` (and per-suite/ablation auto-generated `.tex` tables)
- `paper/figures/*.pdf` (script-generated vector plots, if added)
- Built PDF and clean arXiv source archive (stored in release artifacts; TeX aux files remain gitignored)

## Verification & Exit Gate

- Re-running `paper/scripts/export_tables.py` reproduces every LaTeX table deterministically from committed `results/` JSON files with zero hand-edited numbers.
- PDF builds cleanly with 0 unresolved `??` citations/references.
- Every dataset revision, model revision, hardware spec, driver/CUDA version, and commit SHA referenced in the paper matches `results/manifests/` and `configs/publishing/huggingface.yaml`.

## Risks & Open Questions

- **Local TeX Availability:** Minimal CPU hosts (such as the initial scaffold container) lack `pdflatex`/`xelatex`; compile the final PDF in a containerized TeX Live image (`podman run ... texlive`) or CI workflow during Phase 10.
- **Number Drift Across Revisions:** Always treat `results/*.json` as the single source of truth; if an evaluation is updated, re-run `export_tables.py` and `colonel publish` together so paper tables and HF Model Cards stay 100% synchronized.

## Recommended Interactive Skill(s)

- **`colonel-release-paper`** — Export tables from `results/`, audit `paper/main.tex` claims against artifacts, verify citations, and coordinate paper + HF release consistency.
