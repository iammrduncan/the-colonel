"""Repository root discovery, YAML configuration loading, and config validation."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

REQUIRED_CONFIG_KEYS: dict[str, tuple[str, ...]] = {
    "configs/project.yaml": (
        "project",
        "huggingface",
        "spdx_allowlist",
        "target_hardware_tiers",
        "decontamination_benchmarks",
    ),
    "configs/scraping/sources.yaml": ("version", "sources"),
    "configs/data_prep/pipeline.yaml": ("version", "stages"),
    "configs/training/sft_baseline.yaml": (
        "run_name",
        "stage",
        "framework",
        "algorithm",
        "model",
        "data",
        "optimization",
        "distributed",
    ),
    "configs/training/rlvr_grpo.yaml": (
        "run_name",
        "stage",
        "framework",
        "algorithm",
        "model",
        "data",
        "rlvr",
        "reward",
        "distributed",
        "sandbox_config_ref",
    ),
    "configs/sandbox/verifier.yaml": (
        "version",
        "isolation",
        "static_analysis",
        "correctness",
        "timing",
    ),
    "configs/eval/suite.yaml": (
        "version",
        "kernel_suites",
        "serving_suites",
        "regression_guardrails",
        "gate_policy",
    ),
    "configs/publishing/huggingface.yaml": (
        "version",
        "namespace",
        "license",
        "datasets",
        "models",
        "osaid_checklist",
    ),
}


def find_repo_root(start: Path | None = None) -> Path:
    """Locate the repository root containing ``configs/project.yaml`` or ``pyproject.toml``."""
    candidates: list[Path] = []
    if start is not None:
        candidates.append(start.resolve())
    candidates.append(Path.cwd().resolve())
    candidates.append(Path(__file__).resolve().parents[2])

    for base in candidates:
        for current in (base, *base.parents):
            if (current / "configs" / "project.yaml").is_file() or (
                current / "pyproject.toml"
            ).is_file():
                return current
    return Path.cwd().resolve()


def load_yaml(path: Path) -> dict[str, Any]:
    """Load a YAML file and verify its top-level document is a mapping."""
    with path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"Expected YAML mapping at top level of {path}, got {type(data).__name__}")
    return data


def load_project_config(repo_root: Path | None = None) -> dict[str, Any]:
    """Load ``configs/project.yaml``."""
    root = repo_root or find_repo_root()
    return load_yaml(root / "configs" / "project.yaml")


def get_spdx_allowlist(repo_root: Path | None = None) -> tuple[str, ...]:
    """Return the configured SPDX license allowlist from ``configs/project.yaml``."""
    cfg = load_project_config(repo_root)
    raw = cfg.get("spdx_allowlist", [])
    if not isinstance(raw, list) or not all(isinstance(x, str) for x in raw):
        raise ValueError("configs/project.yaml: 'spdx_allowlist' must be a list of SPDX strings")
    return tuple(raw)


def validate_all_configs(repo_root: Path | None = None) -> list[str]:
    """Validate all YAML files under ``configs/`` for syntax, keys, and policy invariants."""
    root = repo_root or find_repo_root()
    configs_dir = root / "configs"
    errors: list[str] = []

    if not configs_dir.is_dir():
        return [f"Missing configs directory: {configs_dir}"]

    yaml_files = sorted(configs_dir.rglob("*.yaml"))
    if not yaml_files:
        return [f"No YAML config files found under {configs_dir}"]

    loaded: dict[str, dict[str, Any]] = {}
    for path in yaml_files:
        rel = path.relative_to(root).as_posix()
        try:
            data = load_yaml(path)
            loaded[rel] = data
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{rel}: failed to parse YAML ({exc})")
            continue

        expected_keys = REQUIRED_CONFIG_KEYS.get(rel, ())
        for key in expected_keys:
            if key not in data:
                errors.append(f"{rel}: missing required top-level key '{key}'")

    for required_rel in REQUIRED_CONFIG_KEYS:
        if required_rel not in loaded and not (root / required_rel).is_file():
            errors.append(f"Missing required config file: {required_rel}")

    # Cross-config policy checks
    project_cfg = loaded.get("configs/project.yaml")
    sources_cfg = loaded.get("configs/scraping/sources.yaml")
    if project_cfg and sources_cfg:
        allowlist = set(project_cfg.get("spdx_allowlist", []))
        sources = sources_cfg.get("sources", [])
        if not isinstance(sources, list):
            errors.append("configs/scraping/sources.yaml: 'sources' must be a list")
        else:
            seen_ids: set[str] = set()
            for idx, src in enumerate(sources):
                if not isinstance(src, dict):
                    errors.append(f"configs/scraping/sources.yaml: source[{idx}] must be a mapping")
                    continue
                sid = str(src.get("id", f"index-{idx}"))
                if sid in seen_ids:
                    errors.append(f"configs/scraping/sources.yaml: duplicate source id '{sid}'")
                seen_ids.add(sid)
                for req in ("id", "kind", "url", "spdx_license", "tier", "enabled"):
                    if req not in src:
                        errors.append(
                            f"configs/scraping/sources.yaml: source '{sid}' missing '{req}'"
                        )
                if src.get("enabled") and src.get("spdx_license") not in allowlist:
                    errors.append(
                        f"configs/scraping/sources.yaml: enabled source '{sid}' has disallowed "
                        f"SPDX license '{src.get('spdx_license')}'"
                    )

    for train_rel in ("configs/training/sft_baseline.yaml", "configs/training/rlvr_grpo.yaml"):
        tcfg = loaded.get(train_rel)
        if tcfg and "sandbox_config_ref" in tcfg:
            ref = root / str(tcfg["sandbox_config_ref"])
            if not ref.is_file():
                errors.append(
                    f"{train_rel}: sandbox_config_ref '{tcfg['sandbox_config_ref']}' does not exist"
                )

    pub_cfg = loaded.get("configs/publishing/huggingface.yaml")
    if pub_cfg:
        if pub_cfg.get("private") is True:
            errors.append(
                "configs/publishing/huggingface.yaml: 'private' must be false "
                "(public-by-default ethos)"
            )
        for section in ("datasets", "models"):
            entries = pub_cfg.get(section, [])
            if not isinstance(entries, list) or not entries:
                errors.append(
                    f"configs/publishing/huggingface.yaml: '{section}' must be a non-empty list"
                )

    return errors
