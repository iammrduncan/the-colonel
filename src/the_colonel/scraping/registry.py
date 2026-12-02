"""Loader and filter for ``configs/scraping/sources.yaml``."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from the_colonel.config import find_repo_root, get_spdx_allowlist, load_yaml
from the_colonel.scraping.spdx import is_allowed_spdx


@dataclass(frozen=True)
class SourceSpec:
    """Normalized entry from ``configs/scraping/sources.yaml``."""

    id: str
    kind: str
    url: str
    spdx_license: str
    tier: str
    enabled: bool
    dsls: tuple[str, ...] = ()
    corpus_role: str = ""
    training_stages: tuple[str, ...] = ()
    why_included: str = ""
    notes: str = ""


def load_sources(
    path: Path | None = None,
    repo_root: Path | None = None,
) -> list[SourceSpec]:
    """Load source specifications from YAML."""
    root = repo_root or find_repo_root()
    cfg_path = path if path is not None else (root / "configs" / "scraping" / "sources.yaml")
    raw = load_yaml(cfg_path)
    entries = raw.get("sources", [])
    if not isinstance(entries, list):
        raise ValueError(f"{cfg_path}: 'sources' must be a list")

    result: list[SourceSpec] = []
    for item in entries:
        result.append(
            SourceSpec(
                id=str(item["id"]),
                kind=str(item["kind"]),
                url=str(item["url"]),
                spdx_license=str(item["spdx_license"]),
                tier=str(item["tier"]),
                enabled=bool(item.get("enabled", False)),
                dsls=tuple(str(d) for d in item.get("dsls", [])),
                corpus_role=str(item.get("corpus_role", "")),
                training_stages=tuple(str(s) for s in item.get("training_stages", [])),
                why_included=str(item.get("why_included", "")),
                notes=str(item.get("notes", "")),
            )
        )
    return result


def filter_sources(
    sources: Iterable[SourceSpec],
    *,
    enabled_only: bool = True,
    tier: str | None = None,
    kind: str | None = None,
    dsl: str | None = None,
    corpus_role: str | None = None,
) -> list[SourceSpec]:
    """Filter source specs by enabled flag, tier, kind, target DSL, and/or corpus role."""
    filtered: list[SourceSpec] = []
    for src in sources:
        if enabled_only and not src.enabled:
            continue
        if tier is not None and src.tier != tier:
            continue
        if kind is not None and src.kind != kind:
            continue
        if dsl is not None and dsl not in src.dsls:
            continue
        if corpus_role is not None and src.corpus_role != corpus_role:
            continue
        filtered.append(src)
    return filtered


def audit_sources(
    sources: Iterable[SourceSpec],
    allowlist: Iterable[str] | None = None,
    repo_root: Path | None = None,
) -> list[str]:
    """Verify every enabled source has an SPDX license in the allowlist."""
    allowed = tuple(allowlist) if allowlist is not None else get_spdx_allowlist(repo_root)
    violations: list[str] = []
    for src in sources:
        if src.enabled and not is_allowed_spdx(src.spdx_license, allowed):
            violations.append(
                f"Source '{src.id}' has disallowed SPDX license '{src.spdx_license}'"
            )
    return violations
