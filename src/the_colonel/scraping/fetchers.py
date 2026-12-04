"""Multi-medium capture adapters (arXiv, DOI/web via KeiroLabs, ISA archives, HF datasets)."""

from __future__ import annotations

import gzip
import html
import io
import json
import re
import tarfile
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from the_colonel.data_prep.decontamination import content_sha256
from the_colonel.scraping.git_evolution import (
    infer_target_dsl,
    make_record_id,
    repo_slug_from_url,
    utc_now_iso,
)
from the_colonel.scraping.hygiene import scan_file_license, scrub_secrets_and_pii
from the_colonel.scraping.keirolabs import KeiroLabsClient, KeiroLabsError
from the_colonel.scraping.registry import SourceSpec, matches_source_globs

USER_AGENT = "the-colonel/0.1.0 (+https://github.com/iammrduncan/the-colonel)"

_ARXIV_ID_RE = re.compile(
    r"arxiv\.org/(?:abs|pdf|html|e-print)/([0-9]{4}\.[0-9]{4,5}(?:v\d+)?|[a-z-]+/[0-9]{7}(?:v\d+)?)",
    re.IGNORECASE,
)
_SCRIPT_STYLE_RE = re.compile(r"<(?:script|style|noscript)[^>]*>[\s\S]*?</(?:script|style|noscript)>", re.IGNORECASE)
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")
_ARCHIVE_TEXT_EXTS: frozenset[str] = frozenset(
    {".xml", ".md", ".txt", ".json", ".yaml", ".yml", ".csv", ".h", ".hpp", ".c", ".cpp", ".cu", ".py", ".rst"}
)


def extract_arxiv_id(url: str) -> str | None:
    """Extract canonical arXiv identifier from an ``arxiv.org`` URL."""
    match = _ARXIV_ID_RE.search(url)
    if not match:
        return None
    arxiv_id = match.group(1)
    if arxiv_id.lower().endswith(".pdf"):
        arxiv_id = arxiv_id[:-4]
    return arxiv_id


def _http_get_bytes(
    url: str,
    *,
    headers: dict[str, str] | None = None,
    timeout: int = 60,
    max_bytes: int = 50 * 1024 * 1024,
) -> tuple[bytes, str, str]:
    """Perform a polite stdlib HTTP GET returning ``(body_bytes, content_type, final_url)``."""
    req_headers = {"User-Agent": USER_AGENT}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        ctype = str(resp.headers.get("Content-Type", ""))
        final_url = str(resp.geturl() or url)
        data = resp.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ValueError(f"Response from {url} exceeded {max_bytes} bytes")
    return data, ctype, final_url


def probe_http_version(
    url: str,
    *,
    etag: str = "",
    last_modified: str = "",
    timeout: int = 20,
) -> dict[str, Any]:
    """Send a lightweight conditional ``HTTP HEAD`` probe to detect unchanged remote documents.

    Returns ``{"not_modified": bool, "etag": str, "last_modified": str, "probed": bool}``.
    """
    headers = {"User-Agent": USER_AGENT}
    if etag:
        headers["If-None-Match"] = etag
    if last_modified:
        headers["If-Modified-Since"] = last_modified

    req = urllib.request.Request(url, headers=headers, method="HEAD")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            resp_etag = str(resp.headers.get("ETag", "") or "").strip()
            resp_lm = str(resp.headers.get("Last-Modified", "") or "").strip()
            matched = bool(
                (etag and resp_etag and resp_etag == etag)
                or (last_modified and resp_lm and resp_lm == last_modified)
            )
            return {
                "probed": True,
                "not_modified": matched,
                "etag": resp_etag or etag,
                "last_modified": resp_lm or last_modified,
            }
    except urllib.error.HTTPError as exc:
        if int(exc.code) == 304:
            return {
                "probed": True,
                "not_modified": True,
                "etag": etag,
                "last_modified": last_modified,
            }
        return {"probed": False, "not_modified": False, "etag": etag, "last_modified": last_modified}
    except Exception:
        return {"probed": False, "not_modified": False, "etag": etag, "last_modified": last_modified}


def _strip_html_to_text(raw_html: str) -> str:
    cleaned = _SCRIPT_STYLE_RE.sub(" ", raw_html)
    cleaned = _HTML_TAG_RE.sub("\n", cleaned)
    cleaned = html.unescape(cleaned)
    lines = [line.strip() for line in cleaned.splitlines()]
    text = "\n".join(line for line in lines if line)
    return _MULTI_NEWLINE_RE.sub("\n\n", text).strip()


def _extract_tex_from_eprint(payload: bytes) -> str:
    """Extract concatenated ``.tex`` sources from an arXiv e-print tar.gz or gzipped stream."""
    # Case 1: tar or tar.gz archive of LaTeX sources
    try:
        with tarfile.open(fileobj=io.BytesIO(payload), mode="r:*") as tf:
            tex_parts: list[str] = []
            for member in sorted(tf.getmembers(), key=lambda m: m.name):
                if not member.isfile():
                    continue
                if Path(member.name).suffix.lower() not in {".tex", ".sty", ".bbl"}:
                    continue
                if member.size > 2 * 1024 * 1024:
                    continue
                extracted = tf.extractfile(member)
                if extracted is None:
                    continue
                raw = extracted.read()
                if b"\x00" in raw[:4096]:
                    continue
                decoded = raw.decode("utf-8", errors="replace").strip()
                if decoded:
                    tex_parts.append(f"% --- FILE: {member.name} ---\n{decoded}")
            if tex_parts:
                return "\n\n".join(tex_parts)
    except tarfile.TarError:
        pass

    # Case 2: single gzipped .tex file
    if payload[:2] == b"\x1f\x8b":
        try:
            unzipped = gzip.decompress(payload)
            if not unzipped.startswith(b"%PDF") and b"\x00" not in unzipped[:4096]:
                return unzipped.decode("utf-8", errors="replace")
        except OSError:
            pass

    # Case 3: plain text .tex file (not PDF)
    if not payload.startswith(b"%PDF") and b"\x00" not in payload[:4096]:
        return payload.decode("utf-8", errors="replace")

    return ""


def _build_document_record(
    source: SourceSpec,
    *,
    text: str,
    file_path: str,
    source_uri: str,
    record_kind: str,
    allowlist: Iterable[str] | None = None,
    commit_sha: str | None = None,
    title: str = "",
    extra_meta: dict[str, Any] | None = None,
    collected_at: str | None = None,
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """Run SPDX + secret hygiene and build a schema-valid provenance document record."""
    if not text.strip():
        return None, {
            "source_id": source.id,
            "file_path": file_path,
            "reason": "empty_content",
            "detail": f"Empty payload from {source_uri}",
        }

    lic = scan_file_license(text, repo_spdx=source.spdx_license, allowlist=allowlist)
    if not lic.allowed:
        return None, {
            "source_id": source.id,
            "file_path": file_path,
            "reason": "spdx_rejected",
            "detail": lic.reason,
        }

    scrub = scrub_secrets_and_pii(text)
    if scrub.closed_thinking_detected:
        return None, {
            "source_id": source.id,
            "file_path": file_path,
            "reason": "closed_thinking_detected",
            "detail": "Document matched proprietary/encrypted thinking pattern (ADR-0006)",
        }

    effective_sha = commit_sha or source.commit_sha or "n/a"
    if not re.match(r"^([0-9a-f]{7,40}|uncommitted|n/a)$", effective_sha):
        effective_sha = "n/a"

    prov: dict[str, Any] = {
        "record_id": make_record_id(source.id, file_path),
        "source_type": source.kind,
        "source_uri": source_uri,
        "repo": repo_slug_from_url(source.url),
        "commit_sha": effective_sha,
        "file_path": file_path,
        "spdx_license": lic.effective_spdx,
        "source_tier": source.tier,
        "collected_at": collected_at or utc_now_iso(),
        "content_sha256": content_sha256(scrub.text, normalize=True),
        "decontaminated": False,
        "target_dsl": infer_target_dsl(file_path, source.dsls),
    }
    if source.corpus_role:
        prov["corpus_role"] = source.corpus_role

    record: dict[str, Any] = {
        "record_kind": record_kind,
        "logical_id": f"{source.id}:{file_path}",
        "change_type": "added",
        "source_id": source.id,
        "training_stages": list(source.training_stages),
        "dsls": list(source.dsls),
        "title": title,
        "content": scrub.text,
        "redactions": scrub.redactions,
        "license_scan": lic.reason,
        "provenance": prov,
    }
    if extra_meta:
        record["metadata"] = extra_meta
    return record, None


def resolve_openalex_oa_url(doi_url: str, *, timeout: int = 20) -> str | None:
    """Resolve a ``doi.org`` URL to its best Open Access URL via the free OpenAlex API."""
    parsed = urllib.parse.urlparse(doi_url)
    if parsed.netloc.lower() != "doi.org":
        return None
    doi = parsed.path.lstrip("/")
    if not doi:
        return None

    api_url = f"https://api.openalex.org/works/https://doi.org/{urllib.parse.quote(doi, safe='/')}"
    try:
        raw, _ctype, _final = _http_get_bytes(api_url, headers={"Accept": "application/json"}, timeout=timeout)
        data = json.loads(raw.decode("utf-8", errors="replace"))
    except Exception:
        return None

    best_oa = data.get("best_oa_location") or {}
    if isinstance(best_oa, dict):
        for key in ("pdf_url", "landing_page_url"):
            candidate = best_oa.get(key)
            if isinstance(candidate, str) and candidate.startswith(("http://", "https://")):
                return candidate
    return None


def fetch_arxiv_source(
    source: SourceSpec,
    *,
    doc_backend: str = "auto",
    keiro_client: KeiroLabsClient | None = None,
    allowlist: Iterable[str] | None = None,
    timeout: int = 60,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Fetch a ``CC-BY-4.0`` arXiv paper via e-print LaTeX source or KeiroLabs fallback."""
    arxiv_id = extract_arxiv_id(source.url)
    if not arxiv_id:
        return fetch_web_document(
            source,
            doc_backend=doc_backend,
            keiro_client=keiro_client,
            allowlist=allowlist,
            timeout=timeout,
        )

    # Forced KeiroLabs mode: extract arXiv HTML full-text first, fallback to /abs/.
    if doc_backend == "keirolabs":
        if keiro_client is None:
            return [], [
                {
                    "source_id": source.id,
                    "reason": "missing_keiro_api_key",
                    "detail": "doc_backend='keirolabs' requested but KEIRO_API_KEY is unset",
                }
            ]
        return _extract_via_keiro_urls(
            source,
            urls=[f"https://arxiv.org/html/{arxiv_id}", source.url],
            file_path=f"arxiv/{arxiv_id}.md",
            record_kind="arxiv_markdown",
            keiro_client=keiro_client,
            allowlist=allowlist,
        )

    # Auto/direct mode: try official export.arxiv.org e-print LaTeX source first.
    eprint_url = f"https://export.arxiv.org/e-print/{arxiv_id}"
    try:
        payload, _ctype, final_url = _http_get_bytes(eprint_url, timeout=timeout)
        tex = _extract_tex_from_eprint(payload)
        if tex.strip():
            rec, quar = _build_document_record(
                source,
                text=tex,
                file_path=f"arxiv/{arxiv_id}.tex",
                source_uri=final_url,
                record_kind="arxiv_latex",
                allowlist=allowlist,
                extra_meta={"arxiv_id": arxiv_id, "fetcher": "arxiv_eprint"},
            )
            return ([rec] if rec else []), ([quar] if quar else [])
    except Exception as exc:
        direct_err = str(exc)
    else:
        direct_err = "e-print archive contained PDF-only or empty LaTeX"

    # Seamless fallback to KeiroLabs (BrowserFoundry) when configured.
    if doc_backend == "auto" and keiro_client is not None:
        return _extract_via_keiro_urls(
            source,
            urls=[f"https://arxiv.org/html/{arxiv_id}", source.url],
            file_path=f"arxiv/{arxiv_id}.md",
            record_kind="arxiv_markdown",
            keiro_client=keiro_client,
            allowlist=allowlist,
            extra_meta={"arxiv_id": arxiv_id, "fallback_from": direct_err},
        )

    return [], [
        {
            "source_id": source.id,
            "file_path": f"arxiv/{arxiv_id}",
            "reason": "fetch_error",
            "detail": f"arXiv e-print failed ({direct_err}); set KEIRO_API_KEY for KeiroLabs fallback",
        }
    ]


def _extract_via_keiro_urls(
    source: SourceSpec,
    *,
    urls: list[str],
    file_path: str,
    record_kind: str,
    keiro_client: KeiroLabsClient,
    allowlist: Iterable[str] | None = None,
    extra_meta: dict[str, Any] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    errors: list[str] = []
    for target_url in urls:
        try:
            res = keiro_client.extract(target_url)
            meta = {"fetcher": "keirolabs", "keiro_meta": res.metadata}
            if extra_meta:
                meta.update(extra_meta)
            rec, quar = _build_document_record(
                source,
                text=res.content,
                file_path=file_path,
                source_uri=res.resolved_url,
                record_kind=record_kind,
                allowlist=allowlist,
                title=res.title,
                extra_meta=meta,
            )
            return ([rec] if rec else []), ([quar] if quar else [])
        except KeiroLabsError as exc:
            errors.append(f"{target_url}: {exc}")
            # Do not burn extra calls if auth/credits failed.
            if exc.status_code in (401, 402):
                break

    return [], [
        {
            "source_id": source.id,
            "file_path": file_path,
            "reason": "keirolabs_error",
            "detail": "; ".join(errors) or "KeiroLabs extraction failed",
        }
    ]


def _fetch_zip_archive(
    source: SourceSpec,
    *,
    allowlist: Iterable[str] | None = None,
    timeout: int = 120,
    max_file_bytes: int = 2 * 1024 * 1024,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Download a static ``.zip`` spec archive (e.g., AMD ISA XML) and unpack text/XML entries."""
    try:
        payload, _ctype, final_url = _http_get_bytes(source.url, timeout=timeout, max_bytes=120 * 1024 * 1024)
    except Exception as exc:
        return [], [
            {
                "source_id": source.id,
                "file_path": Path(urllib.parse.urlparse(source.url).path).name or "archive.zip",
                "reason": "fetch_error",
                "detail": str(exc),
            }
        ]

    records: list[dict[str, Any]] = []
    quarantine: list[dict[str, Any]] = []
    try:
        with zipfile.ZipFile(io.BytesIO(payload)) as zf:
            for info in sorted(zf.infolist(), key=lambda i: i.filename):
                if info.is_dir():
                    continue
                rel = info.filename.lstrip("/")
                if not matches_source_globs(rel, source.include_globs, source.exclude_globs):
                    continue
                if Path(rel).suffix.lower() not in _ARCHIVE_TEXT_EXTS:
                    continue
                if info.file_size <= 0 or info.file_size > max_file_bytes:
                    quarantine.append(
                        {
                            "source_id": source.id,
                            "file_path": rel,
                            "reason": "oversized_file",
                            "detail": f"{info.file_size} bytes outside (0, {max_file_bytes}]",
                        }
                    )
                    continue
                raw = zf.read(info)
                if b"\x00" in raw[:4096]:
                    continue
                rec, quar = _build_document_record(
                    source,
                    text=raw.decode("utf-8", errors="replace"),
                    file_path=rel,
                    source_uri=f"{final_url}#{rel}",
                    record_kind="archive_spec_file",
                    allowlist=allowlist,
                    extra_meta={"fetcher": "zip_archive"},
                )
                if rec:
                    records.append(rec)
                if quar:
                    quarantine.append(quar)
    except zipfile.BadZipFile as exc:
        quarantine.append(
            {
                "source_id": source.id,
                "file_path": source.url,
                "reason": "invalid_zip",
                "detail": str(exc),
            }
        )
    return records, quarantine


def fetch_web_document(
    source: SourceSpec,
    *,
    doc_backend: str = "auto",
    keiro_client: KeiroLabsClient | None = None,
    resolve_doi_oa: bool = True,
    allowlist: Iterable[str] | None = None,
    timeout: int = 60,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Fetch a web document / DOI open-access paper via KeiroLabs (BrowserFoundry) or direct HTTP."""
    parsed = urllib.parse.urlparse(source.url)
    if parsed.path.lower().endswith(".zip"):
        return _fetch_zip_archive(source, allowlist=allowlist, timeout=max(timeout, 120))

    file_slug = f"web/{source.id}.md"

    # Prefer KeiroLabs (BrowserFoundry) for web docs & DOIs whenever configured.
    if doc_backend in ("auto", "keirolabs") and keiro_client is not None:
        candidate_urls: list[str] = []
        if resolve_doi_oa and parsed.netloc.lower() == "doi.org":
            oa_url = resolve_openalex_oa_url(source.url, timeout=min(timeout, 20))
            if oa_url and oa_url != source.url:
                candidate_urls.append(oa_url)
        candidate_urls.append(source.url)
        return _extract_via_keiro_urls(
            source,
            urls=candidate_urls,
            file_path=file_slug,
            record_kind="web_document_markdown",
            keiro_client=keiro_client,
            allowlist=allowlist,
        )

    if doc_backend == "keirolabs" and keiro_client is None:
        return [], [
            {
                "source_id": source.id,
                "file_path": file_slug,
                "reason": "missing_keiro_api_key",
                "detail": "doc_backend='keirolabs' requested but KEIRO_API_KEY is unset",
            }
        ]

    # Direct HTTP fallback (no KeiroLabs key set).
    target_url = source.url
    if resolve_doi_oa and parsed.netloc.lower() == "doi.org":
        oa_url = resolve_openalex_oa_url(source.url, timeout=min(timeout, 20))
        if oa_url:
            target_url = oa_url

    try:
        payload, ctype, final_url = _http_get_bytes(target_url, timeout=timeout)
    except Exception as exc:
        return [], [
            {
                "source_id": source.id,
                "file_path": file_slug,
                "reason": "fetch_error",
                "detail": f"Direct HTTP fetch failed ({exc}); configure KEIRO_API_KEY to use KeiroLabs",
            }
        ]

    if "pdf" in ctype.lower() or payload.startswith(b"%PDF"):
        return [], [
            {
                "source_id": source.id,
                "file_path": file_slug,
                "reason": "binary_pdf_requires_extractor",
                "detail": (
                    f"Direct fetch returned binary PDF at {final_url}; "
                    "configure KEIRO_API_KEY (KeiroLabs) or run Docling/Marker PDF conversion"
                ),
            }
        ]

    decoded = payload.decode("utf-8", errors="replace")
    text = _strip_html_to_text(decoded) if "html" in ctype.lower() or "<html" in decoded[:1024].lower() else decoded
    rec, quar = _build_document_record(
        source,
        text=text,
        file_path=file_slug,
        source_uri=final_url,
        record_kind="web_document_text",
        allowlist=allowlist,
        extra_meta={"fetcher": "direct_http", "content_type": ctype},
    )
    return ([rec] if rec else []), ([quar] if quar else [])


def parse_hf_dataset_repo_id(url: str) -> tuple[str, str]:
    """Parse ``(repo_type, repo_id)`` from a ``huggingface.co`` URL (e.g., ``('dataset', 'org/name')``)."""
    parts = [p for p in urllib.parse.urlparse(url).path.strip("/").split("/") if p]
    if len(parts) >= 3 and parts[0] in ("datasets", "spaces"):
        repo_type = "dataset" if parts[0] == "datasets" else "space"
        return repo_type, f"{parts[1]}/{parts[2]}"
    if len(parts) >= 2:
        return "model", f"{parts[0]}/{parts[1]}"
    return "dataset", "/".join(parts)


def fetch_hf_dataset_incremental(
    source: SourceSpec,
    *,
    hf_token: str | None = None,
    start_offsets: dict[str, int] | None = None,
    max_rows: int = 1000,
    page_size: int = 100,
    allowlist: Iterable[str] | None = None,
    timeout: int = 60,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, int]]:
    """Incrementally fetch rows from a Hugging Face dataset starting after ``start_offsets``.

    ``start_offsets`` maps ``"{config}/{split}"`` to the next row offset to fetch so
    subsequent incremental runs pull strictly newly appended rows.

    Returns ``(records, quarantine, updated_offsets)``.
    """
    _repo_type, repo_id = parse_hf_dataset_repo_id(source.url)
    headers = {"Accept": "application/json"}
    if hf_token:
        headers["Authorization"] = f"Bearer {hf_token}"

    updated_offsets: dict[str, int] = dict(start_offsets or {})
    encoded_ds = urllib.parse.quote(repo_id, safe="")
    splits_url = f"https://datasets-server.huggingface.co/splits?dataset={encoded_ds}"
    try:
        raw_splits, _ctype, _final = _http_get_bytes(splits_url, headers=headers, timeout=timeout)
        splits_data = json.loads(raw_splits.decode("utf-8", errors="replace"))
    except Exception as exc:
        return (
            [],
            [
                {
                    "source_id": source.id,
                    "file_path": f"hf/{repo_id}",
                    "reason": "hf_api_error",
                    "detail": f"Failed to query HF Datasets Server splits for {repo_id}: {exc}",
                }
            ],
            updated_offsets,
        )

    splits = splits_data.get("splits", [])
    if not isinstance(splits, list) or not splits:
        return (
            [],
            [
                {
                    "source_id": source.id,
                    "file_path": f"hf/{repo_id}",
                    "reason": "hf_no_splits",
                    "detail": f"No readable splits reported by HF Datasets Server for {repo_id}",
                }
            ],
            updated_offsets,
        )

    records: list[dict[str, Any]] = []
    quarantine: list[dict[str, Any]] = []
    timestamp = utc_now_iso()

    for split_info in splits:
        if len(records) >= max_rows:
            break
        cfg = str(split_info.get("config", "default"))
        split_name = str(split_info.get("split", "train"))
        split_key = f"{cfg}/{split_name}"
        offset = int(updated_offsets.get(split_key, 0))

        while len(records) < max_rows:
            batch_len = min(page_size, max_rows - len(records))
            rows_url = (
                "https://datasets-server.huggingface.co/rows?"
                f"dataset={encoded_ds}&config={urllib.parse.quote(cfg, safe='')}"
                f"&split={urllib.parse.quote(split_name, safe='')}&offset={offset}&length={batch_len}"
            )
            try:
                raw_rows, _ctype, _final = _http_get_bytes(rows_url, headers=headers, timeout=timeout)
                rows_payload = json.loads(raw_rows.decode("utf-8", errors="replace"))
            except Exception as exc:
                quarantine.append(
                    {
                        "source_id": source.id,
                        "file_path": f"hf/{repo_id}/{split_key}",
                        "reason": "hf_rows_error",
                        "detail": str(exc),
                    }
                )
                break

            rows = rows_payload.get("rows", [])
            if not isinstance(rows, list) or not rows:
                break

            for row_wrapper in rows:
                row_idx = int(row_wrapper.get("row_idx", offset))
                row_obj = row_wrapper.get("row", row_wrapper)
                serialized = json.dumps(row_obj, sort_keys=True, ensure_ascii=False)
                rec, quar = _build_document_record(
                    source,
                    text=serialized,
                    file_path=f"{cfg}/{split_name}/row_{row_idx}.json",
                    source_uri=f"{source.url.rstrip('/')}/viewer/{cfg}/{split_name}?row={row_idx}",
                    record_kind="hf_dataset_row",
                    allowlist=allowlist,
                    commit_sha=source.commit_sha or "n/a",
                    extra_meta={
                        "fetcher": "hf_datasets_server",
                        "hf_repo": repo_id,
                        "config": cfg,
                        "split": split_name,
                        "row_idx": row_idx,
                    },
                    collected_at=timestamp,
                )
                if rec:
                    rec["row"] = row_obj
                    records.append(rec)
                if quar:
                    quarantine.append(quar)

            offset += len(rows)
            updated_offsets[split_key] = offset
            if len(rows) < batch_len:
                break

    return records, quarantine, updated_offsets


def fetch_hf_dataset_source(
    source: SourceSpec,
    *,
    hf_token: str | None = None,
    max_rows: int = 1000,
    page_size: int = 100,
    allowlist: Iterable[str] | None = None,
    timeout: int = 60,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Fetch rows from a pinned Hugging Face dataset via the official Datasets Server API."""
    records, quarantine, _offsets = fetch_hf_dataset_incremental(
        source,
        hf_token=hf_token,
        max_rows=max_rows,
        page_size=page_size,
        allowlist=allowlist,
        timeout=timeout,
    )
    return records, quarantine
