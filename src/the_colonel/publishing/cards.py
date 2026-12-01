"""Hugging Face Model Card generator with structured ``model-index`` evaluation metadata."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import yaml


def render_model_card(
    repo_id: str,
    base_model: str,
    *,
    license_id: str = "apache-2.0",
    datasets: Iterable[str] = (),
    benchmark_results: Iterable[dict[str, Any]] = (),
    summary: str = (
        "The Colonel is an open-source post-trained model specialized for GPU kernel "
        "and inference engine optimization across CUDA, Triton, CUTLASS/CuTe, vLLM, "
        "SGLang, and llama.cpp."
    ),
) -> str:
    """Render a Hugging Face Model Card with YAML frontmatter and ``model-index``."""
    results_entries: list[dict[str, Any]] = []
    for bench in benchmark_results:
        metrics_payload = []
        for metric_key, metric_val in bench.get("metrics", {}).items():
            if metric_val is not None:
                metrics_payload.append(
                    {
                        "name": metric_key,
                        "type": metric_key,
                        "value": metric_val,
                    }
                )
        if metrics_payload:
            results_entries.append(
                {
                    "task": {"type": "code-generation", "name": "GPU Kernel Optimization"},
                    "dataset": {"name": str(bench.get("suite", "unknown")), "type": "benchmark"},
                    "metrics": metrics_payload,
                }
            )

    frontmatter: dict[str, Any] = {
        "license": license_id.lower(),
        "base_model": base_model,
        "datasets": list(datasets),
        "language": ["en"],
        "pipeline_tag": "text-generation",
        "tags": [
            "gpu-kernels",
            "cuda",
            "triton",
            "inference-optimization",
            "rlvr",
            "osaid-1.0",
            "the-colonel",
        ],
    }
    if results_entries:
        frontmatter["model-index"] = [
            {
                "name": repo_id,
                "results": results_entries,
            }
        ]

    yaml_header = yaml.safe_dump(frontmatter, sort_keys=False).strip()
    lines = [
        "---",
        yaml_header,
        "---",
        "",
        f"# {repo_id}",
        "",
        summary.strip(),
        "",
        "## Model Lineage & Open-Source Compliance (OSAID 1.0)",
        "",
        f"- **Base Model**: `{base_model}`",
        f"- **License**: `{license_id}` (code, weights, configs, and provenance scripts)",
        "- **Source Repository**: "
        "[iammrduncan/the-colonel](https://github.com/iammrduncan/the-colonel)",
        "",
        "## Training Datasets",
        "",
    ]
    ds_list = list(datasets)
    if ds_list:
        for ds in ds_list:
            lines.append(f"- `{ds}`")
    else:
        lines.append("- See `configs/publishing/huggingface.yaml` for the public HF dataset suite.")

    lines.extend(
        [
            "",
            "## Reproducibility & Safety",
            "",
            "- All training corpora are SPDX-filtered, deduplicated, execution-verified, "
            "and decontaminated against held-out kernel and coding benchmarks.",
            "- Training recipes (`configs/training/`) and disaggregated sandbox verifier "
            "policy (`configs/sandbox/verifier.yaml`) are published alongside the weights.",
            "",
        ]
    )
    return "\n".join(lines)
