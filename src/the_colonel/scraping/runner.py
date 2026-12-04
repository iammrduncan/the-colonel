"""Resumable, version-tracked, incremental multi-medium scraping orchestrator for Phase 04."""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from collections.abc import Iterable, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from the_colonel.config import find_repo_root, get_spdx_allowlist
from the_colonel.schemas import validate_instance
from the_colonel.scraping.call_for_data import ingest_file
from the_colonel.scraping.fetchers import (
    fetch_arxiv_source,
    fetch_hf_dataset_incremental,
    fetch_web_document,
    parse_hf_dataset_repo_id,
    probe_http_version,
)
from the_colonel.scraping.git_evolution import (
    clone_or_fetch_repo,
    extract_repo_delta,
    extract_repo_snapshot,
    mine_github_prs_and_issues,
    mine_optimization_commits,
    resolve_remote_head_sha,
    utc_now_iso,
)
from the_colonel.scraping.keirolabs import (
    KeiroLabsClient,
    resolve_keiro_api_key,
    resolve_keiro_extract_url,
)
from the_colonel.scraping.registry import SourceSpec, audit_sources
from the_colonel.scraping.versions import ScrapeVersionStore


@dataclass
class ScrapeConfig:
    """Runtime options for executing ``colonel scrape --run``."""

    output_dir: Path = Path("data/raw")
    doc_backend: str = "auto"  # auto | keirolabs | direct
    keiro_mode: str = "deep"  # standard | deep
    keiro_api_key: str | None = None
    keiro_extract_url: str | None = None
    keiro_rps: float = 2.0
    github_token: str | None = None
    hf_token: str | None = None
    mine_git_history: bool = True
    max_commits_per_repo: int = 50
    mine_prs_issues: bool = False
    max_prs_issues: int = 100
    git_depth: int = 200
    max_files_per_repo: int | None = None
    max_hf_rows: int = 1000
    resolve_doi_oa: bool = True
    incremental: bool = True
    track_latest: bool = False
    refresh_docs: bool = False
    resume: bool = False
    workers: int = 4
    validate_provenance: bool = True
    run_id: str = ""


@dataclass(frozen=True)
class SourceOutcome:
    """Per-source execution summary recorded in checkpoints, version ledger, and run reports."""

    source_id: str
    kind: str
    route: str
    status: str  # completed | unchanged | failed | skipped
    captured: int = 0
    diffs_captured: int = 0
    prs_issues_captured: int = 0
    tombstones: int = 0
    quarantined: int = 0
    generation: int = 0
    version_token: str = ""
    elapsed_seconds: float = 0.0
    manifest_path: str = ""
    delta_path: str = ""
    error: str = ""


def classify_source_route(source: SourceSpec) -> str:
    """Return the canonical capture route name for a ``SourceSpec``."""
    if source.kind == "call_for_data":
        return "call_for_data"
    if source.is_git_repo:
        return "git"
    if source.host == "huggingface.co":
        repo_type, _repo_id = parse_hf_dataset_repo_id(source.url)
        return "git" if repo_type == "space" else "hf_dataset"
    if source.kind == "arxiv_paper" or source.host == "arxiv.org":
        return "arxiv"
    if source.url.lower().endswith(".zip"):
        return "zip_archive"
    return "web_keirolabs"


def summarize_routes(sources: Iterable[SourceSpec]) -> dict[str, int]:
    """Count sources by capture route for dry-run planning."""
    counts: dict[str, int] = {}
    for src in sources:
        route = classify_source_route(src)
        counts[route] = counts.get(route, 0) + 1
    return dict(sorted(counts.items()))


def _mint_run_id() -> str:
    return datetime.now(UTC).strftime("scrape-%Y%m%dT%H%M%S%fZ")


def _load_checkpoint(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {"version": "0.2", "sources": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("sources"), dict):
            return data
    except Exception:
        pass
    return {"version": "0.2", "sources": {}}


def _save_checkpoint(path: Path, state: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(".json.tmp")
    tmp_path.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp_path.replace(path)


def _write_jsonl(path: Path, rows: Sequence[dict[str, Any]], *, append: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if append and path.is_file():
        with path.open("a", encoding="utf-8") as handle:
            for row in rows:
                handle.write(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n")
        return
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with tmp_path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n")
    tmp_path.replace(path)


def _aggregate_records_digest(records: Sequence[dict[str, Any]]) -> str:
    digests = sorted(
        str(rec.get("provenance", {}).get("content_sha256", ""))
        for rec in records
        if isinstance(rec.get("provenance"), dict)
    )
    return hashlib.sha256("\n".join(digests).encode("utf-8")).hexdigest()


def _validate_records_provenance(
    records: list[dict[str, Any]],
    *,
    source_id: str,
    repo_root: Path,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    valid: list[dict[str, Any]] = []
    invalid: list[dict[str, Any]] = []
    for rec in records:
        if rec.get("record_kind") == "tombstone":
            valid.append(rec)
            continue
        prov = rec.get("provenance")
        if not isinstance(prov, dict):
            invalid.append(
                {
                    "source_id": source_id,
                    "reason": "missing_provenance",
                    "detail": "Record missing 'provenance' object",
                }
            )
            continue
        errs = validate_instance(prov, "provenance_record", repo_root=repo_root)
        if errs:
            invalid.append(
                {
                    "source_id": source_id,
                    "record_id": prov.get("record_id", ""),
                    "reason": "provenance_schema_error",
                    "detail": "; ".join(errs),
                }
            )
            continue
        valid.append(rec)
    return valid, invalid


def _process_call_for_data(
    source: SourceSpec,
    *,
    allowlist: tuple[str, ...],
    repo_root: Path,
    seen_records: dict[str, str] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], str]:
    export_root_raw = os.environ.get("CALL_FOR_DATA_EXPORT_PATH") or source.url
    export_path = Path(export_root_raw).expanduser()
    files: list[Path] = []
    if export_path.is_file():
        files = [export_path]
    elif export_path.is_dir():
        files = sorted([*export_path.glob("*.jsonl"), *export_path.glob("*.json")])

    if not files:
        return (
            [],
            [],
            f"No local call-for-data export found at '{export_path}' "
            "(mount sibling repo or set CALL_FOR_DATA_EXPORT_PATH)",
        )

    seen = seen_records or {}
    records: list[dict[str, Any]] = []
    quarantine: list[dict[str, Any]] = []
    for fpath in files:
        res = ingest_file(fpath, allowlist=allowlist, repo_root=repo_root)
        for prov in res["provenance_records"]:
            rid = str(prov["record_id"])
            digest = str(prov["content_sha256"])
            if seen.get(rid) == digest:
                continue
            change_type = "modified" if rid in seen else "added"
            records.append(
                {
                    "record_kind": "call_for_data_submission",
                    "logical_id": rid,
                    "change_type": change_type,
                    "source_id": source.id,
                    "training_stages": list(source.training_stages),
                    "dsls": list(source.dsls),
                    "provenance": prov,
                }
            )
        for err in res["errors"]:
            quarantine.append(
                {
                    "source_id": source.id,
                    "file_path": str(fpath),
                    "reason": "call_for_data_schema_or_spdx_error",
                    "detail": "; ".join(err["errors"]),
                }
            )
    return records, quarantine, ""


def _stamp_delta_metadata(
    rows: list[dict[str, Any]],
    *,
    run_id: str,
    generation: int,
) -> None:
    for row in rows:
        row["scrape_run_id"] = run_id
        row["source_generation"] = generation


def scrape_single_source(
    source: SourceSpec,
    config: ScrapeConfig,
    *,
    allowlist: tuple[str, ...],
    repo_root: Path,
    keiro_client: KeiroLabsClient | None = None,
    version_store: ScrapeVersionStore | None = None,
    run_id: str = "",
) -> SourceOutcome:
    """Execute version-aware incremental capture, hygiene checks, and delta JSONL export."""
    started = time.monotonic()
    route = classify_source_route(source)
    manifests_dir = config.output_dir / "manifests"
    quarantine_dir = config.output_dir / "quarantine"
    git_cache_dir = config.output_dir / "_git_cache"
    eff_run_id = run_id or config.run_id or _mint_run_id()
    deltas_dir = config.output_dir / "deltas" / eff_run_id

    prev_state = (
        version_store.get_source_state(source.id)
        if (config.incremental and version_store is not None)
        else None
    )
    next_gen = (prev_state.generation if prev_state else 0) + 1

    records: list[dict[str, Any]] = []
    tombstones: list[dict[str, Any]] = []
    quarantine: list[dict[str, Any]] = []
    diffs_count = 0
    prs_issues_count = 0

    new_version_token = prev_state.version_token if prev_state else ""
    new_etag = prev_state.etag if prev_state else ""
    new_last_modified = prev_state.last_modified if prev_state else ""
    new_pr_cursor = prev_state.pr_cursor_updated_at if prev_state else ""
    new_hf_watermarks: dict[str, int] | None = None
    git_file_upserts: list[tuple[str, str, str]] = []
    git_deleted_paths: list[str] = []
    new_seen_commits: list[tuple[str, str]] = []
    new_github_items: list[tuple[str, int, str, str]] = []

    try:
        if route == "call_for_data":
            seen_recs = (
                version_store.get_seen_records(source.id)
                if (config.incremental and version_store is not None)
                else {}
            )
            records, quarantine, skip_msg = _process_call_for_data(
                source, allowlist=allowlist, repo_root=repo_root, seen_records=seen_recs
            )
            if skip_msg:
                return SourceOutcome(
                    source_id=source.id,
                    kind=source.kind,
                    route=route,
                    status="skipped",
                    generation=prev_state.generation if prev_state else 0,
                    version_token=prev_state.version_token if prev_state else "",
                    elapsed_seconds=round(time.monotonic() - started, 3),
                    error=skip_msg,
                )
            if config.incremental and prev_state is not None and not records and not quarantine:
                if version_store is not None:
                    version_store.upsert_source_state(source_id=source.id, route=route)
                return SourceOutcome(
                    source_id=source.id,
                    kind=source.kind,
                    route=route,
                    status="unchanged",
                    generation=prev_state.generation,
                    version_token=prev_state.version_token,
                    elapsed_seconds=round(time.monotonic() - started, 3),
                )

        elif route == "git":
            repo_dir = git_cache_dir / source.id
            gh_token = config.github_token or os.environ.get("GITHUB_TOKEN")

            # Fast pre-check when incremental and commit_sha has not moved.
            prev_sha = prev_state.version_token if prev_state else ""
            target_sha = source.commit_sha
            if config.track_latest and prev_sha:
                try:
                    target_sha = resolve_remote_head_sha(source.url, github_token=gh_token)
                except Exception:
                    target_sha = ""

            git_code_unchanged = bool(
                config.incremental
                and prev_state is not None
                and prev_sha
                and target_sha
                and prev_sha == target_sha
            )

            if git_code_unchanged and not config.mine_prs_issues:
                if version_store is not None:
                    version_store.upsert_source_state(source_id=source.id, route=route)
                return SourceOutcome(
                    source_id=source.id,
                    kind=source.kind,
                    route=route,
                    status="unchanged",
                    generation=prev_state.generation if prev_state else 0,
                    version_token=prev_sha,
                    elapsed_seconds=round(time.monotonic() - started, 3),
                )

            resolved_sha = prev_sha
            if not git_code_unchanged:
                resolved_sha = clone_or_fetch_repo(
                    source.url,
                    repo_dir,
                    commit_sha=source.commit_sha,
                    depth=config.git_depth,
                    track_latest=config.track_latest,
                    github_token=gh_token,
                )
                new_version_token = resolved_sha

                if config.incremental and prev_state is not None and prev_sha:
                    if resolved_sha == prev_sha:
                        git_code_unchanged = True
                    else:
                        prev_files = (
                            version_store.get_git_file_map(source.id)
                            if version_store is not None
                            else None
                        )
                        snap_recs, snap_tombs, snap_quar, git_file_upserts, git_deleted_paths = (
                            extract_repo_delta(
                                repo_dir,
                                source,
                                prev_sha=prev_sha,
                                new_sha=resolved_sha,
                                prev_file_map=prev_files,
                                allowlist=allowlist,
                                max_files=config.max_files_per_repo,
                            )
                        )
                        records.extend(snap_recs)
                        tombstones.extend(snap_tombs)
                        quarantine.extend(snap_quar)
                else:
                    snap_recs, snap_quar = extract_repo_snapshot(
                        repo_dir,
                        source,
                        commit_sha=resolved_sha,
                        allowlist=allowlist,
                        max_files=config.max_files_per_repo,
                    )
                    records.extend(snap_recs)
                    quarantine.extend(snap_quar)
                    git_file_upserts = [
                        (
                            str(r["provenance"]["file_path"]),
                            str(r.get("blob_oid", "")),
                            str(r["provenance"]["content_sha256"]),
                        )
                        for r in snap_recs
                    ]

                if config.mine_git_history and source.kind == "github_repo" and not git_code_unchanged:
                    seen_shas = (
                        version_store.get_seen_commits(source.id)
                        if (config.incremental and version_store is not None)
                        else set()
                    )
                    diff_recs, diff_quar = mine_optimization_commits(
                        repo_dir,
                        source,
                        commit_sha=resolved_sha,
                        since_sha=prev_sha if (config.incremental and prev_sha) else None,
                        seen_commits=seen_shas,
                        max_commits=config.max_commits_per_repo,
                        allowlist=allowlist,
                    )
                    diffs_count = len(diff_recs)
                    records.extend(diff_recs)
                    quarantine.extend(diff_quar)
                    new_seen_commits = [
                        (
                            str(r["provenance"]["commit_sha"]),
                            str(r["provenance"].get("parent_sha", "")),
                        )
                        for r in diff_recs
                    ]

            if config.mine_prs_issues and source.kind == "github_repo":
                seen_gh = (
                    version_store.get_seen_github_items(source.id)
                    if (config.incremental and version_store is not None)
                    else {}
                )
                pr_recs, pr_quar, new_github_items, new_pr_cursor = mine_github_prs_and_issues(
                    source,
                    since_iso=prev_state.pr_cursor_updated_at if prev_state else "",
                    seen_items=seen_gh,
                    github_token=gh_token,
                    max_items=config.max_prs_issues,
                    allowlist=allowlist,
                )
                prs_issues_count = len(pr_recs)
                records.extend(pr_recs)
                quarantine.extend(pr_quar)

            if config.incremental and prev_state is not None and not records and not tombstones and not quarantine:
                if version_store is not None:
                    version_store.upsert_source_state(
                        source_id=source.id,
                        route=route,
                        version_token=resolved_sha or prev_sha,
                        pr_cursor_updated_at=new_pr_cursor,
                    )
                    if git_file_upserts:
                        version_store.record_git_file_updates(
                            source.id,
                            commit_sha=resolved_sha or prev_sha,
                            generation=prev_state.generation,
                            upserts=git_file_upserts,
                        )
                return SourceOutcome(
                    source_id=source.id,
                    kind=source.kind,
                    route=route,
                    status="unchanged",
                    generation=prev_state.generation,
                    version_token=resolved_sha or prev_sha,
                    elapsed_seconds=round(time.monotonic() - started, 3),
                )

        elif route == "hf_dataset":
            hf_token = config.hf_token or os.environ.get("HF_TOKEN")
            prev_offsets = prev_state.get_hf_watermarks() if prev_state else {}
            prev_sha = prev_state.version_token if prev_state else ""
            if (
                config.incremental
                and prev_state is not None
                and not config.track_latest
                and prev_sha
                and source.commit_sha
                and prev_sha == source.commit_sha
                and prev_offsets
            ):
                if version_store is not None:
                    version_store.upsert_source_state(source_id=source.id, route=route)
                return SourceOutcome(
                    source_id=source.id,
                    kind=source.kind,
                    route=route,
                    status="unchanged",
                    generation=prev_state.generation,
                    version_token=prev_sha,
                    elapsed_seconds=round(time.monotonic() - started, 3),
                )

            records, quarantine, new_hf_watermarks = fetch_hf_dataset_incremental(
                source,
                hf_token=hf_token,
                start_offsets=prev_offsets if config.incremental else None,
                max_rows=config.max_hf_rows,
                allowlist=allowlist,
            )
            new_version_token = source.commit_sha or prev_sha or "n/a"
            if config.incremental and prev_state is not None and not records and not quarantine:
                if version_store is not None:
                    version_store.upsert_source_state(
                        source_id=source.id,
                        route=route,
                        version_token=new_version_token,
                        hf_row_watermarks=new_hf_watermarks,
                    )
                return SourceOutcome(
                    source_id=source.id,
                    kind=source.kind,
                    route=route,
                    status="unchanged",
                    generation=prev_state.generation,
                    version_token=new_version_token,
                    elapsed_seconds=round(time.monotonic() - started, 3),
                )

        else:
            # Document routes: arxiv, web_keirolabs, zip_archive
            if config.incremental and prev_state is not None and prev_state.content_sha256:
                if not config.refresh_docs:
                    if version_store is not None:
                        version_store.upsert_source_state(source_id=source.id, route=route)
                    return SourceOutcome(
                        source_id=source.id,
                        kind=source.kind,
                        route=route,
                        status="unchanged",
                        generation=prev_state.generation,
                        version_token=prev_state.version_token,
                        elapsed_seconds=round(time.monotonic() - started, 3),
                    )
                probe = probe_http_version(
                    source.url,
                    etag=prev_state.etag,
                    last_modified=prev_state.last_modified,
                )
                new_etag = probe["etag"]
                new_last_modified = probe["last_modified"]
                if probe["not_modified"]:
                    if version_store is not None:
                        version_store.upsert_source_state(
                            source_id=source.id,
                            route=route,
                            etag=new_etag,
                            last_modified=new_last_modified,
                        )
                    return SourceOutcome(
                        source_id=source.id,
                        kind=source.kind,
                        route=route,
                        status="unchanged",
                        generation=prev_state.generation,
                        version_token=prev_state.version_token,
                        elapsed_seconds=round(time.monotonic() - started, 3),
                    )

            if route == "arxiv":
                records, quarantine = fetch_arxiv_source(
                    source,
                    doc_backend=config.doc_backend,
                    keiro_client=keiro_client,
                    allowlist=allowlist,
                )
            else:
                records, quarantine = fetch_web_document(
                    source,
                    doc_backend=config.doc_backend,
                    keiro_client=keiro_client,
                    resolve_doi_oa=config.resolve_doi_oa,
                    allowlist=allowlist,
                )

            if records:
                agg_sha = _aggregate_records_digest(records)
                new_version_token = source.commit_sha or agg_sha[:16]
                if (
                    config.incremental
                    and prev_state is not None
                    and prev_state.content_sha256
                    and prev_state.content_sha256 == agg_sha
                ):
                    if version_store is not None:
                        version_store.upsert_source_state(
                            source_id=source.id,
                            route=route,
                            etag=new_etag,
                            last_modified=new_last_modified,
                        )
                    return SourceOutcome(
                        source_id=source.id,
                        kind=source.kind,
                        route=route,
                        status="unchanged",
                        generation=prev_state.generation,
                        version_token=prev_state.version_token,
                        elapsed_seconds=round(time.monotonic() - started, 3),
                    )
                if prev_state is not None:
                    for rec in records:
                        rec["change_type"] = "modified"

        if config.validate_provenance and records:
            records, schema_bad = _validate_records_provenance(
                records, source_id=source.id, repo_root=repo_root
            )
            quarantine.extend(schema_bad)

        delta_payload = [*records, *tombstones]
        _stamp_delta_metadata(delta_payload, run_id=eff_run_id, generation=next_gen)

        manifest_path = manifests_dir / f"{source.id}.jsonl"
        delta_path = deltas_dir / f"{source.id}.delta.jsonl"

        if delta_payload:
            append_manifest = bool(config.incremental and prev_state is not None and manifest_path.is_file())
            _write_jsonl(manifest_path, delta_payload, append=append_manifest)
            _write_jsonl(delta_path, delta_payload, append=False)

        if quarantine:
            _write_jsonl(quarantine_dir / f"{source.id}.quarantine.jsonl", quarantine)

        elapsed = round(time.monotonic() - started, 3)
        if not delta_payload and quarantine:
            first_err = quarantine[0].get("detail") or quarantine[0].get("reason") or "all quarantined"
            return SourceOutcome(
                source_id=source.id,
                kind=source.kind,
                route=route,
                status="failed",
                captured=0,
                diffs_captured=0,
                prs_issues_captured=0,
                tombstones=0,
                quarantined=len(quarantine),
                generation=prev_state.generation if prev_state else 0,
                version_token=prev_state.version_token if prev_state else "",
                elapsed_seconds=elapsed,
                error=str(first_err),
            )

        if version_store is not None and delta_payload:
            agg_digest = _aggregate_records_digest(records) if records else (
                prev_state.content_sha256 if prev_state else ""
            )
            updated_state = version_store.upsert_source_state(
                source_id=source.id,
                route=route,
                version_token=new_version_token,
                etag=new_etag,
                last_modified=new_last_modified,
                content_sha256=agg_digest,
                pr_cursor_updated_at=new_pr_cursor,
                hf_row_watermarks=new_hf_watermarks,
                bump_generation=True,
            )
            if route == "git":
                if git_file_upserts or git_deleted_paths:
                    version_store.record_git_file_updates(
                        source.id,
                        commit_sha=new_version_token,
                        generation=updated_state.generation,
                        upserts=git_file_upserts,
                        deleted_paths=git_deleted_paths,
                    )
                if new_seen_commits:
                    version_store.record_seen_commits(
                        source.id, new_seen_commits, generation=updated_state.generation
                    )
                if new_github_items:
                    version_store.record_github_items(
                        source.id, new_github_items, generation=updated_state.generation
                    )
            else:
                seen_pairs = [
                    (
                        str(r["provenance"]["record_id"]),
                        str(r["provenance"]["content_sha256"]),
                    )
                    for r in records
                    if isinstance(r.get("provenance"), dict)
                ]
                if seen_pairs:
                    version_store.record_seen_records(
                        source.id, seen_pairs, generation=updated_state.generation
                    )

        return SourceOutcome(
            source_id=source.id,
            kind=source.kind,
            route=route,
            status="completed",
            captured=len(records),
            diffs_captured=diffs_count,
            prs_issues_captured=prs_issues_count,
            tombstones=len(tombstones),
            quarantined=len(quarantine),
            generation=next_gen if delta_payload else (prev_state.generation if prev_state else 0),
            version_token=new_version_token,
            elapsed_seconds=elapsed,
            manifest_path=str(manifest_path) if delta_payload else "",
            delta_path=str(delta_path) if delta_payload else "",
        )
    except Exception as exc:
        elapsed = round(time.monotonic() - started, 3)
        quarantine.append(
            {
                "source_id": source.id,
                "reason": "unhandled_exception",
                "detail": str(exc),
            }
        )
        _write_jsonl(quarantine_dir / f"{source.id}.quarantine.jsonl", quarantine)
        return SourceOutcome(
            source_id=source.id,
            kind=source.kind,
            route=route,
            status="failed",
            captured=len(records),
            diffs_captured=diffs_count,
            prs_issues_captured=prs_issues_count,
            tombstones=len(tombstones),
            quarantined=len(quarantine),
            generation=prev_state.generation if prev_state else 0,
            version_token=prev_state.version_token if prev_state else "",
            elapsed_seconds=elapsed,
            error=str(exc),
        )


def run_scrape(
    sources: Sequence[SourceSpec],
    config: ScrapeConfig,
    *,
    repo_root: Path | None = None,
    allowlist: Iterable[str] | None = None,
    keiro_client: KeiroLabsClient | None = None,
) -> dict[str, Any]:
    """Execute a resumable, version-tracked incremental scraping batch over ``sources``."""
    root = repo_root or find_repo_root()
    allowed = tuple(allowlist) if allowlist is not None else get_spdx_allowlist(root)

    violations = audit_sources(sources, allowlist=allowed, repo_root=root)
    if violations:
        raise ValueError(
            "Refusing to scrape due to SPDX allowlist violations:\n"
            + "\n".join(f"  - {v}" for v in violations)
        )

    client = keiro_client
    if client is None and config.doc_backend in ("auto", "keirolabs"):
        api_key = resolve_keiro_api_key(config.keiro_api_key)
        if api_key:
            client = KeiroLabsClient(
                api_key,
                extract_url=resolve_keiro_extract_url(config.keiro_extract_url),
                mode=config.keiro_mode,
                rate_limit_rps=config.keiro_rps,
            )

    run_id = config.run_id or _mint_run_id()
    checkpoint_path = config.output_dir / "state" / "scrape_checkpoint.json"
    version_db_path = config.output_dir / "state" / "scrape_versions.sqlite"
    version_json_path = config.output_dir / "state" / "scrape_versions.json"

    checkpoint = _load_checkpoint(checkpoint_path) if config.resume else {"version": "0.2", "sources": {}}
    cp_lock = threading.Lock()

    outcomes: list[SourceOutcome] = []
    todo: list[SourceSpec] = []
    for src in sources:
        prev = checkpoint["sources"].get(src.id)
        if config.resume and isinstance(prev, dict) and prev.get("status") in ("completed", "unchanged"):
            outcomes.append(
                SourceOutcome(
                    source_id=src.id,
                    kind=src.kind,
                    route=classify_source_route(src),
                    status="skipped",
                    captured=int(prev.get("captured", 0)),
                    diffs_captured=int(prev.get("diffs_captured", 0)),
                    prs_issues_captured=int(prev.get("prs_issues_captured", 0)),
                    tombstones=int(prev.get("tombstones", 0)),
                    quarantined=int(prev.get("quarantined", 0)),
                    generation=int(prev.get("generation", 0)),
                    version_token=str(prev.get("version_token", "")),
                    manifest_path=str(prev.get("manifest_path", "")),
                    delta_path=str(prev.get("delta_path", "")),
                    error="resumed_already_completed",
                )
            )
            continue
        todo.append(src)

    started_at = utc_now_iso()
    t0 = time.monotonic()

    with ScrapeVersionStore(version_db_path) as version_store:
        max_workers = max(1, min(config.workers, len(todo) or 1))
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            future_map = {
                pool.submit(
                    scrape_single_source,
                    src,
                    config,
                    allowlist=allowed,
                    repo_root=root,
                    keiro_client=client,
                    version_store=version_store,
                    run_id=run_id,
                ): src
                for src in todo
            }
            for fut in as_completed(future_map):
                outcome = fut.result()
                outcomes.append(outcome)
                with cp_lock:
                    checkpoint["updated_at"] = utc_now_iso()
                    checkpoint["sources"][outcome.source_id] = asdict(outcome)
                    _save_checkpoint(checkpoint_path, checkpoint)

        outcomes.sort(key=lambda o: o.source_id)
        finished_at = utc_now_iso()
        completed_count = sum(1 for o in outcomes if o.status == "completed")
        unchanged_count = sum(1 for o in outcomes if o.status == "unchanged")
        failed_count = sum(1 for o in outcomes if o.status == "failed")
        skipped_count = sum(1 for o in outcomes if o.status == "skipped")
        total_captured = sum(o.captured for o in outcomes if o.status == "completed")
        total_tombstones = sum(o.tombstones for o in outcomes if o.status == "completed")

        version_store.log_scrape_run(
            run_id=run_id,
            started_at=started_at,
            finished_at=finished_at,
            incremental=config.incremental,
            track_latest=config.track_latest,
            sources_checked=len(todo),
            sources_changed=completed_count,
            sources_unchanged=unchanged_count,
            delta_records=total_captured,
            tombstones=total_tombstones,
        )
        version_store.export_summary_json(version_json_path)

    delta_files = [
        {
            "source_id": o.source_id,
            "route": o.route,
            "generation": o.generation,
            "version_token": o.version_token,
            "captured": o.captured,
            "diffs_captured": o.diffs_captured,
            "prs_issues_captured": o.prs_issues_captured,
            "tombstones": o.tombstones,
            "delta_path": o.delta_path,
        }
        for o in outcomes
        if o.status == "completed" and o.delta_path
    ]
    delta_index_path = config.output_dir / "deltas" / run_id / "_delta_index.json"
    if delta_files:
        delta_index_path.parent.mkdir(parents=True, exist_ok=True)
        delta_index_path.write_text(
            json.dumps(
                {
                    "run_id": run_id,
                    "started_at": started_at,
                    "finished_at": finished_at,
                    "incremental": config.incremental,
                    "track_latest": config.track_latest,
                    "delta_count": len(delta_files),
                    "total_records": total_captured,
                    "total_tombstones": total_tombstones,
                    "deltas": delta_files,
                },
                indent=2,
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )

    summary: dict[str, Any] = {
        "run_id": run_id,
        "started_at": started_at,
        "finished_at": finished_at,
        "elapsed_seconds": round(time.monotonic() - t0, 3),
        "incremental": config.incremental,
        "track_latest": config.track_latest,
        "doc_backend": config.doc_backend,
        "keirolabs_enabled": client is not None,
        "keiro_calls_made": client.calls_made if client is not None else 0,
        "total_sources": len(sources),
        "completed": completed_count,
        "unchanged": unchanged_count,
        "failed": failed_count,
        "skipped": skipped_count,
        "total_captured_records": total_captured,
        "total_diffs_captured": sum(o.diffs_captured for o in outcomes if o.status == "completed"),
        "total_prs_issues_captured": sum(
            o.prs_issues_captured for o in outcomes if o.status == "completed"
        ),
        "total_tombstones": total_tombstones,
        "total_quarantined": sum(o.quarantined for o in outcomes if o.status != "skipped"),
        "output_dir": str(config.output_dir),
        "delta_index_path": str(delta_index_path) if delta_files else "",
        "version_db_path": str(version_db_path),
        "outcomes": [asdict(o) for o in outcomes],
    }

    summary_path = config.output_dir / "manifests" / "_run_summary.json"
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return summary
