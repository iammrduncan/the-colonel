# Corpus Source Discovery & Review Catalog

Master human-reviewable catalog of candidate scraping sources for **The Colonel** (`ADR-0001`, `ADR-0005`, `ADR-0006`). Every entry is categorized by **medium (`source_type`)**, **corpus contribution (`corpus_role`)**, **rationale (`why_included`)**, **hardware/DSL surface**, **training stage**, **verified SPDX license**, **pinned commit/revision SHA**, and **benchmark contamination risk** prior to Phase 04 scraping.

- **Synced Registry:** [`configs/scraping/sources.yaml`](../../configs/scraping/sources.yaml) (`v0.5`)
- **Hardware Tiers:** [`configs/project.yaml`](../../configs/project.yaml) (includes NVIDIA Hopper/Blackwell/DGX Spark/V100 `sm_70`/P100 `sm_60`, AMD ROCm, Intel Arc Pro B70 `xe2_xpu`, Apple Silicon, Axera AX8860 / Maixstation NPU `ax8860_axdsl`, CPU SIMD)
- **Provenance Contract:** [`schemas/provenance_record.schema.json`](../../schemas/provenance_record.schema.json) (`github_repo`, `hf_dataset`, `call_for_data`, `arxiv_paper`, `technical_article`, `open_docs_or_book`, `course_or_puzzle`, `synthetic_verified`)
- **SPDX Allowlist (`configs/project.yaml`):** `Apache-2.0`, `MIT`, `BSD-2-Clause`, `BSD-3-Clause`, `CC-BY-4.0`, `NCSA`
- **Last Audited:** `2026-12-02` (**Wave 1+2 Live-Verified** — direct `git ls-remote`, treeless `git ls-tree` `third_party/` scan, verbatim raw `LICENSE` / `README.md` inspection, live `arxiv.org` license verification, and live Hugging Face Hub API metadata checks across 74 GitHub repos, 6 HF repos, 8 arXiv papers, and 3 web URLs)

---

## Summary Snapshot

| Bucket | Count | Status in `configs/scraping/sources.yaml` (`v0.5`) |
| :--- | :---: | :--- |
| **Approved & Enabled (`adopt`)** | **71** | `enabled: true` (51 `github_repo`, 1 `call_for_data`, 7 `arxiv_paper`, 1 `technical_article`, 8 `open_docs_or_book`, 3 `course_or_puzzle`) |
| **Pilot Queue (`pilot`)** | **12** | `enabled: false` (7 `github_repo`, 4 `hf_dataset`, 1 `open_docs_or_book` — pending subdir license, include-glob, wheel-extractor, or contamination gate) |
| **Quarantined Alerts (Formerly Enabled)** | **2** | `enabled: false` (`gpumode-kernelbook`, `flashinfer-trace` — retained as disabled audit markers) |
| **Rejected / Reference-Only Ledger** | **27** | Never scraped (logged permanently in Section 4 so nobody re-proposes them) |

### Coverage by Corpus Contribution Role (`enabled: true`)

| `corpus_role` | Active Count | What It Teaches The Colonel |
| :--- | :---: | :--- |
| `production_kernels` | 16 | Canonical CUDA, Triton, CUTLASS/CuTe, ThunderKittens, Volta `sm_70` (`flash-attention-v100`, `xformers`), Intel XPU (`torch-xpu-ops`), Mega MoE (`prime-rl`), HIP/CK/AITER, and Metal/MLX kernels |
| `serving_and_quantization` | 16 | LLM serving engines (`vLLM`, `SGLang`, `FlashInfer`, `FlashMLA`, `TensorRT-Edge-LLM`, `hyperflare-inference`, `TensorFold`, `project-maya`, `Strata`, `vllm-xpu-kernels`, `mlx-lm`) and FP8/FP4/INT4 quantization (`Marlin`, `GemLite`, `ExLlamaV2`, `torchao`, `llm-compressor`) |
| `legacy_gpu_and_cpu_simd` | 15 | Legacy SM60 P100 (`tensorless`, `Scream-P100`, `inkwell`, `llama.cpp`, `ggml`), Volta SM70 (`FasterTransformer`), Vulkan/OpenCL (`ncnn`, `kompute`, `OpenCL-Guide`), and CPU SIMD (`oneDNN`, `Highway`, `XNNPACK`, `BLIS`, `OpenBLAS`, `llamafile`) |
| `hw_architecture_theory` | 12 | `CC-BY-4.0` microarchitecture/systems papers, Modal GPU Glossary, open GPU book, ROCm docs, GPU Puzzles, and GPU MODE lectures |
| `compiler_dsl_lowering` | 10 | Triton, Intel XPU Triton backend, PyTorch Inductor, TileLang, PyTorch Helion, ROCm HIP, LLVM NVPTX/AMDGPU/MLIR docs, and Axera AX8860 AXDSL/Pulsar2 docs |
| `optimization_evolution_diffs` | 1 (+ git history across 51 repos) | Step-by-step CUDA SGEMM optimization worklog (`siboehm/SGEMM_CUDA`) plus git commit/PR evolution mining across enabled GitHub repos |
| `debugging_and_agent_traces` | 1 | Consented community kernel pairs, profiler traces & agent sessions (`call-for-data-app`) |

---

## 1. Existing Registry Alerts & Live Audit Fixes Resolved

During Phase 03 audits, two previously enabled entries were **disabled (`enabled: false`)** and one license record was corrected upon live raw `LICENSE` inspection:

| ID | Source | Issue Found | Resolution |
| :--- | :--- | :--- | :--- |
| `gpumode-kernelbook` | `https://huggingface.co/datasets/GPUMODE/KernelBook` (`@ b76504d85f`) | **SPDX License Mismatch:** Governing HF license (`card_license: other`) is the *June 9 Researcher Reciprocity License (Open RAIL-D style)*, **not** `MIT`—outside our 6-license allowlist. | Set `enabled: false`, corrected `spdx_license` record, and logged in Section 4. |
| `flashinfer-trace` | `https://huggingface.co/datasets/flashinfer-ai/flashinfer-trace` (`@ da915083d4`) | **CRITICAL Benchmark Contamination:** Verified `Apache-2.0`, but it is the official workload dataset for **FlashInfer-Bench** (a headline eval suite in `configs/eval/suite.yaml`). | Set `enabled: false` for training scrapes; use strictly in the **Eval / Decontamination Index**. |
| `triton-puzzles` | `https://github.com/gpu-mode/Triton-Puzzles` (`@ 4d794abed0`) | **SPDX Label Correction:** Previously listed as `MIT`; live raw `LICENSE` verification confirmed **`Apache-2.0`** (still allowlisted). | Updated `spdx_license: Apache-2.0` in `configs/scraping/sources.yaml` and Section 2.5. |

---

## 2. Approved Scrape Catalog (`enabled: true` — 71 Sources)

### 2.1 NVIDIA Modern, DGX Spark, Multi-Backend Engines, Compiler DSLs & Quantization (`github_repo`, 26)

| ID | Repo & Pinned SHA | Verified SPDX | `corpus_role` | Why Included & Exclude Scope | Hardware / DSL | Stage | Contam. Risk |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :---: |
| `flash-attention` | `Dao-AILab/flash-attention` `@ a135446e42` | `BSD-3-Clause` | `production_kernels` | Canonical IO-aware fused attention across Ampere/Hopper/Blackwell (WGMMA, TMA, warp specialization); exclude `third_party/` | NVIDIA `cuda`, `cutlass`, `cute`, `triton` | SFT, RLVR | Low |
| `flashinfer` | `flashinfer-ai/flashinfer` `@ 283e69ad4c` | `Apache-2.0` | `serving_and_quantization` | Production paged/ragged KV-cache attention, MoE & sampling kernels; exclude `3rdparty/`, `3rdparty_patches/` (*decontaminate vs FlashInfer-Bench*) | NVIDIA `cuda`, `cutlass`, `cute` | SFT, RLVR | Med |
| `triton` | `triton-lang/triton` `@ fff4684b6a` | `MIT` | `compiler_dsl_lowering` | Ground-truth Triton tutorials, compiler passes, autotuning & MLIR lowering | NVIDIA/AMD `triton`, `mlir` | SFT, RLVR | Low |
| `cutlass` | `NVIDIA/cutlass` `@ 3e81d0d41f` | `BSD-3-Clause` | `production_kernels` | CUTLASS 4.9.0 CuTe layouts, collective mainloops, epilogue fusion & FP8/FP4 GEMM templates (SM70–SM100); clean tree | NVIDIA `cuda`, `cutlass`, `cute` | SFT, RLVR | Low |
| `thunderkittens` | `HazyResearch/ThunderKittens` `@ 67845f5fa4` | `MIT` | `production_kernels` | Compact tile-centric warp-group CUDA abstractions for Hopper/Blackwell; clean tree | NVIDIA `cuda`, `thunderkittens` | SFT, RLVR | Low |
| `vllm` | `vllm-project/vllm` `@ 760b179294` | `Apache-2.0` | `serving_and_quantization` | Serving optimization PR diffs, PagedAttention, FP8/AWQ/Marlin quantization & ROCm/CPU tuning; exclude `vllm/third_party/` | Multi `cuda`, `hip`, `triton`, `cpu_simd`, `vllm` | SFT, Diffs | Low |
| `sglang` | `sgl-project/sglang` `@ 0361759ad8` | `Apache-2.0` | `serving_and_quantization` | RadixAttention, `sgl-kernel` fused serving ops, speculative decoding & PR histories; exclude `3rdparty/` & `deep_select/vendor/` | Multi `cuda`, `hip`, `triton`, `sglang` | SFT, Diffs | Low |
| `liger-kernel` | `linkedin/Liger-Kernel` `@ ef64c48f5b` | `BSD-2-Clause` | `production_kernels` | Clean standalone fused Triton kernels (RMSNorm, RoPE, SwiGLU, CrossEntropy) with unit tests | NVIDIA `triton` | SFT, RLVR | Med (exclude TritonBench overlap) |
| `pytorch-inductor` | `pytorch/pytorch` (`torch/_inductor`) `@ a9cdad7af1` | `BSD-3-Clause` | `compiler_dsl_lowering` | Graph-to-Triton/CUDA/OpenMP lowering templates—primary `torch.compile` baseline; exclude `third_party/` | Multi `triton`, `cuda`, `hip`, `cpu_simd` | SFT, Diffs | Low |
| `deepseek-deepgemm` | `deepseek-ai/DeepGEMM` `@ 09e7d8e7ed` | `MIT` | `production_kernels` | Clean FP8 GEMM & JIT PTX/CUDA kernels for Hopper/Blackwell (`sm_90a`/`sm_100`); exclude `third-party/` | NVIDIA `cuda`, `ptx` | SFT, RLVR | Low |
| `deepseek-deepep` | `deepseek-ai/DeepEP` `@ 091d508330` | `MIT` | `production_kernels` | High-throughput MoE expert-parallel NVLink/RDMA communication kernels; exclude `third-party/` | NVIDIA `cuda` | SFT | Low |
| `deepseek-flashmla` | `deepseek-ai/FlashMLA` `@ bfba1fdfaf` | `MIT` | `serving_and_quantization` | Multi-head Latent Attention decoding kernels on Hopper/Blackwell; exclude `csrc/3rdparty/` | NVIDIA `cuda` | SFT, RLVR | Low |
| `tilelang` | `tile-ai/tilelang` `@ b1950fcb08` | `MIT` | `compiler_dsl_lowering` | Composable tile programming DSL lowering to CUDA & HIP; exclude `3rdparty/` | NVIDIA/AMD `cuda`, `hip` | SFT, RLVR | Low |
| `pytorch-helion` | `pytorch/helion` `@ db6889215a` | `BSD-3-Clause` | `compiler_dsl_lowering` | PyTorch high-level tile DSL lowering to Triton; clean tree | NVIDIA/AMD `triton` | SFT, RLVR | Low |
| `nvidia-cccl` | `NVIDIA/cccl` `@ 4e7f46dcbb` | `Apache-2.0` | `production_kernels` | Canonical Thrust/CUB/`libcudacxx` warp & block collective primitives (`Apache-2.0 WITH LLVM-exception`); clean tree | NVIDIA `cuda` | SFT | Low |
| `pytorch-ao` | `pytorch/ao` `@ 0a49cd7b6d` | `BSD-3-Clause` | `serving_and_quantization` | PyTorch-native FP8/INT4/MX quantization kernels & Triton/CUDA recipes; exclude `third_party/` | NVIDIA/CPU `triton`, `cuda`, `cpu_simd` | SFT, RLVR | Low |
| `marlin` | `IST-DASLab/marlin` `@ 1f25790bdd` | `Apache-2.0` | `serving_and_quantization` | Canonical FP16×INT4 near-ideal-speedup CUDA matmul kernel; clean tree | NVIDIA `cuda` | SFT, RLVR | Low |
| `gemlite` | `dropbox/gemlite` `@ f649e80e30` | `Apache-2.0` | `serving_and_quantization` | Fast low-bit Triton GEMM/dequantization kernels for serving; clean tree | NVIDIA `triton` | SFT, RLVR | Low |
| `exllamav2` | `turboderp-org/exllamav2` `@ 7dc12af3a8` | `MIT` | `serving_and_quantization` | Consumer & legacy GPU quantized CUDA inference kernels; clean tree | NVIDIA `cuda` | SFT | Low |
| `vllm-llm-compressor` | `vllm-project/llm-compressor` `@ 258560ba1a` | `Apache-2.0` | `serving_and_quantization` | FP8/INT4/2:4 sparsity quantization recipes paired with vLLM serving; clean tree | NVIDIA `vllm`, `cuda` | SFT | Low |
| `nvidia-tensorrt-edge-llm` | `NVIDIA/TensorRT-Edge-LLM` `@ 513dcd1829` | `Apache-2.0` | `serving_and_quantization` | Zero-Python C++ edge runtime + SM100 CuTeDSL sparse-attention kernels; exclude `3rdParty/` | NVIDIA Edge/SM100 `cuda`, `cute` | SFT, Diffs | Low |
| `nvidia-hyperflare-inference` | `NVIDIA/hyperflare-inference` `@ 1fbcc3c990` | `Apache-2.0` | `serving_and_quantization` | SM120/SM121 DGX Spark inference engine (PyTorch+FlashInfer → Rust CUDA-graph server); exclude `packaging/` & `third_party/rust/` | DGX Spark `sm_121`, `cuda` | SFT, Diffs | Low |
| `prime-rl` | `PrimeIntellect-ai/prime-rl` `@ ea200ba6eb` | `Apache-2.0` | `production_kernels` | Companion open repo for Mega MoE kernels & async RL training/serving; exclude `deps/` | NVIDIA `cuda`, `triton` | SFT, Diffs | Low |
| `tensorfold` | `ashhart/TensorFold` `@ f38491ee6b` | `Apache-2.0` | `serving_and_quantization` | Zero-Python Zig inference engine with direct CUDA (DGX Spark) & Metal kernels; exclude `app/mobile/vendor/` (`app/`, `web/`) | DGX Spark + Apple `cuda`, `metal` | SFT, Diffs | Low |
| `project-maya` | `mw00/project-maya` `@ c9f5560142` | `MIT` | `serving_and_quantization` | Multi-GPU NVIDIA/AMD MoE engine supporting Inkling-2 Small/Mini; exclude `third_party/` (`third_party/wheels/`) & model `LICENSE.*` stubs | NVIDIA/AMD `cuda`, `hip` | SFT, Diffs | Low |
| `strata` | `Niko1221/Strata` `@ 8db8753d55` | `MIT` | `serving_and_quantization` | C++/CUDA/SYCL local inference engine; scope strictly to `engine/` + `docs/`, exclude `engine/third_party/`, `app/`, `terminal/serve/` | NVIDIA/Intel `cuda`, `sycl` | SFT, Diffs | Low |

### 2.2 Legacy NVIDIA (P100/V100), Intel Arc XPU, AMD ROCm, Apple Metal & CPU SIMD (`github_repo`, 25)

| ID | Repo & Pinned SHA | Verified SPDX | `corpus_role` | Why Included & Exclude Scope | Hardware / DSL | Stage | Contam. Risk |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :---: |
| `llama-cpp` | `ggml-org/llama.cpp` `@ 94be107ac2` | `MIT` | `legacy_gpu_and_cpu_simd` | Unmatched multi-backend quantized inference kernels (SM60 Pascal → Blackwell, HIP, Metal, Vulkan, OpenCL, CPU); exclude `vendor/`, `ui/` | Multi + `llama_cpp` | SFT, Diffs, RLVR | Low |
| `rocm-composable-kernel` | `ROCm/composable_kernel` `@ 8206f70f88` | `MIT` | `production_kernels` | Canonical AMD wavefront-64/MFMA tile GEMM & attention idioms (CDNA/RDNA); clean tree | AMD `hip`, `rocm` | SFT, RLVR | Low |
| `apple-mlx` | `ml-explore/mlx` `@ 6a4891e5bc` | `MIT` | `production_kernels` | Production Apple Silicon Metal Shading Language (MSL) simdgroup kernels & unified-memory ops; exclude `mlx/3rdparty/` | Apple `metal`, `mlx`, `cpu_simd` | SFT, RLVR | Low |
| `intel-onednn` | `uxlfoundation/oneDNN` `@ a264c31a12` | `Apache-2.0` | `legacy_gpu_and_cpu_simd` | Deep CPU SIMD (AVX2, AVX-512, AMX, NEON) cache-blocking, packing & OpenCL primitives; exclude `third_party/` | CPU `cpu_simd`, `opencl` | SFT | Low |
| `tensorless` | `iammrduncan/tensorless` `@ ca6a82295f` | `Apache-2.0` (+`MIT` upstream) | `legacy_gpu_and_cpu_simd` | Custom P100 (`sm_60`) low-bit quantization & inference engine (Hackers in the Loop); exclude `engine/vendor/` | NVIDIA `sm_60`, `cuda`, `llama_cpp` | SFT, Diffs, RLVR | Low |
| `scream-p100` | `Megla123/Scream-P100` `@ b9e9c66b4f` | `MIT` | `legacy_gpu_and_cpu_simd` | Dual Tesla P100 (`sm_60`) MoE engine (`engine-inkling2` / `ink2`) over PCIe 3.0; exclude `third_party/` | NVIDIA `sm_60`, `cuda`, `llama_cpp` | SFT, Diffs, RLVR | Low |
| `inkwell` | `ash-eriga/inkwell` `@ b262f85713` | `MIT` | `legacy_gpu_and_cpu_simd` | Rust+CUDA Inkling-2 MoE EXL3 engine with Pascal SASS `ch2nopless` & P100 `sm_60` `half2` prefill; exclude `third_party/ggml/` | NVIDIA `sm_60`, `cuda`, `ptx` | SFT, Diffs, RLVR | Low |
| `flash-attention-v100` | `ai-bond/flash-attention-v100` `@ 1446e6cb99` | `BSD-3-Clause` | `production_kernels` | Ground-up FlashAttention-2 CUDA implementation for NVIDIA Tesla V100 (Volta `sm_70`) without CUTLASS; clean tree | NVIDIA `sm_70`, `cuda` | SFT, RLVR | Low |
| `xformers` | `facebookresearch/xformers` `@ 25217ff933` | `BSD-3-Clause` | `production_kernels` | Modular Transformer attention retaining Volta `sm_70` CUDA/CUTLASS & Triton paths; exclude `third_party/cutlass/` | NVIDIA `sm_70`, `cuda`, `triton` | SFT, RLVR | Low |
| `nvidia-fastertransformer` | `NVIDIA/FasterTransformer` `@ df4a753486` | `Apache-2.0` | `legacy_gpu_and_cpu_simd` | Canonical NVIDIA Volta (`sm_70`) WMMA Tensor Core attention/GEMM kernels; exclude `3rdparty/` | NVIDIA `sm_70`, `cuda` | SFT | Low |
| `vllm-xpu-kernels` | `vllm-project/vllm-xpu-kernels` `@ 671f1202eb` | `Apache-2.0` | `serving_and_quantization` | Active vLLM custom SYCL/XPU kernels for Intel Arc (Xe2/B70) LLM serving; clean tree | Intel `xe2_xpu`, `sycl`, `xpu`, `vllm` | SFT, RLVR | Low |
| `intel-torch-xpu-ops` | `intel/torch-xpu-ops` `@ 38e3245c65` | `Apache-2.0` | `production_kernels` | Active upstream PyTorch Intel XPU SYCL operators (successor to archived IPEX); clean tree | Intel `xe2_xpu`, `sycl`, `xpu` | SFT, RLVR | Low |
| `intel-xpu-backend-for-triton` | `intel/intel-xpu-backend-for-triton` `@ b00dad0f9e` | `MIT` | `compiler_dsl_lowering` | Active Intel Xe2/Arc Triton backend; scope `third_party/intel/`, exclude `benchmarks/third_party/` & dedup upstream `amd`/`nvidia`/`proton` | Intel `xe2_xpu`, `triton`, `sycl`, `xpu`, `mlir` | SFT, RLVR | Low |
| `rocm-aiter` | `ROCm/aiter` `@ ab549a2bab` | `MIT` | `production_kernels` | AMD's flagship CDNA/MI300X AI operator & attention kernel engine; exclude `3rdparty/` | AMD `hip`, `rocm`, `triton` | SFT, RLVR | Low |
| `rocm-hip` | `ROCm/HIP` `@ 7862ec3ae8` | `MIT` | `compiler_dsl_lowering` | Core HIP runtime/kernel language & CUDA→HIP porting idioms; clean tree | AMD `hip`, `rocm` | SFT | Low |
| `apple-mlx-lm` | `ml-explore/mlx-lm` `@ 3c5fda5c25` | `MIT` | `serving_and_quantization` | Apple Silicon Metal/MLX LLM serving, KV-cache & quantization recipes; clean tree | Apple `metal`, `mlx` | SFT | Low |
| `metal-flash-attention` | `philipturner/metal-flash-attention` `@ 8671cddc38` | `MIT` | `production_kernels` | Hand-tuned Apple Silicon Metal FlashAttention kernels; clean tree | Apple `metal` | SFT, RLVR | Low |
| `ggml` | `ggml-org/ggml` `@ bb877c0c51` | `MIT` | `legacy_gpu_and_cpu_simd` | Core multi-backend quantized tensor microkernels (SM60, HIP, Metal, Vulkan, OpenCL, CPU); clean tree | Multi + `cpu_simd` | SFT, RLVR | Low |
| `google-highway` | `google/highway` `@ 175af922f5` | `Apache-2.0` (dual w/ `BSD-3-Clause`) | `legacy_gpu_and_cpu_simd` | Portable C++ SIMD (`AVX2`, `AVX-512`, `NEON`, `SVE`) idioms; clean tree | CPU `cpu_simd` | SFT | Low |
| `google-xnnpack` | `google/XNNPACK` `@ 01764f044c` | `BSD-3-Clause` | `legacy_gpu_and_cpu_simd` | Production ARM NEON & x86 AVX2/AVX-512 FP16/INT8 microkernels; exclude `third_party/` | CPU `cpu_simd` | SFT | Low |
| `tencent-ncnn` | `Tencent/ncnn` `@ e8a008917e` | `BSD-3-Clause` | `legacy_gpu_and_cpu_simd` | Vulkan compute shaders & ARM/x86 SIMD inference kernels; clean tree | `vulkan`, `cpu_simd` | SFT | Low |
| `kompute` | `KomputeProject/kompute` `@ 267e019ec4` | `Apache-2.0` | `legacy_gpu_and_cpu_simd` | Clean cross-vendor Vulkan compute shader framework & examples; exclude `external/bin/` | `vulkan` | SFT | Low |
| `flame-blis` | `flame/blis` `@ a8037cfc43` | `BSD-3-Clause` | `legacy_gpu_and_cpu_simd` | Reference CPU cache-blocking, packing & SIMD GEMM microkernels; exclude `vendor/` | CPU `cpu_simd` | SFT | Low |
| `openblas` | `OpenMathLib/OpenBLAS` `@ 4ae1cdcb8c` | `BSD-3-Clause` | `legacy_gpu_and_cpu_simd` | Hand-tuned multi-architecture CPU SIMD BLAS kernels; clean tree | CPU `cpu_simd` | SFT | Low |
| `llamafile` | `mozilla-ai/llamafile` `@ 3c6f7c5313` | `Apache-2.0` (+`MIT` parts) | `legacy_gpu_and_cpu_simd` | `tinyBLAS` hand-tuned CPU AVX/NEON & GPU matmul microkernels; exclude `third_party/` | `cpu_simd`, `cuda`, `llama_cpp` | SFT | Low |

### 2.3 Explicitly `CC-BY-4.0` Research Papers (`arxiv_paper` · `tier4_literature`, 7)

All 7 papers live-verified `200 OK` with `http://creativecommons.org/licenses/by/4.0/` on `2026-12-02`:

| ID | arXiv ID & Title | Verified SPDX | `corpus_role` | Why Included | Hardware / DSL | Stage | Contam. Risk |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :---: |
| `paper-flashattention-3` | `arXiv:2407.08608` — *FlashAttention-3* | `CC-BY-4.0` | `hw_architecture_theory` | Hopper WGMMA, TMA, warp specialization & FP8 attention scheduling theory | NVIDIA `sm_90a`, `cuda` | SFT Docs | Low |
| `paper-pagedattention-vllm` | `arXiv:2309.06180` — *PagedAttention (vLLM)* | `CC-BY-4.0` | `hw_architecture_theory` | Virtual-memory KV-cache paging & serving memory optimization theory | Serving `vllm` | SFT Docs | Low |
| `paper-tilelang` | `arXiv:2504.17577` — *TileLang* | `CC-BY-4.0` | `hw_architecture_theory` | Composable tile programming, layout inference & scheduling theory | NVIDIA/AMD `cuda`, `hip` | SFT Docs | Low |
| `paper-marlin` | `arXiv:2408.11743` — *MARLIN* | `CC-BY-4.0` | `hw_architecture_theory` | Mixed-precision FP16×INT4 dequantization & async pipeline design | NVIDIA `cuda` | SFT Docs | Low |
| `paper-dissecting-blackwell` | `arXiv:2507.10789` — *Dissecting NVIDIA Blackwell* | `CC-BY-4.0` | `hw_architecture_theory` | Blackwell TMEM, 5th-gen FP4/FP6 Tensor Cores & memory microbenchmarks | NVIDIA `sm_100`, `cuda`, `ptx` | SFT Docs | Low |
| `paper-microbenchmarking-blackwell` | `arXiv:2512.02189` — *Microbenchmarking Blackwell* | `CC-BY-4.0` | `hw_architecture_theory` | Deep Blackwell instruction latency, throughput & cache measurements | NVIDIA `sm_100`, `cuda`, `ptx` | SFT Docs | Low |
| `paper-analytical-gpu-perf-modeling` | `arXiv:2605.04178` — *Analytical Perf Modeling Across Modern GPUs* | `CC-BY-4.0` | `hw_architecture_theory` | Cross-vendor AMD CDNA3 + NVIDIA Blackwell analytical roofline modeling | AMD CDNA3 + NVIDIA | SFT Docs | Low |

### 2.4 Technical Articles, Open Books & Official Open Docs (`tier4_literature`, 9: 1 `technical_article` + 8 `open_docs_or_book`)

| ID | Source, Kind & Pinned SHA | Verified SPDX | `corpus_role` | Why Included | Hardware / DSL | Stage | Contam. Risk |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :---: |
| `siboehm-sgemm-cuda` | `siboehm/SGEMM_CUDA` (`technical_article`) `@ 5a7dcc513d` | `MIT` | `optimization_evolution_diffs` | Iconic 10-step CUDA SGEMM optimization worklog (naive → SMEM → 2D blocktiling → warptiling) | NVIDIA `cuda` | SFT Diffs/Docs | Low |
| `modal-gpu-glossary` | `modal-labs/gpu-glossary` (`open_docs_or_book`) `@ 9597497a3d` | `CC-BY-4.0` (prose) / `MIT` (tooling) | `hw_architecture_theory` | Hyperlinked glossary of SMs, warps, Tensor Cores, PTX, SASS & memory hierarchy | NVIDIA `cuda`, `ptx` | SFT Docs | Low |
| `gpu-parallel-book` | `arpanpathak/gpu-parallel-book` (`open_docs_or_book`) `@ c3c340e4ed` | `MIT` | `hw_architecture_theory` | Open CUDA/GPU parallel programming textbook covering warps, SMs, reductions, scans & GEMM | NVIDIA `cuda` | SFT Docs | Low |
| `rocm-docs` | `ROCm/rocm-docs` (`open_docs_or_book`) `@ ec16c51249` | `MIT` | `hw_architecture_theory` | Official AMD ROCm/HIP architecture & performance optimization documentation | AMD `hip`, `rocm` | SFT Docs | Low |
| `khronos-opencl-guide` | `KhronosGroup/OpenCL-Guide` (`open_docs_or_book`) `@ 1269ba618e` | `CC-BY-4.0` | `legacy_gpu_and_cpu_simd` | Official Khronos OpenCL developer guide for cross-vendor & legacy GPUs | `opencl` | SFT Docs | Low |
| `llvm-gpu-mlir-docs` | `llvm/llvm-project` docs subset (`open_docs_or_book`) `@ 7c3d7ba8e1` | `Apache-2.0` (LLVM-exception) | `compiler_dsl_lowering` | Scoped strictly to `llvm/docs/NVPTXUsage.rst`, `AMDGPUUsage.rst`, and `mlir/docs/`; exclude `third-party/` | `ptx`, `rocm`, `mlir` | SFT Docs | Low |
| `axdsl-community-tutorial` | `AXERA-TECH/axdsl-community-tutorial` (`open_docs_or_book`) `@ e1199880b7` | `BSD-3-Clause` | `compiler_dsl_lowering` | AX8860 NPU Python Kernel DSL (AXDSL) tutorial (`@ax.builder` Graph IR, DDR/OCM tiling, PYRUN/CRUN/BRUN) | Edge NPU `axdsl` | SFT Docs, SFT | Low |
| `pulsar2-docs` | `AXERA-TECH/pulsar2-docs` (`open_docs_or_book`) `@ 99daff6b5f` | `BSD-3-Clause` | `compiler_dsl_lowering` | Official Pulsar2 toolchain & Axera Neutron NPU docs (Chinese; GitHub source replaces All-Rights-Reserved RTD site) | Edge NPU `axdsl` | SFT Docs | Low |
| `pulsar2-docs-en` | `AXERA-TECH/pulsar2-docs-en` (`open_docs_or_book`) `@ 83fa86a48e` | `BSD-3-Clause` | `compiler_dsl_lowering` | Official English Pulsar2 toolchain & Axera NPU manual (GitHub source replaces All-Rights-Reserved RTD site) | Edge NPU `axdsl` | SFT Docs | Low |

### 2.5 Interactive GPU/Triton Courses & Puzzles (`course_or_puzzle` · `tier4_literature`, 3)

| ID | Source & Pinned SHA | Verified SPDX | `corpus_role` | Why Included | Hardware / DSL | Stage | Contam. Risk |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :---: |
| `gpu-puzzles` | `srush/GPU-Puzzles` `@ b3c4b237d7` | `MIT` | `hw_architecture_theory` | Progressive hands-on GPU indexing, shared memory & tiling puzzles with tests | NVIDIA `cuda` | SFT, RLVR seed | Low |
| `triton-puzzles` | `gpu-mode/Triton-Puzzles` `@ 4d794abed0` | `Apache-2.0` | `production_kernels` | Progressive Triton kernel puzzles with unit-tested reference solutions (live-corrected from `MIT` → `Apache-2.0`) | NVIDIA `triton` | SFT, RLVR seed | Low |
| `gpumode-lectures` | `gpu-mode/lectures` `@ 77a8df4188` | `Apache-2.0` | `hw_architecture_theory` | GPU MODE community lecture code & slides (CUDA, Triton, profiling, quantization) | Multi `cuda`, `triton` | SFT Docs | Low |

### 2.6 Community Intake (`call_for_data` · `tier2_community`, 1)

| ID | Source | Verified SPDX | `corpus_role` | Why Included | Hardware / DSL | Stage | Contam. Risk |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :---: |
| `call-for-data-community` | `local://~/github/call-for-data-app/exports` | Per-row allowlist (`Apache-2.0` default) | `debugging_and_agent_traces` | Consented community kernel pairs, profiler traces, legacy hardware recipes & multi-turn agent trajectories | All target DSLs (incl. `sycl`, `xpu`, `axdsl`) & HW | SFT, Diffs, RLVR | Low (decontaminated in Phase 05) |

---

## 3. Pilot Queue (`enabled: false` in `sources.yaml` — Pending Audit, 12 Sources)

These live-verified permissive candidates are registered with `enabled: false` until their specific subdirectory license audit, strict include-glob scoping, wheel-extraction filter, or benchmark decontamination check is completed before Phase 04 extraction:

| ID | Source, Kind & Pinned SHA | Verified SPDX | `corpus_role` | Gate Required Before Enabling |
| :--- | :--- | :--- | :--- | :--- |
| `nvidia-tensorrt-llm` | `NVIDIA/TensorRT-LLM` (`github_repo`) `@ 3b79ec91b8` | `Apache-2.0` | `serving_and_quantization` | Audit & exclude `3rdparty/` headers and any non-allowlisted vendor blobs |
| `bitsandbytes` | `bitsandbytes-foundation/bitsandbytes` (`github_repo`) `@ be0de797e4` | `MIT` | `serving_and_quantization` | Run per-file SPDX header check across `csrc/` CUDA/ROCm subdirs |
| `apache-tvm` | `apache/tvm` (`github_repo`) `@ 958f45a7eb` | `Apache-2.0` | `compiler_dsl_lowering` | Exclude `3rdparty/` & scope include-globs strictly to tensor schedule / GPU+CPU codegen dirs |
| `iree` | `iree-org/iree` (`github_repo`) `@ ac2d0966a3` | `Apache-2.0` (LLVM-exception) | `compiler_dsl_lowering` | Exclude `third_party/`, `build_tools/third_party/`, `tests/external/` & scope to MLIR lowering passes |
| `rocm-libraries` | `ROCm/rocm-libraries` (`github_repo`) `@ 16d430b49e` | Per-subdir `MIT` (no root LICENSE; 85 nested) | `production_kernels` | Per-subfolder license audit (`projects/hipblaslt`, `rocPRIM`, `rocBLAS` only) |
| `amd-kernel-vault` | `AMD-AGI/AMDKernelVault` (`github_repo`) `@ d678cfcb32` | `Apache-2.0` (6 nested licenses) | `production_kernels` | Audit nested `rl/` subdirs & verify zero overlap with KernelBench/TritonBench tasks |
| `makora-triton-gpu-latency` | `makora-ai/triton-gpu-latency` (`hf_dataset`) `@ 3b30911350` | `Apache-2.0` | `production_kernels` | **Med-High contam. check:** decontaminate ~600k rows vs KernelBench & TritonBench |
| `edwixx-triton-code-dataset` | `edwixx/triton-code-dataset` (`hf_dataset`) `@ db676b9d40` | `MIT` | `production_kernels` | Audit upstream `PROVENANCE.md` row licenses & decontaminate vs TritonBench/KernelBench |
| `bigcode-commitpackft` | `bigcode/commitpackft` (`hf_dataset`) `@ fc56fe33c0` | `MIT` | `optimization_evolution_diffs` | Filter strictly to CUDA/C++/C/Triton/MLIR kernel & perf commits |
| `khronos-vulkan-docs` | `KhronosGroup/Vulkan-Docs` (`open_docs_or_book`) `@ d4e43a045c` | `CC-BY-4.0` / `Apache-2.0` | `legacy_gpu_and_cpu_simd` | Restrict extractor strictly to AsciiDoc (`CC-BY-4.0`) + XML (`Apache-2.0`); exclude `LicenseRef-KhronosSpecCopyright.adoc` rendered spec |
| `axera-pulsar2-wheels` | `AXERA-TECH/Pulsar2` `tree/main/9.0` (`hf_dataset` — HF model repo) `@ 48f15828d8` | `BSD-3-Clause` | `compiler_dsl_lowering` | Build pure-Python `.py` wheel extractor scoped strictly to `ax_kernels-0.1.0-py3-none-any.whl`, `sgl_kernel_axera-0.1.0-py3-none-any.whl`, `sglang_axera-0.5.18-py3-none-any.whl` (exclude compiled binaries & multi-GB `.tar.gz` archives) |
| `intel-llvm-sycl` | `intel/llvm` branch `sycl` (`github_repo`) `@ f6ba891684` | `Apache-2.0` (LLVM-exception) | `compiler_dsl_lowering` | 201k-file LLVM fork; define strict include-globs scoped solely to `sycl/doc/` and `sycl/include/` (exclude `sycl/test-e2e/` & `third-party/`) |

---

## 4. Rejected / Reference-Only Ledger (NEVER Scrape — 27 Entries)

Every candidate below was evaluated and **excluded from scraping** for license compliance, benchmark contamination, archived/security risks, or unverified text licensing. Keep this ledger intact so future scouting passes do not re-propose them.

| Candidate | Medium | Verified Status / Reason | Permitted Use |
| :--- | :--- | :--- | :--- |
| `GPUMODE/KernelBook` (`@ b76504d85f`) | `hf_dataset` | **License:** June 9 Researcher Reciprocity License (Open RAIL-D, `card_license: other` — outside 6-license allowlist) | Reference / Revisit only via ADR |
| `gpu-mode/reference-kernels` | `github_repo` | **License:** June 9 Researcher Reciprocity License (Open RAIL-D) | Reference only |
| `flashinfer-ai/flashinfer-trace` (`@ da915083d4`) | `hf_dataset` | **Contamination (CRITICAL):** Official benchmark dataset for FlashInfer-Bench (`Apache-2.0`) | **Eval & Decontamination Index only** |
| `SakanaAI/AI-CUDA-Engineer-Archive` | `hf_dataset` | **Contamination (CRITICAL):** `CC-BY-4.0`, but generated directly on KernelBench tasks | Never scrape |
| `arXiv:2502.10517` (*KernelBench*) | `arxiv_paper` | **Contamination (HIGH):** `CC-BY-4.0`, contains KernelBench task specs | Cite in `paper/references.bib` only |
| `arXiv:2507.11948` (*Kevin-32B*) | `arxiv_paper` | **Contamination (HIGH):** `CC-BY-4.0`, discusses KernelBench task specifics | Cite in `paper/references.bib` only |
| `TandemLLM/TandemEngine` (`@ 429522324d`) | `github_repo` | **License (Live-Verified 2026-12-02):** `AGPL-3.0-only` (dual commercial — copyleft automatic reject) | Never scrape |
| `primeintellect.ai/blog/fused-load-balancing-mega-moe` | `technical_article` | **License (Live-Verified 2026-12-02):** `All rights reserved` website footer | Human reference only (companion `Apache-2.0` repo `PrimeIntellect-ai/prime-rl` adopted in Section 2.1) |
| `arXiv:2610.02185` (*Decoding Looped Transformers Better for (Almost) Free* — **LoopCD**) | `arxiv_paper` | **License (Live-Verified 2026-12-02):** `arXiv-nonexclusive-1.0` (not `CC-BY-4.0`) | Cite in `paper/references.bib` & evaluate LoopCD decoding technique on `Inkling-2-Mini` |
| `pulsar2-docs.readthedocs.io` rendered RTD site | `open_docs_or_book` | **License (Live-Verified 2026-12-02):** `All rights reserved` / `Copyright 2026, AXERA Semiconductor Co` HTML footer | Never scrape RTD site (use `BSD-3-Clause` GitHub repos `AXERA-TECH/pulsar2-docs` & `pulsar2-docs-en` in Section 2.4) |
| `intel/intel-extension-for-pytorch` (`@ 6d3ba89cf9`) | `github_repo` | **Archived / Security Risk (Live-Verified 2026-12-02):** `Apache-2.0`, but README explicitly declares `THIS PROJECT IS ARCHIVED` with known security issues | Never scrape (replaced by active `intel/torch-xpu-ops` in Section 2.2) |
| `intel/ipex-llm` (`@ de6bce2713`) | `github_repo` | **Archived / Security & License Risk (Live-Verified 2026-12-02):** Root `Apache-2.0`, but README declares `THIS PROJECT IS ARCHIVED` with known security issues + 81 nested mixed/proprietary license notices | Never scrape (replaced by active `vllm-xpu-kernels`, `torch-xpu-ops`, `intel-xpu-backend-for-triton`) |
| `xlite-dev/LeetCUDA` | `github_repo` / book | **License:** `GPL-3.0` (copyleft — automatic reject) | Never scrape |
| `algorithmica-org/algorithmica` (*Algorithms for Modern Hardware*) | Web Book | **License:** `CC-BY-SA-4.0` (share-alike — automatic reject) | Human reference only |
| `arXiv:2501.01005` (*FlashInfer* paper) | `arxiv_paper` | **License:** `CC-BY-SA-4.0` (share-alike; keep `flashinfer-ai/flashinfer` `Apache-2.0` code repo only) | Cite in `paper/references.bib` only |
| `arXiv:2312.07104` (*SGLang*) | `arxiv_paper` | **License:** arXiv perpetual non-exclusive (not `CC-BY-4.0`) | Cite only |
| `arXiv:2402.13499` (*Dissecting Nvidia Hopper*) | `arxiv_paper` | **License:** arXiv perpetual non-exclusive (not `CC-BY-4.0`) | Cite only |
| `arXiv:2412.19437` (*DeepSeek-V3 Technical Report*) | `arxiv_paper` | **License:** arXiv perpetual non-exclusive (not `CC-BY-4.0`) | Cite only |
| `arXiv:2306.00978` (*AWQ*) | `arxiv_paper` | **License:** arXiv perpetual non-exclusive (not `CC-BY-4.0`) | Cite only |
| `arXiv:2503.14476` (*DAPO*) | `arxiv_paper` | **License:** arXiv perpetual non-exclusive (not `CC-BY-4.0`) | Cite only |
| `arXiv:2503.20783` (*Dr. GRPO*) | `arxiv_paper` | **Domain Scope (`defer`):** Verified `CC-BY-4.0`, but covers RL algorithm theory rather than GPU kernels | Cite in `paper/references.bib` only |
| `NVIDIA/AutoFA` | `github_repo` | **Tooling Scope (Not a Kernel Corpus):** Dual-licensed `Apache-2.0` (code) + `CC-BY-4.0` (docs/prompts/skills); eval/trace failure-analysis framework rather than kernel code | **Adopted as offline Phase 06–09 sidecar** (`configs/eval/suite.yaml`) & cite in `paper/references.bib`; never scrape into training data (`ADR-0006`) |
| `arXiv:2410.20399` (*ThunderKittens* paper) | `arxiv_paper` | **Allowlist Boundary (`CC0-1.0`):** Public domain—strictly more permissive than `CC-BY-4.0`, deferred until `CC0-1.0` is formally added to `spdx_allowlist` via ADR | Cite / reconsider via ADR |
| `NVIDIA/cuda-samples` | `github_repo` | **License:** Proprietary NVIDIA Software License Agreement / CUDA EULA | Never scrape |
| NVIDIA *PTX ISA* & *CUDA C++ Programming Guide* | Vendor Docs | **License:** Proprietary NVIDIA EULA | Human reference only |
| *Programming Massively Parallel Processors (PMPP)* (Kirk & Hwu) | Commercial Book | **License:** All Rights Reserved | Human reference only |
| *Making Deep Learning Go Brrrr* (Horace He), `jax-ml/scaling-book`, HF *Ultra-Scale Playbook*, `ColfaxResearch` blog posts | Articles / Books | **License (`UNVERIFIED`):** Pending Wave 3 live verification of raw repo/site licenses | Human reference only unless SPDX text license verified |

---

## 5. Wave 3 Deep-Dive Pending Queue (Scouts Running)

All Wave 1+2 sources (initial registry + maintainer-submitted batch + Volta `sm_70` & Intel Arc B70 gap-fills) have been live-verified and promoted/piloted/rejected above.

Parallel **Wave 3 Deep-Dive Scouts** are currently executing live Git/HTTP/HF/OpenAlex/Crossref/OpenReview audits across four expansion tracks—nothing below is promoted to `configs/scraping/sources.yaml` until independent verification passes:

1. **Inference Engines & Quantization Runtimes (`scout-engines`):** Rust/Zig/C++ engines, distributed KV-cache/MoE/speculative serving stacks, and low-bit quantization runtimes.
2. **Kernel Libraries, Compiler/Tile DSLs & Permissive HF Datasets (`scout-kernels`):** Standalone attention/SSM/MoE/collective libraries, multi-vendor (AMD/Intel/Apple/ARM/Vulkan/legacy NVIDIA) kernels, compilers, and decontaminated HF datasets.
3. **CC-BY-4.0 Papers & Alternate-Venue License Recovery (`scout-papers`):** Recovering official `CC-BY-4.0` publications for non-CC-BY arXiv preprints plus discovering new verified `CC-BY-4.0` GPU/compiler/serving papers.
4. **Open Technical Articles, Books, Courses & ISA Specs (`scout-docs-courses`):** Live-verifying engineering blogs, university GPU/systems courses, open textbooks, hardware specs, and any needed `source_type` taxonomy extensions.

---

## 6. How to Review & Revise This Catalog

1. **Drop or pause an active source:** Flip `enabled: false` in `configs/scraping/sources.yaml` and move the row to Section 3 or Section 4 with a short rationale.
2. **Promote a `pilot` source:** Complete its subdir license, include-glob, wheel-extractor, or contamination check, record exclude-globs in `notes:`, set `enabled: true` in `configs/scraping/sources.yaml`, and move the row to Section 2.
3. **Add a newly discovered source or medium:** Run `colonel-research-scout` to verify live raw SPDX + pinned SHA + contamination; if a new `source_type` is needed, sync `schemas/provenance_record.schema.json`, `.agents/skills/colonel-research-scout/references/spdx-and-provenance.md`, `configs/scraping/sources.yaml`, and `tests/test_schemas_and_configs.py`, then validate with `PYTHONPATH=src python3 -m the_colonel scrape --dry-run` and `bash scripts/check.sh`.
