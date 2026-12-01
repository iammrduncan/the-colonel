# ADR-0009: Dual-Headline Constant-Harness Benchmarks, Multi-Hardware Holdout Suite & Coding Regression Gate

- **Status**: `accepted`
- **Date**: `2026-12-01`
- **Decision ID**: `D7`
- **Affected Phases**: `phase-01`, `phase-05`, `phase-08`, `phase-09`, `phase-10`, `phase-11`
- **Affected Files**: `configs/eval/suite.yaml`, `configs/data_prep/pipeline.yaml`, `schemas/benchmark_result.schema.json`, `src/the_colonel/eval/gate.py`, `paper/scripts/export_tables.py`

## Context

To substantiate that The Colonel genuinely improves GPU/CPU kernel engineering and LLM inference optimization without degrading general coding capability, every checkpoint (unmodified base, SFT, and RLVR) must be evaluated under a **constant harness** (identical hardware model, architecture, driver, toolkit/CUDA version, device count, runtime flags, warmups, seeds, and `tasks_evaluated`). Existing public kernel suites (**KernelBench**, **TritonBench**, **FlashInfer-Bench**) provide indispensable external comparability against published baselines, but they overwhelmingly cover modern NVIDIA CUDA/Triton and do not measure The Colonel's broader multi-vendor, legacy GPU, CPU SIMD, and local serving mission (`ADR-0005`).

## Options Considered

| Option | Summary | Pros | Cons / Failure Modes |
| :--- | :--- | :--- | :--- |
| **Option A (Chosen)** | **Dual-Headline Constant-Harness Suite**: Public KernelBench (L1–L4) + TritonBench + FlashInfer-Bench **AND** an open, strictly held-out **Colonel Multi-Hardware Suite** (`llama.cpp`, vLLM/SGLang, AMD ROCm/HIP, Apple Metal/MLX, P100 SM60, DGX Spark, CPU SIMD), reporting single-turn `pass@1` + multi-turn `T=6` (+ `pass@5` on KernelBench), gated by `<= 2.0` pp LiveCodeBench/EvalPlus drop | Apples-to-apples leaderboard comparability *plus* genuine proof across multi-vendor/legacy/CPU/serving workloads; open holdout suite published on HF becomes a standalone community asset; prevents silent general-coding regressions. | Requires authoring, verifying, and strictly decontaminating the Colonel Multi-Hardware Holdout Suite before Phase 05 data prep closes. |
| **Option B** | Standard public suites only (KernelBench + TritonBench + FlashInfer-Bench + `vllm`/`llama.cpp` serving) | Faster setup; no custom suite curation. | Fails to measure AMD ROCm/HIP, Apple Metal/MLX, P100 SM60, or CPU SIMD optimization gains. |
| **Option C** | Relaxed coding regression guardrail (`<= 5.0` pp drop) or single-turn only | Lower eval compute; more room for aggressive specialization. | Misses multi-turn iterative debugging gains and risks shipping a model that regresses badly on general software engineering tasks. |

## Decision

1. **Dual-Headline Constant-Harness Benchmark Matrix**:
   - **External Comparability Suites**: **KernelBench (L1–L4)**, **TritonBench**, and **FlashInfer-Bench**, tracking `compile_rate`, `correct_rate`, `fast_0`, `fast_1`, `fast_1.5`, `fast_2`, and `geomean_speedup` against both PyTorch Eager and `torch.compile`.
   - **Colonel Multi-Hardware Holdout Suite** (published openly under `iamMrDuncan` on Hugging Face and added to the mandatory Phase 05 decontamination index): real-world kernel and end-to-end serving tasks covering **`llama.cpp`/GGML**, **`vLLM`/`SGLang`**, **AMD ROCm/HIP**, **Apple Metal/MLX**, **legacy NVIDIA P100 SM60**, **DGX Spark**, and **CPU SIMD** (`AVX2`/`AVX-512`/`NEON`), tracking `ttft_ms_p50/p99`, `tpot_ms_p50`, `throughput_tok_s`, and kernel speedup.
2. **Sampling & Multi-Turn Evaluation Protocol**:
   - Evaluate and report both **single-turn `pass@1`** (zero-feedback generation) and **multi-turn `T=6`** (matching the `ADR-0007` RLVR optimization horizon with real compiler/timing feedback), plus **`pass@5`** on KernelBench for direct literature comparison.
   - Enforce strict constant-harness parity via `colonel eval` (`src/the_colonel/eval/gate.py`), verifying all 5 hardware fields (`gpu_model`, `sm_arch`, `driver`, `cuda_version`, `count`) and identical `tasks_evaluated` across baseline and candidate JSON artifacts.
3. **Release-Blocking General Coding Regression Guardrail**:
   - Evaluate every candidate release on **LiveCodeBench** (post-cutoff) and **EvalPlus** (`HumanEval+`/`MBPP+`). Any checkpoint dropping **`> 2.0` percentage points** below its unmodified base model (`thinkingmachines/Inkling-2-Mini` or `nvidia/NVIDIA-Nemotron-3.5-Bolt-E4B-BF16`) fails the release gate.

## Consequences & Tradeoffs

- **Positive**: Gives both the academic systems community and real-world local/multi-vendor hardware practitioners rigorous, reproducible before-vs-after evidence—and turns our multi-hardware holdout suite into a reusable open benchmark on Hugging Face.
- **Negative / Accepted Cost**: Adds holdout-suite design and strict decontamination discipline in Phases 04–05, and requires consistent multi-turn `T=6` evaluation compute across base, SFT, and RLVR checkpoints in Phases 08–09.
- **Follow-Up Work**:
  - [ ] Add `colonel_multi_hw_bench` to `configs/eval/suite.yaml`, `configs/data_prep/pipeline.yaml` (`decontamination.benchmarks`), and `configs/publishing/huggingface.yaml`.
  - [ ] Confirm multi-turn `T=6` and `pass@5` metadata fields in `schemas/benchmark_result.schema.json`.
  - [ ] Curate and freeze `v1.0` of the Colonel Multi-Hardware Holdout Suite before Phase 05 decontamination runs.

## Revisit Trigger

Reopen this ADR if (a) contamination leakage is detected between scraped repos and the Colonel Multi-Hardware Holdout Suite (requiring immediate version rotation), or (b) `pass@5` evaluation on KernelBench L4 exceeds available verifier compute budget.
