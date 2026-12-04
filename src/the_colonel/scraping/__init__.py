"""Open-source scraping, SPDX gating, incremental versioning, git evolution mining, and KeiroLabs client."""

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
    fetch_hf_dataset_incremental,
    fetch_hf_dataset_source,
    fetch_web_document,
    parse_hf_dataset_repo_id,
    probe_http_version,
    resolve_openalex_oa_url,
)
from the_colonel.scraping.git_evolution import (
    clone_or_fetch_repo,
    extract_repo_delta,
    extract_repo_snapshot,
    mine_github_prs_and_issues,
    mine_optimization_commits,
    resolve_remote_head_sha,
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
from the_colonel.scraping.versions import ScrapeVersionStore, SourceVersionState

__all__ = [
    "DEFAULT_KEIRO_EXTRACT_URL",
    "DEFAULT_SPDX_ALLOWLIST",
    "KeiroExtractResult",
    "KeiroLabsClient",
    "KeiroLabsError",
    "LicenseScanResult",
    "ScrapeConfig",
    "ScrapeVersionStore",
    "ScrubResult",
    "SourceOutcome",
    "SourceSpec",
    "SourceVersionState",
    "audit_licenses",
    "audit_sources",
    "classify_source_route",
    "clone_or_fetch_repo",
    "extract_arxiv_id",
    "extract_repo_delta",
    "extract_repo_snapshot",
    "fetch_arxiv_source",
    "fetch_hf_dataset_incremental",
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
    "mine_github_prs_and_issues",
    "mine_optimization_commits",
    "parse_hf_dataset_repo_id",
    "parse_keiro_extract_payload",
    "probe_http_version",
    "resolve_keiro_api_key",
    "resolve_keiro_extract_url",
    "resolve_openalex_oa_url",
    "resolve_remote_head_sha",
    "run_scrape",
    "scan_file_license",
    "score_optimization_commit",
    "scrub_secrets_and_pii",
    "submission_to_provenance",
    "summarize_routes",
    "validate_submission",
]
