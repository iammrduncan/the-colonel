"""OSAID 1.0 release readiness pre-flight auditor for Hugging Face publishing."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from the_colonel.config import find_repo_root, load_yaml
from the_colonel.data_prep.pipeline import validate_pipeline_plan


@dataclass(frozen=True)
class AuditItem:
    """Single OSAID 1.0 / Hugging Face release readiness check."""

    check: str
    passed: bool
    detail: str


def audit_osaid_readiness(repo_root: Path | None = None) -> dict[str, Any]:
    """Audit repository compliance with OSAID 1.0 and public Hugging Face publishing rules."""
    root = repo_root or find_repo_root()
    items: list[AuditItem] = []

    license_path = root / "LICENSE"
    has_apache = license_path.is_file() and "Apache License" in license_path.read_text(
        encoding="utf-8", errors="ignore"
    )
    items.append(
        AuditItem(
            "open_code_license_apache_2",
            has_apache,
            "LICENSE contains Apache-2.0 text" if has_apache else "Missing Apache-2.0 LICENSE",
        )
    )

    pub_path = root / "configs" / "publishing" / "huggingface.yaml"
    pub_cfg: dict[str, Any] = {}
    if pub_path.is_file():
        pub_cfg = load_yaml(pub_path)
        all_ds_public = all(
            d.get("public") is True and d.get("croissant_enabled") is True
            for d in pub_cfg.get("datasets", [])
        )
        all_models_apache = all(
            m.get("public") is True
            and m.get("license") == "Apache-2.0"
            and m.get("include_model_index") is True
            for m in pub_cfg.get("models", [])
        )
        ds_count = len(pub_cfg.get("datasets", []))
        mdl_count = len(pub_cfg.get("models", []))
        items.append(
            AuditItem(
                "hf_datasets_public_and_croissant",
                bool(pub_cfg.get("datasets")) and all_ds_public and pub_cfg.get("private") is False,
                f"{ds_count} public dataset repos configured with Croissant metadata",
            )
        )
        items.append(
            AuditItem(
                "hf_models_apache_and_model_index",
                bool(pub_cfg.get("models")) and all_models_apache,
                f"{mdl_count} Apache-2.0 model repos configured with model-index",
            )
        )
    else:
        items.append(
            AuditItem(
                "hf_publishing_config",
                False,
                "Missing configs/publishing/huggingface.yaml",
            )
        )

    pipeline_path = root / "configs" / "data_prep" / "pipeline.yaml"
    if pipeline_path.is_file():
        p_errors = validate_pipeline_plan(load_yaml(pipeline_path), repo_root=root)
        items.append(
            AuditItem(
                "data_prep_license_and_decontamination",
                len(p_errors) == 0,
                "license_gate + decontamination verified" if not p_errors else "; ".join(p_errors),
            )
        )
    else:
        items.append(
            AuditItem(
                "data_prep_license_and_decontamination",
                False,
                "Missing pipeline.yaml",
            )
        )

    sft_ok = (root / "configs" / "training" / "sft_baseline.yaml").is_file()
    rlvr_ok = (root / "configs" / "training" / "rlvr_grpo.yaml").is_file()
    train_detail = (
        "sft_baseline.yaml & rlvr_grpo.yaml present"
        if (sft_ok and rlvr_ok)
        else "Missing training configs"
    )
    items.append(AuditItem("public_training_configs_and_seeds", sft_ok and rlvr_ok, train_detail))

    sandbox_path = root / "configs" / "sandbox" / "verifier.yaml"
    sandbox_ok = (
        sandbox_path.is_file()
        and load_yaml(sandbox_path).get("isolation", {}).get("network_mode") == "none"
    )
    sandbox_detail = (
        "verifier.yaml enforces network_mode=none"
        if sandbox_ok
        else "Verifier policy missing or non-isolated"
    )
    items.append(AuditItem("disaggregated_offline_verifier_policy", sandbox_ok, sandbox_detail))

    prov_ok = (root / "schemas" / "provenance_record.schema.json").is_file()
    prov_detail = (
        "schemas/provenance_record.schema.json present"
        if prov_ok
        else "Missing provenance schema"
    )
    items.append(AuditItem("row_level_provenance_schema", prov_ok, prov_detail))

    paper_ok = (root / "paper" / "main.tex").is_file() and (
        root / "paper" / "scripts" / "export_tables.py"
    ).is_file()
    items.append(
        AuditItem(
            "reproducible_paper_artifacts",
            paper_ok,
            "paper/main.tex & export_tables.py present" if paper_ok else "Missing paper scaffold",
        )
    )

    namespace = str(pub_cfg.get("namespace", "TBD"))
    passed = all(i.passed for i in items)
    return {
        "osaid_version": "1.0",
        "namespace": namespace,
        "namespace_note": str(pub_cfg.get("namespace_note", "")),
        "datasets": pub_cfg.get("datasets", []),
        "models": pub_cfg.get("models", []),
        "checks": items,
        "passed": passed,
    }


def format_osaid_audit(audit: dict[str, Any]) -> str:
    """Render OSAID 1.0 audit and Hugging Face publishing matrix as Markdown."""
    lines = [
        f"### OSAID {audit['osaid_version']} & Hugging Face Publishing Readiness: "
        f"{'PASS' if audit['passed'] else 'FAIL'}",
        "",
        f"- **Target HF Namespace**: `{audit['namespace']}` ({audit['namespace_note']})",
        "",
        "#### Compliance Checks",
        "",
    ]
    for item in audit["checks"]:
        badge = "PASS" if item.passed else "FAIL"
        lines.append(f"- [{badge}] `{item.check}` — {item.detail}")

    lines.extend(
        [
            "",
            "#### Planned Public Hugging Face Repositories",
            "",
            "| Kind | ID | Repo ID | Stage | Public |",
            "|---|---|---|---|---|",
        ]
    )
    for ds in audit["datasets"]:
        lines.append(
            f"| dataset | `{ds['id']}` | `{ds['repo_id']}` | "
            f"`{ds.get('stage', '')}` | `{ds.get('public')}` |"
        )
    for mdl in audit["models"]:
        lines.append(
            f"| model | `{mdl['id']}` | `{mdl['repo_id']}` | "
            f"`{mdl.get('stage', '')}` | `{mdl.get('public')}` |"
        )
    return "\n".join(lines)
