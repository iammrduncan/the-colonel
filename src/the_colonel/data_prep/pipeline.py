"""Data preparation pipeline config loader and validator."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from the_colonel.config import find_repo_root, load_yaml

EXPECTED_REQUIRED_STAGES: tuple[str, ...] = (
    "license_gate",
    "exact_dedup",
    "decontamination",
    "hf_parquet_export",
)


def load_pipeline_plan(
    path: Path | None = None,
    repo_root: Path | None = None,
) -> dict[str, Any]:
    """Load ``configs/data_prep/pipeline.yaml``."""
    root = repo_root or find_repo_root()
    cfg_path = path if path is not None else (root / "configs" / "data_prep" / "pipeline.yaml")
    return load_yaml(cfg_path)


def validate_pipeline_plan(
    plan: dict[str, Any],
    repo_root: Path | None = None,
) -> list[str]:
    """Validate stage ordering, required safety gates, and referenced sandbox config."""
    root = repo_root or find_repo_root()
    errors: list[str] = []
    stages = plan.get("stages")
    if not isinstance(stages, list) or not stages:
        return ["pipeline.yaml: 'stages' must be a non-empty list"]

    stage_names: list[str] = []
    enabled_names: set[str] = set()
    for idx, stage in enumerate(stages):
        if not isinstance(stage, dict):
            errors.append(f"pipeline.yaml: stage[{idx}] must be a mapping")
            continue
        name = stage.get("name")
        if not isinstance(name, str) or not name.strip():
            errors.append(f"pipeline.yaml: stage[{idx}] missing non-empty 'name'")
            continue
        if name in stage_names:
            errors.append(f"pipeline.yaml: duplicate stage '{name}'")
        stage_names.append(name)
        if stage.get("enabled", True):
            enabled_names.add(name)

        params = stage.get("params", {})
        if isinstance(params, dict) and "sandbox_config" in params:
            ref = root / str(params["sandbox_config"])
            if not ref.is_file():
                errors.append(
                    f"pipeline.yaml: stage '{name}' references missing sandbox_config "
                    f"'{params['sandbox_config']}'"
                )

    for required in EXPECTED_REQUIRED_STAGES:
        if required not in enabled_names:
            errors.append(f"pipeline.yaml: mandatory safety stage '{required}' must be enabled")

    if "license_gate" in stage_names and stage_names[0] != "license_gate":
        errors.append("pipeline.yaml: 'license_gate' must run first before downstream transforms")

    if (
        "decontamination" in stage_names
        and "hf_parquet_export" in stage_names
        and stage_names.index("decontamination") > stage_names.index("hf_parquet_export")
    ):
        errors.append(
            "pipeline.yaml: 'decontamination' must run before 'hf_parquet_export'"
        )

    return errors


def format_pipeline_plan(plan: dict[str, Any]) -> str:
    """Format the pipeline stage plan as a Markdown table."""
    stages = plan.get("stages", [])
    lines = [
        "| Order | Stage | Enabled | Description |",
        "|---:|---|---|---|",
    ]
    for idx, stage in enumerate(stages, start=1):
        lines.append(
            f"| {idx} | `{stage.get('name', '?')}` | "
            f"{'yes' if stage.get('enabled', True) else 'no'} | "
            f"{stage.get('description', '')} |"
        )
    return "\n".join(lines)
