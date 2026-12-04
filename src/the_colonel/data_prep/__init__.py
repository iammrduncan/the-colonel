"""Data preparation, incremental versioning, MinHash/exact dedup, decontamination, and HF Cards."""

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
from the_colonel.data_prep.incremental import (
    PrepConfig,
    PrepVersionStore,
    compute_minhash_signature,
    compute_pipeline_fingerprint,
    minhash_jaccard,
    run_incremental_prep,
)
from the_colonel.data_prep.pipeline import (
    format_pipeline_plan,
    load_pipeline_plan,
    validate_pipeline_plan,
)

__all__ = [
    "DecontaminationIndex",
    "DecontaminationMatch",
    "PrepConfig",
    "PrepVersionStore",
    "compute_minhash_signature",
    "compute_pipeline_fingerprint",
    "content_sha256",
    "exact_deduplicate",
    "extract_ngrams",
    "format_pipeline_plan",
    "load_pipeline_plan",
    "minhash_jaccard",
    "normalize_code_text",
    "render_dataset_card",
    "run_incremental_prep",
    "tokenize",
    "validate_pipeline_plan",
]
