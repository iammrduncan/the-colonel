"""Pinned-commit Git snapshot extraction and optimization commit/PR evolution mining."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from the_colonel.data_prep.decontamination import content_sha256
from the_colonel.scraping.hygiene import scan_file_license, scrub_secrets_and_pii
from the_colonel.scraping.registry import SourceSpec, matches_source_globs

DEFAULT_ALLOWED_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".cu",
        ".cuh",
        ".ptx",
        ".sass",
        ".hip",
        ".metal",
        ".cl",
        ".sycl",
        ".mlir",
        ".td",
        ".ll",
        ".wgsl",
        ".comp",
        ".glsl",
        ".hlsl",
        ".py",
        ".pyi",
        ".ipynb",
        ".c",
        ".cc",
        ".cpp",
        ".cxx",
        ".h",
        ".hh",
        ".hpp",
        ".hxx",
        ".inl",
        ".s",
        ".S",
        ".asm",
        ".rs",
        ".go",
        ".zig",
        ".sh",
        ".cmake",
        ".mk",
        ".md",
        ".rst",
        ".adoc",
        ".txt",
        ".tex",
        ".xml",
        ".yaml",
        ".yml",
        ".json",
        ".toml",
        ".csv",
    }
)

DEFAULT_ALLOWED_FILENAMES: frozenset[str] = frozenset(
    {"CMakeLists.txt", "Makefile", "meson.build", "BUILD", "BUILD.bazel"}
)

DEFAULT_BINARY_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".png",
        ".jpg",
        ".jpeg",
        ".gif",
        ".bmp",
        ".ico",
        ".icns",
        ".svg",
        ".webp",
        ".mp4",
        ".mov",
        ".avi",
        ".wav",
        ".mp3",
        ".pdf",
        ".zip",
        ".tar",
        ".gz",
        ".tgz",
        ".bz2",
        ".xz",
        ".7z",
        ".whl",
        ".egg",
        ".jar",
        ".so",
        ".dylib",
        ".dll",
        ".a",
        ".lib",
        ".o",
        ".obj",
        ".exe",
        ".bin",
        ".dat",
        ".pt",
        ".pth",
        ".safetensors",
        ".gguf",
        ".onnx",
        ".pb",
        ".npy",
        ".npz",
        ".cubin",
        ".fatbin",
        ".hsaco",
        ".metallib",
        ".axmodel",
        ".ncu-rep",
        ".nsys-rep",
        ".pyc",
        ".pyo",
        ".class",
        ".wasm",
        ".ttf",
        ".otf",
        ".woff",
        ".woff2",
    }
)

CODE_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".cu",
        ".cuh",
        ".ptx",
        ".sass",
        ".hip",
        ".metal",
        ".cl",
        ".sycl",
        ".mlir",
        ".td",
        ".wgsl",
        ".comp",
        ".glsl",
        ".py",
        ".c",
        ".cc",
        ".cpp",
        ".cxx",
        ".h",
        ".hh",
        ".hpp",
        ".hxx",
        ".inl",
        ".s",
        ".S",
        ".asm",
        ".rs",
        ".zig",
    }
)

_EXT_TO_DSL: dict[str, str] = {
    ".cu": "cuda",
    ".cuh": "cuda",
    ".ptx": "ptx",
    ".sass": "sass",
    ".hip": "hip",
    ".metal": "metal",
    ".cl": "opencl",
    ".mlir": "mlir",
    ".td": "mlir",
    ".wgsl": "vulkan",
    ".comp": "vulkan",
    ".glsl": "vulkan",
    ".s": "asm",
    ".S": "asm",
    ".asm": "asm",
    ".c": "c",
    ".cc": "cpp",
    ".cpp": "cpp",
    ".cxx": "cpp",
    ".h": "cpp",
    ".hpp": "cpp",
    ".inl": "cpp",
}

_OPT_COMMIT_KEYWORDS: tuple[tuple[str, int], ...] = (
    ("speedup", 3),
    ("faster", 2),
    ("optimiz", 2),
    ("perf", 2),
    ("throughput", 2),
    ("latency", 2),
    ("tflops", 3),
    ("gb/s", 3),
    ("fuse", 2),
    ("fused", 2),
    ("fusion", 2),
    ("tiling", 2),
    ("tile", 1),
    ("shared mem", 2),
    ("smem", 2),
    ("warp", 2),
    ("wavefront", 2),
    ("wgmma", 3),
    ("tma", 2),
    ("mma", 2),
    ("wmma", 2),
    ("tensor core", 2),
    ("occupancy", 2),
    ("coalesc", 2),
    ("bank conflict", 3),
    ("vectoriz", 2),
    ("unroll", 2),
    ("register", 1),
    ("quant", 2),
    ("fp8", 2),
    ("fp4", 2),
    ("nvfp4", 3),
    ("mxfp4", 3),
    ("int4", 2),
    ("int8", 2),
    ("kv cache", 2),
    ("kv-cache", 2),
    ("paged", 2),
    ("flash", 1),
    ("gemm", 2),
    ("gemv", 2),
    ("cutlass", 2),
    ("cute", 2),
    ("triton", 2),
    ("cuda", 1),
    ("ptx", 2),
    ("sass", 2),
    ("hip", 1),
    ("rocm", 1),
    ("metal", 1),
    ("mlx", 1),
    ("sycl", 1),
    ("avx", 2),
    ("neon", 2),
    ("simd", 2),
    ("kernel", 1),
    ("bench", 1),
)

_PR_NUMBER_RE = re.compile(r"(?:\(#(\d+)\)|Merge pull request #(\d+)\b)")
_HEX_SHA_RE = re.compile(r"^[0-9a-f]{7,40}$")


def utc_now_iso() -> str:
    """Return current UTC timestamp formatted for ``provenance_record.schema.json``."""
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def repo_slug_from_url(url: str) -> str:
    """Extract ``owner/repo`` (or host path) from a repository URL."""
    parsed = urlparse(url)
    path = parsed.path.strip("/")
    if path.endswith(".git"):
        path = path[:-4]
    return path or url


def infer_target_dsl(rel_path: str, source_dsls: Sequence[str] = ()) -> str:
    """Infer a concise ``target_dsl`` string from file extension and source metadata."""
    ext = Path(rel_path).suffix
    lower_ext = ext.lower()
    if ext in _EXT_TO_DSL:
        return _EXT_TO_DSL[ext]
    if lower_ext in _EXT_TO_DSL:
        return _EXT_TO_DSL[lower_ext]
    if lower_ext in {".py", ".pyi", ".ipynb"}:
        for preferred in ("triton", "cutedsl", "cute", "mlx", "inductor", "vllm", "sglang"):
            if preferred in source_dsls:
                return preferred
        return "python"
    if source_dsls:
        return str(source_dsls[0])
    return "docs"


def make_record_id(prefix: str, *parts: str) -> str:
    """Build a deterministic ``record_id`` strictly bounded to <= 160 chars."""
    joined = ":".join([prefix, *parts])
    if len(joined) <= 160:
        return joined
    digest = hashlib.sha256(joined.encode("utf-8")).hexdigest()[:16]
    keep = max(8, 160 - len(prefix) - len(digest) - 2)
    tail = ":".join(parts)[:keep]
    return f"{prefix}:{tail}:{digest}"


def _git_env() -> dict[str, str]:
    env = dict(os.environ)
    env["GIT_TERMINAL_PROMPT"] = "0"
    env.setdefault("LC_ALL", "C")
    return env


def _github_auth_args(url: str, github_token: str | None) -> list[str]:
    if not github_token:
        return []
    host = urlparse(url).netloc.lower()
    if host != "github.com":
        return []
    raw = f"x-access-token:{github_token}".encode()
    encoded = base64.b64encode(raw).decode("ascii")
    return ["-c", f"http.https://github.com/.extraheader=AUTHORIZATION: basic {encoded}"]


def _run_git(
    args: list[str],
    *,
    cwd: Path | None = None,
    timeout: int = 300,
    check: bool = True,
) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        ["git", *args],
        cwd=str(cwd) if cwd is not None else None,
        env=_git_env(),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout,
        check=check,
    )


def resolve_remote_head_sha(
    url: str,
    *,
    github_token: str | None = None,
    timeout: int = 60,
) -> str:
    """Resolve remote repository ``HEAD`` commit SHA via ``git ls-remote`` without cloning."""
    auth_args = _github_auth_args(url, github_token)
    proc = _run_git([*auth_args, "ls-remote", url, "HEAD"], timeout=timeout)
    first_line = proc.stdout.decode("utf-8", errors="replace").splitlines()
    if not first_line:
        raise RuntimeError(f"git ls-remote returned no HEAD ref for {url}")
    sha = first_line[0].split()[0].strip()
    if not _HEX_SHA_RE.match(sha):
        raise RuntimeError(f"Unexpected HEAD SHA '{sha}' from git ls-remote for {url}")
    return sha


def clone_or_fetch_repo(
    url: str,
    dest_dir: Path,
    *,
    commit_sha: str = "",
    depth: int = 200,
    track_latest: bool = False,
    github_token: str | None = None,
    timeout: int = 300,
) -> str:
    """Clone (treeless) or fetch ``url`` into ``dest_dir`` and resolve target ``commit_sha``."""
    dest_dir.parent.mkdir(parents=True, exist_ok=True)
    auth_args = _github_auth_args(url, github_token)
    depth_args = ["--depth", str(depth)] if depth > 0 else []

    if not (dest_dir / ".git").exists():
        _run_git(
            [
                *auth_args,
                "clone",
                "--filter=blob:none",
                "--no-checkout",
                *depth_args,
                url,
                str(dest_dir),
            ],
            timeout=timeout,
        )

    if track_latest:
        _run_git(
            [*auth_args, "fetch", "--filter=blob:none", *depth_args, "origin", "HEAD"],
            cwd=dest_dir,
            timeout=timeout,
        )
        resolved = _run_git(["rev-parse", "FETCH_HEAD^{commit}"], cwd=dest_dir, timeout=30)
        return resolved.stdout.decode("utf-8").strip()

    target_ref = commit_sha.strip() if commit_sha and _HEX_SHA_RE.match(commit_sha.strip()) else ""
    if target_ref:
        verify = _run_git(
            ["rev-parse", "--verify", f"{target_ref}^{{commit}}"],
            cwd=dest_dir,
            timeout=30,
            check=False,
        )
        if verify.returncode != 0:
            fetched = _run_git(
                [
                    *auth_args,
                    "fetch",
                    "--filter=blob:none",
                    *depth_args,
                    "origin",
                    target_ref,
                ],
                cwd=dest_dir,
                timeout=timeout,
                check=False,
            )
            if fetched.returncode != 0:
                # Fallback for servers that only allow depth=1 fetch by exact SHA.
                _run_git(
                    [
                        *auth_args,
                        "fetch",
                        "--filter=blob:none",
                        "--depth",
                        "1",
                        "origin",
                        target_ref,
                    ],
                    cwd=dest_dir,
                    timeout=timeout,
                )
        resolved = _run_git(["rev-parse", f"{target_ref}^{{commit}}"], cwd=dest_dir, timeout=30)
        return resolved.stdout.decode("utf-8").strip()

    resolved = _run_git(["rev-parse", "HEAD"], cwd=dest_dir, timeout=30)
    return resolved.stdout.decode("utf-8").strip()


def _should_keep_path(rel_path: str, source: SourceSpec) -> tuple[bool, str]:
    if not matches_source_globs(rel_path, source.include_globs, source.exclude_globs):
        return False, "filtered_by_glob"

    name = Path(rel_path).name
    ext = Path(rel_path).suffix.lower()
    if ext in DEFAULT_BINARY_EXTENSIONS:
        return False, "binary_extension"

    if not source.include_globs:
        if name not in DEFAULT_ALLOWED_FILENAMES and Path(rel_path).suffix not in DEFAULT_ALLOWED_EXTENSIONS and ext not in DEFAULT_ALLOWED_EXTENSIONS:
            return False, "unlisted_extension"

    return True, "ok"


def _list_tree_blobs(repo_dir: Path, ref: str) -> list[tuple[str, int, str]]:
    """Return ``(blob_oid, size_bytes, rel_path)`` entries from ``git ls-tree -r -z -l``."""
    proc = _run_git(["ls-tree", "-r", "-z", "-l", ref], cwd=repo_dir, timeout=120)
    blobs: list[tuple[str, int, str]] = []
    for entry in proc.stdout.split(b"\x00"):
        if not entry:
            continue
        meta_bytes, sep, path_bytes = entry.partition(b"\t")
        if not sep:
            continue
        parts = meta_bytes.decode("utf-8", errors="replace").split()
        if len(parts) < 4 or parts[1] != "blob":
            continue
        oid = parts[2]
        size_str = parts[3]
        size = int(size_str) if size_str.isdigit() else 0
        rel_path = path_bytes.decode("utf-8", errors="replace")
        blobs.append((oid, size, rel_path))
    return blobs


def _read_blobs_batch(repo_dir: Path, oids: Sequence[str], *, timeout: int = 300) -> dict[str, bytes]:
    """Read many git blobs efficiently through one ``git cat-file --batch`` process."""
    if not oids:
        return {}
    proc = subprocess.Popen(
        ["git", "cat-file", "--batch"],
        cwd=str(repo_dir),
        env=_git_env(),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    assert proc.stdin is not None and proc.stdout is not None

    # Deduplicate oids while preserving order.
    unique_oids = list(dict.fromkeys(oids))
    payload = ("\n".join(unique_oids) + "\n").encode("ascii")
    out_bytes, err_bytes = proc.communicate(payload, timeout=timeout)
    if proc.returncode != 0:
        raise RuntimeError(
            f"git cat-file --batch failed: {err_bytes.decode('utf-8', errors='replace')}"
        )

    result: dict[str, bytes] = {}
    cursor = 0
    total_len = len(out_bytes)
    for oid in unique_oids:
        nl = out_bytes.find(b"\n", cursor)
        if nl == -1:
            break
        header = out_bytes[cursor:nl].decode("utf-8", errors="replace")
        cursor = nl + 1
        parts = header.split()
        if len(parts) >= 2 and parts[1] == "missing":
            continue
        if len(parts) < 3 or not parts[2].isdigit():
            break
        size = int(parts[2])
        if cursor + size > total_len:
            break
        result[oid] = out_bytes[cursor : cursor + size]
        cursor += size + 1  # skip trailing newline
    return result


def extract_repo_snapshot(
    repo_dir: Path,
    source: SourceSpec,
    *,
    commit_sha: str | None = None,
    allowlist: Iterable[str] | None = None,
    max_file_bytes: int = 524_288,
    max_files: int | None = None,
    collected_at: str | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Extract SPDX- and secret-checked files from a local git repository at ``commit_sha``."""
    ref = commit_sha or source.commit_sha or "HEAD"
    resolved_sha = _run_git(["rev-parse", f"{ref}^{{commit}}"], cwd=repo_dir, timeout=30).stdout.decode(
        "utf-8"
    ).strip()
    timestamp = collected_at or utc_now_iso()
    repo_slug = repo_slug_from_url(source.url)

    tree_entries = _list_tree_blobs(repo_dir, resolved_sha)
    selected: list[tuple[str, int, str]] = []
    quarantine: list[dict[str, Any]] = []

    for oid, size, rel_path in tree_entries:
        keep, _reason = _should_keep_path(rel_path, source)
        if not keep:
            continue
        if size <= 0:
            continue
        if size > max_file_bytes:
            quarantine.append(
                {
                    "source_id": source.id,
                    "file_path": rel_path,
                    "reason": "oversized_file",
                    "detail": f"{size} bytes exceeds limit {max_file_bytes}",
                }
            )
            continue
        selected.append((oid, size, rel_path))
        if max_files is not None and len(selected) >= max_files:
            break

    blob_map = _read_blobs_batch(repo_dir, [oid for oid, _, _ in selected])
    records: list[dict[str, Any]] = []

    for oid, _size, rel_path in selected:
        raw = blob_map.get(oid)
        if raw is None or b"\x00" in raw[:8192]:
            continue
        text = raw.decode("utf-8", errors="replace")
        if not text.strip():
            continue

        lic = scan_file_license(text, repo_spdx=source.spdx_license, allowlist=allowlist)
        if not lic.allowed:
            quarantine.append(
                {
                    "source_id": source.id,
                    "commit_sha": resolved_sha,
                    "file_path": rel_path,
                    "reason": "spdx_rejected",
                    "detail": lic.reason,
                }
            )
            continue

        scrub = scrub_secrets_and_pii(text)
        if scrub.closed_thinking_detected:
            quarantine.append(
                {
                    "source_id": source.id,
                    "commit_sha": resolved_sha,
                    "file_path": rel_path,
                    "reason": "closed_thinking_detected",
                    "detail": "File matched proprietary/encrypted thinking pattern (ADR-0006)",
                }
            )
            continue

        digest = content_sha256(scrub.text, normalize=True)
        prov: dict[str, Any] = {
            "record_id": make_record_id(source.id, resolved_sha[:12], rel_path),
            "source_type": source.kind,
            "source_uri": f"{source.url.rstrip('/')}/blob/{resolved_sha}/{rel_path}",
            "repo": repo_slug,
            "commit_sha": resolved_sha,
            "file_path": rel_path,
            "spdx_license": lic.effective_spdx,
            "source_tier": source.tier,
            "collected_at": timestamp,
            "content_sha256": digest,
            "decontaminated": False,
            "target_dsl": infer_target_dsl(rel_path, source.dsls),
        }
        if source.corpus_role:
            prov["corpus_role"] = source.corpus_role

        records.append(
            {
                "record_kind": "snapshot_file",
                "logical_id": f"{source.id}:file:{rel_path}",
                "change_type": "added",
                "blob_oid": oid,
                "source_id": source.id,
                "training_stages": list(source.training_stages),
                "dsls": list(source.dsls),
                "content": scrub.text,
                "redactions": scrub.redactions,
                "license_scan": lic.reason,
                "provenance": prov,
            }
        )

    return records, quarantine


def extract_repo_delta(
    repo_dir: Path,
    source: SourceSpec,
    *,
    prev_sha: str,
    new_sha: str,
    prev_file_map: dict[str, tuple[str, str]] | None = None,
    allowlist: Iterable[str] | None = None,
    max_file_bytes: int = 524_288,
    max_files: int | None = None,
    collected_at: str | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[tuple[str, str, str]], list[str]]:
    """Extract strictly added, modified, and deleted files between ``prev_sha`` and ``new_sha``.

    Compares ``git ls-tree`` blob OIDs at ``new_sha`` against ``prev_file_map`` (and/or
    ``git diff --name-status prev_sha new_sha``) so unchanged files are never re-read or
    re-indexed.

    Returns ``(changed_records, tombstones, quarantine, file_upserts, deleted_paths)``.
    """
    resolved_new = _run_git(
        ["rev-parse", f"{new_sha}^{{commit}}"], cwd=repo_dir, timeout=30
    ).stdout.decode("utf-8").strip()
    timestamp = collected_at or utc_now_iso()
    repo_slug = repo_slug_from_url(source.url)

    # Build baseline file -> blob_oid map from SQLite state, or directly from prev_sha tree.
    baseline_map: dict[str, tuple[str, str]]
    if prev_file_map is not None:
        baseline_map = dict(prev_file_map)
    elif prev_sha:
        prev_verify = _run_git(
            ["rev-parse", "--verify", f"{prev_sha}^{{commit}}"],
            cwd=repo_dir,
            timeout=30,
            check=False,
        )
        if prev_verify.returncode == 0:
            baseline_map = {
                rel: (oid, "")
                for oid, _sz, rel in _list_tree_blobs(repo_dir, prev_sha)
                if _should_keep_path(rel, source)[0]
            }
        else:
            baseline_map = {}
    else:
        baseline_map = {}

    new_entries = _list_tree_blobs(repo_dir, resolved_new)
    current_paths: set[str] = set()
    to_read: list[tuple[str, int, str, str]] = []  # (oid, size, rel_path, change_type)
    quarantine: list[dict[str, Any]] = []

    for oid, size, rel_path in new_entries:
        keep, _reason = _should_keep_path(rel_path, source)
        if not keep or size <= 0:
            continue
        current_paths.add(rel_path)

        prev_entry = baseline_map.get(rel_path)
        if prev_entry is not None and prev_entry[0] == oid:
            # Blob OID identical -> byte-for-byte unchanged, skip reading completely!
            continue

        if size > max_file_bytes:
            quarantine.append(
                {
                    "source_id": source.id,
                    "file_path": rel_path,
                    "reason": "oversized_file",
                    "detail": f"{size} bytes exceeds limit {max_file_bytes}",
                }
            )
            continue

        change_type = "added" if prev_entry is None else "modified"
        to_read.append((oid, size, rel_path, change_type))
        if max_files is not None and len(to_read) >= max_files:
            break

    deleted_paths = sorted(path for path in baseline_map if path not in current_paths)
    tombstones: list[dict[str, Any]] = [
        {
            "record_kind": "tombstone",
            "logical_id": f"{source.id}:file:{rel_path}",
            "change_type": "deleted",
            "source_id": source.id,
            "file_path": rel_path,
            "commit_sha": resolved_new,
            "previous_commit_sha": prev_sha,
            "collected_at": timestamp,
        }
        for rel_path in deleted_paths
    ]

    blob_map = _read_blobs_batch(repo_dir, [oid for oid, _, _, _ in to_read])
    records: list[dict[str, Any]] = []
    file_upserts: list[tuple[str, str, str]] = []

    for oid, _size, rel_path, change_type in to_read:
        raw = blob_map.get(oid)
        if raw is None or b"\x00" in raw[:8192]:
            continue
        text = raw.decode("utf-8", errors="replace")
        if not text.strip():
            continue

        lic = scan_file_license(text, repo_spdx=source.spdx_license, allowlist=allowlist)
        if not lic.allowed:
            quarantine.append(
                {
                    "source_id": source.id,
                    "commit_sha": resolved_new,
                    "file_path": rel_path,
                    "reason": "spdx_rejected",
                    "detail": lic.reason,
                }
            )
            continue

        scrub = scrub_secrets_and_pii(text)
        if scrub.closed_thinking_detected:
            quarantine.append(
                {
                    "source_id": source.id,
                    "commit_sha": resolved_new,
                    "file_path": rel_path,
                    "reason": "closed_thinking_detected",
                    "detail": "File matched proprietary/encrypted thinking pattern (ADR-0006)",
                }
            )
            continue

        digest = content_sha256(scrub.text, normalize=True)
        prev_entry = baseline_map.get(rel_path)
        if prev_entry is not None and prev_entry[1] and prev_entry[1] == digest:
            # Whitespace-only edit normalized to identical content_sha256; update blob OID only.
            file_upserts.append((rel_path, oid, digest))
            continue

        prov: dict[str, Any] = {
            "record_id": make_record_id(source.id, resolved_new[:12], rel_path),
            "source_type": source.kind,
            "source_uri": f"{source.url.rstrip('/')}/blob/{resolved_new}/{rel_path}",
            "repo": repo_slug,
            "commit_sha": resolved_new,
            "file_path": rel_path,
            "spdx_license": lic.effective_spdx,
            "source_tier": source.tier,
            "collected_at": timestamp,
            "content_sha256": digest,
            "decontaminated": False,
            "target_dsl": infer_target_dsl(rel_path, source.dsls),
        }
        if prev_sha and _HEX_SHA_RE.match(prev_sha):
            prov["parent_sha"] = prev_sha
        if source.corpus_role:
            prov["corpus_role"] = source.corpus_role

        records.append(
            {
                "record_kind": "snapshot_file",
                "logical_id": f"{source.id}:file:{rel_path}",
                "change_type": change_type,
                "blob_oid": oid,
                "source_id": source.id,
                "training_stages": list(source.training_stages),
                "dsls": list(source.dsls),
                "content": scrub.text,
                "redactions": scrub.redactions,
                "license_scan": lic.reason,
                "provenance": prov,
            }
        )
        file_upserts.append((rel_path, oid, digest))

    return records, tombstones, quarantine, file_upserts, deleted_paths


def score_optimization_commit(subject: str, body: str, changed_files: Sequence[str]) -> int:
    """Score a commit for GPU kernel / inference optimization relevance."""
    text = f"{subject}\n{body}".lower()
    score = 0
    for keyword, weight in _OPT_COMMIT_KEYWORDS:
        if keyword in text:
            score += weight

    code_touches = sum(
        1 for path in changed_files if Path(path).suffix in CODE_EXTENSIONS or Path(path).suffix.lower() in CODE_EXTENSIONS
    )
    if code_touches == 0:
        return 0
    if code_touches <= 12:
        score += 2
    return score


def parse_pr_url(repo_url: str, subject: str, body: str) -> str | None:
    """Extract a GitHub pull-request URL from commit subject/body when present."""
    if urlparse(repo_url).netloc.lower() != "github.com":
        return None
    match = _PR_NUMBER_RE.search(f"{subject}\n{body}")
    if not match:
        return None
    pr_num = match.group(1) or match.group(2)
    return f"{repo_url.rstrip('/')}/pull/{pr_num}"


def mine_optimization_commits(
    repo_dir: Path,
    source: SourceSpec,
    *,
    commit_sha: str | None = None,
    since_sha: str | None = None,
    seen_commits: set[str] | None = None,
    max_commits: int = 50,
    scan_window: int = 400,
    min_score: int = 3,
    max_diff_bytes: int = 65_536,
    allowlist: Iterable[str] | None = None,
    collected_at: str | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Mine ``parent_sha -> commit_sha`` optimization diffs from local git history (ADR-0006).

    When ``since_sha`` is provided and reachable as an ancestor of ``commit_sha``, only commits
    in ``since_sha..commit_sha`` are inspected; any SHA already in ``seen_commits`` is skipped.
    """
    if max_commits <= 0:
        return [], []

    ref = commit_sha or source.commit_sha or "HEAD"
    resolved_tip = _run_git(["rev-parse", f"{ref}^{{commit}}"], cwd=repo_dir, timeout=30).stdout.decode(
        "utf-8"
    ).strip()
    if since_sha and since_sha.strip() == resolved_tip:
        return [], []

    rev_spec = resolved_tip
    if since_sha and _HEX_SHA_RE.match(since_sha.strip()):
        anc = _run_git(
            ["merge-base", "--is-ancestor", since_sha.strip(), resolved_tip],
            cwd=repo_dir,
            timeout=30,
            check=False,
        )
        if anc.returncode == 0:
            rev_spec = f"{since_sha.strip()}..{resolved_tip}"

    timestamp = collected_at or utc_now_iso()
    repo_slug = repo_slug_from_url(source.url)
    skip_shas = seen_commits or set()

    log_proc = _run_git(
        [
            "log",
            "--no-merges",
            "-n",
            str(scan_window),
            "--format=%H%x1f%P%x1f%aI%x1f%s%x1f%b%x1e",
            rev_spec,
        ],
        cwd=repo_dir,
        timeout=120,
    )
    raw_log = log_proc.stdout.decode("utf-8", errors="replace")

    records: list[dict[str, Any]] = []
    quarantine: list[dict[str, Any]] = []

    for chunk in raw_log.split("\x1e"):
        chunk = chunk.strip("\r\n")
        if not chunk:
            continue
        fields = chunk.split("\x1f")
        if len(fields) < 5:
            continue
        sha, parents_str, author_date, subject, body = (
            fields[0].strip(),
            fields[1].strip(),
            fields[2].strip(),
            fields[3].strip(),
            fields[4].strip(),
        )
        if sha in skip_shas:
            continue
        parents = parents_str.split()
        if not parents:
            continue
        parent_sha = parents[0]

        files_proc = _run_git(
            ["diff-tree", "--no-commit-id", "--name-only", "-r", sha],
            cwd=repo_dir,
            timeout=30,
            check=False,
        )
        if files_proc.returncode != 0:
            continue
        all_files = [
            line.strip()
            for line in files_proc.stdout.decode("utf-8", errors="replace").splitlines()
            if line.strip()
        ]
        filtered_files = [p for p in all_files if _should_keep_path(p, source)[0]]
        if not filtered_files:
            continue

        score = score_optimization_commit(subject, body, filtered_files)
        if score < min_score:
            continue

        diff_proc = _run_git(
            ["diff", "--unified=3", parent_sha, sha, "--", *filtered_files],
            cwd=repo_dir,
            timeout=60,
            check=False,
        )
        if diff_proc.returncode != 0 or not diff_proc.stdout:
            continue

        if len(diff_proc.stdout) > max_diff_bytes:
            quarantine.append(
                {
                    "source_id": source.id,
                    "commit_sha": sha,
                    "reason": "oversized_diff",
                    "detail": f"{len(diff_proc.stdout)} bytes exceeds limit {max_diff_bytes}",
                }
            )
            continue

        diff_text = diff_proc.stdout.decode("utf-8", errors="replace")
        lic = scan_file_license(diff_text, repo_spdx=source.spdx_license, allowlist=allowlist)
        if not lic.allowed:
            quarantine.append(
                {
                    "source_id": source.id,
                    "commit_sha": sha,
                    "reason": "spdx_rejected",
                    "detail": lic.reason,
                }
            )
            continue

        scrub = scrub_secrets_and_pii(f"{subject}\n\n{body}\n\n{diff_text}")
        if scrub.closed_thinking_detected:
            quarantine.append(
                {
                    "source_id": source.id,
                    "commit_sha": sha,
                    "reason": "closed_thinking_detected",
                    "detail": "Diff matched proprietary/encrypted thinking pattern",
                }
            )
            continue

        pr_url = parse_pr_url(source.url, subject, body)
        primary_file = filtered_files[0]
        prov: dict[str, Any] = {
            "record_id": make_record_id(source.id, "diff", sha[:12]),
            "source_type": source.kind,
            "source_uri": f"{source.url.rstrip('/')}/commit/{sha}",
            "repo": repo_slug,
            "commit_sha": sha,
            "parent_sha": parent_sha,
            "file_path": primary_file,
            "spdx_license": lic.effective_spdx,
            "source_tier": source.tier,
            "collected_at": timestamp,
            "content_sha256": content_sha256(scrub.text, normalize=True),
            "decontaminated": False,
            "target_dsl": infer_target_dsl(primary_file, source.dsls),
            "corpus_role": "optimization_evolution_diffs",
        }
        if pr_url:
            prov["pr_url"] = pr_url

        records.append(
            {
                "record_kind": "optimization_commit_diff",
                "logical_id": f"{source.id}:commit:{sha}",
                "change_type": "added",
                "source_id": source.id,
                "training_stages": list(
                    dict.fromkeys([*source.training_stages, "sft_reasoning_diffs"])
                ),
                "dsls": list(source.dsls),
                "commit_subject": subject,
                "commit_body": body,
                "author_date": author_date,
                "optimization_score": score,
                "changed_files": filtered_files,
                "diff": scrub.text,
                "redactions": scrub.redactions,
                "provenance": prov,
            }
        )
        if len(records) >= max_commits:
            break

    return records, quarantine


def _score_github_item(title: str, body: str, labels: Sequence[str]) -> int:
    text = f"{title}\n{body}\n{' '.join(labels)}".lower()
    score = 0
    for keyword, weight in _OPT_COMMIT_KEYWORDS:
        if keyword in text:
            score += weight
    for lbl in labels:
        low = lbl.lower()
        if any(tag in low for tag in ("perf", "optim", "kernel", "cuda", "triton", "quant", "rocm", "metal", "xpu")):
            score += 2
    return score


def mine_github_prs_and_issues(
    source: SourceSpec,
    *,
    since_iso: str = "",
    seen_items: dict[tuple[str, int], tuple[str, str]] | None = None,
    github_token: str | None = None,
    max_items: int = 100,
    min_score: int = 2,
    allowlist: Iterable[str] | None = None,
    timeout: int = 30,
    collected_at: str | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[tuple[str, int, str, str]], str]:
    """Incrementally fetch newly created/updated GitHub PRs and issues via ``?since=`` cursor.

    Returns ``(records, quarantine, tracked_items, newest_updated_at)``.
    """
    if urlparse(source.url).netloc.lower() != "github.com" or max_items <= 0:
        return [], [], [], since_iso

    repo_slug = repo_slug_from_url(source.url)
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "the-colonel/0.1.0 (+https://github.com/iammrduncan/the-colonel)",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if github_token:
        headers["Authorization"] = f"Bearer {github_token}"

    seen = seen_items or {}
    records: list[dict[str, Any]] = []
    quarantine: list[dict[str, Any]] = []
    tracked_updates: list[tuple[str, int, str, str]] = []
    newest_updated = since_iso
    timestamp = collected_at or utc_now_iso()
    eff_sha = source.commit_sha if _HEX_SHA_RE.match(source.commit_sha) else "n/a"

    page = 1
    fetched_total = 0
    while fetched_total < max_items:
        per_page = min(100, max_items - fetched_total)
        params: dict[str, str] = {
            "state": "all",
            "sort": "updated",
            "direction": "desc",
            "per_page": str(per_page),
            "page": str(page),
        }
        if since_iso:
            params["since"] = since_iso

        api_url = (
            f"https://api.github.com/repos/{repo_slug}/issues?"
            f"{urllib.parse.urlencode(params)}"
        )
        req = urllib.request.Request(api_url, headers=headers, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
            batch = json.loads(raw)
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, json.JSONDecodeError) as exc:
            quarantine.append(
                {
                    "source_id": source.id,
                    "file_path": f"github_api/{repo_slug}/issues",
                    "reason": "github_api_error",
                    "detail": str(exc),
                }
            )
            break

        if not isinstance(batch, list) or not batch:
            break

        for item in batch:
            if not isinstance(item, dict):
                continue
            fetched_total += 1
            number = int(item.get("number", 0))
            if number <= 0:
                continue
            item_type = "pr" if "pull_request" in item else "issue"
            updated_at = str(item.get("updated_at") or item.get("created_at") or "")
            if updated_at and (not newest_updated or updated_at > newest_updated):
                newest_updated = updated_at

            title = str(item.get("title") or "")
            body = str(item.get("body") or "")
            labels = [
                str(lbl.get("name", ""))
                for lbl in (item.get("labels") or [])
                if isinstance(lbl, dict) and lbl.get("name")
            ]
            score = _score_github_item(title, body, labels)
            if score < min_score:
                continue

            combined_text = (
                f"# {item_type.upper()} #{number}: {title}\n"
                f"State: {item.get('state', '')} | Labels: {', '.join(labels)}\n"
                f"Updated: {updated_at}\n\n{body}\n"
            )
            lic = scan_file_license(combined_text, repo_spdx=source.spdx_license, allowlist=allowlist)
            if not lic.allowed:
                quarantine.append(
                    {
                        "source_id": source.id,
                        "file_path": f"{item_type}s/{number}.md",
                        "reason": "spdx_rejected",
                        "detail": lic.reason,
                    }
                )
                continue

            scrub = scrub_secrets_and_pii(combined_text)
            if scrub.closed_thinking_detected:
                quarantine.append(
                    {
                        "source_id": source.id,
                        "file_path": f"{item_type}s/{number}.md",
                        "reason": "closed_thinking_detected",
                        "detail": "PR/issue body matched proprietary/encrypted thinking pattern",
                    }
                )
                continue

            digest = content_sha256(scrub.text, normalize=True)
            prev_item = seen.get((item_type, number))
            if prev_item is not None and prev_item[1] == digest:
                # Identical normalized content -> no delta to emit!
                continue

            change_type = "added" if prev_item is None else "modified"
            html_url = str(
                item.get("html_url")
                or f"{source.url.rstrip('/')}/{'pull' if item_type == 'pr' else 'issues'}/{number}"
            )
            role = "optimization_evolution_diffs" if item_type == "pr" else "debugging_and_agent_traces"
            prov: dict[str, Any] = {
                "record_id": make_record_id(source.id, item_type, str(number), digest[:10]),
                "source_type": source.kind,
                "source_uri": html_url,
                "repo": repo_slug,
                "commit_sha": eff_sha,
                "file_path": f"{item_type}s/{number}.md",
                "spdx_license": lic.effective_spdx,
                "source_tier": source.tier,
                "collected_at": timestamp,
                "content_sha256": digest,
                "decontaminated": False,
                "target_dsl": source.dsls[0] if source.dsls else "docs",
                "corpus_role": role,
            }
            if item_type == "pr":
                prov["pr_url"] = html_url

            records.append(
                {
                    "record_kind": "github_pr" if item_type == "pr" else "github_issue",
                    "logical_id": f"{source.id}:{item_type}:{number}",
                    "change_type": change_type,
                    "source_id": source.id,
                    "item_number": number,
                    "state": str(item.get("state", "")),
                    "labels": labels,
                    "updated_at": updated_at,
                    "optimization_score": score,
                    "training_stages": list(
                        dict.fromkeys([*source.training_stages, "sft_reasoning_diffs"])
                    ),
                    "dsls": list(source.dsls),
                    "content": scrub.text,
                    "redactions": scrub.redactions,
                    "provenance": prov,
                }
            )
            tracked_updates.append((item_type, number, updated_at, digest))

        if len(batch) < per_page:
            break
        page += 1

    return records, quarantine, tracked_updates, newest_updated
