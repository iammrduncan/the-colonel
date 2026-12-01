# ADR-0004: Dual-Track Base Models (`Nemotron-3.5-Bolt-E4B` Pilot + `Inkling 2 Mini` Flagship)

- **Status**: `accepted`
- **Date**: `2026-12-01`
- **Decision ID**: `D2`
- **Affected Phases**: `phase-01`, `phase-03`, `phase-06`, `phase-07`, `phase-08`, `phase-10`, `phase-11`
- **Affected Files**: `configs/training/sft_baseline.yaml`, `configs/training/rlvr_grpo.yaml`, `configs/publishing/huggingface.yaml`, `docs/high-level-plan.md`, `docs/rubber-ducking.md`

## Context

The Colonel needs a fast-iteration pilot model to validate data prep, disaggregated execution verification, reward shaping, and constant-harness benchmarking before spending flagship compute, paired with a flagship model capable of strong multi-turn GPU kernel and inference optimization that still runs locally on compact hardware (DGX Spark / single-node workstations) and delivers high RLVR rollout throughput. Thinking Machines Lab's **`Inkling 2 Mini`** (~26.4B total / ~3.4B active / ~5.4B effective 3× looped MoE, 8/128 experts, 1M context, Apache-2.0) directly matches our local-first + fast-rollout goals, while **`nvidia/NVIDIA-Nemotron-3.5-Bolt-E4B-BF16`** (8B total / 4B effective, Gemma-4-E4B architecture, 64K context, OpenMDW-1.1) provides an ultra-fast, lightweight pilot base.

## Options Considered

| Option | Summary | Pros | Cons / Failure Modes |
| :--- | :--- | :--- | :--- |
| **Option A (Chosen)** | **`Nemotron-3.5-Bolt-E4B`** pilot (+ optional residual-gated looped-E4B ablation) → **`Inkling 2 Mini`** flagship (Apache-2.0) + mandatory Phase 06 looped-MoE smoke test | Blazing RLVR rollout speed (~3.4B–4B active params); runs locally on DGX Spark / workstation; novel looped-transformer reasoning research story; flagship weights remain Apache-2.0. | Pilot uses `OpenMDW-1.1` (must be clearly labeled if published or kept internal); `Inkling 2 Mini`'s 3× looped MoE requires specialized SFT/RL tooling (`Unsloth`/`TRL`/`SkyRL`/`Miles`) rather than generic dense FSDP recipes. |
| **Option B** | Pure Apache-2.0 `Gemma-4-E4B-it` pilot → `Inkling 2 Mini` flagship | Both pilot and flagship strictly Apache-2.0. | Gives up NVIDIA's Bolt post-training reasoning/coding uplift in the pilot. |
| **Option C** | Dense `Qwen3-8B` pilot → Dense `Qwen3-32B` flagship | Most mature off-the-shelf FSDP2/veRL dense recipes. | Much slower 32B dense RLVR rollouts; weaker local workstation/DGX Spark fit; deferred as fallback only. |
| **Option D** | `Qwen3-Coder-30B-A3B` MoE flagship | Standard non-looped MoE with strong coding priors. | Less architectural differentiation than `Inkling 2 Mini`; retained as secondary fallback if `Inkling 2 Mini` fails Phase 06 smoke tests. |

## Decision

1. **Pilot Track (`v0.1`)**: Use **`nvidia/NVIDIA-Nemotron-3.5-Bolt-E4B-BF16`** (8B total / 4B effective) to validate end-to-end data prep, sandbox execution verification, tiered RLVR rewards, and constant-harness benchmarking. If pilot checkpoints are published on Hugging Face, explicitly attribute and license them under upstream **`OpenMDW-1.1`** (or retain pilot checkpoints internally while keeping all flagship public weights Apache-2.0).
2. **Optional Pilot Loop Ablation (`v0.1-loop`)**: Reserve an optional controlled ablation adding **near-identity residual-gated middle-layer looping** to `Nemotron-3.5-Bolt-E4B` (gated behind a short loop-adaptation SFT warmup so step-0 preserves base perplexity). Keep the unmodified E4B run as the clean control so pipeline debugging is never confounded with architecture surgery.
3. **Flagship Track (`v1.0`)**: Target Thinking Machines Lab's **`Inkling 2 Mini`** (**Apache-2.0**, ~26.4B total / ~3.4B active / ~5.4B effective 3× looped MoE, 1M context) as the primary open-source release model.
4. **Mandatory Phase 06 Architecture Gate**: Because `Nemotron-3.5-Bolt-E4B` (Gemma-4) and `Inkling 2 Mini` (3× looped MoE with 128 experts + loop message gates) differ structurally, execute a **50-step looped-MoE SFT + RLVR gradient/router stability smoke test directly on `Inkling 2 Mini`** in Phase 06 (keeping loop gates in BF16/FP16) before launching full flagship runs.
5. **Explicitly Deferred**: Dense `Qwen3-8B`/`Qwen3-32B` and `Qwen3-Coder-30B-A3B` are deferred as fallback tracks only.

## Consequences & Tradeoffs

- **Positive**: Ultra-low active parameter footprint (~3.4B–4B) accelerates multi-turn kernel RLVR rollouts and makes The Colonel genuinely runnable on community hardware (DGX Spark / consumer workstations). Adds a compelling scientific contribution on post-training looped transformers (including optional looped-E4B ablation) for iterative kernel optimization.
- **Negative / Accepted Cost**: Requires verifying `Inkling 2 Mini` SFT/RLVR support (`Unsloth`/`TRL`/`PEFT` + `SkyRL`/`Miles`) in Phase 03 & `D5`, and auditing Thinking Machines' accompanying Model Acceptable Use Policy against OSAID 1.0 disclosure requirements in Phase 11.
- **Follow-Up Work**:
  - [ ] Update `configs/training/sft_baseline.yaml` and `configs/training/rlvr_grpo.yaml` once `D5` (framework & RLVR algorithm) is finalized.
  - [ ] Benchmark unmodified `Nemotron-3.5-Bolt-E4B` and `Inkling 2 Mini` baselines on KernelBench/TritonBench in Phase 03/08.
  - [ ] Scope the optional `v0.1-loop` residual-gated looping experiment in `docs/phases/06-post-training-pipeline.md` (with clean control against unmodified E4B).

## Revisit Trigger

Reopen this ADR if (a) `Inkling 2 Mini` fails the Phase 06 50-step looped-MoE RL stability/router-collapse smoke test, (b) `Inkling 2 Mini` exhibits severely worse zero-shot CUDA/Triton syntax priors than `Qwen3-Coder-30B-A3B` during Phase 03 baseline probes, or (c) Thinking Machines' Model AUP creates an unacceptable OSAID 1.0 blocker.
