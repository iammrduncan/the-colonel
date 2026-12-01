# ADR-0008: Disaggregated Thermite v1 RLVR Plugin, Tiered Worker Trust & Fast-Loop Untouchable Judge

- **Status**: `accepted`
- **Date**: `2026-12-01`
- **Decision ID**: `D6`
- **Affected Phases**: `phase-01`, `phase-05`, `phase-06`, `phase-07`, `phase-08`, `phase-09`
- **Affected Files**: `configs/sandbox/verifier.yaml`, `src/the_colonel/sandbox/policy.py`, `src/the_colonel/sandbox/reward.py`, `docs/architecture.md`, `docs/phases/06-post-training-pipeline.md`

## Context

Untrusted LLM-generated GPU/CPU kernels routinely trigger illegal memory accesses, sticky CUDA/HIP context faults, OOMs, and infinite loops—making co-located verification on training GPUs unacceptable. Furthermore, kernel RL policies aggressively exploit timing and correctness loopholes (async stream evasion, reference monkey-patching, output caching, fixed-shape memorization). Because `ADR-0005` targets multi-vendor + legacy GPU + CPU hardware across on-hand and community machines and `ADR-0007` adopts `TRL AsyncGRPOTrainer` (OpenEnv-compatible async reward execution), **Thermite v1**'s existing remote worker/judge execution model is uniquely positioned as the execution backbone—provided we build an explicit Thermite RLVR plugin/kit and enforce strict trust boundaries against noisy or compromised community workers.

## Options Considered

| Option | Summary | Pros | Cons / Failure Modes |
| :--- | :--- | :--- | :--- |
| **Option A (Chosen)** | **Thermite v1 RLVR plugin + kernel-verification kit** with **tiered worker trust** (trusted lab/cloud workers for primary live RLVR; community workers gated by canary calibration + clamped rewards + redundant spot-checks) and **fast-loop telemetry** (compile + fuzz + event timing; deep profilers offline) | Air-gapped from training GPUs; spans NVIDIA, AMD, Apple Silicon, legacy GPUs, and CPUs natively; protects GRPO gradients from throttled/malicious community nodes; fast 1–15s turn loops. | Requires explicit Phase 06 engineering to build the Thermite v1 OpenEnv/TRL plugin and cross-vendor kernel kit; defers live `ncu`/`rocprof` roofline feedback inside RLVR turns. |
| **Option B** | Trusted lab/cloud workers only; ban community workers from RLVR entirely | Simplest trust boundary. | Leaves community-contributed heterogeneous hardware (legacy GPUs, AMD, Apple Silicon, CPUs) unused for RLVR expansion. |
| **Option C** | Open federated community RLVR with 2-of-3 consensus + live `ncu`/`rocprof` every turn | Maximum decentralization and per-turn profiler richness. | 3× verification compute overhead + 5–30× profiler latency stalls async RLVR and requires privileged host counters inside containers. |

## Decision

1. **Disaggregated Execution via Dedicated Thermite v1 Plugin/Kit**: Never execute untrusted model-generated kernels on training GPUs. Build a first-class **Thermite v1 RLVR plugin (OpenEnv/TRL adapter) + cross-vendor kernel-verification kit** in Phase 06 routing verification tasks by hardware capability tag (`nvidia-*`, `amd-*`, `apple-metal`, `cpu-*`).
2. **Ephemeral Isolation & Untouchable Judge**:
   - Execute every candidate kernel in an ephemeral isolated worker boundary (rootless Podman `--network=none` / Linux Landlock / macOS sandbox-exec, host RAM & device memory caps, hard `30s` compile and `15s` run timeouts, automatic subprocess/context recycling on sticky CUDA/HIP errors).
   - Run pre-execution static AST anti-cheat screening (`src/the_colonel/sandbox/policy.py`), hidden randomized multi-shape / multi-dtype / multi-seed correctness tests with NaN/Inf and output-aliasing checks, L2 cache flush, explicit device synchronization, and synchronized median event timing.
   - Any detected cheat or policy violation immediately emits `hack_penalty (-1.0)` and aborts execution.
3. **Tiered Worker Trust Boundary**:
   - **Tier 1 (Trusted Lab & Cloud Thermite Workers)**: Directly drive live RLVR rewards.
   - **Tier 2 (Community-Contributed Thermite Workers)**: Start in Phase 05 synthetic trace rejection-sampling and Phase 08 cross-hardware benchmarking; when promoted to live RLVR, enforce **per-batch canary baseline calibration** (rejecting thermally throttled or drifted nodes), **clamped speedup reward ceilings**, and **redundant spot-checks** against trusted nodes.
4. **Fast-Loop RLVR Telemetry vs. Offline Deep Profiling**:
   - Inside live RLVR multi-turn rollouts, return **compiler/linker diagnostics, numerical mismatch summaries, and synchronized median event timings** (low overhead, uniform across NVIDIA/AMD/Apple/CPU).
   - Reserve heavy hardware counters (**`ncu`**, **`rocprof`**, **`perf`**, **Metal GPU counters**) for **Phase 05 synthetic trace curation** and **Phase 08 deep benchmarking**.

## Consequences & Tradeoffs

- **Positive**: Reuses Shannon Duncan's Thermite v1 untouchable-judge architecture while staying realistic about plugin work, protecting GRPO gradients from community hardware noise, and preserving fast multi-turn RLVR throughput.
- **Negative / Accepted Cost**: Requires building and hardening the Thermite v1 plugin, canary calibration kernel suite, and vendor-specific timing harnesses (CUDA Event / HIP Event / Metal GPU timestamps / CPU `perf_counter`) in Phase 06.
- **Follow-Up Work**:
  - [ ] Add `thermite_plugin`, `worker_trust_tiers`, `canary_calibration`, and multi-vendor timing backends to `configs/sandbox/verifier.yaml`.
  - [ ] Specify the Thermite v1 RLVR plugin / OpenEnv contract in `docs/phases/06-post-training-pipeline.md`.
  - [ ] Extend `src/the_colonel/sandbox/policy.py` with C++/HIP/Metal static banlist rules alongside the existing Python AST scanner.

## Revisit Trigger

Reopen this ADR if (a) community canary calibration shows `>5%` timing drift or reward anomalies during live RLVR, (b) an agent discovers a novel reward-hacking bypass not caught by static + randomized fuzz checks, or (c) RLVR optimization plateaus without roofline counter feedback (motivating adaptive turn-5+ `ncu`/`rocprof` activation).
