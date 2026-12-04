"""SQLite WAL-backed incremental version & watermark ledger for Phase 04 scraping.

Tracks per-source upstream revisions (pinned/live git commit SHAs, HTTP ETags /
Last-Modified headers, HF dataset revision SHAs & per-split row offsets, GitHub
PR/issue ``updated_at`` cursors, and per-file git blob OIDs / content SHA-256
digests) using Python stdlib ``sqlite3`` only so re-runs capture and emit strictly
new or changed items without re-scraping unchanged corpora.
"""

from __future__ import annotations

import json
import sqlite3
import threading
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def _utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass(frozen=True)
class SourceVersionState:
    """Persisted version watermark for a single source in ``scrape_versions.sqlite``."""

    source_id: str
    route: str
    version_token: str = ""
    etag: str = ""
    last_modified: str = ""
    content_sha256: str = ""
    pr_cursor_updated_at: str = ""
    hf_row_watermarks: dict[str, int] | None = None
    generation: int = 0
    last_checked_at: str = ""
    last_changed_at: str = ""

    def get_hf_watermarks(self) -> dict[str, int]:
        return dict(self.hf_row_watermarks or {})


class ScrapeVersionStore:
    """Thread-safe SQLite WAL version store for incremental multi-medium scraping."""

    SCHEMA_VERSION = 1

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def __enter__(self) -> ScrapeVersionStore:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def _init_schema(self) -> None:
        with self._lock, self._conn:
            self._conn.execute("PRAGMA journal_mode=WAL;")
            self._conn.execute("PRAGMA synchronous=NORMAL;")
            self._conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS meta (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS source_versions (
                    source_id TEXT PRIMARY KEY,
                    route TEXT NOT NULL,
                    version_token TEXT NOT NULL DEFAULT '',
                    etag TEXT NOT NULL DEFAULT '',
                    last_modified TEXT NOT NULL DEFAULT '',
                    content_sha256 TEXT NOT NULL DEFAULT '',
                    pr_cursor_updated_at TEXT NOT NULL DEFAULT '',
                    hf_row_watermarks_json TEXT NOT NULL DEFAULT '{}',
                    generation INTEGER NOT NULL DEFAULT 0,
                    last_checked_at TEXT NOT NULL DEFAULT '',
                    last_changed_at TEXT NOT NULL DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS git_file_state (
                    source_id TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    blob_oid TEXT NOT NULL DEFAULT '',
                    content_sha256 TEXT NOT NULL DEFAULT '',
                    commit_sha TEXT NOT NULL DEFAULT '',
                    generation INTEGER NOT NULL DEFAULT 1,
                    deleted INTEGER NOT NULL DEFAULT 0,
                    updated_at TEXT NOT NULL DEFAULT '',
                    PRIMARY KEY (source_id, file_path)
                );

                CREATE TABLE IF NOT EXISTS seen_git_commits (
                    source_id TEXT NOT NULL,
                    commit_sha TEXT NOT NULL,
                    parent_sha TEXT NOT NULL DEFAULT '',
                    generation INTEGER NOT NULL DEFAULT 1,
                    captured_at TEXT NOT NULL DEFAULT '',
                    PRIMARY KEY (source_id, commit_sha)
                );

                CREATE TABLE IF NOT EXISTS seen_github_items (
                    source_id TEXT NOT NULL,
                    item_type TEXT NOT NULL,
                    item_number INTEGER NOT NULL,
                    updated_at TEXT NOT NULL DEFAULT '',
                    content_sha256 TEXT NOT NULL DEFAULT '',
                    generation INTEGER NOT NULL DEFAULT 1,
                    PRIMARY KEY (source_id, item_type, item_number)
                );

                CREATE TABLE IF NOT EXISTS seen_records (
                    source_id TEXT NOT NULL,
                    record_id TEXT NOT NULL,
                    content_sha256 TEXT NOT NULL,
                    generation INTEGER NOT NULL DEFAULT 1,
                    updated_at TEXT NOT NULL DEFAULT '',
                    PRIMARY KEY (source_id, record_id)
                );

                CREATE TABLE IF NOT EXISTS scrape_runs (
                    run_id TEXT PRIMARY KEY,
                    started_at TEXT NOT NULL,
                    finished_at TEXT NOT NULL DEFAULT '',
                    incremental INTEGER NOT NULL DEFAULT 1,
                    track_latest INTEGER NOT NULL DEFAULT 0,
                    sources_checked INTEGER NOT NULL DEFAULT 0,
                    sources_changed INTEGER NOT NULL DEFAULT 0,
                    sources_unchanged INTEGER NOT NULL DEFAULT 0,
                    delta_records INTEGER NOT NULL DEFAULT 0,
                    tombstones INTEGER NOT NULL DEFAULT 0
                );
                """
            )
            self._conn.execute(
                "INSERT OR REPLACE INTO meta (key, value) VALUES ('schema_version', ?)",
                (str(self.SCHEMA_VERSION),),
            )

    def get_source_state(self, source_id: str) -> SourceVersionState | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM source_versions WHERE source_id = ?",
                (source_id,),
            ).fetchone()
            if row is None:
                return None
            try:
                watermarks = json.loads(row["hf_row_watermarks_json"] or "{}")
            except json.JSONDecodeError:
                watermarks = {}
            return SourceVersionState(
                source_id=str(row["source_id"]),
                route=str(row["route"]),
                version_token=str(row["version_token"]),
                etag=str(row["etag"]),
                last_modified=str(row["last_modified"]),
                content_sha256=str(row["content_sha256"]),
                pr_cursor_updated_at=str(row["pr_cursor_updated_at"]),
                hf_row_watermarks={str(k): int(v) for k, v in watermarks.items()},
                generation=int(row["generation"]),
                last_checked_at=str(row["last_checked_at"]),
                last_changed_at=str(row["last_changed_at"]),
            )

    def upsert_source_state(
        self,
        *,
        source_id: str,
        route: str,
        version_token: str | None = None,
        etag: str | None = None,
        last_modified: str | None = None,
        content_sha256: str | None = None,
        pr_cursor_updated_at: str | None = None,
        hf_row_watermarks: dict[str, int] | None = None,
        bump_generation: bool = False,
    ) -> SourceVersionState:
        """Create or update a source's version watermark, optionally incrementing ``generation``."""
        now = _utc_now()
        with self._lock, self._conn:
            prev = self.get_source_state(source_id)
            next_gen = (prev.generation if prev else 0) + (1 if bump_generation else 0)
            if next_gen == 0 and bump_generation:
                next_gen = 1

            eff_version = version_token if version_token is not None else (prev.version_token if prev else "")
            eff_etag = etag if etag is not None else (prev.etag if prev else "")
            eff_lm = last_modified if last_modified is not None else (prev.last_modified if prev else "")
            eff_sha = content_sha256 if content_sha256 is not None else (prev.content_sha256 if prev else "")
            eff_pr = (
                pr_cursor_updated_at
                if pr_cursor_updated_at is not None
                else (prev.pr_cursor_updated_at if prev else "")
            )
            eff_hf = (
                hf_row_watermarks
                if hf_row_watermarks is not None
                else (prev.get_hf_watermarks() if prev else {})
            )
            eff_changed_at = now if bump_generation else (prev.last_changed_at if prev else "")

            self._conn.execute(
                """
                INSERT INTO source_versions (
                    source_id, route, version_token, etag, last_modified,
                    content_sha256, pr_cursor_updated_at, hf_row_watermarks_json,
                    generation, last_checked_at, last_changed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(source_id) DO UPDATE SET
                    route = excluded.route,
                    version_token = excluded.version_token,
                    etag = excluded.etag,
                    last_modified = excluded.last_modified,
                    content_sha256 = excluded.content_sha256,
                    pr_cursor_updated_at = excluded.pr_cursor_updated_at,
                    hf_row_watermarks_json = excluded.hf_row_watermarks_json,
                    generation = excluded.generation,
                    last_checked_at = excluded.last_checked_at,
                    last_changed_at = excluded.last_changed_at
                """,
                (
                    source_id,
                    route,
                    eff_version,
                    eff_etag,
                    eff_lm,
                    eff_sha,
                    eff_pr,
                    json.dumps(eff_hf, sort_keys=True),
                    next_gen,
                    now,
                    eff_changed_at,
                ),
            )
            return SourceVersionState(
                source_id=source_id,
                route=route,
                version_token=eff_version,
                etag=eff_etag,
                last_modified=eff_lm,
                content_sha256=eff_sha,
                pr_cursor_updated_at=eff_pr,
                hf_row_watermarks=eff_hf,
                generation=next_gen,
                last_checked_at=now,
                last_changed_at=eff_changed_at,
            )

    def get_git_file_map(self, source_id: str) -> dict[str, tuple[str, str]]:
        """Return ``{file_path: (blob_oid, content_sha256)}`` for all active files of ``source_id``."""
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT file_path, blob_oid, content_sha256
                FROM git_file_state
                WHERE source_id = ? AND deleted = 0
                """,
                (source_id,),
            ).fetchall()
            return {str(r["file_path"]): (str(r["blob_oid"]), str(r["content_sha256"])) for r in rows}

    def record_git_file_updates(
        self,
        source_id: str,
        *,
        commit_sha: str,
        generation: int,
        upserts: list[tuple[str, str, str]],
        deleted_paths: list[str] | None = None,
    ) -> None:
        """Persist added/modified file ``(file_path, blob_oid, content_sha256)`` and tombstones."""
        now = _utc_now()
        with self._lock, self._conn:
            if upserts:
                self._conn.executemany(
                    """
                    INSERT INTO git_file_state (
                        source_id, file_path, blob_oid, content_sha256,
                        commit_sha, generation, deleted, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, 0, ?)
                    ON CONFLICT(source_id, file_path) DO UPDATE SET
                        blob_oid = excluded.blob_oid,
                        content_sha256 = excluded.content_sha256,
                        commit_sha = excluded.commit_sha,
                        generation = excluded.generation,
                        deleted = 0,
                        updated_at = excluded.updated_at
                    """,
                    [(source_id, fp, oid, digest, commit_sha, generation, now) for fp, oid, digest in upserts],
                )
            if deleted_paths:
                self._conn.executemany(
                    """
                    INSERT INTO git_file_state (
                        source_id, file_path, blob_oid, content_sha256,
                        commit_sha, generation, deleted, updated_at
                    ) VALUES (?, ?, '', '', ?, ?, 1, ?)
                    ON CONFLICT(source_id, file_path) DO UPDATE SET
                        commit_sha = excluded.commit_sha,
                        generation = excluded.generation,
                        deleted = 1,
                        updated_at = excluded.updated_at
                    """,
                    [(source_id, fp, commit_sha, generation, now) for fp in deleted_paths],
                )

    def get_seen_commits(self, source_id: str) -> set[str]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT commit_sha FROM seen_git_commits WHERE source_id = ?",
                (source_id,),
            ).fetchall()
            return {str(r["commit_sha"]) for r in rows}

    def record_seen_commits(
        self,
        source_id: str,
        commits: list[tuple[str, str]],
        *,
        generation: int,
    ) -> None:
        if not commits:
            return
        now = _utc_now()
        with self._lock, self._conn:
            self._conn.executemany(
                """
                INSERT OR IGNORE INTO seen_git_commits (
                    source_id, commit_sha, parent_sha, generation, captured_at
                ) VALUES (?, ?, ?, ?, ?)
                """,
                [(source_id, sha, parent, generation, now) for sha, parent in commits],
            )

    def get_seen_github_items(self, source_id: str) -> dict[tuple[str, int], tuple[str, str]]:
        """Return ``{(item_type, item_number): (updated_at, content_sha256)}``."""
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT item_type, item_number, updated_at, content_sha256
                FROM seen_github_items
                WHERE source_id = ?
                """,
                (source_id,),
            ).fetchall()
            return {
                (str(r["item_type"]), int(r["item_number"])): (str(r["updated_at"]), str(r["content_sha256"]))
                for r in rows
            }

    def record_github_items(
        self,
        source_id: str,
        items: list[tuple[str, int, str, str]],
        *,
        generation: int,
    ) -> None:
        if not items:
            return
        with self._lock, self._conn:
            self._conn.executemany(
                """
                INSERT INTO seen_github_items (
                    source_id, item_type, item_number, updated_at, content_sha256, generation
                ) VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(source_id, item_type, item_number) DO UPDATE SET
                    updated_at = excluded.updated_at,
                    content_sha256 = excluded.content_sha256,
                    generation = excluded.generation
                """,
                [(source_id, itype, num, upd, sha, generation) for itype, num, upd, sha in items],
            )

    def get_seen_records(self, source_id: str) -> dict[str, str]:
        """Return ``{record_id: content_sha256}`` for non-git / community sources."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT record_id, content_sha256 FROM seen_records WHERE source_id = ?",
                (source_id,),
            ).fetchall()
            return {str(r["record_id"]): str(r["content_sha256"]) for r in rows}

    def record_seen_records(
        self,
        source_id: str,
        records: list[tuple[str, str]],
        *,
        generation: int,
    ) -> None:
        if not records:
            return
        now = _utc_now()
        with self._lock, self._conn:
            self._conn.executemany(
                """
                INSERT INTO seen_records (
                    source_id, record_id, content_sha256, generation, updated_at
                ) VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(source_id, record_id) DO UPDATE SET
                    content_sha256 = excluded.content_sha256,
                    generation = excluded.generation,
                    updated_at = excluded.updated_at
                """,
                [(source_id, rid, digest, generation, now) for rid, digest in records],
            )

    def log_scrape_run(
        self,
        *,
        run_id: str,
        started_at: str,
        finished_at: str,
        incremental: bool,
        track_latest: bool,
        sources_checked: int,
        sources_changed: int,
        sources_unchanged: int,
        delta_records: int,
        tombstones: int,
    ) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                """
                INSERT OR REPLACE INTO scrape_runs (
                    run_id, started_at, finished_at, incremental, track_latest,
                    sources_checked, sources_changed, sources_unchanged,
                    delta_records, tombstones
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    started_at,
                    finished_at,
                    1 if incremental else 0,
                    1 if track_latest else 0,
                    sources_checked,
                    sources_changed,
                    sources_unchanged,
                    delta_records,
                    tombstones,
                ),
            )

    def export_summary_json(self, path: Path) -> dict[str, Any]:
        """Write a human-readable snapshot of all tracked source versions."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM source_versions ORDER BY source_id ASC"
            ).fetchall()
            sources_map: dict[str, Any] = {}
            for r in rows:
                sources_map[str(r["source_id"])] = {
                    "route": str(r["route"]),
                    "version_token": str(r["version_token"]),
                    "etag": str(r["etag"]),
                    "last_modified": str(r["last_modified"]),
                    "content_sha256": str(r["content_sha256"]),
                    "pr_cursor_updated_at": str(r["pr_cursor_updated_at"]),
                    "hf_row_watermarks": json.loads(r["hf_row_watermarks_json"] or "{}"),
                    "generation": int(r["generation"]),
                    "last_checked_at": str(r["last_checked_at"]),
                    "last_changed_at": str(r["last_changed_at"]),
                }
        payload = {
            "schema_version": self.SCHEMA_VERSION,
            "exported_at": _utc_now(),
            "tracked_sources": len(sources_map),
            "sources": sources_map,
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        tmp.replace(path)
        return payload
