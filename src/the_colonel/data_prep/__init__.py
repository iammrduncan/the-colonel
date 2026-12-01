"""Data preparation, deduplication, benchmark decontamination, and HF Dataset Cards."""

from __future__ import annotations

from the_colonel.data_prep.dataset_card import render_dataset_card
from the_colonel.data_prep.decontamination import (
    DecontaminationIndex,
    DecontaminationMatch,
    content_sha256,
    exact_deduplicate,
    extract_ngrams,
    normalize_code_text,
    tokenize,
)
from the_colonel.data_prep.pipeline import (
    format_pipeline_plan,
    load_pipeline_plan,
    validate_pipeline_plan,
)

__all__ = [
    "DecontaminationIndex",
    "DecontaminationMatch",
    "content_sha256",
    "exact_deduplicate",
    "extract_ngrams",
    "format_pipeline_plan",
    "load_pipeline_plan",
    "normalize_code_text",
    "render_dataset_card",
    "tokenize",
    "validate_pipeline_plan",
]
