---
id: phase-11
number: 11
title: Hugging Face Publishing & OSAID 1.0 Release
slug: huggingface-publish
status: planned
depends_on:
  - phase-05
  - phase-09
  - phase-10
outputs:
  - configs/publishing/huggingface.yaml
  - docs/phases/11-huggingface-publish.md
---

# Phase 11: Hugging Face Publishing & OSAID 1.0 Release

## Objective

Complete the **OSAID 1.0 compliance audit** and publish all open-source artifacts—datasets, BF16 safetensors, quantized local/legacy checkpoints (FP8/GGUF/`tensorless`-compatible), Model Cards with `model-index`, Dataset Cards with Croissant JSON-LD, and arXiv paper links—publicly on Hugging Face and GitHub Releases.

## Scope & Non-Goals

- **In Scope:**
  - Running `PYTHONPATH=src python3 -m the_colonel publish --audit` (`src/the_colonel/publishing/osaid.py`) to verify every OSAID 1.0 pillar: Apache-2.0 code, Apache-2.0 weights, public training/provenance datasets, reproducible configs/manifests, and decontamination reports.
  - Generating complete Hugging Face Model Cards (`src/the_colonel/publishing/cards.py`) with YAML frontmatter (`license: apache-2.0`, `base_model`, `datasets`, `tags`, and `model-index` / `eval_results` synced directly from `results/` JSONs).
  - Publishing and verifying all 5 public dataset repos (`raw-manifests`, `community-call-for-data`, `curated-kernels`, `sft-traces`, `rlvr-trajectories`) and final model repos (8B pilot + flagship 32B/30B-A3B BF16 + GGUF/FP8 quantized exports) configured in `configs/publishing/huggingface.yaml`.
  - Creating a unified Hugging Face Collection linking every dataset, checkpoint, `call-for-data-app`, and the arXiv paper, plus tagging a signed GitHub Release (`v1.0.0`).
- **Non-Goals:**
  - Releasing checkpoints without synchronized `results/` benchmarks, `model-index` entries, or complete dataset provenance.
  - Pushing unverified or license-tainted weights under Apache-2.0.

## Inputs & Dependencies

- [Phase 05: Data Prep, Synthetic Traces & HF Datasets](./05-data-prep.md) (curated & trace Parquet datasets)
- [Phase 09: Evaluation, Ablations & Regression Guardrails](./09-evaluation.md) (approved release checkpoints & passing `colonel eval` gates)
- [Phase 10: Technical Paper Write-Up & Artifact Export](./10-paper-writeup.md) (arXiv ID / preprint link & finalized tables)
- `configs/publishing/huggingface.yaml`, `src/the_colonel/publishing/{cards.py,osaid.py}`, `HF_TOKEN`

## Detailed Workstreams & Checklist

- [ ] Run `PYTHONPATH=src python3 -m the_colonel publish --audit` and resolve every remaining warning across code license, weight license, dataset provenance, decontamination report, and reproducibility configs.
- [ ] Generate final HF Model Cards via `src/the_colonel/publishing/cards.py` with verified `base_model`, `datasets`, hardware usage notes (H100/B200, DGX Spark, P100/`llama.cpp`), and `model-index` metrics matching `results/` and `paper/tables/`.
- [ ] Upload and pin final dataset revisions for `<org>/the-colonel-rlvr-trajectories` (alongside Phase 04–05 datasets) and confirm MLCommons Croissant JSON-LD loads cleanly on the HF Hub API for every dataset repo.
- [ ] Export and verify model weights: BF16 `safetensors`, FP8 datacenter serving weights, and quantized GGUF builds (`Q4_K_M`, `Q8_0`, plus optional `tensorless`/P100-friendly builds) with SHA-256 checksum manifests.
- [ ] Push model repos to Hugging Face under the locked namespace (`ADR-0003`), run fresh clean-machine smoke downloads (`vLLM` / `SGLang` / `llama.cpp` inference + `datasets.load_dataset`), and verify tokenizer/chat-template parity.
- [ ] Publish the unified Hugging Face Collection, link the arXiv paper ID across all Model/Dataset Cards and `README.md`, and cut GitHub Release `v1.0.0` referencing pinned HF commit SHAs.
- [ ] Publish community acknowledgment & launch announcement connecting back to `call-for-data-app` to seed v2 community submissions.

## Concrete Deliverables & Artifact Paths

- Updated `configs/publishing/huggingface.yaml` with live HF repo IDs and pinned revision SHAs
- Generated Model Card (`README.md`) and Dataset Card artifacts matching `results/` JSONs
- OSAID 1.0 pre-flight & final audit report (`colonel publish --audit`)
- Public Hugging Face Collection containing all 5 dataset repos + 8B & flagship model repos + GGUF/FP8 quant repos
- Tagged GitHub Release (`v1.0.0`) with reproducible artifact manifest

## Verification & Exit Gate

- `PYTHONPATH=src python3 -m the_colonel publish --audit` exits `0` with 100% OSAID 1.0 readiness checks passing.
- Fresh download smoke tests pass from public Hugging Face URLs without authentication (`huggingface_hub`, `datasets.load_dataset`, and inference load in `vLLM` and `llama.cpp`).
- Every metric reported in HF `model-index` matches `results/post_trained/*.json` and `paper/tables/benchmark_comparison.tex` to full reported precision.
- All 5 dataset repos expose valid YAML Dataset Cards and passing Croissant JSON-LD metadata on the Hub.

## Risks & Open Questions

- **Tokenizer / Chat Template Drift:** Exporting merged LoRA or FSDP2 checkpoints can silently drop special tokens or multi-turn tool/reasoning chat templates; verify exact token IDs and prompt formatting on a clean download before announcing release.
- **Quantization Degradation on Kernels:** Aggressive 4-bit quantization can harm syntax precision on subtle CUDA/PTX indices; run a quick KernelBench sanity check on released GGUF/FP8 quantizations and publish honest quant delta numbers in the Model Card.

## Recommended Interactive Skill(s)

- **`colonel-release-paper`** — Run OSAID 1.0 audits, generate and verify HF Model/Dataset Cards (`model-index` + Croissant), and coordinate the final public release checklist.
- **`colonel-phase-planner`** — Mark `phase-11` `completed` and archive the v1.0 release cycle.
