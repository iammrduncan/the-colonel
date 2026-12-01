# Technical Paper (`paper/`)

Reproducible arXiv-ready LaTeX scaffold for **The Colonel: Open-Source Post-Training for GPU Kernel and Inference Optimization**.

## Files

- [`main.tex`](main.tex): Paper manuscript skeleton mirroring the 11-phase research and engineering lifecycle.
- [`references.bib`](references.bib): Core bibliography covering KernelBench, Triton, FlashAttention-2/3, vLLM, SGLang, DeepSeekMath/GRPO, CUTLASS, and FlashInfer.
- [`scripts/export_tables.py`](scripts/export_tables.py): Deterministic generator converting validated `benchmark_result` JSON files into `booktabs` LaTeX tables (`tables/benchmark_comparison.tex`).

## Generating Tables from Benchmark Artifacts

```bash
PYTHONPATH=src python3 paper/scripts/export_tables.py \
  --baseline results/examples/baseline_sample.json \
  --candidate results/examples/post_trained_sample.json \
  --out paper/tables/benchmark_comparison.tex
```

> **Note**: Generated tables from `results/examples/*.json` are explicitly watermarked as synthetic fixtures. Replace inputs with real constant-harness artifacts from `results/runs/` before submission.
