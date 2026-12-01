"""Pure-Python SHA-256 exact deduplication and n-gram benchmark decontamination."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

_WHITESPACE_RE = re.compile(r"\s+")
_TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*|[0-9]+")


@dataclass(frozen=True)
class DecontaminationMatch:
    """Result of checking a candidate code/text snippet against benchmark corpora."""

    contaminated: bool
    reason: str
    matched_benchmarks: tuple[str, ...]
    overlap_ratio: float


def normalize_code_text(text: str) -> str:
    """Normalize line endings and collapse whitespace runs for stable hashing."""
    return _WHITESPACE_RE.sub(" ", text.replace("\r\n", "\n")).strip()


def content_sha256(text: str, *, normalize: bool = True) -> str:
    """Compute hex SHA-256 over raw or whitespace-normalized text."""
    payload = normalize_code_text(text) if normalize else text
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def exact_deduplicate(
    records: Iterable[dict[str, Any]],
    *,
    text_key: str = "code",
    normalize: bool = True,
) -> tuple[list[dict[str, Any]], int]:
    """Deduplicate records by SHA-256 of ``record[text_key]``, preserving order."""
    seen: set[str] = set()
    kept: list[dict[str, Any]] = []
    dropped = 0
    for rec in records:
        text = str(rec.get(text_key, ""))
        digest = content_sha256(text, normalize=normalize)
        if digest in seen:
            dropped += 1
            continue
        seen.add(digest)
        kept.append(rec)
    return kept, dropped


def tokenize(text: str) -> list[str]:
    """Extract lowercase identifier/number tokens for n-gram decontamination."""
    return [tok.lower() for tok in _TOKEN_RE.findall(text)]


def extract_ngrams(text: str, n: int = 13) -> set[tuple[str, ...]]:
    """Build the set of contiguous token n-grams of length ``n``."""
    if n < 1:
        raise ValueError("n must be >= 1")
    tokens = tokenize(text)
    if len(tokens) < n:
        return set()
    return {tuple(tokens[idx : idx + n]) for idx in range(len(tokens) - n + 1)}


class DecontaminationIndex:
    """Exact-hash and token n-gram index over held-out benchmark tasks."""

    def __init__(self, *, ngram_size: int = 13, min_overlap_ratio: float = 0.2) -> None:
        if ngram_size < 1:
            raise ValueError("ngram_size must be >= 1")
        if not 0.0 < min_overlap_ratio <= 1.0:
            raise ValueError("min_overlap_ratio must be in (0, 1]")
        self.ngram_size = ngram_size
        self.min_overlap_ratio = min_overlap_ratio
        self._exact_hashes: dict[str, set[str]] = {}
        self._ngram_map: dict[tuple[str, ...], set[str]] = {}

    def add_benchmark_item(self, benchmark_name: str, text: str) -> None:
        """Index a single reference item from a held-out benchmark."""
        digest = content_sha256(text, normalize=True)
        self._exact_hashes.setdefault(digest, set()).add(benchmark_name)
        for gram in extract_ngrams(text, self.ngram_size):
            self._ngram_map.setdefault(gram, set()).add(benchmark_name)

    def add_benchmark_corpus(self, benchmark_name: str, texts: Iterable[str]) -> None:
        """Index all snippets belonging to ``benchmark_name``."""
        for text in texts:
            self.add_benchmark_item(benchmark_name, text)

    def check(self, text: str) -> DecontaminationMatch:
        """Return whether ``text`` collides with any indexed benchmark snippet."""
        digest = content_sha256(text, normalize=True)
        if digest in self._exact_hashes:
            return DecontaminationMatch(
                contaminated=True,
                reason="exact_hash_match",
                matched_benchmarks=tuple(sorted(self._exact_hashes[digest])),
                overlap_ratio=1.0,
            )

        grams = extract_ngrams(text, self.ngram_size)
        if not grams:
            return DecontaminationMatch(
                contaminated=False,
                reason="clean",
                matched_benchmarks=(),
                overlap_ratio=0.0,
            )

        hits_by_benchmark: dict[str, int] = {}
        matched_grams = 0
        for gram in grams:
            benches = self._ngram_map.get(gram)
            if benches:
                matched_grams += 1
                for bench in benches:
                    hits_by_benchmark[bench] = hits_by_benchmark.get(bench, 0) + 1

        overlap_ratio = matched_grams / len(grams)
        if overlap_ratio >= self.min_overlap_ratio:
            matched = tuple(sorted(hits_by_benchmark))
            return DecontaminationMatch(
                contaminated=True,
                reason=f"ngram_{self.ngram_size}_overlap",
                matched_benchmarks=matched,
                overlap_ratio=round(overlap_ratio, 4),
            )

        return DecontaminationMatch(
            contaminated=False,
            reason="clean",
            matched_benchmarks=(),
            overlap_ratio=round(overlap_ratio, 4),
        )

    def filter_records(
        self,
        records: Iterable[dict[str, Any]],
        *,
        text_key: str = "code",
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """Split ``records`` into ``(clean_records, contaminated_records)``."""
        clean: list[dict[str, Any]] = []
        flagged: list[dict[str, Any]] = []
        for rec in records:
            match = self.check(str(rec.get(text_key, "")))
            if match.contaminated:
                flagged.append(
                    {
                        "record": rec,
                        "reason": match.reason,
                        "matched_benchmarks": list(match.matched_benchmarks),
                        "overlap_ratio": match.overlap_ratio,
                    }
                )
            else:
                clean.append(rec)
        return clean, flagged
