"""Open-source scraping, SPDX gating, source registry, and call-for-data ingestion."""

from __future__ import annotations

from the_colonel.scraping.call_for_data import (
    ingest_file,
    load_submissions,
    submission_to_provenance,
    validate_submission,
)
from the_colonel.scraping.registry import SourceSpec, audit_sources, filter_sources, load_sources
from the_colonel.scraping.spdx import DEFAULT_SPDX_ALLOWLIST, audit_licenses, is_allowed_spdx

__all__ = [
    "DEFAULT_SPDX_ALLOWLIST",
    "SourceSpec",
    "audit_licenses",
    "audit_sources",
    "filter_sources",
    "ingest_file",
    "is_allowed_spdx",
    "load_sources",
    "load_submissions",
    "submission_to_provenance",
    "validate_submission",
]
