# OSAID 1.0 & Hugging Face Public Release Checklist

Pre-flight audit reference for `colonel-release-paper` (paired with `src/the_colonel/publishing/osaid.py`, `cards.py`, and `configs/publishing/huggingface.yaml`).

---

## 1. Open Source AI Definition (OSAID 1.0) — Four Mandatory Pillars

An AI release is OSAID 1.0 compliant only when a third party receives the **"preferred form to make modifications"** across all four pillars:

### Pillar A — Open Code (Apache-2.0)
- [ ] Root `LICENSE` is unmodified Apache License 2.0.
- [ ] All scraping, `call-for-data-app` ingestion, decontamination, sandbox verifier, SFT/RLVR training, benchmarking, and paper table-export scripts are committed and tagged at a release git SHA.
- [ ] `bash scripts/check.sh` passes cleanly at the exact release commit.

### Pillar B — Open Model Weights (Apache-2.0)
- [ ] Base model license is verified Apache-2.0 (or compatible permissive license documented in `NOTICE`).
- [ ] Released weights (`safetensors` + tokenizer + chat template + quantized GGUF variants if shipped) carry `license: apache-2.0` with no extra use-restriction riders.
- [ ] SHA-256 checksums / HF commit revisions are recorded in `schemas/experiment_manifest.schema.json`.

### Pillar C — Open Data Information & Public Datasets
- [ ] Every dataset tier in `configs/publishing/huggingface.yaml` is publicly accessible on Hugging Face (`raw-manifests`, `community-call-for-data`, `curated-kernels`, `sft-traces`, `rlvr-trajectories`) with pinned revisions.
- [ ] Every row carries verified SPDX metadata (`Apache-2.0`, `MIT`, `BSD-2-Clause`, `BSD-3-Clause`, `CC-BY-4.0`, `NCSA`) and provenance conforming to `schemas/provenance_record.schema.json`.
- [ ] Exact decontamination script, benchmark exclusion list, and dropped-row statistics are published openly.
- [ ] `call-for-data-app` community contributors receive clear attribution per submission provenance.

### Pillar D — Reproducible Recipes, Hyperparameters & Eval Artifacts
- [ ] Full `configs/training/*.yaml`, `configs/sandbox/verifier.yaml`, `configs/eval/suite.yaml`, random seeds, GPU topology, and `schemas/experiment_manifest.schema.json` logs are published.
- [ ] Raw `results/*.json` files for both pre-training baselines and post-trained checkpoints are published so anyone can re-run `colonel bench`, `colonel eval`, and `paper/scripts/export_tables.py`.

---

## 2. Hugging Face Model Card (`README.md`) Verification

Confirm generated Model Cards (`src/the_colonel/publishing/cards.py`) contain valid YAML frontmatter:

- [ ] `license: apache-2.0`
- [ ] `base_model:` — Exact Hugging Face ID + revision of the base checkpoint
- [ ] `datasets:` — Exact list of all public Colonel HF dataset repos used in SFT & RLVR
- [ ] `language: [en]` and domain tags (`cuda`, `triton`, `gpu-kernels`, `inference-optimization`, `rlvr`, `the-colonel`)
- [ ] `model-index:` — Structured `eval_results` entries matching `results/*.json` (KernelBench `fast_1`/`fast_1_5`/`fast_2`, TritonBench, FlashInfer-Bench, LiveCodeBench, EvalPlus) with hardware metadata noted
- [ ] Explicit **Limitations & Safety** section (sandbox requirement: never execute model-generated CUDA/Triton kernels directly on untrusted production/training hosts; numerical tolerance caveats; target SM architecture notes).

---

## 3. Hugging Face Dataset Card & Croissant Verification

- [ ] All five dataset repos in `configs/publishing/huggingface.yaml` have complete Dataset Cards (see `.agents/skills/colonel-data-curator/references/dataset-card-checklist.md`).
- [ ] Resolved Hugging Face namespace (no `TBD` placeholder in `configs/publishing/huggingface.yaml`).
- [ ] After upload, validate Hugging Face's auto-generated **MLCommons Croissant (`JSON-LD`)** endpoint for every dataset repo.

---

## 4. Paper (`paper/`) Reproducibility Gate

- [ ] `paper/scripts/export_tables.py` regenerates `paper/tables/benchmark_comparison.tex` cleanly from real measured `results/*.json` artifacts (zero hand-edited metrics).
- [ ] Every benchmark number in `paper/main.tex` matches the corresponding HF Model Card `model-index` entry and `results/*.json` file.
- [ ] `paper/references.bib` includes complete, accurate citations for all base models, datasets, frameworks, and benchmarks (KernelBench, Triton, FlashAttention, FlashInfer, vLLM, SGLang, CUTLASS, GRPO/Dr. GRPO/DAPO, OSAID 1.0).
- [ ] `paper/main.tex` compiles cleanly on a TeX-equipped build host (`pdflatex` / `latexmk`) and PDF artifact links match the tagged GitHub release + HF repos.
