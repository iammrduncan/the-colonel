"""Resumable, checkpointed multi-medium scraping orchestrator for Phase 04."""

from __future__ import annotations

import json
import os
import threading
import time
from collections.abc import Iterable, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from the_colonel.config import find_repo_root, get_spdx_allowlist
from the_colonel.schemas import validate_instance
from the_colonel.scraping.call_for_data import ingest_file
from the_colonel.scraping.fetchers import (
    fetch_arxiv_source,
    fetch_hf_dataset_source,
    fetch_web_document,
    parse_hf_dataset_repo_id,
)
from the_colonel.scraping.git_evolution import (
    clone_or_fetch_repo,
    extract_repo_snapshot,
    mine_optimization_commits,
    utc_now_iso,
)
from the_colonel.scraping.keirolabs import (
    KeiroLabsClient,
    resolve_keiro_api_key,
    resolve_keiro_extract_url,
)
from the_colonel.scraping.registry import SourceSpec, audit_sources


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
    git_depth: int = 200
    max_files_per_repo: int | None = None
    max_hf_rows: int = 1000
    resolve_doi_oa: bool = True
    resume: bool = False
    workers: int = 4
    validate_provenance: bool = True


@dataclass(frozen=True)
class SourceOutcome:
    """Per-source execution summary recorded in checkpoints and run reports."""

    source_id: str
    kind: str
    route: str
    status: str  # completed | failed | skipped
    captured: int = 0
    diffs_captured: int = 0
    quarantined: int = 0
    elapsed_seconds: float = 0.0
    manifest_path: str = ""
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


def _load_checkpoint(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {"version": "0.1", "sources": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("sources"), dict):
            return data
    except Exception:
        pass
    return {"version": "0.1", "sources": {}}


def _save_checkpoint(path: Path, state: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(".json.tmp")
    tmp_path.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp_path.replace(path)


def _write_jsonl(path: Path, rows: Sequence[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with tmp_path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n")
    tmp_path.replace(path)


def _validate_records_provenance(
    records: list[dict[str, Any]],
    *,
    source_id: str,
    repo_root: Path,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    valid: list[dict[str, Any]] = []
    invalid: list[dict[str, Any]] = []
    for rec in records:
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
            f"No local call-for-data export found at '{export_path}' (mount sibling repo or set CALL_FOR_DATA_EXPORT_PATH)",
        )

    records: list[dict[str, Any]] = []
    quarantine: list[dict[str, Any]] = []
    for fpath in files:
        res = ingest_file(fpath, allowlist=allowlist, repo_root=repo_root)
        for prov in res["provenance_records"]:
            records.append(
                {
                    "record_kind": "call_for_data_submission",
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


def scrape_single_source(
    source: SourceSpec,
    config: ScrapeConfig,
    *,
    allowlist: tuple[str, ...],
    repo_root: Path,
    keiro_client: KeiroLabsClient | None = None,
) -> SourceOutcome:
    """Execute capture, hygiene checks, provenance validation, and JSONL export for one source."""
    started = time.monotonic()
    route = classify_source_route(source)
    manifests_dir = config.output_dir / "manifests"
    quarantine_dir = config.output_dir / "quarantine"
    git_cache_dir = config.output_dir / "_git_cache"

    records: list[dict[str, Any]] = []
    quarantine: list[dict[str, Any]] = []
    diffs_count = 0

    try:
        if route == "call_for_data":
            records, quarantine, skip_msg = _process_call_for_data(
                source, allowlist=allowlist, repo_root=repo_root
            )
            if skip_msg:
                return SourceOutcome(
                    source_id=source.id,
                    kind=source.kind,
                    route=route,
                    status="skipped",
                    elapsed_seconds=round(time.monotonic() - started, 3),
                    error=skip_msg,
                )

        elif route == "git":
            repo_dir = git_cache_dir / source.id
            gh_token = config.github_token or os.environ.get("GITHUB_TOKEN")
            resolved_sha = clone_or_fetch_repo(
                source.url,
                repo_dir,
                commit_sha=source.commit_sha,
                depth=config.git_depth,
                github_token=gh_token,
            )
            snap_recs, snap_quar = extract_repo_snapshot(
                repo_dir,
                source,
                commit_sha=resolved_sha,
                allowlist=allowlist,
                max_files=config.max_files_per_repo,
            )
            records.extend(snap_recs)
            quarantine.extend(snap_quar)

            if config.mine_git_history and source.kind == "github_repo":
                diff_recs, diff_quar = mine_optimization_commits(
                    repo_dir,
                    source,
                    commit_sha=resolved_sha,
                    max_commits=config.max_commits_per_repo,
                    allowlist=allowlist,
                )
                diffs_count = len(diff_recs)
                records.extend(diff_recs)
                quarantine.extend(diff_quar)

        elif route == "hf_dataset":
            hf_token = config.hf_token or os.environ.get("HF_TOKEN")
            records, quarantine = fetch_hf_dataset_source(
                source,
                hf_token=hf_token,
                max_rows=config.max_hf_rows,
                allowlist=allowlist,
            )

        elif route == "arxiv":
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

        if config.validate_provenance and records:
            records, schema_bad = _validate_records_provenance(
                records, source_id=source.id, repo_root=repo_root
            )
            quarantine.extend(schema_bad)

        manifest_path = manifests_dir / f"{source.id}.jsonl"
        if records:
            _write_jsonl(manifest_path, records)

        if quarantine:
            _write_jsonl(quarantine_dir / f"{source.id}.quarantine.jsonl", quarantine)

        elapsed = round(time.monotonic() - started, 3)
        if not records and quarantine:
            first_err = quarantine[0].get("detail") or quarantine[0].get("reason") or "all quarantined"
            return SourceOutcome(
                source_id=source.id,
                kind=source.kind,
                route=route,
                status="failed",
                captured=0,
                diffs_captured=0,
                quarantined=len(quarantine),
                elapsed_seconds=elapsed,
                error=str(first_err),
            )

        return SourceOutcome(
            source_id=source.id,
            kind=source.kind,
            route=route,
            status="completed",
            captured=len(records),
            diffs_captured=diffs_count,
            quarantined=len(quarantine),
            elapsed_seconds=elapsed,
            manifest_path=str(manifest_path) if records else "",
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
            quarantined=len(quarantine),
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
    """Execute a resumable, SPDX-audited scraping batch over ``sources``."""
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

    checkpoint_path = config.output_dir / "state" / "scrape_checkpoint.json"
    checkpoint = _load_checkpoint(checkpoint_path) if config.resume else {"version": "0.1", "sources": {}}
    cp_lock = threading.Lock()

    outcomes: list[SourceOutcome] = []
    todo: list[SourceSpec] = []
    for src in sources:
        prev = checkpoint["sources"].get(src.id)
        if config.resume and isinstance(prev, dict) and prev.get("status") == "completed":
            outcomes.append(
                SourceOutcome(
                    source_id=src.id,
                    kind=src.kind,
                    route=classify_source_route(src),
                    status="skipped",
                    captured=int(prev.get("captured", 0)),
                    diffs_captured=int(prev.get("diffs_captured", 0)),
                    quarantined=int(prev.get("quarantined", 0)),
                    manifest_path=str(prev.get("manifest_path", "")),
                    error="resumed_already_completed",
                )
            )
            continue
        todo.append(src)

    started_at = utc_now_iso()
    t0 = time.monotonic()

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
    summary: dict[str, Any] = {
        "started_at": started_at,
        "finished_at": utc_now_iso(),
        "elapsed_seconds": round(time.monotonic() - t0, 3),
        "doc_backend": config.doc_backend,
        "keirolabs_enabled": client is not None,
        "keiro_calls_made": client.calls_made if client is not None else 0,
        "total_sources": len(sources),
        "completed": sum(1 for o in outcomes if o.status == "completed"),
        "failed": sum(1 for o in outcomes if o.status == "failed"),
        "skipped": sum(1 for o in outcomes if o.status == "skipped"),
        "total_captured_records": sum(o.captured for o in outcomes if o.status == "completed"),
        "total_diffs_captured": sum(o.diffs_captured for o in outcomes if o.status == "completed"),
        "total_quarantined": sum(o.quarantined for o in outcomes if o.status != "skipped"),
        "output_dir": str(config.output_dir),
        "outcomes": [asdict(o) for o in outcomes],
    }

    summary_path = config.output_dir / "manifests" / "_run_summary.json"
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return summary
