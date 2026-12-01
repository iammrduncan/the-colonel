"""SFT and multi-turn RLVR training recipe validator and GPU memory estimator."""

from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Any

from the_colonel.config import find_repo_root, get_spdx_allowlist, load_yaml
from the_colonel.scraping.spdx import is_allowed_spdx

_PARAM_RE = re.compile(r"(\d+(?:\.\d+)?)\s*[bB]\b")

VALID_FRAMEWORKS: frozenset[str] = frozenset(
    {
        "unsloth",
        "trl",
        "skyrl",
        "miles",
        "axolotl",
        "llama_factory",
        "verl",
        "prime_rl",
        "openrlhf",
    }
)
VALID_ALGORITHMS: frozenset[str] = frozenset(
    {"sft", "grpo", "dr_grpo", "dapo", "rloo", "async_grpo"}
)


def infer_param_billions(model_name: str, default: float = 8.0) -> float:
    """Infer parameter count (in billions) from a model identifier like ``Qwen/Qwen3-32B``."""
    match = _PARAM_RE.search(model_name)
    if match:
        return float(match.group(1))
    return default


def validate_training_recipe(
    recipe: dict[str, Any],
    repo_root: Path | None = None,
) -> list[str]:
    """Validate an SFT or RLVR YAML training recipe and its referenced sandbox config."""
    root = repo_root or find_repo_root()
    errors: list[str] = []

    for req in ("run_name", "stage", "framework", "algorithm", "model", "data", "distributed"):
        if req not in recipe:
            errors.append(f"training recipe missing required key '{req}'")

    stage = recipe.get("stage")
    if stage not in {"sft", "rlvr"}:
        errors.append(f"invalid stage '{stage}' (expected 'sft' or 'rlvr')")

    framework = recipe.get("framework")
    if framework not in VALID_FRAMEWORKS:
        errors.append(f"unsupported framework '{framework}'")

    algorithm = recipe.get("algorithm")
    if algorithm not in VALID_ALGORITHMS:
        errors.append(f"unsupported algorithm '{algorithm}'")

    model = recipe.get("model", {})
    if isinstance(model, dict):
        if not model.get("base_model"):
            errors.append("model.base_model must be set")
        lic = model.get("license")
        allowlist = get_spdx_allowlist(root)
        if lic and not is_allowed_spdx(str(lic), allowlist):
            errors.append(f"model.license '{lic}' is not in SPDX allowlist {list(allowlist)}")

    distributed = recipe.get("distributed", {})
    if isinstance(distributed, dict):
        if int(distributed.get("num_nodes", 0)) < 1:
            errors.append("distributed.num_nodes must be >= 1")
        if int(distributed.get("gpus_per_node", 0)) < 1:
            errors.append("distributed.gpus_per_node must be >= 1")

    sandbox_ref = recipe.get("sandbox_config_ref")
    if sandbox_ref:
        sandbox_path = root / str(sandbox_ref)
        if not sandbox_path.is_file():
            errors.append(f"sandbox_config_ref '{sandbox_ref}' does not exist")
        else:
            try:
                sandbox_cfg = load_yaml(sandbox_path)
                isolation = sandbox_cfg.get("isolation", {})
                if isolation.get("network_mode") != "none":
                    errors.append(
                        f"sandbox config '{sandbox_ref}' must enforce "
                        "isolation.network_mode == 'none'"
                    )
            except Exception as exc:  # noqa: BLE001
                errors.append(f"failed to load sandbox config '{sandbox_ref}': {exc}")
    elif stage == "rlvr":
        errors.append("RLVR recipe must declare 'sandbox_config_ref'")

    if stage == "sft":
        opt = recipe.get("optimization", {})
        if not isinstance(opt, dict) or float(opt.get("learning_rate", 0)) <= 0:
            errors.append("SFT recipe requires optimization.learning_rate > 0")
        data = recipe.get("data", {})
        if not isinstance(data, dict) or int(data.get("max_seq_len", 0)) < 1024:
            errors.append("SFT recipe requires data.max_seq_len >= 1024")

    if stage == "rlvr":
        rlvr = recipe.get("rlvr", {})
        if not isinstance(rlvr, dict):
            errors.append("RLVR recipe requires 'rlvr' mapping")
        else:
            if int(rlvr.get("group_size", 0)) < 2:
                errors.append("rlvr.group_size must be >= 2 for group-relative advantages")
            if int(rlvr.get("max_turns", 0)) < 1:
                errors.append("rlvr.max_turns must be >= 1")

        reward = recipe.get("reward", {})
        if not isinstance(reward, dict):
            errors.append("RLVR recipe requires 'reward' mapping")
        else:
            if float(reward.get("hack_penalty", 0)) >= 0:
                errors.append("reward.hack_penalty must be strictly negative")
            c_fail = float(reward.get("compile_fail", 0))
            c_pass = float(reward.get("compile_pass", 0))
            correct = float(reward.get("correct_pass", 0))
            if not (c_fail < c_pass < correct):
                errors.append(
                    "reward tiers must satisfy compile_fail < compile_pass < correct_pass"
                )

        if isinstance(distributed, dict):
            if not distributed.get("disaggregated_verifier", False):
                errors.append("RLVR recipe must set distributed.disaggregated_verifier: true")
            if int(distributed.get("verifier_gpus", 0)) < 1:
                errors.append("RLVR recipe must allocate distributed.verifier_gpus >= 1")

    return errors


def estimate_gpu_requirements(
    recipe: dict[str, Any],
    *,
    param_billions: float | None = None,
) -> dict[str, Any]:
    """Estimate training + verification GPU count and aggregate VRAM requirements."""
    model = recipe.get("model", {})
    base_model = str(model.get("base_model", "unknown"))
    if param_billions is not None:
        params_b = param_billions
    elif "total_params_b" in model:
        params_b = float(model["total_params_b"])
    else:
        params_b = infer_param_billions(base_model)
    stage = str(recipe.get("stage", "sft"))

    distributed = recipe.get("distributed", {})
    num_nodes = int(distributed.get("num_nodes", 1))
    gpus_per_node = int(distributed.get("gpus_per_node", 8))
    train_gpus = num_nodes * gpus_per_node
    verifier_gpus = int(distributed.get("verifier_gpus", 0)) if stage == "rlvr" else 0

    # Full BF16 FSDP2 footprint: ~18 GB/B-params (weights + grads + AdamW fp32 states).
    # LoRA/PEFT stores frozen base weights (~2 GB/B bf16) + small adapter states (~3.2 GB/B).
    # RLVR adds reference/vLLM rollout KV-cache overhead (~1.35x multiplier).
    peft = recipe.get("peft", {})
    is_peft = isinstance(peft, dict) and str(peft.get("method", "")).lower() in {"lora", "qlora"}
    base_bytes_per_param_gb = 3.2 if is_peft else 18.0
    bytes_per_param_gb = base_bytes_per_param_gb * (1.35 if stage == "rlvr" else 1.0)
    activation_multiplier = 1.25
    total_vram_gb = round(params_b * bytes_per_param_gb * activation_multiplier, 1)
    vram_per_train_gpu_gb = round(total_vram_gb / max(train_gpus, 1), 1)

    recommended_gpu_memory_gb = 80
    if vram_per_train_gpu_gb > 140:
        recommended_gpu_memory_gb = 192
    elif vram_per_train_gpu_gb > 80:
        recommended_gpu_memory_gb = 141
    elif vram_per_train_gpu_gb <= 40:
        recommended_gpu_memory_gb = 48

    return {
        "run_name": str(recipe.get("run_name", "unnamed")),
        "stage": stage,
        "base_model": base_model,
        "estimated_params_b": params_b,
        "training_gpus": train_gpus,
        "verifier_gpus": verifier_gpus,
        "total_gpus": train_gpus + verifier_gpus,
        "estimated_cluster_vram_gb": total_vram_gb,
        "estimated_vram_per_train_gpu_gb": vram_per_train_gpu_gb,
        "recommended_min_gpu_vram_gb": recommended_gpu_memory_gb,
        "min_80gb_gpus_required": max(1, math.ceil(total_vram_gb / 72.0)),
    }


def format_training_summary(recipe: dict[str, Any], estimate: dict[str, Any]) -> str:
    """Format a dry-run training execution plan summary."""
    gpu_model = recipe.get("distributed", {}).get("gpu_model", "unspecified")
    stage_desc = f"{estimate['stage']} ({recipe.get('framework')} / {recipe.get('algorithm')})"
    lines = [
        f"Run Name:      {estimate['run_name']}",
        f"Stage:         {stage_desc}",
        f"Base Model:    {estimate['base_model']} (~{estimate['estimated_params_b']}B params)",
        f"Train GPUs:    {estimate['training_gpus']} ({gpu_model})",
        f"Verifier GPUs: {estimate['verifier_gpus']}",
        f"Total GPUs:    {estimate['total_gpus']}",
        f"Est. VRAM:     {estimate['estimated_cluster_vram_gb']} GB cluster "
        f"({estimate['estimated_vram_per_train_gpu_gb']} GB/train GPU; "
        f"min {estimate['min_80gb_gpus_required']}x 80GB GPUs)",
        f"Sandbox Ref:   {recipe.get('sandbox_config_ref', 'n/a')}",
    ]
    return "\n".join(lines)
