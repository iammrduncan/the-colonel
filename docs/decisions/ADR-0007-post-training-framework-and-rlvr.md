# ADR-0007: Unified Unsloth/TRL SFT & TRL `AsyncGRPOTrainer` Multi-Turn RLVR Stack

- **Status**: `accepted`
- **Date**: `2026-12-01`
- **Decision ID**: `D5`
- **Affected Phases**: `phase-01`, `phase-03`, `phase-06`, `phase-07`
- **Affected Files**: `configs/training/sft_baseline.yaml`, `configs/training/rlvr_grpo.yaml`, `src/the_colonel/training/recipes.py`, `docs/phases/06-post-training-pipeline.md`, `docs/phases/07-post-training-runs.md`

## Context

`ADR-0004` locks a dual-track base model strategy: `nvidia/NVIDIA-Nemotron-3.5-Bolt-E4B-BF16` (pilot) and Thinking Machines Lab's `thinkingmachines/Inkling-2-Mini` (~26.4B total / ~3.4B active 3× looped MoE, flagship). `ADR-0005` establishes an SFT-heavy foundation followed by capability-routed live RLVR across heterogeneous hardware (NVIDIA, AMD, Apple Silicon, CPU) with variable compile/timing latencies (5–60s per kernel). Production evidence from `harness-hub/Inkling-2-Mini-pi-adapted` demonstrates that **Hugging Face TRL `AsyncGRPOTrainer`** with **attention-projection LoRA (`r=32`)** and decoupled async **vLLM** rollout workers trains `thinkingmachines/Inkling-2-Mini` cleanly on compact multi-GPU setups without destabilizing the 128 NVFP4/MXFP8 MoE experts or loop gates.

## Options Considered

| Option | Summary | Pros | Cons / Failure Modes |
| :--- | :--- | :--- | :--- |
| **Option A (Chosen)** | **Unsloth + TRL/PEFT** for heavy SFT (16-bit loop message gates) → **TRL `AsyncGRPOTrainer`** (attention-only LoRA `r=32`, Dr. GRPO/DAPO normalization, 4–6 turns, async vLLM rollouts, custom OpenEnv/Thermite v1 plugin) | Proven in production on `thinkingmachines/Inkling-2-Mini`; single Python stack handles both E4B and Inkling 2 Mini; runs on compact hardware (2+ GPUs / DGX Spark); zero Ray/Megatron cluster overhead in v1. | Requires building an explicit Thermite v1 plugin / OpenEnv bridge + kernel verification kit in Phase 06; attention-only RL LoRA has less raw parameter capacity than full-weight MoE RL. |
| **Option B** | Unsloth/TRL SFT → `SkyRL` (`skyrl-agent` + `skyrl-train`) | Official Thinking Machines multi-node async agentic RL framework. | Heavier distributed Ray/orchestration footprint; retained strictly as scale-out fallback if single-node TRL bottlenecks. |
| **Option C** | Unsloth/TRL SFT → `Miles` (SGLang + Megatron-LM) | Native Megatron-LM plugin for full-parameter Hopper/Blackwell Inkling MoE RL. | High cluster complexity; retained strictly as multi-node full-weight fallback. |
| **Option D** | Axolotl/LLaMA-Factory SFT → `veRL` / `Prime-RL` | Mature general RL ecosystems. | Requires custom Inkling 2 Mini looped-MoE plumbing vs. day-zero Unsloth/TRL support. |

## Decision

1. **Heavy SFT Stage (`Unsloth + TRL/PEFT`)**:
   - Run heavy multi-vendor/legacy/CPU SFT on both `Nemotron-3.5-Bolt-E4B` and `thinkingmachines/Inkling-2-Mini` using **Unsloth + TRL/PEFT**, keeping `Inkling-2-Mini`'s loop message gates (`message_gate.down_proj`) in 16-bit while training adapters cleanly, then merge/checkpoint the verified SFT model as the RLVR starting policy.
2. **Async Multi-Turn RLVR Stage (`TRL AsyncGRPOTrainer` + `vLLM`)**:
   - Decouple rollout generation (**vLLM** serving `thinkingmachines/Inkling-2-Mini` with `--enable-lora --tool-call-parser inkling --reasoning-parser inkling`) from gradient updates via **TRL `AsyncGRPOTrainer`** (`weight_sync_steps=1`, `num_generations=8`, baseline `lr=2e-5`).
   - Use **LoRA (`r=32`, `lora_alpha=32`) targeting attention projections (`q_proj`, `k_proj`, `v_proj`, `o_proj`)** during RLVR to protect the 128 MoE experts and loop gates from routing collapse and enable fast vLLM LoRA hot-swapping.
   - Adopt **Dr. GRPO / DAPO** loss normalization and dynamic sampling across **4–6 repair/optimization turns** per episode.
3. **Two-Stage Reward Curriculum**:
   - **Stage A (Stabilization)**: Emphasize `hack_penalty (-1.0)` < `compile_fail (0.0)` < `compile_pass (0.1)` < `correct_pass (0.3)` until compilation and randomized numerical correctness stabilize.
   - **Stage B (Speedup Optimization)**: Activate clipped wall-clock speedup bonuses against baseline (Eager / `torch.compile` / engine reference) once correctness is solid.
4. **Explicit Thermite v1 Bridge Deliverable**: Treat connecting `TRL AsyncGRPOTrainer` / OpenEnv to **Thermite v1** as a first-class Phase 06 engineering deliverable (building a dedicated **Thermite RLVR plugin / kernel-verification kit** rather than assuming out-of-the-box integration).
5. **Scale-Out Fallbacks**: Retain **`SkyRL`** and **`Miles`** as documented fallbacks only if Phase 07 hits single-node TRL rollout bottlenecks or requires full-weight multi-node MoE RL.

## Consequences & Tradeoffs

- **Positive**: Lean, reproducible, single-ecosystem Python stack proven on `thinkingmachines/Inkling-2-Mini` that scales down to 2 GPUs / DGX Spark while decoupling slow remote Thermite kernel compiles from policy updates.
- **Negative / Accepted Cost**: Requires building and testing the Thermite v1 plugin/kit in Phase 06; if attention-only `r=32` LoRA saturates on complex multi-vendor kernel idioms, we may need higher rank (`r=64`) or a follow-up full-SFT / SkyRL stage.
- **Follow-Up Work**:
  - [ ] Update `configs/training/sft_baseline.yaml` and `configs/training/rlvr_grpo.yaml` to reflect `Nemotron-3.5-Bolt-E4B` / `thinkingmachines/Inkling-2-Mini`, Unsloth SFT, and TRL `AsyncGRPOTrainer` (`r=32`, attention projections, 4–6 turns, two-stage curriculum).
  - [ ] Scope the Phase 06 **Thermite v1 plugin / OpenEnv adapter & kernel-verification kit** in `docs/phases/06-post-training-pipeline.md`.
  - [ ] Validate the 50-step Inkling-2-Mini looped-MoE smoke test (`ADR-0004`) on `TRL AsyncGRPOTrainer` + vLLM before flagship RLVR runs.

## Revisit Trigger

Reopen this ADR if (a) `TRL AsyncGRPOTrainer` exhibits instability or throughput bottlenecks on `thinkingmachines/Inkling-2-Mini` during the Phase 06 50-step smoke test (triggering migration to `SkyRL` or `Miles`), or (b) attention-only LoRA `r=32` plateaus early on KernelBench `fast_1` despite strong verifier signal.
