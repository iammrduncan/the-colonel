"""KeiroLabs (BrowserFoundry) ``/api/v2/extract`` client using Python stdlib only."""

from __future__ import annotations

import json
import os
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any

DEFAULT_KEIRO_EXTRACT_URL = "https://api.keirolabs.cloud/api/v2/extract"


class KeiroLabsError(RuntimeError):
    """Error raised when a KeiroLabs (BrowserFoundry) API call fails."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        retryable: bool = False,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.retryable = retryable


@dataclass(frozen=True)
class KeiroExtractResult:
    """Normalized response from KeiroLabs ``POST /api/v2/extract``."""

    url: str
    resolved_url: str
    title: str
    content: str
    metadata: dict[str, Any] = field(default_factory=dict)
    status_code: int = 200


def resolve_keiro_api_key(explicit_key: str | None = None) -> str | None:
    """Resolve KeiroLabs API key from explicit arg, ``KEIRO_API_KEY``, or ``BROWSERFOUNDRY_API_KEY``."""
    for candidate in (
        explicit_key,
        os.environ.get("KEIRO_API_KEY"),
        os.environ.get("BROWSERFOUNDRY_API_KEY"),
    ):
        if candidate and candidate.strip():
            return candidate.strip()
    return None


def resolve_keiro_extract_url(explicit_url: str | None = None) -> str:
    """Resolve the KeiroLabs v2 extract endpoint URL."""
    raw = (
        explicit_url
        or os.environ.get("KEIRO_EXTRACT_URL")
        or os.environ.get("KEIRO_BASE_URL")
        or DEFAULT_KEIRO_EXTRACT_URL
    ).strip()
    if not raw:
        return DEFAULT_KEIRO_EXTRACT_URL
    if raw.rstrip("/").endswith("/extract"):
        return raw.rstrip("/")
    return f"{raw.rstrip('/')}/api/v2/extract"


def parse_keiro_extract_payload(
    request_url: str,
    payload: Any,
    *,
    status_code: int = 200,
) -> KeiroExtractResult:
    """Parse KeiroLabs ``/api/v2/extract`` JSON payloads across v2 response shapes."""
    if not isinstance(payload, dict):
        raise KeiroLabsError(
            f"Unexpected non-object KeiroLabs response for {request_url}",
            status_code=status_code,
        )

    item: dict[str, Any] = payload
    results = payload.get("results")
    if isinstance(results, list) and results and isinstance(results[0], dict):
        item = results[0]
    elif isinstance(payload.get("data"), dict):
        item = payload["data"]

    content = ""
    for key in ("content", "markdown", "text", "body"):
        val = item.get(key)
        if isinstance(val, str) and val.strip():
            content = val
            break
    if not content and isinstance(item.get("extracted"), (dict, list)):
        content = json.dumps(item["extracted"], indent=2, sort_keys=True)

    if not content.strip():
        err_msg = payload.get("error") or item.get("error") or "empty content returned"
        raise KeiroLabsError(
            f"KeiroLabs returned empty extraction for {request_url}: {err_msg}",
            status_code=status_code,
            retryable=False,
        )

    resolved_url = str(item.get("url") or payload.get("url") or request_url)
    title = str(item.get("title") or payload.get("title") or "")
    meta: dict[str, Any] = {}
    if isinstance(item.get("metadata"), dict):
        meta.update(item["metadata"])
    for extra_key in ("credits_used", "mode", "request_id", "status"):
        if extra_key in payload and extra_key not in meta:
            meta[extra_key] = payload[extra_key]

    return KeiroExtractResult(
        url=request_url,
        resolved_url=resolved_url,
        title=title,
        content=content,
        metadata=meta,
        status_code=status_code,
    )


class KeiroLabsClient:
    """Thread-safe, rate-limited stdlib client for KeiroLabs (BrowserFoundry) ``/api/v2/extract``."""

    def __init__(
        self,
        api_key: str,
        *,
        extract_url: str | None = None,
        mode: str = "deep",
        timeout: int = 90,
        max_retries: int = 3,
        backoff_seconds: float = 2.0,
        rate_limit_rps: float = 2.0,
    ) -> None:
        if not api_key or not api_key.strip():
            raise ValueError("KeiroLabsClient requires a non-empty api_key (KEIRO_API_KEY)")
        self.api_key = api_key.strip()
        self.extract_url = resolve_keiro_extract_url(extract_url)
        self.mode = mode
        self.timeout = timeout
        self.max_retries = max(1, max_retries)
        self.backoff_seconds = max(0.1, backoff_seconds)
        self.rate_limit_rps = max(0.0, rate_limit_rps)
        self._lock = threading.Lock()
        self._last_request_ts = 0.0
        self.calls_made = 0

    def _wait_rate_limit(self) -> None:
        if self.rate_limit_rps <= 0:
            return
        min_interval = 1.0 / self.rate_limit_rps
        with self._lock:
            now = time.monotonic()
            wait = min_interval - (now - self._last_request_ts)
            if wait > 0:
                time.sleep(wait)
            self._last_request_ts = time.monotonic()

    def build_request(
        self,
        url: str,
        *,
        mode: str | None = None,
        json_schema: dict[str, Any] | None = None,
    ) -> urllib.request.Request:
        """Construct the authenticated ``urllib.request.Request`` for ``/api/v2/extract``."""
        body: dict[str, Any] = {"url": url}
        effective_mode = mode if mode is not None else self.mode
        if effective_mode:
            body["mode"] = effective_mode
        if json_schema is not None:
            body["json_schema"] = json_schema

        encoded = json.dumps(body).encode("utf-8")
        return urllib.request.Request(
            self.extract_url,
            data=encoded,
            method="POST",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": "the-colonel/0.1.0 (+https://github.com/iammrduncan/the-colonel)",
            },
        )

    def extract(
        self,
        url: str,
        *,
        mode: str | None = None,
        json_schema: dict[str, Any] | None = None,
    ) -> KeiroExtractResult:
        """Fetch and extract a URL into clean Markdown via KeiroLabs ``/api/v2/extract``."""
        last_err: Exception | None = None

        for attempt in range(1, self.max_retries + 1):
            self._wait_rate_limit()
            req = self.build_request(url, mode=mode, json_schema=json_schema)
            with self._lock:
                self.calls_made += 1

            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    status = int(getattr(resp, "status", 200))
                    raw = resp.read().decode("utf-8", errors="replace")
                parsed = json.loads(raw)
                return parse_keiro_extract_payload(url, parsed, status_code=status)
            except urllib.error.HTTPError as exc:
                status = int(exc.code)
                err_body = ""
                try:
                    err_body = exc.read().decode("utf-8", errors="replace")[:400]
                except Exception:
                    err_body = str(exc.reason)

                if status in (401, 402, 403):
                    hint = (
                        "Check KEIRO_API_KEY validity or account credits."
                        if status in (401, 402)
                        else "Request forbidden by KeiroLabs API."
                    )
                    raise KeiroLabsError(
                        f"KeiroLabs HTTP {status} for {url}: {err_body}. {hint}",
                        status_code=status,
                        retryable=False,
                    ) from exc

                retryable = status in (408, 429) or status >= 500
                last_err = KeiroLabsError(
                    f"KeiroLabs HTTP {status} for {url}: {err_body}",
                    status_code=status,
                    retryable=retryable,
                )
                if not retryable or attempt >= self.max_retries:
                    raise last_err from exc
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
                last_err = KeiroLabsError(
                    f"KeiroLabs transport/parse failure for {url}: {exc}",
                    retryable=True,
                )
                if attempt >= self.max_retries:
                    raise last_err from exc

            time.sleep(self.backoff_seconds * (2 ** (attempt - 1)))

        raise last_err or KeiroLabsError(f"KeiroLabs extraction failed for {url}")
