---
name: colonel-eval-harness
description: >-
  Runs and audits constant-harness benchmarking and evaluation for Phases 8 and 9
  of The Colonel, comparing pre-training baselines against post-trained checkpoints
  across KernelBench, TritonBench, FlashInfer-Bench (fast_p, correct@k, geomean
  speedup), vLLM/SGLang/llama.cpp serving benchmarks, and LiveCodeBench/EvalPlus
  coding regression gates. Use when configuring configs/eval/suite.yaml, comparing
  benchmark_result JSONs, or running colonel bench and colonel eval.
---

# Colonel Eval Harness

Run rigorous, apples-to-apples pre-training vs post-trained evaluations across Phases 8 (`docs/phases/08-benchmarking.md`) and 9 (`docs/phases/09-evaluation.md`). Enforce constant-harness comparability, verify kernel speedup metrics, and block releases that regress general coding ability.

## When to Use (and When to Hand Off)

- **Use this skill** when designing or auditing `configs/eval/suite.yaml`, validating `results/*.json` against `schemas/benchmark_result.schema.json`, running `colonel bench` (baseline-vs-candidate delta tables) or `colonel eval` (regression gate checks), or analyzing `fast_p`, `correct@k`, geomean speedup, and serving latency/throughput.
- **Hand off instead** when modifying SFT/RLVR training configs or sandbox policies (`colonel-training-ops`), auditing dataset contamination (`colonel-data-curator`), or exporting verified results into LaTeX tables and Hugging Face Model Cards (`colonel-release-paper`).

## Interactive Protocol

Never declare a model "better" from cherry-picked runs, mismatched hardware/drivers, or synthetic example fixtures. Enforce constant-harness parity at every step.

### Step 1 — Inspect Suite Config & Available Result Artifacts
1. Read `configs/eval/suite.yaml`, `docs/phases/08-benchmarking.md`, and `docs/phases/09-evaluation.md`.
2. Inspect tracked artifacts under `results/` (distinguishing clearly between synthetic fixtures in `results/examples/` and real measured runs) and verify baseline tooling works:
   ```bash
   PYTHONPATH=src python3 -m the_colonel bench \
     --baseline results/examples/baseline_sample.json \
     --candidate results/examples/post_trained_sample.json
   PYTHONPATH=src python3 -m the_colonel eval \
     --baseline results/examples/baseline_sample.json \
     --candidate results/examples/post_trained_sample.json
   ```
3. Load [references/metrics-and-baselines.md](./references/metrics-and-baselines.md) whenever interpreting `fast_p`, serving SLO metrics, or regression thresholds.

### Step 2 — Scope the Evaluation Run (Check-In #1)
Ask the user to confirm:
1. **Comparison Pair**: Exact baseline JSON (`stage: baseline`) and candidate JSON (`stage: sft` | `rlvr` | `post_trained`), OR whether we are planning a fresh pre-training baseline capture.
2. **Active Benchmark Tiers**:
   - **Kernel Suites**: KernelBench (Levels 1–4), TritonBench (GitHub + PyTorch-aligned), FlashInfer-Bench (`apply()` in serving), MultiKernelBench.
   - **Inference Serving Suites**: `vllm bench serve`, SGLang `bench_serving`, GuideLLM (SLO-aware TTFT/TPOT/ITL/throughput), and `llama.cpp` / `tensorless` recipes (including DGX Spark / P100 SM60 if in scope).
   - **Regression Guardrails**: LiveCodeBench (temporal cutoff), EvalPlus (`HumanEval+` / `MBPP+`), optional SWE-bench Verified subset.
3. **Target Hardware Signature**: GPU model, SM arch, driver version, CUDA toolkit, and count.

### Step 3 — Audit Constant-Harness Parity (Hard Gate)
Before trusting any metric delta, compare metadata across `baseline` and `candidate` JSONs (`schemas/benchmark_result.schema.json`):
- **Hardware Parity**: Exact match on `hardware.gpu_model`, `sm_arch`, `driver`, `cuda_version`, and `count`.
- **Config & Suite Parity**: Exact match on `suite`, `tasks_evaluated`, and `config_sha256` (from `configs/eval/suite.yaml`).
- **Contamination & Fixture Guard**: Confirm neither file is a synthetic fixture from `results/examples/` when making empirical claims, and verify the evaluated checkpoint's training corpus passed Phase 5 decontamination.
- If ANY parity check fails, **stop and flag the mismatch** to the user — never bury apples-to-oranges comparisons in a table.

### Step 4 — Execute Comparison, Regression Gate & Deep Dive (Check-In #2)
Run both CLI gates on the verified JSON pair:
```bash
PYTHONPATH=src python3 -m the_colonel bench --baseline <baseline.json> --candidate <candidate.json>
PYTHONPATH=src python3 -m the_colonel eval --baseline <baseline.json> --candidate <candidate.json>
```
Present the Markdown comparison table and regression gate verdict, then ask the user to inspect anomalies:
- Did `compile_rate` or `correct_rate` climb while `fast_1` / `fast_1_5` / `fast_2` stalled (indicating safe but unoptimized kernels)?
- Did speedup beat PyTorch Eager (`geomean_speedup_eager`) but lose to `torch.compile` (`geomean_speedup_compile`)?
- Did `LiveCodeBench` or `EvalPlus` (`pass_at_1`) breach the regression guardrail in `configs/eval/suite.yaml`?
- **Offline Failure Analysis (`NVIDIA/AutoFA` Sidecar)**: When raw multi-turn evaluation traces are available, run the external `NVIDIA/AutoFA` sidecar configured under `configs/eval/suite.yaml` (`failure_analysis`) to (a) screen winning & failed rollouts for harness/grader defects and cheat patterns (`autofa preflight`), (b) attribute failures to **Model vs. Harness vs. Grader**, and (c) build/re-run reusable Python failure detectors (`results/autofa_library/`) feeding `results/failure_taxonomy.md` and `src/the_colonel/sandbox/policy.py`. Enforce `ADR-0002` (keep AutoFA external, never in core deps), `ADR-0008` (offline post-hoc only), and `ADR-0006` (never feed closed-agent AutoFA prose into training datasets).
- Ask whether to: (a) record the verdict and promote the checkpoint to Phase 10 (`colonel-release-paper`), (b) tune `configs/eval/suite.yaml` / add missing hardware tiers, or (c) loop back to `colonel-training-ops` to fix reward shaping / SFT mix.

### Step 5 — Validate & Hand Off
Re-run `the_colonel validate` and `bash scripts/check.sh`. When both kernel gains and regression gates pass on real measured JSONs, hand off those exact artifact paths to `colonel-release-paper` for LaTeX table export (`paper/scripts/export_tables.py`) and HF Model Card `model-index` generation.

## Concrete Repo Touchpoints

- **Config & Schema**: `configs/eval/suite.yaml`, `schemas/benchmark_result.schema.json`
- **Core Python Modules**: `src/the_colonel/benchmarks/metrics.py`, `src/the_colonel/benchmarks/compare.py`, `src/the_colonel/eval/gate.py`
- **Results & Synthetic Fixtures**: `results/README.md`, `results/examples/baseline_sample.json`, `results/examples/post_trained_sample.json`
- **Phase Docs**: `docs/phases/08-benchmarking.md`, `docs/phases/09-evaluation.md`
- **CLI Commands**:
  - `PYTHONPATH=src python3 -m the_colonel bench --baseline <baseline.json> --candidate <candidate.json>`
  - `PYTHONPATH=src python3 -m the_colonel eval --baseline <baseline.json> --candidate <candidate.json>`
  - `PYTHONPATH=src python3 -m the_colonel validate`
- **Progressive Disclosure Reference**: [references/metrics-and-baselines.md](./references/metrics-and-baselines.md)

## Verification & Exit Criteria

1. Both baseline and candidate JSON artifacts validate cleanly against `schemas/benchmark_result.schema.json` with matching `suite`, `hardware`, `tasks_evaluated`, and `config_sha256`.
2. `the_colonel bench` produces a clean Markdown delta table and `the_colonel eval` explicitly reports PASS/FAIL on all configured regression guardrails.
3. Synthetic fixtures (`results/examples/*.json`) are never mislabeled as real measured benchmarks.
4. Full test and repo checks pass:
   ```bash
   PYTHONPATH=src python3 -m unittest tests/test_benchmarks_and_paper.py -v
   bash scripts/check.sh
   ```
