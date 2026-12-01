# Kernel, Serving & Regression Metrics Reference

Canonical metric definitions and constant-harness rules for `colonel-eval-harness` (implemented in `src/the_colonel/benchmarks/metrics.py`, `compare.py`, and `src/the_colonel/eval/gate.py`).

---

## 1. Kernel Benchmark Metrics (`KernelBench`, `TritonBench`, `FlashInfer-Bench`, `MultiKernelBench`)

| Metric | Definition | Interpretation & Pitfall Watch |
| :--- | :--- | :--- |
| `compile_rate` | Fraction of tasks whose generated kernel compiles cleanly (`nvcc`/Triton/CUTLASS). | High compile rate with low `correct_rate` signals logic/indexing bugs or numerical drift. |
| `correct_rate` (`correct@k`) | Fraction of tasks passing randomized multi-shape/dtype/seed `atol`/`rtol` + finite checks within `k` samples/turns. | Always report `k` and number of repair turns explicitly. |
| `fast_p` (`fast_0`, `fast_1`, `fast_1_5`, `fast_2`) | Fraction of tasks that are **both functionally correct AND faster than baseline by strictly `> p×`** (KernelBench definition). | `fast_0` == `correct_rate`. `fast_1` beats baseline; `fast_1_5` and `fast_2` prove genuine optimization rather than noise. |
| `geomean_speedup_eager` | Geometric mean of `(eager_ms / candidate_ms)` over verified correct tasks. | Use **geometric mean** (never arithmetic mean, which is dominated by single small-op outliers). |
| `geomean_speedup_compile` | Geometric mean of `(torch_compile_ms / candidate_ms)` over verified correct tasks. | Essential honesty check: beating PyTorch Eager alone is far easier than beating Inductor (`torch.compile`). |

### Mandatory Reporting Hygiene
- Always pair `geomean_speedup_*` with `correct_rate` (speedup computed on only 5% of easy tasks is misleading).
- Pin and report exact `(gpu_model, sm_arch, driver, cuda_version, count)` in `schemas/benchmark_result.schema.json`.
- Separate datacenter GPUs (`H100 SM90a`, `H200`, `B200 SM100`), compact clusters (`DGX Spark`), and legacy/budget GPUs (`P100 SM60`, consumer cards) — never average speedups across distinct SM architectures.

---

## 2. Inference Serving Metrics (`vLLM`, `SGLang`, `GuideLLM`, `llama.cpp`)

| Metric | Definition | Target Direction |
| :--- | :--- | :--- |
| `ttft_ms_p50` (and `p95`/`p99`) | Time To First Token (ms) under constant Poisson / concurrency sweep. | Lower is better. |
| `tpot_ms_p50` (and `ITL`) | Time Per Output Token / Inter-Token Latency (ms). | Lower is better. |
| `throughput_tok_s` | Sustained decode/total tokens per second under matched SLO & KV-cache budget. | Higher is better. |

### Constant-Harness Serving Rules (Bench / Small Model Arena Pattern)
Fix and record every tuple dimension before comparing engines or optimized kernels:
`(model_family_size, checkpoint_or_quant, runtime_commit, hardware_and_driver, launch_flags, prompt_output_distribution, concurrency_rate)`.

---

## 3. General Coding Regression Guardrails

Post-training on GPU kernels must not catastrophically degrade general software engineering or reasoning:

| Benchmark | Metric | Purpose |
| :--- | :--- | :--- |
| **LiveCodeBench** | `pass_at_1` (post-cutoff split) | Contamination-resistant algorithmic & general coding guardrail. |
| **EvalPlus** (`HumanEval+` / `MBPP+`) | `pass_at_1` | Strict edge-case Python synthesis sanity check. |
| **SWE-bench Verified** (optional subset) | Resolved % | Multi-file repo engineering regression check (optional for 32B flagship). |

### Gate Verdict Logic (`src/the_colonel/eval/gate.py`)
A candidate checkpoint passes `colonel eval` only when:
1. All required constant-harness fields (`suite`, `hardware`, `tasks_evaluated`, `config_sha256`) match the baseline.
2. Primary kernel metrics show non-trivial lift (`fast_1` / `geomean_speedup_*` >= configured minimum gain in `configs/eval/suite.yaml`).
3. General coding metrics (`LiveCodeBench`, `EvalPlus`) remain within the maximum permitted regression delta in `configs/eval/suite.yaml`.
