# ADR-0005: Multi-Vendor, Legacy GPU & CPU Target Surface (No Custom DSL, SFT-Heavy + Capability-Routed RLVR)

- **Status**: `accepted`
- **Date**: `2026-12-01`
- **Decision ID**: `D3`
- **Affected Phases**: `phase-01`, `phase-03`, `phase-04`, `phase-05`, `phase-06`, `phase-07`, `phase-08`
- **Affected Files**: `configs/project.yaml`, `configs/scraping/sources.yaml`, `configs/eval/suite.yaml`, `schemas/call_for_data_submission.schema.json`, `schemas/benchmark_result.schema.json`

## Context

Most open kernel post-training projects narrowly optimize PyTorch→Triton or CUDA on a single modern datacenter GPU (H100/A100). The Colonel serves a broader open-source hardware and inference community (Hackers in the Loop, `tensorless`, `call-for-data-app`) spanning modern datacenter GPUs, compact desktop clusters (DGX Spark), legacy/unsupported GPUs (e.g., Tesla P100 SM60, older Maxwell/Pascal/Volta/Turing, older Radeon), Apple Silicon, and CPUs. At the same time, RLVR requires real physical execution on matching target hardware to produce honest speedup rewards, and mixing incompatible architecture idioms (e.g., NVIDIA warp-32 vs. AMD CDNA wavefront-64 vs. Apple SIMD-group-32 vs. CPU AVX-512/NEON) without explicit conditioning causes cross-architecture hallucinations.

## Options Considered

| Option | Summary | Pros | Cons / Failure Modes |
| :--- | :--- | :--- | :--- |
| **Option A (Chosen)** | **No custom DSL; broad multi-vendor + legacy GPU + CPU SFT** with mandatory hardware-conditioned prompts + **capability-routed live RLVR** across on-hand & community devices | Differentiates The Colonel across every real-world target (NVIDIA modern + legacy, AMD ROCm/HIP, Apple Metal/MLX, Vulkan/OpenCL, `llama.cpp`, CPU SIMD); heavy SFT builds wide competency while RLVR only scores on real online verifier hardware. | Larger scraping/curation surface; requires strict hardware metadata tags and balanced sampling so legacy/rare backends aren't drowned out by CUDA/Triton volume. |
| **Option B** | NVIDIA-only v1 (CUDA/Triton/CUTLASS) | Narrower curation and simpler single-vendor CI/evals. | Leaves AMD, Apple Silicon, Vulkan/OpenCL, and CPU SIMD inference optimization unaddressed in v1. |
| **Option C** | Introduce a new unified Colonel DSL | Abstracts away vendor syntax differences. | Creates an adoption barrier; practitioners want fast native CUDA, Triton, HIP, Metal, `llama.cpp`, and SIMD C/C++ kernels, not a new proprietary abstraction. |

## Decision

1. **No Custom DSL**: Do **not** invent a new Colonel kernel DSL. Support real-world production and legacy optimization surfaces directly:
   - **NVIDIA**: CUDA C++/PTX (including legacy/unsupported SM60 P100 and older architectures through SM90a/SM100/DGX Spark), Triton, CUTLASS/CuTe, ThunderKittens, FlashInfer, vLLM, SGLang.
   - **AMD**: ROCm/HIP, Triton-ROCm, Composable Kernel (CK), vLLM/SGLang ROCm.
   - **Apple Silicon**: Metal Shading Language (MSL), MLX custom kernels.
   - **Cross-Vendor, Legacy & Engine Surfaces**: `llama.cpp` / GGML (CUDA, HIP, Metal, Vulkan, SYCL, CPU), Vulkan compute, OpenCL (legacy GPU fallback), PyTorch Inductor, and custom quantization engines (`tensorless`/PN3, GGUF, FP8/FP4).
   - **CPU SIMD**: x86 AVX2 / AVX-512 / AMX and ARM NEON / SVE / SME intrinsics and inference kernels.
2. **Mandatory Hardware-Conditioned Prompt Schema**: Every SFT, RLVR, and eval prompt must include a structured hardware target header (`vendor`, `device_model`, `arch_isa`, `warp_wavefront_simd_width`, `sram_or_cache_kb`, `memory_bandwidth_gbs`, `target_backend`) so architecture-specific idioms are explicitly conditioned and never conflated.
3. **SFT-Heavy Foundation + Capability-Routed Live RLVR**:
   - Invest heavily in **SFT** across the entire multi-vendor, legacy-GPU, and CPU corpus (open-source scraping + `call-for-data-app` + execution-verified synthetic traces).
   - Run **live RLVR** opportunistically across **all on-hand and community-contributed verifier devices** (NVIDIA, AMD, Apple Silicon, legacy GPUs, and CPUs), routed by worker capability tags (planned to leverage **Thermite v1** remote worker/judge execution—architecture and trust boundaries finalized in `D6` / `ADR-0008`). Never fabricate RLVR speedup rewards for offline hardware.

## Consequences & Tradeoffs

- **Positive**: Makes The Colonel genuinely useful to every practitioner—from H100/B200 clusters to P100s, Mac Studios, Radeon boxes, and CPU-only inference nodes—while naturally aligning with `call-for-data-app` community submissions and `Thermite v1` heterogeneous remote workers.
- **Negative / Accepted Cost**: Requires expanding `configs/scraping/sources.yaml`, `schemas/call_for_data_submission.schema.json`, and `schemas/benchmark_result.schema.json` to represent AMD, Apple, Vulkan/OpenCL, and CPU targets cleanly, plus stratified SFT sampling so high-volume CUDA/Triton repos don't swamp legacy/Metal/CPU examples.
- **Follow-Up Work**:
  - [ ] Expand `target_dsl` / `hardware` enums in `schemas/call_for_data_submission.schema.json`, `schemas/benchmark_result.schema.json`, and `configs/project.yaml` to cover AMD ROCm/HIP, Apple Metal/MLX, Vulkan, OpenCL, and CPU SIMD (`avx2`, `avx512`, `amx`, `neon`, `sve`).
  - [ ] Add multi-vendor + legacy + CPU open-source repositories (e.g., `ROCm/composable_kernel`, `ml-explore/mlx`, `ggml-org/llama.cpp` backends, `intel/oneDNN`, `google/highway` / SIMD inference kernels) to `configs/scraping/sources.yaml` in `D4` / Phase 04.
  - [ ] Finalize Thermite v1 heterogeneous RLVR worker integration in `D6` (`ADR-0008`).

## Revisit Trigger

Reopen this ADR if (a) controlled Phase 07 SFT ablations show `>5%` negative transfer on primary NVIDIA/Triton `fast_1` from multi-vendor mixing (requiring vendor-specific LoRA/mixture weights), or (b) a target vendor lacks enough clean SPDX-compliant data to pass quality gates.
