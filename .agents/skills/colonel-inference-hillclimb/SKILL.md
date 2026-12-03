---
name: colonel-inference-hillclimb
description: >-
  Hill-climbs local LLM serving speed (c1/cN decode tok/s, speculative decoding,
  prefill tok/s, KV capacity, startup time, and TTFT) across NVIDIA (H100/B200/DGX
  Spark/P100), AMD ROCm, Intel Arc XPU, and Apple Silicon for vLLM, SGLang, BARE,
  llama.cpp, ExLlama, and MLX servers. Computes roofline ceilings first, runs
  interleaved control/candidate/control A/B benchmarks under memory watchdogs and
  full-context needle gates, and logs evidence compatible with configs/eval/suite.yaml.
  Use when tuning or hill-climbing a serving engine or computing theoretical max tok/s.
---

# Colonel Inference Hill-Climb

> Adapted with full attribution from [`sybil-solutions/inference-optimisation-skill`](https://github.com/sybil-solutions/inference-optimisation-skill) (`@ fda968e7fc`, MIT License — see [LICENSE-MIT-UPSTREAM](./LICENSE-MIT-UPSTREAM)) and wired into The Colonel's constant-harness evaluation protocol ([`configs/eval/suite.yaml`](../../../configs/eval/suite.yaml)) and roofline calculator ([`src/the_colonel/benchmarks/ceiling.py`](../../../src/the_colonel/benchmarks/ceiling.py)).

Improve how fast a local LLM inference server (`vLLM`, `SGLang`, `BARE`, `llama.cpp`, `ExLlama`/`TabbyAPI`, `MLX`) runs on target hardware with **measured, noise-controlled, full-context-verified evidence**.

## When to Use (and When to Hand Off)

- **Use this skill** when hill-climbing decode/prefill/TTFT/KV capacity on a live serving engine, computing theoretical hardware ceilings (`% of practical ceiling`), sweeping speculative decoding (`MTP`, `EAGLE`, `DFlash2`, `DSpark`), or qualifying a reproducible serving recipe.
- **Hand off instead** when running formal KernelBench/TritonBench/FlashInfer-Bench + LiveCodeBench/EvalPlus release gates (`colonel-eval-harness`), configuring SFT/RLVR training (`colonel-training-ops`), or publishing final HF model releases (`colonel-release-paper`).

## Progressive Disclosure References & Harness Scripts

Load only what the current step needs:
- [references/ceilings.md](./references/ceilings.md) — Theoretical decode, prefill, TTFT, startup, and KV ceiling math + worked MoE example.
- [references/methodology.md](./references/methodology.md) — Measurement traps (SSE chunk token miscounting, tokenizer prompt sizing, ±5–10% drift, unified-memory accounting).
- [references/levers.md](./references/levers.md) — Evidence-backed optimization levers ordered cheapest-first (tagged general vs. stack-specific).
- [references/gotchas.md](./references/gotchas.md) — Engine- and hardware-specific traps across vLLM, SGLang, llama.cpp, ExLlama, NVIDIA, AMD ROCm, Intel Arc XPU, and Apple Silicon.
- [references/publishing.md](./references/publishing.md) — Pinned clean builds, six acceptance gates, and A/B equivalence qualification.
- [scripts/ceiling.py](./scripts/ceiling.py) / `src/the_colonel/benchmarks/ceiling.py` — Stdlib roofline ceiling calculator.
- [scripts/bench.py](./scripts/bench.py), [scripts/queue.sh](./scripts/queue.sh), [scripts/mem.sh](./scripts/mem.sh) — Stdlib engine-agnostic OpenAI-API benchmark harness, `flock`-serialized A/B queue, and unified-memory (`drm-resident` + `nvidia-smi` + cgroup `anon`) watchdog.

---

## Step 0 — Target, Inventory & Experiment Workspace

1. **Lock targets & hard constraints:** Priority metrics (`c1` decode, `cN` aggregate decode, cold prefill at 4K/32K/long, KV capacity, startup, TTFT), strict memory cap, required stable context length, and lossless-only vs. labelled lossy quality policy.
2. **Inventory hardware & measure real limits (never trust spec sheets):**
   - Accelerator, memory type/size (discrete vs. unified — e.g. DGX Spark GB10, Intel Arc iGPU, Apple Silicon), driver/CUDA/ROCm/XPU version, engine version, model revision, quantization, launch command.
   - Measure real device-to-device copy bandwidth and real large square GEMM throughput (`4096^3` and `8192^3` to expose thermal/clock drop).
3. **Create a clean experiment directory** (outside tracked repo root or under gitignored `results/hillclimb/<run>/`):
   - `THEORY.md` (roofline ceilings)
   - `PLAN.md` (timestamped experiment log recording **every failure and why it failed**)
   - `ledger.jsonl` (append-only harness runs)
   - `configs/` (one JSON per experiment) and `best-config.json`

## Step 1 — Compute Theoretical Ceilings First

Run `scripts/ceiling.py` (or `the_colonel.benchmarks.ceiling`) and record in `THEORY.md`:
- **Decode (memory-bandwidth bound):** Sum checkpoint tensor bytes read per emitted token (`dense + routed_expert_union + lm_head + kv_at_context + 2x recurrent_state`, plus speculative draft layer + draft LM head divided by accepted length `a`), divided by **measured** bandwidth.
- **Prefill (compute bound):** `0.5 * measured_peak_flops / (2 * active_params + 4 * attn_layers * heads * head_dim * L/2)`.
- **KV capacity:** `(memory_cap - weights - state - runtime) / (kv_bytes_per_token * context)`.
- Express all progress as **`% of practical ceiling`**. If a target exceeds physics, report the arithmetic immediately.

## Step 2 — Non-Negotiable Ground Rules (`configs/eval/suite.yaml`)

1. **One change per experiment.** Derive each new config JSON from `best-config.json`.
2. **Interleaved noise control:** Run `control -> candidate -> control` via `scripts/queue.sh`, taking `>= 6` decode samples per run and comparing **medians**. Accept only if the candidate beats **both** neighboring controls and regresses no other metric by `> 3%`.
3. **Count real tokens only:** Use `stream_options: {include_usage: true}` or the server tokenizer — never count streamed SSE chunks (breaks under speculative decoding / MTP).
4. **Cold vs. warm prefill isolation:** Prefix every cold prefill prompt with a unique nonce so prefix caching never silently inflates prefill numbers.
5. **Fixed environment & GPU lock:** AC power only, fixed performance profile, idle host, `flock` serialized GPU queue (`scripts/queue.sh`).
6. **Unified-memory watchdog (`scripts/mem.sh`):** On GB10/DGX Spark, Intel Arc iGPUs, and Apple Silicon, cgroup `MemAvailable` misses GPU residency — sum driver residency + anonymous RSS and abort at cap.
7. **Drain before stopping servers:** Never force-kill mid-batch (prevents GPU driver faults).
8. **Verify outputs & full context:** Always check for shingle looping (`LOOP` flag), failed requests, exact-match needle retrieval at `50% / 85% / 100%` context, concurrent full-KV soak, and 4-level lossless verification (`weights bit-exact -> layer vs fp64 -> graph vs eager -> model KL`) for any lossless claim.
9. **Log negative results in `PLAN.md`** and never print/commit credentials or secret paths.

## Step 3 — Hill-Climbing Loop & Cheapest-First Lever Ladder

```text
baseline -> profile -> pick lever (ceiling gap x likelihood) -> configs/NEW.json
   ^                                                                  |
   +--- update best-config + PLAN.md + ledger <--- interleaved A/B <--+
```

Apply levers cheapest-first (details and evidence in [references/levers.md](./references/levers.md)):
1. **Persistent JIT/compile/graph caches & eager safetensors loading** (cuts startup 50–70%).
2. **Decode graphs** (CUDA/XPU/HIP graph capture — often 2× `c1` alone).
3. **Speculative decoding** (`MTP`, `EAGLE`, `DFlash2`, `DSpark`, n-gram): prune draft LM-head vocabulary, sweep draft depth per concurrency & context, keep sampling on GPU, and ensure verify uses decode-style attention.
4. **Concurrency, KV pool & hybrid SSM/GDN state slots:** explicitly size KV & Mamba/GDN state slots and verify `cached_tokens > 0` for prefix caching.
5. **Prefill:** tune chunk size, swap faster attention backend, test labelled FP8/INT8 prefill GEMMs, and eliminate grouped-MoE padding cliffs.
6. **Kernel thread/tile sizing:** retune defaults copied from larger datacenter GPUs.
7. **ISA-level kernel engineering:** only after config levers plateau — profile, read PTX/SASS/ISA, and gate with the 4-level lossless check across every served row count `M`.

Declare a **plateau** when three consecutive levers land inside noise, write a `STATUS` block in `PLAN.md` comparing `baseline -> now -> ceiling`, and only continue at kernel-level cadence if requested.

## Step 4 — Qualify, Export to Colonel Schema & Report

1. Pin weights by revision, engine by commit/digest, and kernels by commit; rebuild cleanly and A/B against the hill-climb winner ([references/publishing.md](./references/publishing.md)).
2. When capturing formal Phase 08 evidence for The Colonel, record the pinned config SHA-256 and serving metrics (`ttft_ms_p50`, `tpot_ms_p50`, `throughput_tok_s`) into a schema-valid [`schemas/benchmark_result.schema.json`](../../../schemas/benchmark_result.schema.json) artifact and compare via:
   ```bash
   PYTHONPATH=src python3 -m the_colonel bench --baseline <base.json> --candidate <cand.json>
   ```
3. Report results starting with a single table (`Metric | Baseline | Now | Ceiling | % Ceiling | How Measured`), followed by winning levers, limiting bottlenecks, rejected experiments, changed system state, and unverified items.
