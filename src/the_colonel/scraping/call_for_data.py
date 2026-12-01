"""Ingestion validator and provenance normalizer for ``call-for-data-app`` exports."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from the_colonel.config import find_repo_root, get_spdx_allowlist
from the_colonel.schemas import validate_instance
from the_colonel.scraping.spdx import is_allowed_spdx


def load_submissions(path: Path) -> list[dict[str, Any]]:
    """Load one or more submissions from a JSON object, JSON array, or JSONL file."""
    raw_text = path.read_text(encoding="utf-8").strip()
    if not raw_text:
        return []

    if path.suffix.lower() == ".jsonl":
        records: list[dict[str, Any]] = []
        for line_no, line in enumerate(raw_text.splitlines(), start=1):
            stripped = line.strip()
            if not stripped:
                continue
            item = json.loads(stripped)
            if not isinstance(item, dict):
                raise ValueError(f"{path}:{line_no}: expected JSON object per JSONL line")
            records.append(item)
        return records

    parsed = json.loads(raw_text)
    if isinstance(parsed, dict):
        return [parsed]
    if isinstance(parsed, list):
        if not all(isinstance(item, dict) for item in parsed):
            raise ValueError(f"{path}: JSON array must contain only objects")
        return parsed
    raise ValueError(f"{path}: expected JSON object, JSON array, or JSONL")


def validate_submission(
    record: dict[str, Any],
    *,
    allowlist: Iterable[str] | None = None,
    repo_root: Path | None = None,
) -> list[str]:
    """Validate a single ``call-for-data-app`` submission against schema and SPDX allowlist."""
    root = repo_root or find_repo_root()
    errors = validate_instance(record, "call_for_data_submission", repo_root=root)

    allowed = tuple(allowlist) if allowlist is not None else get_spdx_allowlist(root)
    spdx = record.get("spdx_license")
    if not is_allowed_spdx(spdx if isinstance(spdx, str) else None, allowed):
        errors.append(
            f"spdx_license '{spdx}' is not in the project allowlist {list(allowed)}"
        )
    return errors


def submission_to_provenance(
    record: dict[str, Any],
    *,
    collected_at: str | None = None,
    decontaminated: bool = False,
) -> dict[str, Any]:
    """Normalize a validated ``call-for-data-app`` submission into ``provenance_record`` format."""
    canonical_payload = json.dumps(record.get("payload", {}), sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(canonical_payload.encode("utf-8")).hexdigest()
    prov = record.get("provenance", {})
    hw = record.get("target_hardware", {})
    timestamp = collected_at or datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

    hardware_tags = [
        tag
        for tag in (hw.get("sm_arch"), hw.get("gpu_model"))
        if isinstance(tag, str) and tag.strip()
    ]

    return {
        "record_id": f"cfd:{record['id']}",
        "source_type": "call_for_data",
        "source_uri": str(prov.get("source_uri", f"call-for-data://{record['id']}")),
        "repo": str(prov.get("repo") or "call-for-data-app/community"),
        "commit_sha": str(prov.get("commit_sha") or "n/a"),
        "file_path": str(prov.get("file_path") or f"submissions/{record['id']}.json"),
        "spdx_license": str(record["spdx_license"]),
        "source_tier": "tier2_community",
        "collected_at": timestamp,
        "content_sha256": digest,
        "decontaminated": bool(decontaminated),
        "target_dsl": str(record["target_dsl"]),
        "hardware_tags": hardware_tags,
    }


def ingest_file(
    path: Path,
    *,
    allowlist: Iterable[str] | None = None,
    repo_root: Path | None = None,
) -> dict[str, Any]:
    """Validate and normalize all submissions in a JSON/JSONL file."""
    root = repo_root or find_repo_root()
    submissions = load_submissions(path)
    provenance_records: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []

    for idx, sub in enumerate(submissions):
        sub_errors = validate_submission(sub, allowlist=allowlist, repo_root=root)
        if sub_errors:
            errors.append(
                {
                    "index": idx,
                    "id": sub.get("id", f"row-{idx}"),
                    "errors": sub_errors,
                }
            )
            continue
        prov = submission_to_provenance(sub)
        prov_errors = validate_instance(prov, "provenance_record", repo_root=root)
        if prov_errors:
            errors.append(
                {
                    "index": idx,
                    "id": sub.get("id", f"row-{idx}"),
                    "errors": prov_errors,
                }
            )
            continue
        provenance_records.append(prov)

    return {
        "path": str(path),
        "total": len(submissions),
        "accepted": len(provenance_records),
        "rejected": len(errors),
        "provenance_records": provenance_records,
        "errors": errors,
    }
