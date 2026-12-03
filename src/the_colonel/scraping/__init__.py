"""Open-source scraping, SPDX gating, git evolution mining, KeiroLabs client, and ingestion."""

from __future__ import annotations

from the_colonel.scraping.call_for_data import (
    ingest_file,
    load_submissions,
    submission_to_provenance,
    validate_submission,
)
from the_colonel.scraping.fetchers import (
    extract_arxiv_id,
    fetch_arxiv_source,
    fetch_hf_dataset_source,
    fetch_web_document,
    parse_hf_dataset_repo_id,
    resolve_openalex_oa_url,
)
from the_colonel.scraping.git_evolution import (
    clone_or_fetch_repo,
    extract_repo_snapshot,
    mine_optimization_commits,
    score_optimization_commit,
)
from the_colonel.scraping.hygiene import (
    LicenseScanResult,
    ScrubResult,
    has_closed_thinking_trace,
    scan_file_license,
    scrub_secrets_and_pii,
)
from the_colonel.scraping.keirolabs import (
    DEFAULT_KEIRO_EXTRACT_URL,
    KeiroExtractResult,
    KeiroLabsClient,
    KeiroLabsError,
    parse_keiro_extract_payload,
    resolve_keiro_api_key,
    resolve_keiro_extract_url,
)
from the_colonel.scraping.registry import (
    SourceSpec,
    audit_sources,
    filter_sources,
    glob_match,
    load_sources,
    matches_source_globs,
)
from the_colonel.scraping.runner import (
    ScrapeConfig,
    SourceOutcome,
    classify_source_route,
    run_scrape,
    summarize_routes,
)
from the_colonel.scraping.spdx import DEFAULT_SPDX_ALLOWLIST, audit_licenses, is_allowed_spdx

__all__ = [
    "DEFAULT_KEIRO_EXTRACT_URL",
    "DEFAULT_SPDX_ALLOWLIST",
    "KeiroExtractResult",
    "KeiroLabsClient",
    "KeiroLabsError",
    "LicenseScanResult",
    "ScrapeConfig",
    "ScrubResult",
    "SourceOutcome",
    "SourceSpec",
    "audit_licenses",
    "audit_sources",
    "classify_source_route",
    "clone_or_fetch_repo",
    "extract_arxiv_id",
    "extract_repo_snapshot",
    "fetch_arxiv_source",
    "fetch_hf_dataset_source",
    "fetch_web_document",
    "filter_sources",
    "glob_match",
    "has_closed_thinking_trace",
    "ingest_file",
    "is_allowed_spdx",
    "load_sources",
    "load_submissions",
    "matches_source_globs",
    "mine_optimization_commits",
    "parse_hf_dataset_repo_id",
    "parse_keiro_extract_payload",
    "resolve_keiro_api_key",
    "resolve_keiro_extract_url",
    "resolve_openalex_oa_url",
    "run_scrape",
    "scan_file_license",
    "score_optimization_commit",
    "scrub_secrets_and_pii",
    "submission_to_provenance",
    "summarize_routes",
    "validate_submission",
]
