# Interactive Rubber-Ducking Workbook

This workbook holds the **8 open architecture and research decisions** (`D1`–`D8`) that shape The Colonel before heavy scraping and GPU training begin. It is designed to be worked through interactively—one decision at a time—with the **`colonel-rubber-duck`** skill (`.agents/skills/colonel-rubber-duck/SKILL.md`).

### How to Use This Workbook
1. Pick a decision below (`D1` through `D8`) or ask your agent to walk through them sequentially.
2. Answer the Socratic questions, challenge the recommended default, and stress-test assumptions against hardware, budget, and open-science constraints.
3. Once a decision is settled, update its **Status** row below and graduate it into a numbered Architecture Decision Record under [`docs/decisions/`](./decisions/README.md) (`ADR-NNNN-<slug>.md`), then update the corresponding config in `configs/`.

### Decision Status Summary

| ID | Topic | Status | Recommended Default | Target ADR | Config Impact |
| :-: | :--- | :--- | :--- | :--- | :--- |
| **D1** | `call-for-data-app` Contract & HF Namespace | `decided` ([ADR-0003](./decisions/ADR-0003-call-for-data-and-hf-namespace.md)) | `iamMrDuncan` HF namespace + `the-colonel` Collection; versioned JSONL batch export w/ mandatory SPDX | `ADR-0003` | `configs/project.yaml`, `configs/publishing/huggingface.yaml`, `schemas/call_for_data_submission.schema.json` |
| **D2** | Base Model Track & Parameter Sizes | `decided` ([ADR-0004](./decisions/ADR-0004-base-model-track.md)) | `Nemotron-3.5-Bolt-E4B` pilot (+ optional looped-E4B ablation) → `Inkling 2 Mini` (Apache-2.0 looped MoE) flagship | `ADR-0004` | `configs/training/sft_baseline.yaml`, `configs/training/rlvr_grpo.yaml` |
| **D3** | Target Kernel DSLs & GPU Hardware Matrix | `decided` ([ADR-0005](./decisions/ADR-0005-target-dsls-and-hardware-matrix.md)) | No custom DSL; full multi-vendor + legacy GPU + CPU SFT w/ hardware headers + capability-routed live RLVR | `ADR-0005` | `configs/project.yaml`, `configs/eval/suite.yaml` |
| **D4** | Scraping Scope, SPDX Allowlist & Synthetic Budget | `decided` ([ADR-0006](./decisions/ADR-0006-data-sourcing-and-synthetic-policy.md)) | GitHub commit/PR/issue evolution + open-weights teachers + consented community traces; zero closed-API distillation; tiered exec gate | `ADR-0006` | `configs/scraping/sources.yaml`, `configs/data_prep/pipeline.yaml` |
| **D5** | Post-Training Framework & RLVR Algorithm | `decided` ([ADR-0007](./decisions/ADR-0007-post-training-framework-and-rlvr.md)) | Unsloth/TRL SFT (16-bit loop gates) → TRL `AsyncGRPOTrainer` (LoRA r=32 attn, Dr. GRPO/DAPO, 4–6 turns, vLLM + Thermite plugin) | `ADR-0007` | `configs/training/sft_baseline.yaml`, `configs/training/rlvr_grpo.yaml` |
| **D6** | Disaggregated Sandbox & Anti-Reward-Hacking Judge | `decided` ([ADR-0008](./decisions/ADR-0008-execution-sandbox-and-judge.md)) | Thermite v1 RLVR plugin/kit + tiered worker trust (canary + spot-checks) + fast-loop event timing & AST/fuzz untouchable judge | `ADR-0008` | `configs/sandbox/verifier.yaml` |
| **D7** | Benchmark & Regression Evaluation Suite | `decided` ([ADR-0009](./decisions/ADR-0009-benchmark-and-eval-suite.md)) | KernelBench/TritonBench/FlashInfer-Bench + open Colonel Multi-Hardware Holdout Suite; `pass@1` + multi-turn `T=6`; `<=2.0` pp LiveCodeBench/EvalPlus gate | `ADR-0009` | `configs/eval/suite.yaml` |
| **D8** | Technical Paper Format & Release Cadence | `leaning` (deferred → Phase 09/10) | Share public X/Twitter progress updates as we go; defer formal paper venue, release cadence & quant bundle until eval results are in | `ADR-0010` (deferred) | `paper/main.tex`, `configs/publishing/huggingface.yaml` |

---

## D1: `call-for-data-app` Schema Contract & Hugging Face Namespace

**Context:** `the-colonel` is the companion implementation repository to `~/github/call-for-data-app`, which collects community-contributed kernel pairs, optimization diffs, profiler traces, and quantization/serving recipes. Because `call-for-data-app` was outside the initial scaffold sandbox, `schemas/call_for_data_submission.schema.json` is currently a `v0.1-draft`. We also need one canonical Hugging Face namespace for all public datasets and model releases (`iamMrDuncan`, `Hackers-in-the-Loop`, or a dedicated `the-colonel` org).

| Option | Pros | Cons / Tradeoffs |
| :--- | :--- | :--- |
| **A. `iamMrDuncan` personal namespace** | Immediate continuity with existing `tensorless` GGUF repos; zero org setup overhead. | Less community-neutral if external contributors co-author datasets/weights. |
| **B. `Hackers-in-the-Loop` org namespace** | Aligns with Hackers in the Loop mission (`hackersintheloop.org`), multi-maintainer permissions, clean brand for `call-for-data-app` contributors. | Requires org collection setup and syncing cross-links with `iamMrDuncan`. |
| **C. Dedicated `the-colonel` HF org** | Cleanest namespace (`the-colonel/colonel-32b`, `the-colonel/curated-kernels`). | Extra org to administer; fragments lab visibility. |

- **Recommended Default:** Publish under **`Hackers-in-the-Loop`** (or `iamMrDuncan` with a `the-colonel` collection if preferring single-maintainer speed), and adopt a versioned **JSONL batch export** from `call-for-data-app` reconciled directly against `schemas/call_for_data_submission.schema.json`.
- **Socratic Questions:**
  1. Does `call-for-data-app` already persist submissions to Postgres/SQLite/S3/GitHub PRs, and what fields does its contributor license checkbox record today?
  2. Will external contributors submit raw `.cu`/`.py` files, GitHub PR URLs, or full benchmark bundles with hardware specs?
  3. Should datasets and models live under the exact same Hugging Face org, and do we want a public HF Collection linking `call-for-data-app` directly?
- **ADR Graduation:** **Decided** — locked in [`ADR-0003`](./decisions/ADR-0003-call-for-data-and-hf-namespace.md) (`iamMrDuncan` HF namespace + `the-colonel` Collection; versioned JSONL batch export with mandatory SPDX intake attestation, pending field sync against `~/github/call-for-data-app` before Phase 04).

---

## D2: Base Model Track & Parameter Sizes

**Context:** Post-training for GPU kernels requires strong base priors in C++, Python, systems programming, and long-chain reasoning, while remaining strictly **Apache-2.0** for OSAID 1.0 compliance. Kevin-32B demonstrated strong multi-turn RLVR gains starting from `QwQ-32B`, while `Qwen3` (8B/14B/32B) and `Qwen3-Coder` (30B-A3B MoE) offer newer coding/reasoning priors and faster rollout throughput.

| Option | Pros | Cons / Tradeoffs |
| :--- | :--- | :--- |
| **A. Dual-Track: `Qwen3-8B` (pilot) + `Qwen3-32B` (flagship)** | Cheap fast iteration on 8B; strong dense 32B flagship; standard FSDP2/vLLM support; Apache-2.0. | Dense 32B rollout generation in RLVR is slower per token than MoE. |
| **B. Dual-Track: `Qwen3-8B` + `Qwen3-Coder-30B-A3B` (MoE)** | 3B active params gives massive RLVR rollout throughput and fits compact desktop/DGX Spark deployment beautifully. | MoE RL stability (expert routing drift) requires extra tuning in veRL/Megatron. |
| **C. Single-Track: `QwQ-32B` or `Qwen2.5-Coder-32B`** | Directly comparable to published Kevin-32B baselines. | Older base priors; expensive to iterate on bugs in data/reward logic. |

- **Recommended Default:** **Dual-Track (`Qwen3-8B` pilot → `Qwen3-32B` or `Qwen3-Coder-30B-A3B` flagship)**, running a quick Phase 03 baseline benchmark on both 30B-A3B and 32B before committing flagship compute.
- **Socratic Questions:**
  1. Is local deployment on **DGX Spark / single 24GB–48GB GPU** a primary user persona (favoring 8B dense + 30B-A3B MoE), or is maximum KernelBench `fast_2` accuracy on H100/B200 the #1 goal (favoring 32B dense)?
  2. What is our realistic GPU-hour budget for SFT + RLVR across both pilot and flagship runs?
  3. Do we want to release **both** the 8B and 32B/30B-A3B models publicly so community hardware can run at least one tier locally?
- **ADR Graduation:** **Decided** — locked in [`ADR-0004`](./decisions/ADR-0004-base-model-track.md) (`Nemotron-3.5-Bolt-E4B` pilot + optional residual-gated looped-E4B ablation → `Inkling 2 Mini` Apache-2.0 looped-MoE flagship, with mandatory Phase 06 Inkling-2-Mini smoke test).

---

## D3: Target Kernel DSLs & GPU Hardware Matrix

**Context:** Most kernel RL projects target only PyTorch→Triton or PyTorch→CUDA on a single datacenter GPU (H100 or A100). Hackers in the Loop uniquely spans flagship datacenter GPUs (H100/H200/B200), compact desktop clusters (3× DGX Spark), and legacy/budget GPUs (Tesla P100 SM60, `tensorless`/`llama.cpp`). Scope creep across too many DSLs and architectures can dilute training signal unless tiered cleanly.

| Option | Pros | Cons / Tradeoffs |
| :--- | :--- | :--- |
| **A. Tiered Focus (Recommended): Primary CUDA + Triton + CUTLASS; Secondary `llama.cpp`/vLLM/SGLang/ThunderKittens** | Strong core benchmark scores while retaining The Colonel's unique cross-hardware edge (H100/B200 + DGX Spark + P100/consumer). | Requires hardware-conditioned prompts (`sm_arch`, SRAM, tensor cores) and multi-tier verification runners. |
| **B. Datacenter Triton/CUDA Only** | Fastest path to clean KernelBench/TritonBench leaderboard numbers. | Loses differentiation on inference serving (`vLLM`/`SGLang`/`llama.cpp`) and legacy/compact GPUs. |
| **C. Kitchen-Sink (Add ROCm/HIP, Metal, SYCL, WebGPU in v1)** | Maximum portability story. | Fragments data and verification GPUs; delays v1 launch substantially. |

- **Recommended Default:** **Option A (NVIDIA-first v1 across Tier 1 Datacenter, Tier 2 DGX Spark/Desktop, Tier 3 Legacy P100/Consumer)** with CUDA C++/PTX, Triton, and CUTLASS/CuTe as primary training targets, plus `llama.cpp`/vLLM/SGLang/FlashInfer/ThunderKittens optimization recipes. Defer AMD ROCm/HIP and Apple Metal to v2.
- **Socratic Questions:**
  1. Which exact GPUs do we have reliable access to for RLVR rollout verification (cloud H100/H200/L40S vs local DGX Spark/P100)?
  2. Should hardware specs (`sm_arch`, shared memory, bandwidth, warp size, tensor core support) be a **mandatory structured header** in every training prompt?
  3. How much dataset weight should go to `llama.cpp`/quantized inference kernels (e.g., `tensorless`-style custom formats) vs PyTorch/Triton/CUDA training/serving ops?
- **ADR Graduation:** **Decided** — locked in [`ADR-0005`](./decisions/ADR-0005-target-dsls-and-hardware-matrix.md) (No custom DSL; full multi-vendor + legacy GPU + CPU SFT with mandatory structured hardware headers + capability-routed live RLVR on on-hand & community devices).

---

## D4: Scraping Scope, SPDX Allowlist & Synthetic Trace Budget

**Context:** High-quality kernel optimization traces are scarce on the open web; raw scraped repos mostly contain final kernels without the iterative reasoning, compiler errors, or profiler insights that produced them. Meanwhile, license compliance (SPDX allowlist) and benchmark decontamination are non-negotiable.

| Option | Pros | Cons / Tradeoffs |
| :--- | :--- | :--- |
| **A. Curated OSS + Community + Execution-Verified Synthetic Multi-Turn Traces** | Combines real-world production kernels (`FlashAttention`, `FlashInfer`, `CUTLASS`, `vLLM`, `SGLang`, `llama.cpp`, `KernelBook`, `call-for-data-app`) with rejection-sampled debugging/speedup traces. | Requires sandbox GPU compute during Phase 05 to verify synthetic traces. |
| **B. Static Scraped Corpora Only (No Synthetic Traces)** | Zero teacher-model API/inference cost in Phase 05. | Weak multi-turn error-recovery behavior; harder RLVR cold-start. |
| **C. Heavy Synthetic Distillation from Frontier Proprietary Models** | Fast trace generation. | Risk of ToS restrictions conflicting with strict Apache-2.0 / OSAID 1.0 open dataset redistribution! |

- **Recommended Default:** **Option A using open-weights teacher models** (e.g., Qwen3/DeepSeek/QwQ self-hosted or permissive open outputs) paired with real sandbox execution rejection sampling so every synthetic trace can be redistributed openly on Hugging Face with zero proprietary ToS taint.
- **Socratic Questions:**
  1. Are we enforcing a **strict open-weights-only policy** for any synthetic trace generation so no proprietary model ToS can ever challenge OSAID 1.0 compliance?
  2. Are there specific GitHub repositories, PR histories, or `tensorless`/HACK Lab experiments we should prioritize in `configs/scraping/sources.yaml`?
  3. What minimum execution filter should a synthetic SFT trace pass: compiles-only, correct-only, or strictly faster than PyTorch Eager (`speedup >= 1.0`)?
- **ADR Graduation:** **Decided** — locked in [`ADR-0006`](./decisions/ADR-0006-data-sourcing-and-synthetic-policy.md) (GitHub evolution mining + open-weights teacher distillation + consented community agent traces via `call-for-data-app`; zero closed-API distillation or encrypted thinking capture; tiered quality gate with mandatory Thermite execution rejection sampling for synthetic kernels).

---

## D5: Post-Training Framework & RLVR Algorithm

**Context:** SFT cold-start is mature (Axolotl, LLaMA-Factory + Liger-Kernel + sequence packing), whereas multi-turn RLVR with slow external GPU execution feedback (2–20 seconds per candidate kernel) is sensitive to trainer/rollout synchronization, context-length bias, and GPU idle time.

| Option | Pros | Cons / Tradeoffs |
| :--- | :--- | :--- |
| **A. Axolotl / LLaMA-Factory (SFT) + `veRL` (Multi-Turn RLVR with Dr. GRPO / DAPO)** | Battle-tested HybridFlow architecture, vLLM/SGLang rollout engines, FSDP2/Megatron, wide community recipes for code/kernel RL. | Synchronous step barriers can stall if long-tail kernel compilations aren't tightly timed out. |
| **B. Axolotl (SFT) + `Prime-RL` + `verifiers` (Async Multi-Turn RLVR)** | Natively disaggregated async rollout/verifier/trainer loop; avoids GPU bubbles during slow NVCC/Triton compiles; zero-retokenization multi-turn. | Younger ecosystem than veRL; fewer off-the-shelf Megatron MoE recipes. |
| **C. TRL `GRPOTrainer` (Single-Node Prototype) → Migrate to veRL/Prime-RL** | Fastest local smoke test on 1–4 GPUs; simple Python debugging. | Limited multi-node scaling and async multi-turn execution ergonomics. |

- **Recommended Default:** **LLaMA-Factory or Axolotl** for SFT cold-start, **`TRL` only for 1-node smoke tests**, and **`veRL` (or `Prime-RL` if async verifier latency dominates)** running **multi-turn Dr. GRPO / DAPO** (`max_turns: 4–8`, compiler + `ncu`/event timing feedback per turn).
- **Socratic Questions:**
  1. Will our training cluster be single-node (`1×8 H100/H200`) or multi-node (`2–4×8 H100/H200`), and do we prefer FSDP2 simplicity over Megatron-Core?
  2. How many repair/optimization turns per episode (`4`, `6`, or `8`) strike the best balance between discovery and rollout cost?
  3. Should reward shaping heavily weight speedup vs `torch.compile` immediately, or use a curriculum (Phase A: compile + correctness; Phase B: speedup vs Eager & `torch.compile`)?
- **ADR Graduation:** **Decided** — locked in [`ADR-0007`](./decisions/ADR-0007-post-training-framework-and-rlvr.md) (Unsloth/TRL heavy SFT → TRL `AsyncGRPOTrainer` with attention-only LoRA `r=32`, Dr. GRPO/DAPO, 4–6 turns, two-stage reward curriculum, vLLM async rollouts, and dedicated Phase 06 Thermite v1 plugin/kit).

---

## D6: Disaggregated Execution Sandbox & Anti-Reward-Hacking Judge

**Context:** Kernel RL models are notorious reward hackers (cf. Kevin-32B, KernelBench, Dr. Kernel): they try calling `torch.nn.functional` directly, monkey-patching reference implementations, returning precomputed buffers, exploiting asynchronous CUDA streams to return before work finishes, or passing only fixed tensor shapes. Inspired by `Thermite`'s untouchable judge, verification must be physically and logically untouchable.

| Option | Pros | Cons / Tradeoffs |
| :--- | :--- | :--- |
| **A. Dedicated Remote/Local Verifier Pool + Rootless Podman (`--network=none`) + Ephemeral Subprocess** | Zero risk to training GPUs; full OS/filesystem/network isolation; works identically on cloud VMs and local Linux boxes. | Requires lightweight job queue / HTTP worker harness and container image build. |
| **B. Serverless GPU Sandbox (e.g., Modal / RunPod Workers)** | Elastic burst concurrency during large RLVR rollout batches; clean per-task isolation. | External vendor dependency, cold-start latency, variable per-second cost. |
| **C. Same-Node Subprocess Isolation Only** | Simplest setup. | **Rejected for production RLVR:** sticky CUDA errors and OOMs destabilize training nodes. |

- **Recommended Default:** **Option A** (disaggregated verifier GPU pool with rootless Podman `--network=none`, optional burst to Option B), paired with `src/the_colonel/sandbox/policy.py` static AST screening, randomized multi-shape/multi-dtype/multi-seed inputs, L2 cache flush, explicit `torch.cuda.synchronize()`, and `torch.cuda.Event` median timing.
- **Socratic Questions:**
  1. Should we reuse or directly integrate patterns from **`iammrduncan/thermite`** (Landlock + untouchable judge runner) for the verification worker?
  2. Do we need full **`ncu` (Nsight Compute)** hardware counter feedback inside RLVR turns (richer signal, slower runtime) or lightweight CUDA-event timing + occupancy stats during training, reserving `ncu` for Phase 05 synthetic traces and Phase 08 benchmarking?
  3. What exact wall-clock timeout (`30s` compile, `15s` run) and memory limit (`16 GB` host RAM, dedicated GPU slice) match our target workloads?
- **ADR Graduation:** **Decided** — locked in [`ADR-0008`](./decisions/ADR-0008-execution-sandbox-and-judge.md) (Dedicated Phase 06 Thermite v1 RLVR plugin/kit, tiered worker trust with canary calibration & spot-checks, ephemeral isolation, and fast-loop compile/fuzz/timing telemetry with offline deep profiling).

---

## D7: Benchmark & Evaluation Suite

**Context:** To prove The Colonel genuinely improves kernel and inference optimization—without degrading general coding—we must run baseline, SFT, and RLVR checkpoints under a **constant harness** (identical hardware, driver, CUDA version, runtime flags, warmups, and seeds).

| Suite Category | Candidate Benchmarks | Key Metrics |
| :--- | :--- | :--- |
| **Kernel Generation** | **KernelBench** (250 tasks, L1–L4), **TritonBench**, **FlashInfer-Bench**, MultiKernelBench | `compile_rate`, `correct_rate`, `fast_0`, `fast_1`, `fast_1.5`, `fast_2`, `geomean_speedup` vs Eager & `torch.compile` |
| **Inference Serving & Local Engines** | `vllm bench serve`, SGLang `bench_serving`, GuideLLM, `llama.cpp` / `tensorless` bench | `ttft_ms_p50/p99`, `tpot_ms_p50`, `throughput_tok_s`, VRAM footprint |
| **General Coding Regressions** | **LiveCodeBench** (post-cutoff), **EvalPlus** (`HumanEval+`/`MBPP+`) | `pass@1`, max delta $\le -2.0$ pts vs base model |

- **Recommended Default:** Run **KernelBench (L1–L4)** + **TritonBench** + **FlashInfer-Bench** as primary kernel suites, **`vllm bench serve` + `llama.cpp` Tier-2/3 bench** for end-to-end serving, and **LiveCodeBench + EvalPlus** as mandatory release gates via `colonel eval`.
- **Socratic Questions:**
  1. Which single benchmark metric is our headline North Star for the paper abstract (`KernelBench fast_1` on H100, `FlashInfer-Bench` serving speedup, or multi-tier speedup including DGX Spark / P100)?
  2. Should we include a dedicated **HACK Lab / `benchmarks.iammrduncan.com` holdout suite** of real `llama.cpp`/P100/DGX Spark tasks curated from `call-for-data-app` (held out strictly from training)?
  3. How many samples `k` (`pass@1`, `pass@5`, multi-turn `T=1..8`) will we standardize across baseline and post-trained runs?
- **ADR Graduation:** **Decided** — locked in [`ADR-0009`](./decisions/ADR-0009-benchmark-and-eval-suite.md) (Dual-headline public kernel suites + open held-out Colonel Multi-Hardware Suite, single-turn `pass@1` + multi-turn `T=6` + `pass@5` on KernelBench, and `<= 2.0` pp LiveCodeBench/EvalPlus release gate).

---

## D8: Technical Paper Format & Release Cadence

**Context:** Phase 10 and Phase 11 produce both a reproducible technical paper (`paper/main.tex`) and public Hugging Face releases. Deciding the target venue/format and cadence early prevents last-minute rewriting and ensures every experiment logs the exact artifacts needed for tables and plots.

| Option | Pros | Cons / Tradeoffs |
| :--- | :--- | :--- |
| **A. arXiv Technical Report + Companion Technical Blog + Staged HF Drops** | Zero artificial page limits; fast publication as soon as results pass gates; blog reaches practitioners (`iammrduncan.com` / Hackers in the Loop); full artifact reproducibility. | No formal peer-review badge unless later submitted to MLSys/NeurIPS Datasets & Benchmarks. |
| **B. Conference Target (MLSys / NeurIPS D&B / ICML) + arXiv Preprint** | High academic credibility; artifact evaluation badge. | Rigid formatting/page caps and deadline pressure that can rush ablations. |

- **Recommended Default:** **Option A (arXiv technical report + Hackers in the Loop companion write-up)** with staged public releases: (1) Open Datasets release after Phase 05, (2) 8B Pilot Checkpoint + early eval notes after Phase 07/08, (3) Flagship 32B Model + Paper + OSAID 1.0 release in Phases 10–11 (keeping LaTeX clean enough for an optional MLSys / NeurIPS D&B follow-up).
- **Socratic Questions:**
  1. Do we want to release the curated datasets publicly **immediately after Phase 05** (building community momentum around `call-for-data-app`) or hold everything for one coordinated launch?
  2. Who should be listed in paper acknowledgments / community contributor credits for `call-for-data-app` submissions?
  3. Besides BF16 weights on Hugging Face, which quantized formats (GGUF Q4_K_M/Q8_0, FP8, `tensorless`/PN3) are mandatory on launch day?
- **Working Leaning (Deferred to Phase 09/10):** Do not over-commit paper venue, big-bang vs. staged drop cadence, or launch-day quantization matrix during Phase 01. Share open progress updates on **X/Twitter** as milestones land, and revisit `D8` to mint `docs/decisions/ADR-0010-paper-and-release-cadence.md` at the **Phase 09 exit gate** once measured baseline vs. post-trained results are in hand.
