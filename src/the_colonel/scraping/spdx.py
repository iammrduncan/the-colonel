"""SPDX license allowlist validation utilities."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

DEFAULT_SPDX_ALLOWLIST: tuple[str, ...] = (
    "Apache-2.0",
    "MIT",
    "BSD-2-Clause",
    "BSD-3-Clause",
    "CC-BY-4.0",
    "NCSA",
)


def normalize_spdx(license_id: str) -> str:
    """Trim whitespace around an SPDX license identifier."""
    return license_id.strip()


def is_allowed_spdx(
    license_id: str | None,
    allowlist: Iterable[str] | None = None,
) -> bool:
    """Return True iff ``license_id`` is explicitly present in ``allowlist``."""
    if not license_id or not isinstance(license_id, str):
        return False
    allowed = {normalize_spdx(item) for item in (allowlist or DEFAULT_SPDX_ALLOWLIST)}
    return normalize_spdx(license_id) in allowed


def audit_licenses(
    records: Iterable[dict[str, Any]],
    allowlist: Iterable[str] | None = None,
    field: str = "spdx_license",
) -> dict[str, Any]:
    """Audit a stream of records and summarize allowed vs rejected SPDX licenses."""
    allowed_set = tuple(allowlist or DEFAULT_SPDX_ALLOWLIST)
    accepted = 0
    rejected: list[dict[str, Any]] = []
    counts: dict[str, int] = {}

    for idx, record in enumerate(records):
        lic = record.get(field)
        lic_key = str(lic) if lic is not None else "<missing>"
        counts[lic_key] = counts.get(lic_key, 0) + 1
        if is_allowed_spdx(lic if isinstance(lic, str) else None, allowed_set):
            accepted += 1
        else:
            rejected.append(
                {
                    "index": idx,
                    "id": record.get("id") or record.get("record_id") or f"row-{idx}",
                    "spdx_license": lic_key,
                }
            )

    return {
        "total": accepted + len(rejected),
        "accepted": accepted,
        "rejected_count": len(rejected),
        "rejected": rejected,
        "license_counts": counts,
    }
