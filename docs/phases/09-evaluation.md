---
id: phase-09
number: 9
title: Evaluation, Ablations & Regression Guardrails
slug: evaluation
status: planned
depends_on:
  - phase-08
outputs:
  - results/eval_summary.md
  - results/failure_taxonomy.md
  - docs/phases/09-evaluation.md
---

# Phase 09: Evaluation, Ablations & Regression Guardrails

## Objective

Rigorously analyze all Phase 08 benchmark artifacts—quantifying statistical significance, evaluating `RQ1`–`RQ7` hypotheses, dissecting failure modes, confirming zero general-coding regression via `colonel eval`, and issuing an explicit **Release Go / Iterate Decision** before writing the final paper or publishing weights.

## Scope & Non-Goals

- **In Scope:**
  - Running automated regression gate checks via `PYTHONPATH=src python3 -m the_colonel eval --baseline <base.json> --candidate <post.json>` against thresholds in `configs/eval/suite.yaml`.
  - Computing bootstrap confidence intervals and per-level / per-DSL / per-hardware-tier breakdowns across KernelBench L1–L4, TritonBench, FlashInfer-Bench, serving suites, and Tier 2/3 hardware.
  - Synthesizing ablation findings (`SFT-only` vs `RLVR`, `single-turn` vs `multi-turn`, `8B` vs `flagship`, static-only vs `call-for-data-app` + PR-diff mixtures) directly against falsifiable hypotheses [`H1`–`H7`](../research-directive.md#4-core-research-questions--falsifiable-hypotheses).
  - Building a categorized **Failure Taxonomy** (compile errors, numerical precision bugs, boundary/masking bugs, slower-than-eager regressions, shared-memory/register spills, multi-turn looping) plus qualitative kernel case studies comparing human/compiler baselines against The Colonel's emitted kernels.
- **Non-Goals:**
  - Cherry-picking favorable tasks or re-running evaluations silently until numbers look better.
  - Drafting the full LaTeX manuscript (Phase 10) or uploading final weights (Phase 11).

## Inputs & Dependencies

- [Phase 08: Pre- vs Post-Training Benchmarking](./08-benchmarking.md) (`results/baseline/*.json`, `results/post_trained/*.json`)
- `configs/eval/suite.yaml`, `src/the_colonel/eval/gate.py`
- [`docs/research-directive.md`](../research-directive.md) (`RQ1`–`RQ7` / `H1`–`H7`)

## Detailed Workstreams & Checklist

- [ ] Run `PYTHONPATH=src python3 -m the_colonel eval --baseline <base.json> --candidate <post.json>` across every suite and verify all release gate rules pass (meaningful kernel speedup + LiveCodeBench/EvalPlus drop within `<= 2.0` pts).
- [ ] Compute paired bootstrap confidence intervals and task-level win/tie/loss matrices for Baseline vs SFT vs RLVR across KernelBench L1–L4, TritonBench, and FlashInfer-Bench.
- [ ] Evaluate cross-tier transfer (`RQ6`): compare speedup gains on Tier 1 (H100/B200), Tier 2 (DGX Spark), and Tier 3 (P100 SM60 / `llama.cpp` quantized kernels).
- [ ] Evaluate each hypothesis `H1`–`H7` explicitly as **Supported**, **Partially Supported**, or **Refuted** (recording negative results honestly for Phase 10!).
- [ ] Build `results/failure_taxonomy.md` sampling failed and slow kernels across levels/DSLs and documenting concrete root causes for v2 roadmap improvements.
- [ ] Select 3–5 representative, verified kernel case studies (including PTX/Triton/CUDA diffs and profiler counters) illustrating genuine optimization wins for the paper.
- [ ] Conduct explicit **Go / Iterate Gate Review**: if regression gates fail or gains are statistically indistinguishable from noise, loop back cleanly to Phase 05/07 with targeted fixes rather than shipping a weak checkpoint.

## Concrete Deliverables & Artifact Paths

- `results/eval_summary.md` (gate outcomes, hypothesis verdicts `H1`–`H7`, confidence intervals, ablation synthesis)
- `results/failure_taxonomy.md` (categorized error breakdown + verified case studies)
- Final selected release checkpoint IDs recorded in `results/manifests/`

## Verification & Exit Gate

- `colonel eval` exits `0` (PASS) on every primary benchmark and general coding regression guardrail (`LiveCodeBench`, `EvalPlus`).
- Every hypothesis `H1`–`H7` in [`docs/research-directive.md`](../research-directive.md) has an evidence-backed verdict tied to specific `results/*.json` files.
- Failure taxonomy and negative results are documented transparently with zero omitted benchmark splits.

## Risks & Open Questions

- **Silent General-Capability Regression:** If RLVR improves KernelBench but drops EvalPlus/LiveCodeBench beyond threshold, mitigate via SFT replay tuning, stronger KL penalty, or weight merging (SLERP/linear interpolation between SFT and RLVR checkpoints) and re-run Phase 08 verification.
- **Small Sample Variance:** Low task counts on specialized suites (e.g., KernelBench Level 4 or Tier-3 P100 custom ops) can have wide error bars; always report confidence intervals alongside point estimates.

## Recommended Interactive Skill(s)

- **`colonel-eval-harness`** — Execute `colonel eval` gates, audit confidence intervals and failure taxonomies, and approve checkpoint promotion to Phases 10–11.
