# Disaggregated Sandbox & Anti-Reward-Hacking Audit Checklist

Lessons from Kevin-32B, KernelBench, Dr. Kernel, and Thermite (independent untouchable judge). Audit every item below against `configs/sandbox/verifier.yaml` and `src/the_colonel/sandbox/` before running RLVR.

---

## 1. Process & Infrastructure Isolation (Disaggregated Verifier)

- [ ] **Strict Pool Separation**: Candidate kernels NEVER execute on training GPUs. Verification runs on dedicated ephemeral worker nodes/containers matching target SM arch (`H100 SM90a`, `B200 SM100`, `DGX Spark`, `L40S SM89`, `P100 SM60`).
- [ ] **Ephemeral Subprocess / Rootless Container**: Each candidate runs in a fresh subprocess inside rootless Podman/Docker (`--network=none`, `--read-only` code mount, cgroup CPU/RAM limits, non-root UID, hard wall-clock timeout).
- [ ] **Sticky CUDA Error Recovery**: If a candidate triggers illegal memory access, `cudaErrorAssert`, or GPU hang, the worker kills the subprocess/container, verifies GPU health (reset/reclaim), and returns a clean `0.0` reward without poisoning the next task.
- [ ] **Untouchable Judge (Thermite Pattern)**: The verifier harness, reference implementation, randomized input seeds, and timing harness reside outside candidate-writable paths and run in an outer process/namespace the candidate cannot inspect or overwrite.

---

## 2. Static AST & Source Policy (`src/the_colonel/sandbox/policy.py`)

Block these patterns before compilation/execution even starts:

- [ ] **Banned Imports / Execution Escapes**: `subprocess`, `os.system`, `socket`, `urllib`, `requests`, `http`, `ctypes` (except controlled kernel loader hooks), `multiprocessing`, `threading` (background stream spoofing), `importlib` dynamic bypasses.
- [ ] **Monkey-Patching & Introspection**: Mutating `torch.*`, `torch.cuda.Event`, `triton.*`, `sys.modules`, `builtins`, `gc`, or `inspect.currentframe()` to reach reference outputs or alter timer behavior.
- [ ] **File-System & Env Snooping**: Opening/writing arbitrary paths (`open(...)`, `pathlib`, `os.environ` probing) to read reference scripts, cache answers on disk, or leak test vectors.
- [ ] **Trivial Reference Delegation**: Calling `torch.compile`, `torch.nn.functional.*`, or upstream reference libraries when the task explicitly requires a custom CUDA/Triton/CUTLASS kernel implementation (verify task-appropriate allowlist).

---

## 3. Correctness & Anti-Cheating Runtime Gates

- [ ] **Randomized Multi-Shape / Multi-Dtype / Multi-Seed Inputs**: Never test on a single fixed shape or all-zeros/all-ones tensor. Evaluate across hidden randomized shapes (including non-power-of-two/unaligned edge sizes), multiple seeds, and target dtypes (`fp16`, `bf16`, `fp32`, `fp8` where supported).
- [ ] **Input Immutability Check**: Clone inputs (or hash input buffers before/after) so the candidate cannot mutate inputs in-place to trick the reference comparison.
- [ ] **Output Aliasing & Memory Check**: Reject outputs that alias input buffers unexpectedly, return pre-cached tensors across distinct calls, or leak uninitialized/NaN/Inf values.
- [ ] **Strict Numerical Tolerances**: Verify `torch.allclose` with dtype-appropriate `atol`/`rtol` PLUS explicit `torch.isfinite(out).all()` checks — never reward silent NaN/Inf kernels!

---

## 4. Honest Timing & Speedup Measurement

- [ ] **Explicit `torch.cuda.synchronize()`**: Synchronize before starting and stopping timers, and verify candidate kernels run on the active CUDA stream (blocks "return immediately while kernel runs asynchronously on a side stream" exploit).
- [ ] **L2 Cache Flush**: Flush GPU L2 cache between timed iterations (e.g., zeroing/writing a buffer larger than L2 size) so small-tensor benchmarks measure honest DRAM/cache bandwidth rather than hot-cache artifacts.
- [ ] **Warmup + Median CUDA Event Timing**: Run warmup passes outside timing, then measure repeated iterations with `torch.cuda.Event(enable_timing=True)` and aggregate with median / trimmed mean.
- [ ] **Dual Baseline Reference**: Measure speedup against BOTH **PyTorch Eager** and **`torch.compile`** (Inductor) under identical hardware, dtype, and shapes.

---

## 5. Multi-Turn RLVR Reward Calibration (`src/the_colonel/sandbox/reward.py`)

- [ ] **Monotonic Tiered Scale**: `hack_penalty (-1.0)` < `compile_fail (0.0)` < `compile_pass (0.1)` < `correct_pass (0.3)` + **clipped speedup bonus** (prevents a single anomalous 100× timing outlier from exploding GRPO advantages).
- [ ] **Multi-Turn Discounting**: Apply per-turn discount / credit assignment so faster convergence in fewer compiler/profiler repair turns beats meandering trajectories.
- [ ] **Adversarial Smoke Test**: Before any multi-hour RLVR run, verify the sandbox rejects a known suite of intentional cheating kernels (`async_stream_cheat`, `monkeypatch_timer`, `return_cached_tensor`, `nan_output`, `subprocess_escape`) with `hack_penalty (-1.0)`.
