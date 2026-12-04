"""Incremental, version-tracked data preparation engine (Phase 05).

Executes the ordered stages in ``configs/data_prep/pipeline.yaml`` strictly over
newly arrived or modified raw records (and tombstones), persisting global exact
SHA-256 hashes, deterministic pure-Python MinHash LSH bands, logical record
versions, and pipeline config fingerprints in a stdlib SQLite WAL database so
incremental runs never re-index unchanged corpora.
"""

from __future__ import annotations

import ast
import hashlib
import json
import sqlite3
import struct
import time
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from the_colonel.config import find_repo_root, get_spdx_allowlist
from the_colonel.data_prep.decontamination import (
    DecontaminationIndex,
    content_sha256,
    tokenize,
)
from the_colonel.data_prep.pipeline import load_pipeline_plan, validate_pipeline_plan
from the_colonel.schemas import validate_instance
from the_colonel.scraping.hygiene import scan_file_license, scrub_secrets_and_pii
from the_colonel.scraping.spdx import is_allowed_spdx

# Mersenne prime 2^61 - 1 for deterministic 64-bit universal MinHash permutations.
_MERSENNE_PRIME = (1 << 61) - 1
_DEFAULT_NUM_PERM = 128
_DEFAULT_BANDS = 16


def _utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _mint_prep_run_id() -> str:
    return datetime.now(UTC).strftime("prep-%Y%m%dT%H%M%S%fZ")


def _make_permutations(num_perm: int) -> tuple[tuple[int, int], ...]:
    """Generate deterministic ``(a, b)`` universal hash coefficients without external RNG state."""
    coeffs: list[tuple[int, int]] = []
    for idx in range(num_perm):
        digest = hashlib.sha256(f"the-colonel-minhash-perm-{idx}".encode("ascii")).digest()
        a_raw, b_raw = struct.unpack(">QQ", digest[:16])
        a = (a_raw % (_MERSENNE_PRIME - 1)) + 1
        b = b_raw % _MERSENNE_PRIME
        coeffs.append((a, b))
    return tuple(coeffs)


_PERM_CACHE: dict[int, tuple[tuple[int, int], ...]] = {}


def _get_permutations(num_perm: int) -> tuple[tuple[int, int], ...]:
    if num_perm not in _PERM_CACHE:
        _PERM_CACHE[num_perm] = _make_permutations(num_perm)
    return _PERM_CACHE[num_perm]


def compute_minhash_signature(
    text: str,
    *,
    num_perm: int = _DEFAULT_NUM_PERM,
    shingle_size: int = 5,
) -> tuple[int, ...] | None:
    """Compute a deterministic MinHash signature over ``shingle_size`` token shingles."""
    tokens = tokenize(text)
    if len(tokens) < shingle_size:
        return None
    shingles = {
        " ".join(tokens[i : i + shingle_size])
        for i in range(len(tokens) - shingle_size + 1)
    }
    if not shingles:
        return None

    shingle_hashes = [
        int.from_bytes(hashlib.blake2b(s.encode("utf-8"), digest_size=8).digest(), "big")
        % _MERSENNE_PRIME
        for s in shingles
    ]
    perms = _get_permutations(num_perm)
    sig: list[int] = []
    for a, b in perms:
        best = _MERSENNE_PRIME
        for h in shingle_hashes:
            val = (a * h + b) % _MERSENNE_PRIME
            if val < best:
                best = val
        sig.append(best)
    return tuple(sig)


def pack_signature(sig: Sequence[int]) -> bytes:
    """Pack a MinHash signature into a compact binary blob for SQLite storage."""
    return struct.pack(f">{len(sig)}Q", *sig)


def unpack_signature(blob: bytes) -> tuple[int, ...]:
    """Unpack a binary MinHash signature blob."""
    count = len(blob) // 8
    return struct.unpack(f">{count}Q", blob)


def minhash_jaccard(sig_a: Sequence[int], sig_b: Sequence[int]) -> float:
    """Estimate Jaccard similarity from two equal-length MinHash signatures."""
    if not sig_a or len(sig_a) != len(sig_b):
        return 0.0
    matches = sum(1 for x, y in zip(sig_a, sig_b, strict=True) if x == y)
    return matches / len(sig_a)


def compute_lsh_bands(sig: Sequence[int], *, num_bands: int = _DEFAULT_BANDS) -> list[tuple[int, str]]:
    """Split ``sig`` into ``num_bands`` hashed LSH buckets for O(1) candidate lookup."""
    rows_per_band = max(1, len(sig) // num_bands)
    bands: list[tuple[int, str]] = []
    for band_idx in range(num_bands):
        start = band_idx * rows_per_band
        chunk = sig[start : start + rows_per_band]
        if not chunk:
            break
        packed = struct.pack(f">{len(chunk)}Q", *chunk)
        band_hash = hashlib.blake2b(packed, digest_size=8).hexdigest()
        bands.append((band_idx, band_hash))
    return bands


def compute_pipeline_fingerprint(
    plan: dict[str, Any],
    *,
    allowlist: Sequence[str],
    benchmark_fingerprint: str = "",
) -> str:
    """Hash active pipeline stages, SPDX allowlist, and benchmark index version."""
    canonical = json.dumps(
        {
            "version": plan.get("version", ""),
            "stages": plan.get("stages", []),
            "allowlist": sorted(allowlist),
            "benchmark_fingerprint": benchmark_fingerprint,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def extract_record_text(record: dict[str, Any]) -> str:
    """Return the primary textual/code payload from a raw scraped record."""
    for key in ("content", "diff", "code", "text"):
        val = record.get(key)
        if isinstance(val, str) and val.strip():
            return val
    if isinstance(record.get("row"), dict):
        return json.dumps(record["row"], sort_keys=True, ensure_ascii=False)
    return ""


def resolve_logical_id(record: dict[str, Any]) -> str:
    """Return stable logical identity across versions of the same file/PR/issue/doc."""
    explicit = record.get("logical_id")
    if isinstance(explicit, str) and explicit.strip():
        return explicit.strip()
    prov = record.get("provenance")
    if isinstance(prov, dict):
        src_id = str(record.get("source_id") or prov.get("repo") or "unknown")
        file_path = str(prov.get("file_path") or prov.get("record_id") or "")
        kind = str(record.get("record_kind") or "record")
        if kind == "optimization_commit_diff":
            return f"{src_id}:commit:{prov.get('commit_sha', '')}"
        if file_path:
            return f"{src_id}:{kind}:{file_path}"
        if prov.get("record_id"):
            return str(prov["record_id"])
    return f"unknown:{content_sha256(json.dumps(record, sort_keys=True))[:16]}"


def check_syntax_sanity(record: dict[str, Any], text: str) -> tuple[bool, str]:
    """Perform lightweight language-aware AST/structural validation (zero external deps)."""
    if not text.strip():
        return False, "empty_payload"
    if "\x00" in text:
        return False, "binary_nul_byte"

    prov = record.get("provenance") or {}
    file_path = str(prov.get("file_path") or "")
    ext = Path(file_path).suffix.lower()
    record_kind = str(record.get("record_kind") or "")

    # Skip AST parsing on unified diffs, markdown/docs, JSONL rows, PRs/issues.
    if record_kind in (
        "optimization_commit_diff",
        "github_pr",
        "github_issue",
        "hf_dataset_row",
        "call_for_data_submission",
        "arxiv_latex",
        "arxiv_markdown",
        "web_document_markdown",
        "web_document_text",
        "archive_spec_file",
    ):
        return True, "ok"

    if ext == ".py":
        try:
            ast.parse(text)
        except SyntaxError as exc:
            return False, f"python_syntax_error:{exc.msg}"
        return True, "python_ast_ok"

    if ext in {".cu", ".cuh", ".hip", ".metal", ".cl", ".c", ".cc", ".cpp", ".cxx", ".h", ".hpp", ".sycl"}:
        # Lightweight structural sanity: ensure meaningful tokens exist.
        if len(tokenize(text)) < 3:
            return False, "too_few_tokens"
        return True, "c_like_ok"

    return True, "ok"


def route_training_splits(record: dict[str, Any]) -> list[str]:
    """Determine which curated output split(s) a clean record belongs to."""
    splits: list[str] = []
    record_kind = str(record.get("record_kind") or "")
    prov = record.get("provenance") or {}
    role = str(prov.get("corpus_role") or "")
    stages = {str(s) for s in (record.get("training_stages") or [])}

    if record_kind in (
        "optimization_commit_diff",
        "github_pr",
        "github_issue",
        "call_for_data_submission",
    ) or role in ("optimization_evolution_diffs", "debugging_and_agent_traces"):
        splits.append("sft_traces")

    if "rlvr_task_pool" in stages and record_kind in ("snapshot_file", "hf_dataset_row"):
        splits.append("rlvr_candidates")

    if not splits or record_kind not in ("optimization_commit_diff", "github_pr", "github_issue"):
        if "curated_kernels" not in splits:
            splits.insert(0, "curated_kernels")

    return splits


class PrepVersionStore:
    """SQLite WAL state store for incremental Phase 05 data preparation & dedup."""

    SCHEMA_VERSION = 1

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path))
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> PrepVersionStore:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def _init_schema(self) -> None:
        with self._conn:
            self._conn.execute("PRAGMA journal_mode=WAL;")
            self._conn.execute("PRAGMA synchronous=NORMAL;")
            self._conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS meta (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS processed_inputs (
                    file_path TEXT PRIMARY KEY,
                    file_sha256 TEXT NOT NULL,
                    line_count INTEGER NOT NULL DEFAULT 0,
                    prep_run_id TEXT NOT NULL,
                    processed_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS logical_records (
                    logical_id TEXT PRIMARY KEY,
                    active_record_id TEXT NOT NULL,
                    source_id TEXT NOT NULL,
                    content_sha256 TEXT NOT NULL,
                    status TEXT NOT NULL,
                    splits_json TEXT NOT NULL DEFAULT '[]',
                    source_generation INTEGER NOT NULL DEFAULT 1,
                    prep_generation INTEGER NOT NULL DEFAULT 1,
                    pipeline_config_sha256 TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS seen_content_hashes (
                    content_sha256 TEXT PRIMARY KEY,
                    logical_id TEXT NOT NULL,
                    record_id TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS minhash_signatures (
                    logical_id TEXT PRIMARY KEY,
                    record_id TEXT NOT NULL,
                    sig_blob BLOB NOT NULL
                );

                CREATE TABLE IF NOT EXISTS minhash_bands (
                    band_idx INTEGER NOT NULL,
                    band_hash TEXT NOT NULL,
                    logical_id TEXT NOT NULL,
                    PRIMARY KEY (band_idx, band_hash, logical_id)
                );

                CREATE INDEX IF NOT EXISTS idx_minhash_bands_lookup
                    ON minhash_bands (band_idx, band_hash);

                CREATE TABLE IF NOT EXISTS prep_runs (
                    prep_run_id TEXT PRIMARY KEY,
                    started_at TEXT NOT NULL,
                    finished_at TEXT NOT NULL,
                    incremental INTEGER NOT NULL,
                    pipeline_config_sha256 TEXT NOT NULL,
                    inputs_scanned INTEGER NOT NULL,
                    inputs_skipped INTEGER NOT NULL,
                    records_evaluated INTEGER NOT NULL,
                    records_skipped_unchanged INTEGER NOT NULL,
                    kept INTEGER NOT NULL,
                    superseded INTEGER NOT NULL,
                    tombstoned INTEGER NOT NULL,
                    dropped_license INTEGER NOT NULL,
                    dropped_syntax INTEGER NOT NULL,
                    dropped_exact_dup INTEGER NOT NULL,
                    dropped_minhash_dup INTEGER NOT NULL,
                    dropped_contaminated INTEGER NOT NULL
                );
                """
            )
            self._conn.execute(
                "INSERT OR REPLACE INTO meta (key, value) VALUES ('schema_version', ?)",
                (str(self.SCHEMA_VERSION),),
            )

    def reset_for_full_rebuild(self) -> None:
        with self._conn:
            for tbl in (
                "processed_inputs",
                "logical_records",
                "seen_content_hashes",
                "minhash_signatures",
                "minhash_bands",
            ):
                self._conn.execute(f"DELETE FROM {tbl}")

    def get_meta(self, key: str) -> str:
        row = self._conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
        return str(row["value"]) if row else ""

    def set_meta(self, key: str, value: str) -> None:
        with self._conn:
            self._conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)", (key, value))

    def is_input_unchanged(self, file_path: str, file_sha256: str) -> bool:
        row = self._conn.execute(
            "SELECT file_sha256 FROM processed_inputs WHERE file_path = ?",
            (file_path,),
        ).fetchone()
        return row is not None and str(row["file_sha256"]) == file_sha256

    def mark_input_processed(
        self,
        file_path: str,
        file_sha256: str,
        line_count: int,
        prep_run_id: str,
    ) -> None:
        with self._conn:
            self._conn.execute(
                """
                INSERT OR REPLACE INTO processed_inputs (
                    file_path, file_sha256, line_count, prep_run_id, processed_at
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (file_path, file_sha256, line_count, prep_run_id, _utc_now()),
            )

    def get_logical_record(self, logical_id: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT * FROM logical_records WHERE logical_id = ?",
            (logical_id,),
        ).fetchone()
        return dict(row) if row is not None else None

    def remove_logical_indexes(self, logical_id: str) -> None:
        """Remove exact-hash and MinHash LSH entries for a superseded/deleted logical record."""
        with self._conn:
            self._conn.execute("DELETE FROM seen_content_hashes WHERE logical_id = ?", (logical_id,))
            self._conn.execute("DELETE FROM minhash_signatures WHERE logical_id = ?", (logical_id,))
            self._conn.execute("DELETE FROM minhash_bands WHERE logical_id = ?", (logical_id,))

    def has_exact_hash(self, digest: str, *, exclude_logical_id: str = "") -> str | None:
        row = self._conn.execute(
            "SELECT logical_id, record_id FROM seen_content_hashes WHERE content_sha256 = ?",
            (digest,),
        ).fetchone()
        if row is None:
            return None
        if exclude_logical_id and str(row["logical_id"]) == exclude_logical_id:
            return None
        return str(row["record_id"])

    def find_minhash_duplicate(
        self,
        sig: Sequence[int],
        *,
        threshold: float,
        num_bands: int = _DEFAULT_BANDS,
        exclude_logical_id: str = "",
    ) -> tuple[str, float] | None:
        bands = compute_lsh_bands(sig, num_bands=num_bands)
        candidates: set[str] = set()
        for band_idx, band_hash in bands:
            rows = self._conn.execute(
                "SELECT logical_id FROM minhash_bands WHERE band_idx = ? AND band_hash = ?",
                (band_idx, band_hash),
            ).fetchall()
            for r in rows:
                cand_id = str(r["logical_id"])
                if cand_id != exclude_logical_id:
                    candidates.add(cand_id)

        best_match: tuple[str, float] | None = None
        for cand_id in candidates:
            row = self._conn.execute(
                "SELECT record_id, sig_blob FROM minhash_signatures WHERE logical_id = ?",
                (cand_id,),
            ).fetchone()
            if row is None:
                continue
            cand_sig = unpack_signature(bytes(row["sig_blob"]))
            sim = minhash_jaccard(sig, cand_sig)
            if sim >= threshold and (best_match is None or sim > best_match[1]):
                best_match = (str(row["record_id"]), round(sim, 4))
        return best_match

    def register_kept_record(
        self,
        *,
        logical_id: str,
        record_id: str,
        source_id: str,
        digest: str,
        splits: Sequence[str],
        source_generation: int,
        prep_generation: int,
        pipeline_config_sha256: str,
        minhash_sig: Sequence[int] | None,
        num_bands: int = _DEFAULT_BANDS,
    ) -> None:
        now = _utc_now()
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO logical_records (
                    logical_id, active_record_id, source_id, content_sha256, status,
                    splits_json, source_generation, prep_generation, pipeline_config_sha256, updated_at
                ) VALUES (?, ?, ?, ?, 'kept', ?, ?, ?, ?, ?)
                ON CONFLICT(logical_id) DO UPDATE SET
                    active_record_id = excluded.active_record_id,
                    source_id = excluded.source_id,
                    content_sha256 = excluded.content_sha256,
                    status = 'kept',
                    splits_json = excluded.splits_json,
                    source_generation = excluded.source_generation,
                    prep_generation = excluded.prep_generation,
                    pipeline_config_sha256 = excluded.pipeline_config_sha256,
                    updated_at = excluded.updated_at
                """,
                (
                    logical_id,
                    record_id,
                    source_id,
                    digest,
                    json.dumps(list(splits)),
                    source_generation,
                    prep_generation,
                    pipeline_config_sha256,
                    now,
                ),
            )
            self._conn.execute(
                """
                INSERT OR REPLACE INTO seen_content_hashes (content_sha256, logical_id, record_id)
                VALUES (?, ?, ?)
                """,
                (digest, logical_id, record_id),
            )
            if minhash_sig is not None:
                self._conn.execute(
                    """
                    INSERT OR REPLACE INTO minhash_signatures (logical_id, record_id, sig_blob)
                    VALUES (?, ?, ?)
                    """,
                    (logical_id, record_id, pack_signature(minhash_sig)),
                )
                self._conn.executemany(
                    """
                    INSERT OR IGNORE INTO minhash_bands (band_idx, band_hash, logical_id)
                    VALUES (?, ?, ?)
                    """,
                    [
                        (b_idx, b_hash, logical_id)
                        for b_idx, b_hash in compute_lsh_bands(minhash_sig, num_bands=num_bands)
                    ],
                )

    def register_non_kept_record(
        self,
        *,
        logical_id: str,
        record_id: str,
        source_id: str,
        digest: str,
        status: str,
        source_generation: int,
        prep_generation: int,
        pipeline_config_sha256: str,
    ) -> None:
        now = _utc_now()
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO logical_records (
                    logical_id, active_record_id, source_id, content_sha256, status,
                    splits_json, source_generation, prep_generation, pipeline_config_sha256, updated_at
                ) VALUES (?, ?, ?, ?, ?, '[]', ?, ?, ?, ?)
                ON CONFLICT(logical_id) DO UPDATE SET
                    active_record_id = excluded.active_record_id,
                    source_id = excluded.source_id,
                    content_sha256 = excluded.content_sha256,
                    status = excluded.status,
                    splits_json = '[]',
                    source_generation = excluded.source_generation,
                    prep_generation = excluded.prep_generation,
                    pipeline_config_sha256 = excluded.pipeline_config_sha256,
                    updated_at = excluded.updated_at
                """,
                (
                    logical_id,
                    record_id,
                    source_id,
                    digest,
                    status,
                    source_generation,
                    prep_generation,
                    pipeline_config_sha256,
                    now,
                ),
            )

    def log_prep_run(self, summary: dict[str, Any]) -> None:
        with self._conn:
            self._conn.execute(
                """
                INSERT OR REPLACE INTO prep_runs (
                    prep_run_id, started_at, finished_at, incremental, pipeline_config_sha256,
                    inputs_scanned, inputs_skipped, records_evaluated, records_skipped_unchanged,
                    kept, superseded, tombstoned, dropped_license, dropped_syntax,
                    dropped_exact_dup, dropped_minhash_dup, dropped_contaminated
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    summary["prep_run_id"],
                    summary["started_at"],
                    summary["finished_at"],
                    1 if summary["incremental"] else 0,
                    summary["pipeline_config_sha256"],
                    summary["inputs_scanned"],
                    summary["inputs_skipped"],
                    summary["records_evaluated"],
                    summary["records_skipped_unchanged"],
                    summary["kept"],
                    summary["superseded"],
                    summary["tombstoned"],
                    summary["dropped_license"],
                    summary["dropped_syntax"],
                    summary["dropped_exact_dup"],
                    summary["dropped_minhash_dup"],
                    summary["dropped_contaminated"],
                ),
            )

    def export_state_summary(self, path: Path) -> dict[str, Any]:
        counts_rows = self._conn.execute(
            "SELECT status, COUNT(*) AS cnt FROM logical_records GROUP BY status"
        ).fetchall()
        status_counts = {str(r["status"]): int(r["cnt"]) for r in counts_rows}
        runs_count = int(self._conn.execute("SELECT COUNT(*) FROM prep_runs").fetchone()[0])
        payload = {
            "schema_version": self.SCHEMA_VERSION,
            "exported_at": _utc_now(),
            "last_pipeline_config_sha256": self.get_meta("last_pipeline_config_sha256"),
            "total_prep_runs": runs_count,
            "logical_record_counts": status_counts,
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        tmp.replace(path)
        return payload


@dataclass
class PrepConfig:
    """Runtime options for ``colonel prep --run``."""

    input_dir: Path = Path("data/raw")
    output_dir: Path = Path("data/curated")
    pipeline_config_path: Path | None = None
    benchmark_dir: Path | None = None
    decontam_report_path: Path | None = None
    incremental: bool = True
    prefer_deltas: bool = True
    prep_run_id: str = ""


def _discover_input_files(input_dir: Path, *, prefer_deltas: bool = True) -> list[Path]:
    """Discover raw JSONL inputs, preferring ordered ``deltas/<run_id>/*.delta.jsonl`` when present."""
    deltas_root = input_dir / "deltas"
    if prefer_deltas and deltas_root.is_dir():
        delta_files = sorted(deltas_root.glob("*/*.delta.jsonl"))
        if delta_files:
            return delta_files

    manifests_dir = input_dir / "manifests"
    if manifests_dir.is_dir():
        manifest_files = sorted(p for p in manifests_dir.glob("*.jsonl") if not p.name.startswith("_"))
        if manifest_files:
            return manifest_files

    if input_dir.is_file() and input_dir.suffix.lower() == ".jsonl":
        return [input_dir]

    if input_dir.is_dir():
        return sorted(p for p in input_dir.glob("*.jsonl") if not p.name.startswith("_"))
    return []


def _load_benchmark_index(
    benchmark_dir: Path | None,
    *,
    ngram_size: int = 13,
    min_overlap_ratio: float = 0.2,
) -> tuple[DecontaminationIndex, list[str], str]:
    """Load read-only benchmark reference snippets from ``benchmark_dir`` into ``DecontaminationIndex``."""
    index = DecontaminationIndex(ngram_size=ngram_size, min_overlap_ratio=min_overlap_ratio)
    if benchmark_dir is None or not benchmark_dir.is_dir():
        return index, [], ""

    loaded_suites: list[str] = []
    hasher = hashlib.sha256()
    for path in sorted(benchmark_dir.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in {".jsonl", ".json", ".py", ".cu", ".txt"}:
            continue
        suite_name = path.stem
        raw = path.read_bytes()
        hasher.update(f"{path.name}:".encode("utf-8"))
        hasher.update(hashlib.sha256(raw).digest())

        text = raw.decode("utf-8", errors="replace")
        added = 0
        if path.suffix.lower() == ".jsonl":
            for line in text.splitlines():
                if not line.strip():
                    continue
                obj = json.loads(line)
                if isinstance(obj, dict):
                    snippet = extract_record_text(obj) or str(obj.get("prompt", ""))
                    if snippet.strip():
                        index.add_benchmark_item(suite_name, snippet)
                        added += 1
        elif path.suffix.lower() == ".json":
            parsed = json.loads(text)
            items = parsed if isinstance(parsed, list) else [parsed]
            for obj in items:
                if isinstance(obj, dict):
                    snippet = extract_record_text(obj) or str(obj.get("prompt", ""))
                    if snippet.strip():
                        index.add_benchmark_item(suite_name, snippet)
                        added += 1
        else:
            if text.strip():
                index.add_benchmark_item(suite_name, text)
                added += 1

        if added > 0:
            loaded_suites.append(suite_name)

    return index, sorted(set(loaded_suites)), hasher.hexdigest() if loaded_suites else ""


def _file_sha256(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()


def _write_jsonl_rows(path: Path, rows: Sequence[dict[str, Any]], *, append: bool = False) -> None:
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = "a" if (append and path.is_file()) else "w"
    with path.open(mode, encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n")


def run_incremental_prep(
    config: PrepConfig,
    *,
    repo_root: Path | None = None,
    allowlist: Iterable[str] | None = None,
) -> dict[str, Any]:
    """Run the ordered Phase 05 data-prep pipeline incrementally over new/modified raw records."""
    root = repo_root or find_repo_root()
    plan = load_pipeline_plan(path=config.pipeline_config_path, repo_root=root)
    plan_errors = validate_pipeline_plan(plan, repo_root=root)
    if plan_errors:
        raise ValueError("Invalid pipeline.yaml:\n" + "\n".join(f"  - {e}" for e in plan_errors))

    allowed = tuple(allowlist) if allowlist is not None else get_spdx_allowlist(root)
    stages_by_name = {
        str(s["name"]): s for s in plan.get("stages", []) if isinstance(s, dict) and s.get("name")
    }

    minhash_stage = stages_by_name.get("minhash_dedup", {})
    minhash_enabled = bool(minhash_stage.get("enabled", True))
    minhash_params = minhash_stage.get("params", {}) or {}
    num_perm = int(minhash_params.get("num_perm", _DEFAULT_NUM_PERM))
    jaccard_thresh = float(minhash_params.get("jaccard_threshold", 0.85))
    shingle_size = int(minhash_params.get("shingle_size", 5))

    decontam_stage = stages_by_name.get("decontamination", {})
    decontam_params = decontam_stage.get("params", {}) or {}
    ngram_size = int(decontam_params.get("ngram_size", 13))
    min_overlap = float(decontam_params.get("min_overlap_ratio", 0.2))

    decontam_index, loaded_suites, bench_fp = _load_benchmark_index(
        config.benchmark_dir,
        ngram_size=ngram_size,
        min_overlap_ratio=min_overlap,
    )
    config_fp = compute_pipeline_fingerprint(plan, allowlist=allowed, benchmark_fingerprint=bench_fp)

    prep_run_id = config.prep_run_id or _mint_prep_run_id()
    started_at = _utc_now()
    t0 = time.monotonic()

    state_db_path = config.output_dir / "state" / "prep_state.sqlite"
    state_json_path = config.output_dir / "state" / "prep_versions.json"
    delta_out_dir = config.output_dir / "deltas" / prep_run_id

    input_files = _discover_input_files(config.input_dir, prefer_deltas=config.prefer_deltas)

    stats: dict[str, int] = {
        "inputs_scanned": 0,
        "inputs_skipped": 0,
        "records_evaluated": 0,
        "records_skipped_unchanged": 0,
        "kept": 0,
        "superseded": 0,
        "tombstoned": 0,
        "dropped_license": 0,
        "dropped_syntax": 0,
        "dropped_exact_dup": 0,
        "dropped_minhash_dup": 0,
        "dropped_contaminated": 0,
    }
    split_buffers: dict[str, list[dict[str, Any]]] = {
        "curated_kernels": [],
        "sft_traces": [],
        "rlvr_candidates": [],
    }
    tombstone_buffer: list[dict[str, Any]] = []
    contaminated_log: list[dict[str, Any]] = []

    with PrepVersionStore(state_db_path) as store:
        prev_fp = store.get_meta("last_pipeline_config_sha256")
        config_changed = bool(prev_fp and prev_fp != config_fp)

        if not config.incremental:
            store.reset_for_full_rebuild()

        for fpath in input_files:
            file_key = str(fpath.resolve())
            f_sha = _file_sha256(fpath)
            if config.incremental and not config_changed and store.is_input_unchanged(file_key, f_sha):
                stats["inputs_skipped"] += 1
                continue

            stats["inputs_scanned"] += 1
            line_count = 0
            with fpath.open("r", encoding="utf-8") as handle:
                for raw_line in handle:
                    stripped = raw_line.strip()
                    if not stripped:
                        continue
                    line_count += 1
                    rec = json.loads(stripped)
                    if not isinstance(rec, dict):
                        continue

                    logical_id = resolve_logical_id(rec)
                    source_id = str(rec.get("source_id") or "unknown")
                    source_gen = int(rec.get("source_generation", 1))
                    prev_rec = store.get_logical_record(logical_id)
                    next_prep_gen = (int(prev_rec["prep_generation"]) if prev_rec else 0) + 1

                    # Handle explicit deletions / tombstones from incremental scraper deltas.
                    if rec.get("record_kind") == "tombstone" or rec.get("change_type") == "deleted":
                        stats["records_evaluated"] += 1
                        if prev_rec is not None and prev_rec["status"] != "deleted":
                            store.remove_logical_indexes(logical_id)
                            store.register_non_kept_record(
                                logical_id=logical_id,
                                record_id=str(prev_rec["active_record_id"]),
                                source_id=source_id,
                                digest="",
                                status="deleted",
                                source_generation=source_gen,
                                prep_generation=next_prep_gen,
                                pipeline_config_sha256=config_fp,
                            )
                            tombstone_buffer.append(
                                {
                                    "logical_id": logical_id,
                                    "superseded_record_id": str(prev_rec["active_record_id"]),
                                    "reason": "upstream_deleted",
                                    "source_id": source_id,
                                    "prep_run_id": prep_run_id,
                                }
                            )
                            stats["tombstoned"] += 1
                        continue

                    text = extract_record_text(rec)
                    prov = rec.get("provenance")
                    if not isinstance(prov, dict):
                        stats["records_evaluated"] += 1
                        stats["dropped_license"] += 1
                        continue

                    record_id = str(prov.get("record_id") or logical_id)
                    scrub = scrub_secrets_and_pii(text)
                    digest = content_sha256(scrub.text, normalize=True)

                    # Skip unchanged logical records when pipeline fingerprint matches.
                    if (
                        config.incremental
                        and prev_rec is not None
                        and prev_rec["content_sha256"] == digest
                        and prev_rec["pipeline_config_sha256"] == config_fp
                        and prev_rec["status"] != "deleted"
                    ):
                        stats["records_skipped_unchanged"] += 1
                        continue

                    stats["records_evaluated"] += 1

                    # If modifying an existing kept logical record, remove old dedup indexes & emit tombstone.
                    if prev_rec is not None and prev_rec["status"] == "kept":
                        store.remove_logical_indexes(logical_id)
                        tombstone_buffer.append(
                            {
                                "logical_id": logical_id,
                                "superseded_record_id": str(prev_rec["active_record_id"]),
                                "replaced_by_record_id": record_id,
                                "reason": "upstream_modified",
                                "source_id": source_id,
                                "prep_run_id": prep_run_id,
                            }
                        )
                        stats["superseded"] += 1

                    # Stage 1: license_gate
                    prov_errs = validate_instance(prov, "provenance_record", repo_root=root)
                    spdx = str(prov.get("spdx_license") or "")
                    lic_scan = scan_file_license(scrub.text, repo_spdx=spdx, allowlist=allowed)
                    if prov_errs or not is_allowed_spdx(spdx, allowed) or not lic_scan.allowed:
                        store.register_non_kept_record(
                            logical_id=logical_id,
                            record_id=record_id,
                            source_id=source_id,
                            digest=digest,
                            status="dropped_license",
                            source_generation=source_gen,
                            prep_generation=next_prep_gen,
                            pipeline_config_sha256=config_fp,
                        )
                        stats["dropped_license"] += 1
                        continue

                    # Stage 2: ast_syntax_check + closed-thinking guard
                    syntax_ok, _syntax_reason = check_syntax_sanity(rec, scrub.text)
                    if not syntax_ok or scrub.closed_thinking_detected:
                        store.register_non_kept_record(
                            logical_id=logical_id,
                            record_id=record_id,
                            source_id=source_id,
                            digest=digest,
                            status="dropped_syntax",
                            source_generation=source_gen,
                            prep_generation=next_prep_gen,
                            pipeline_config_sha256=config_fp,
                        )
                        stats["dropped_syntax"] += 1
                        continue

                    # Stage 3: exact_dedup (global persistent SHA-256)
                    if store.has_exact_hash(digest, exclude_logical_id=logical_id) is not None:
                        store.register_non_kept_record(
                            logical_id=logical_id,
                            record_id=record_id,
                            source_id=source_id,
                            digest=digest,
                            status="dropped_exact_dup",
                            source_generation=source_gen,
                            prep_generation=next_prep_gen,
                            pipeline_config_sha256=config_fp,
                        )
                        stats["dropped_exact_dup"] += 1
                        continue

                    # Stage 4: minhash_dedup (global persistent LSH bands)
                    sig: tuple[int, ...] | None = None
                    if minhash_enabled:
                        sig = compute_minhash_signature(
                            scrub.text, num_perm=num_perm, shingle_size=shingle_size
                        )
                        if sig is not None:
                            dup = store.find_minhash_duplicate(
                                sig,
                                threshold=jaccard_thresh,
                                exclude_logical_id=logical_id,
                            )
                            if dup is not None:
                                store.register_non_kept_record(
                                    logical_id=logical_id,
                                    record_id=record_id,
                                    source_id=source_id,
                                    digest=digest,
                                    status="dropped_minhash_dup",
                                    source_generation=source_gen,
                                    prep_generation=next_prep_gen,
                                    pipeline_config_sha256=config_fp,
                                )
                                stats["dropped_minhash_dup"] += 1
                                continue

                    # Stage 5: decontamination
                    if loaded_suites:
                        match = decontam_index.check(scrub.text)
                        if match.contaminated:
                            store.register_non_kept_record(
                                logical_id=logical_id,
                                record_id=record_id,
                                source_id=source_id,
                                digest=digest,
                                status="dropped_contaminated",
                                source_generation=source_gen,
                                prep_generation=next_prep_gen,
                                pipeline_config_sha256=config_fp,
                            )
                            contaminated_log.append(
                                {
                                    "logical_id": logical_id,
                                    "record_id": record_id,
                                    "source_id": source_id,
                                    "reason": match.reason,
                                    "matched_benchmarks": list(match.matched_benchmarks),
                                    "overlap_ratio": match.overlap_ratio,
                                }
                            )
                            stats["dropped_contaminated"] += 1
                            continue

                    # Record survived all gates -> emit curated versioned row
                    clean_prov = dict(prov)
                    clean_prov["content_sha256"] = digest
                    clean_prov["decontaminated"] = bool(loaded_suites)
                    clean_rec = dict(rec)
                    if "content" in clean_rec:
                        clean_rec["content"] = scrub.text
                    elif "diff" in clean_rec:
                        clean_rec["diff"] = scrub.text
                    clean_rec["logical_id"] = logical_id
                    clean_rec["prep_run_id"] = prep_run_id
                    clean_rec["prep_generation"] = next_prep_gen
                    clean_rec["provenance"] = clean_prov

                    splits = route_training_splits(clean_rec)
                    store.register_kept_record(
                        logical_id=logical_id,
                        record_id=record_id,
                        source_id=source_id,
                        digest=digest,
                        splits=splits,
                        source_generation=source_gen,
                        prep_generation=next_prep_gen,
                        pipeline_config_sha256=config_fp,
                        minhash_sig=sig,
                    )
                    for split_name in splits:
                        split_buffers[split_name].append(clean_rec)
                    stats["kept"] += 1

            store.mark_input_processed(file_key, f_sha, line_count, prep_run_id)

        # Write delta batches and append/write cumulative splits.
        append_cumulative = config.incremental
        for split_name, rows in split_buffers.items():
            if rows:
                _write_jsonl_rows(delta_out_dir / f"{split_name}.jsonl", rows, append=False)
                _write_jsonl_rows(config.output_dir / f"{split_name}.jsonl", rows, append=append_cumulative)

        if tombstone_buffer:
            _write_jsonl_rows(delta_out_dir / "tombstones.jsonl", tombstone_buffer, append=False)
            _write_jsonl_rows(config.output_dir / "tombstones.jsonl", tombstone_buffer, append=append_cumulative)

        finished_at = _utc_now()
        summary: dict[str, Any] = {
            "prep_run_id": prep_run_id,
            "started_at": started_at,
            "finished_at": finished_at,
            "elapsed_seconds": round(time.monotonic() - t0, 3),
            "incremental": config.incremental,
            "pipeline_config_sha256": config_fp,
            "config_changed_since_last_run": config_changed,
            "benchmarks_indexed": loaded_suites,
            "decontamination_verified": bool(loaded_suites),
            "input_dir": str(config.input_dir),
            "output_dir": str(config.output_dir),
            "delta_output_dir": str(delta_out_dir),
            "state_db_path": str(state_db_path),
            "split_counts": {k: len(v) for k, v in split_buffers.items()},
            **stats,
        }

        store.set_meta("last_pipeline_config_sha256", config_fp)
        store.log_prep_run(summary)
        store.export_state_summary(state_json_path)

    delta_out_dir.mkdir(parents=True, exist_ok=True)
    (delta_out_dir / "_prep_summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    report_path = config.decontam_report_path or (config.output_dir / "decontamination_report.json")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(
        json.dumps(
            {
                "prep_run_id": prep_run_id,
                "timestamp": finished_at,
                "benchmarks_indexed": loaded_suites,
                "decontamination_verified": bool(loaded_suites),
                "records_evaluated": stats["records_evaluated"],
                "kept_clean": stats["kept"],
                "contaminated_dropped": stats["dropped_contaminated"],
                "flagged": contaminated_log,
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    summary["decontamination_report_path"] = str(report_path)
    return summary
