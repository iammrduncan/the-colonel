# Decision Domains & Socratic Stress-Test Probes

Use these domain-specific adversarial questions selectively during Step 3 of `colonel-rubber-duck`. Pick only the 1–2 sharpest probes for the decision at hand — never fire the entire list at once.

---

## D1 — `call-for-data-app` Contract & Hugging Face Namespace

- **Key Tension**: Shipping a usable ingestion pipeline today (`schemas/call_for_data_submission.schema.json` v0.1-draft) vs drifting from `~/github/call-for-data-app` wire exports, plus picking a permanent HF org/namespace (`iamMrDuncan` vs `Hackers-in-the-Loop` vs dedicated org).
- **Probes**:
  1. If `call-for-data-app` ships a different field layout next week, is our schema strictly additive/versioned (`schema_version`) or will early community drops break ingestion?
  2. Does the contributor intake flow capture an explicit SPDX identifier and attribution consent at submission time, or would we have to reject anonymous submissions later?
  3. Once datasets and model cards are cited in the paper and Croissant metadata, moving HF namespaces breaks links — which namespace should own long-term citations?

## D2 — Base Model Track & Parameter Sizes

- **Key Tension**: Fast iteration (7B–8B dense) vs frontier kernel reasoning capability (32B dense or 30B-A3B MoE), constrained by Apache-2.0 licensing and GPU hours.
- **Probes**:
  1. Can our SFT + RLVR harness prove measurable `fast_1` lift on an 8B track first before burning 10× compute on 32B?
  2. Are all candidate base models strictly Apache-2.0 (e.g., Qwen3 / Qwen3-Coder / QwQ-32B) with clean tokenizer behavior for CUDA C++, PTX, and Triton syntax?
  3. Does a MoE base (e.g., Qwen3-Coder-30B-A3B) complicate FSDP2/veRL rollout synchronization more than a dense 8B/32B model?

## D3 — Target Kernel DSLs & GPU Hardware Matrix

- **Key Tension**: Broad appeal across modern datacenter GPUs (H100 SM90a / H200 / B200 SM100), compact clusters (DGX Spark), and legacy/budget hardware (Tesla P100 SM60, consumer GPUs) vs diluting RLVR signal across incompatible architectures.
- **Probes**:
  1. SM60 (P100, no Tensor Cores, Pascal) and SM90a/SM100 (H100/B200, TMA/WGMMA/FP8) require completely different optimization idioms — do we condition prompts on explicit `(target_gpu, sm_arch, dsl)` metadata or separate training tracks?
  2. Which hardware pools do we actually control for **verifiable execution** during RLVR? Never train RLVR on a target architecture you cannot benchmark live in the verifier!
  3. Should v1 prioritize Triton + CUDA C++ first and treat CUTLASS/ThunderKittens/`llama.cpp` as Phase 2 tracks, or bundle them from day one?

## D4 — Scraping Scope, SPDX Allowlist & Synthetic Trace Budget

- **Key Tension**: High volume from GitHub repos and optimization PRs vs high precision (compiling, benchmark-verified, non-contaminated pairs with clean SPDX headers).
- **Probes**:
  1. GitHub repo-level licenses frequently hide vendored GPL or proprietary subdirectories — how strict is our file-header audit (`configs/scraping/sources.yaml`)?
  2. For synthetic multi-turn reasoning traces, are we enforcing **execution-based rejection sampling** (only keeping traces whose final kernel compiles, passes correctness, and improves latency), or risking distilling hallucinated CUDA?
  3. What is our hard dollar cap on teacher-model synthesis vs investing that budget into real RLVR rollouts?

## D5 — Post-Training Framework & RLVR Algorithm

- **Key Tension**: SFT cold-start (`Axolotl` / `LLaMA-Factory`) + multi-turn RLVR (`veRL` vs `Prime-RL` vs `TRL`) using GRPO / Dr. GRPO / DAPO.
- **Probes**:
  1. Does the chosen RLVR stack natively support **asynchronous multi-turn tool/compiler feedback** without retokenization drift across turns?
  2. Long chain-of-thought kernel debugging easily hits length bias under vanilla GRPO — are we adopting Dr. GRPO constant-length normalization and/or DAPO dynamic sampling (`configs/training/rlvr_grpo.yaml`)?
  3. How fast can we run a 100-step end-to-end smoke test on real hardware before committing to a multi-day run?

## D6 — Disaggregated Execution Sandbox & Anti-Reward-Hacking Judge

- **Key Tension**: Verifier throughput (hundreds of candidate kernels per RLVR step) vs airtight isolation and zero exploitable reward loopholes.
- **Probes**:
  1. What happens when a generated CUDA kernel triggers an illegal memory access or sticky CUDA context error — does the worker recycle an ephemeral subprocess/container automatically without poisoning subsequent reward scores?
  2. Could a policy cheat timing by launching async work without `torch.cuda.synchronize()`, caching outputs across calls, mutating input tensors, monkey-patching `torch`, or reading reference implementations from disk?
  3. Is the judge completely untouchable by the candidate process (Thermite pattern: separate process/namespace, read-only code mount, `--network=none`, hidden randomized test shapes/seeds)?

## D7 — Benchmark & Evaluation Suite

- **Key Tension**: Kernel-level microbenchmarks (KernelBench, TritonBench, FlashInfer-Bench) vs end-to-end serving metrics (vLLM, SGLang, `llama.cpp` TTFT/TPOT/throughput) vs general coding regression guardrails (LiveCodeBench, EvalPlus).
- **Probes**:
  1. Are baseline and post-trained checkpoints pinned to the exact same GPU model, driver, CUDA toolkit, runtime commit, and `configs/eval/suite.yaml` hash?
  2. What exact coding regression threshold (e.g., max `-2.0` pp on LiveCodeBench or EvalPlus) blocks a release even if `fast_1` jumps?
  3. How do we prevent benchmark leakage when scraping repos like FlashInfer, Triton, or vLLM that overlap with evaluation tasks?

## D8 — Paper Format, Artifact Reproducibility & Release Cadence

- **Key Tension**: Shipping early open checkpoints/datasets for community momentum vs waiting for full arXiv-grade ablations and multi-GPU tables.
- **Probes**:
  1. Are we releasing an iterative series (`v0.1` 8B preview -> `v1.0` 32B + paper) or a single coordinated drop?
  2. Can every number in `paper/main.tex` be regenerated deterministically from `results/*.json` via `paper/scripts/export_tables.py` with zero manual copy-paste?
  3. Does our release satisfy all four OSAID 1.0 pillars (code, weights, training/prep data & provenance scripts, full configs/seeds)?
