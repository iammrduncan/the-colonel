"""Loader, glob matcher, and filter for ``configs/scraping/sources.yaml``."""

from __future__ import annotations

import fnmatch
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse

from the_colonel.config import find_repo_root, get_spdx_allowlist, load_yaml
from the_colonel.scraping.spdx import is_allowed_spdx

GIT_HOSTS: frozenset[str] = frozenset({"github.com", "gitlab.com"})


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
    commit_sha: str = ""
    include_globs: tuple[str, ...] = ()
    exclude_globs: tuple[str, ...] = ()

    @property
    def host(self) -> str:
        """Return lowercased URL hostname (or empty string for local paths)."""
        return urlparse(self.url).netloc.lower()

    @property
    def is_git_repo(self) -> bool:
        """Return True when this source is hosted as a clonable Git repository."""
        return self.host in GIT_HOSTS


def _normalize_rel_path(path: str) -> str:
    norm = path.replace("\\", "/").strip()
    while norm.startswith("./"):
        norm = norm[2:]
    return norm.lstrip("/")


@lru_cache(maxsize=2048)
def _compile_glob(pattern: str) -> re.Pattern[str]:
    """Compile a git-style glob (supporting ``**``, ``*``, ``?``) into a regex."""
    pat = _normalize_rel_path(pattern)
    if pat.endswith("/"):
        pat = f"{pat}**"

    tokens: list[str] = ["^"]
    idx = 0
    length = len(pat)
    while idx < length:
        if pat[idx : idx + 3] == "**/":
            tokens.append("(?:.*/)?")
            idx += 3
        elif pat[idx : idx + 3] == "/**":
            tokens.append("(?:/.*)?")
            idx += 3
        elif pat[idx : idx + 2] == "**":
            tokens.append(".*")
            idx += 2
        elif pat[idx] == "*":
            tokens.append("[^/]*")
            idx += 1
        elif pat[idx] == "?":
            tokens.append("[^/]")
            idx += 1
        else:
            tokens.append(re.escape(pat[idx]))
            idx += 1
    tokens.append("$")
    return re.compile("".join(tokens))


def glob_match(rel_path: str, pattern: str) -> bool:
    """Return True if ``rel_path`` matches a single ``include_globs``/``exclude_globs`` pattern."""
    norm = _normalize_rel_path(rel_path)
    pat = _normalize_rel_path(pattern)
    if not pat:
        return False

    if "/" not in pat:
        if any(ch in pat for ch in ("*", "?", "[")):
            basename = norm.rsplit("/", 1)[-1]
            return fnmatch.fnmatchcase(basename, pat) or fnmatch.fnmatchcase(norm, pat)
        return norm == pat

    return _compile_glob(pat).match(norm) is not None


def matches_source_globs(
    rel_path: str,
    include_globs: Sequence[str] = (),
    exclude_globs: Sequence[str] = (),
) -> bool:
    """Evaluate ``include_globs`` and ``exclude_globs`` (exclude always takes precedence)."""
    norm = _normalize_rel_path(rel_path)
    if exclude_globs and any(glob_match(norm, pat) for pat in exclude_globs):
        return False
    if include_globs:
        return any(glob_match(norm, pat) for pat in include_globs)
    return True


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
                commit_sha=str(item.get("commit_sha", "") or ""),
                include_globs=tuple(str(g) for g in item.get("include_globs", [])),
                exclude_globs=tuple(str(g) for g in item.get("exclude_globs", [])),
            )
        )
    return result


def filter_sources(
    sources: Iterable[SourceSpec],
    *,
    enabled_only: bool = True,
    ids: Iterable[str] | None = None,
    tier: str | None = None,
    kind: str | None = None,
    dsl: str | None = None,
    corpus_role: str | None = None,
) -> list[SourceSpec]:
    """Filter source specs by enabled flag, IDs, tier, kind, target DSL, and/or corpus role."""
    id_set = {item.strip() for item in ids if item.strip()} if ids is not None else None
    filtered: list[SourceSpec] = []
    for src in sources:
        if enabled_only and not src.enabled:
            continue
        if id_set is not None and src.id not in id_set:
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
