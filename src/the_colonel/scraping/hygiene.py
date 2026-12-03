"""Per-file SPDX license header scanner and secret/PII/closed-thinking hygiene filters."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

from the_colonel.scraping.spdx import DEFAULT_SPDX_ALLOWLIST, is_allowed_spdx, normalize_spdx

# Scan only the header region (first 80 lines / 6 KiB) to avoid false positives on
# license-parser test fixtures or strings deep inside source code.
HEADER_SCAN_LINES = 80
HEADER_SCAN_CHARS = 6144

_SPDX_HEADER_RE = re.compile(
    r"SPDX-License-Identifier\s*:\s*([A-Za-z0-9.+-]+(?:\s+(?:OR|AND|WITH)\s+[A-Za-z0-9.+-]+)*)",
    re.IGNORECASE,
)

# Canonical case-insensitive mapping for common SPDX variants / LLVM exception.
_SPDX_NORMALIZATION_MAP: dict[str, str] = {
    "apache-2.0": "Apache-2.0",
    "apache-2.0 with llvm-exception": "Apache-2.0",
    "mit": "MIT",
    "bsd-2-clause": "BSD-2-Clause",
    "bsd-3-clause": "BSD-3-Clause",
    "cc-by-4.0": "CC-BY-4.0",
    "ncsa": "NCSA",
}

_COPYLEFT_OR_PROPRIETARY_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "copyleft_gpl_header",
        re.compile(
            r"\b(?:GNU\s+(?:Affero\s+|Lesser\s+|Library\s+)?General\s+Public\s+License"
            r"|GPLv[23]|AGPLv?3?|LGPLv?[23](?:\.\d)?)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "proprietary_nvidia_header",
        re.compile(
            r"\b(?:NVIDIA\s+PROPRIETARY|PROPRIETARY\s+AND\s+CONFIDENTIAL"
            r"|Confidential\s+and\s+Proprietary|NVIDIA\s+Software\s+License\s+Agreement)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "non_commercial_cc_header",
        re.compile(
            r"\b(?:CC-BY-NC(?:-[A-Z0-9.]+)?|Creative\s+Commons\s+Attribution-NonCommercial)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "open_rail_header",
        re.compile(r"\bOpen\s*RAIL(?:-?[MD])?\b", re.IGNORECASE),
    ),
)

_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str], str], ...] = (
    (
        "private_key_block",
        re.compile(
            r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]+?-----END [A-Z0-9 ]*PRIVATE KEY-----"
        ),
        "[REDACTED_PRIVATE_KEY]",
    ),
    (
        "github_token",
        re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b|\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
        "[REDACTED_GITHUB_TOKEN]",
    ),
    (
        "huggingface_token",
        re.compile(r"\bhf_[A-Za-z0-9]{20,}\b"),
        "[REDACTED_HF_TOKEN]",
    ),
    (
        "keiro_api_key",
        re.compile(r"\bkeiro_[A-Za-z0-9_-]{16,}\b"),
        "[REDACTED_KEIRO_KEY]",
    ),
    (
        "openai_or_anthropic_key",
        re.compile(r"\bsk-(?:proj-|ant-|live-|test-)?[A-Za-z0-9_-]{20,}\b"),
        "[REDACTED_API_KEY]",
    ),
    (
        "aws_access_key",
        re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
        "[REDACTED_AWS_KEY]",
    ),
    (
        "email_address",
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
        "[REDACTED_EMAIL]",
    ),
    (
        "local_home_path",
        re.compile(r"(?:/Users/|/home/)[A-Za-z0-9._-]+/"),
        "/home/[REDACTED_USER]/",
    ),
)

_CLOSED_THINKING_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r'"encrypted_content"\s*:\s*"[A-Za-z0-9+/=_-]{32,}"'),
    re.compile(r'"redacted_thinking"\s*:\s*'),
    re.compile(r'"type"\s*:\s*"redacted_thinking"'),
)


@dataclass(frozen=True)
class LicenseScanResult:
    """Outcome of scanning a single file header for SPDX and copyleft/proprietary clauses."""

    allowed: bool
    effective_spdx: str
    detected_expression: str | None
    reason: str


@dataclass(frozen=True)
class ScrubResult:
    """Outcome of running secret/PII redaction and closed-thinking detection."""

    text: str
    redactions: dict[str, int]
    total_redactions: int
    closed_thinking_detected: bool


def _canonicalize_atom(atom: str) -> str:
    cleaned = " ".join(atom.strip().strip("()").split())
    return _SPDX_NORMALIZATION_MAP.get(cleaned.lower(), cleaned)


def _evaluate_spdx_expression(expr: str, allowed: set[str]) -> tuple[bool, str]:
    """Evaluate a simple SPDX expression (``OR`` / ``AND`` / ``WITH``) fail-closed."""
    # Disjunctive OR: allowed if any branch is completely allowed.
    or_branches = [b.strip() for b in re.split(r"\s+OR\s+", expr, flags=re.IGNORECASE) if b.strip()]
    for branch in or_branches:
        and_atoms = [
            a.strip() for a in re.split(r"\s+AND\s+", branch, flags=re.IGNORECASE) if a.strip()
        ]
        canonical_atoms = [_canonicalize_atom(atom) for atom in and_atoms]
        if canonical_atoms and all(atom in allowed for atom in canonical_atoms):
            return True, canonical_atoms[0]
    return False, normalize_spdx(expr)


def scan_file_license(
    text: str,
    *,
    repo_spdx: str,
    allowlist: Iterable[str] | None = None,
) -> LicenseScanResult:
    """Inspect a file's header for SPDX tags and copyleft/proprietary traps (fail-closed)."""
    allowed_tuple = tuple(allowlist or DEFAULT_SPDX_ALLOWLIST)
    allowed_set = {normalize_spdx(item) for item in allowed_tuple}

    if not is_allowed_spdx(repo_spdx, allowed_tuple):
        return LicenseScanResult(
            allowed=False,
            effective_spdx=repo_spdx,
            detected_expression=None,
            reason=f"repo_spdx_disallowed:{repo_spdx}",
        )

    header = "\n".join(text[:HEADER_SCAN_CHARS].splitlines()[:HEADER_SCAN_LINES])

    spdx_matches = _SPDX_HEADER_RE.findall(header)
    if spdx_matches:
        # Every distinct SPDX header in the file header must resolve cleanly to allowlist.
        chosen_spdx = repo_spdx
        for expr in spdx_matches:
            ok, resolved = _evaluate_spdx_expression(expr, allowed_set)
            if not ok:
                return LicenseScanResult(
                    allowed=False,
                    effective_spdx=resolved,
                    detected_expression=expr.strip(),
                    reason=f"file_spdx_disallowed:{expr.strip()}",
                )
            chosen_spdx = resolved
        return LicenseScanResult(
            allowed=True,
            effective_spdx=chosen_spdx,
            detected_expression=spdx_matches[0].strip(),
            reason="file_spdx_verified",
        )

    for reason, pat in _COPYLEFT_OR_PROPRIETARY_PATTERNS:
        if pat.search(header):
            return LicenseScanResult(
                allowed=False,
                effective_spdx="UNKNOWN",
                detected_expression=None,
                reason=reason,
            )

    return LicenseScanResult(
        allowed=True,
        effective_spdx=normalize_spdx(repo_spdx),
        detected_expression=None,
        reason="inherited_repo_spdx",
    )


def has_closed_thinking_trace(text: str) -> bool:
    """Return True if ``text`` appears to contain closed/encrypted proprietary reasoning blobs."""
    return any(pat.search(text) is not None for pat in _CLOSED_THINKING_PATTERNS)


def scrub_secrets_and_pii(
    text: str,
    *,
    redact_emails: bool = True,
) -> ScrubResult:
    """Redact API keys, private keys, tokens, home paths, and optionally emails."""
    redactions: dict[str, int] = {}
    cleaned = text

    for label, pattern, replacement in _SECRET_PATTERNS:
        if label == "email_address" and not redact_emails:
            continue
        cleaned, count = pattern.subn(replacement, cleaned)
        if count:
            redactions[label] = count

    return ScrubResult(
        text=cleaned,
        redactions=redactions,
        total_redactions=sum(redactions.values()),
        closed_thinking_detected=has_closed_thinking_trace(cleaned),
    )
