"""Hardware roofline ceiling calculator for LLM decode, prefill, and KV-cache capacity.

Adapted with attribution from ``sybil-solutions/inference-optimisation-skill``
(``scripts/ceiling.py``, MIT License, Copyright (c) 2026 Sybil Solutions contributors).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class SpeculativeMode:
    """Single speculative-decoding operating point (draft depth & mean accepted length)."""

    drafts: int = 0
    accept: float = 1.0


@dataclass(frozen=True)
class RooflineSpec:
    """Measured hardware limits and checkpoint byte/FLOP component sizes."""

    bandwidth_gbs: float
    peak_tflops: float
    dense_gb: float
    lm_head_gb: float
    active_params_b: float
    mfu: float = 0.5
    experts_gb: float = 0.0
    top_k: int = 0
    n_experts: int = 0
    attn_layers: int = 0
    attn_heads: int = 0
    head_dim: int = 0
    kv_bytes_per_token: int = 0
    recurrent_state_gb: float = 0.0
    draft_layer_gb: float = 0.0
    draft_head_gb: float | None = None
    kv_per_verify_row: bool = False
    extra_flops_per_token: float = 0.0
    spec_modes: tuple[SpeculativeMode, ...] = (SpeculativeMode(0, 1.0),)
    contexts: tuple[int, ...] = (4096, 32768)
    concurrency: tuple[int, ...] = (1,)

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> RooflineSpec:
        """Build a ``RooflineSpec`` from a JSON/YAML mapping (compatible with ``ceiling.py``)."""
        raw_spec = raw.get("spec") or [{"drafts": 0, "accept": 1.0}]
        spec_modes = tuple(
            SpeculativeMode(drafts=int(item.get("drafts", 0)), accept=float(item.get("accept", 1.0)))
            for item in raw_spec
        )
        raw_draft_head = raw.get("draft_head_gb")
        return cls(
            bandwidth_gbs=float(raw["bandwidth_gbs"]),
            peak_tflops=float(raw["peak_tflops"]),
            dense_gb=float(raw["dense_gb"]),
            lm_head_gb=float(raw["lm_head_gb"]),
            active_params_b=float(raw["active_params_b"]),
            mfu=float(raw.get("mfu", 0.5)),
            experts_gb=float(raw.get("experts_gb", 0.0)),
            top_k=int(raw.get("top_k", 0)),
            n_experts=int(raw.get("n_experts", 0)),
            attn_layers=int(raw.get("attn_layers", 0)),
            attn_heads=int(raw.get("attn_heads", 0)),
            head_dim=int(raw.get("head_dim", 0)),
            kv_bytes_per_token=int(raw.get("kv_bytes_per_token", 0)),
            recurrent_state_gb=float(raw.get("recurrent_state_gb", 0.0)),
            draft_layer_gb=float(raw.get("draft_layer_gb", 0.0)),
            draft_head_gb=float(raw_draft_head) if raw_draft_head is not None else None,
            kv_per_verify_row=bool(raw.get("kv_per_verify_row", False)),
            extra_flops_per_token=float(raw.get("extra_flops_per_token", 0.0)),
            spec_modes=spec_modes,
            contexts=tuple(int(c) for c in raw.get("contexts", [4096, 32768])),
            concurrency=tuple(int(n) for n in raw.get("concurrency", [1])),
        )


def load_roofline_spec(path: Path) -> RooflineSpec:
    """Load a ``RooflineSpec`` from a JSON file."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected JSON object for roofline spec")
    return RooflineSpec.from_dict(data)


def compute_decode_ceiling(
    spec: RooflineSpec,
    *,
    drafts: int = 0,
    accept: float = 1.0,
    context_len: int = 0,
    concurrency: int = 1,
) -> float:
    """Compute theoretical aggregate decode tok/s from measured memory bandwidth."""
    if spec.bandwidth_gbs <= 0:
        raise ValueError("bandwidth_gbs must be > 0")
    if drafts < 0:
        raise ValueError("drafts must be >= 0")
    if accept <= 0:
        raise ValueError("accept must be > 0")
    if concurrency < 1:
        raise ValueError("concurrency must be >= 1")

    if spec.experts_gb > 0 and spec.n_experts > 0 and spec.top_k > 0:
        expert_union = 1.0 - (1.0 - (spec.top_k / spec.n_experts)) ** ((drafts + 1) * concurrency)
    else:
        expert_union = 0.0

    verify_gb = spec.dense_gb + spec.lm_head_gb + spec.experts_gb * expert_union
    verify_gb += 2.0 * spec.recurrent_state_gb * concurrency
    if spec.kv_bytes_per_token > 0 and context_len > 0:
        kv_mult = (drafts + 1) if spec.kv_per_verify_row else 1
        verify_gb += concurrency * spec.kv_bytes_per_token * context_len / 1e9 * kv_mult

    draft_head = spec.draft_head_gb if spec.draft_head_gb is not None else spec.lm_head_gb
    draft_gb = drafts * concurrency * (spec.draft_layer_gb + draft_head)

    gb_per_emitted_token = (verify_gb + draft_gb) / (accept * concurrency)
    if gb_per_emitted_token <= 0:
        raise ValueError("Total read bytes per emitted token must be > 0")
    return (spec.bandwidth_gbs / gb_per_emitted_token) * concurrency


def compute_prefill_ceiling(spec: RooflineSpec, *, context_len: int = 4096) -> float:
    """Compute practical compute-bound prefill tok/s at sequence length ``context_len``."""
    if spec.peak_tflops <= 0 or spec.mfu <= 0:
        raise ValueError("peak_tflops and mfu must be > 0")
    if context_len < 0:
        raise ValueError("context_len must be >= 0")

    linear_flops = 2.0 * spec.active_params_b * 1e9
    attn_flops = 4.0 * spec.attn_layers * spec.attn_heads * spec.head_dim * (context_len / 2.0)
    total_flops = linear_flops + attn_flops + spec.extra_flops_per_token
    if total_flops <= 0:
        raise ValueError("FLOPs per token must be > 0")
    return (spec.mfu * spec.peak_tflops * 1e12) / total_flops


def compute_kv_stream_gb(spec: RooflineSpec, *, context_len: int = 262_144) -> float:
    """Return KV-cache size in GB (decimal, 1e9 bytes) for one stream of ``context_len`` tokens."""
    if context_len < 0:
        raise ValueError("context_len must be >= 0")
    return (spec.kv_bytes_per_token * context_len) / 1e9


def compute_ceiling_utilization(measured_tok_s: float, ceiling_tok_s: float) -> float:
    """Return achieved fraction of theoretical practical ceiling (e.g. ``0.62`` = 62%)."""
    if ceiling_tok_s <= 0:
        raise ValueError("ceiling_tok_s must be > 0")
    return round(measured_tok_s / ceiling_tok_s, 4)


def render_roofline_markdown(spec: RooflineSpec) -> str:
    """Render decode ceilings, prefill ceilings, and KV-cache footprint as Markdown."""
    lines = [
        f"Measured hardware: `{spec.bandwidth_gbs:.1f} GB/s` bandwidth, "
        f"`{spec.peak_tflops:.1f} TFLOPS` peak (practical MFU `{spec.mfu:.2f}`)",
        "",
    ]

    for conc in spec.concurrency:
        ctx_headers = " | ".join(f"{ctx // 1024}K" for ctx in spec.contexts)
        ctx_align = " | ".join("---:" for _ in spec.contexts)
        lines.append(f"### Decode Ceiling — Concurrency `c{conc}` (aggregate tok/s)")
        lines.append("")
        lines.append(f"| Drafts | Accept | {ctx_headers} |")
        lines.append(f"|---:|---:|{ctx_align}|")
        for mode in spec.spec_modes:
            vals = " | ".join(
                f"{compute_decode_ceiling(spec, drafts=mode.drafts, accept=mode.accept, context_len=ctx, concurrency=conc):.1f}"
                for ctx in spec.contexts
            )
            lines.append(f"| {mode.drafts} | {mode.accept:.2f} | {vals} |")
        lines.append("")

    lines.append("### Prefill Ceiling (practical tok/s)")
    lines.append("")
    lines.append("| Context | Practical Ceiling (tok/s) |")
    lines.append("|---:|---:|")
    for ctx in spec.contexts:
        pref = compute_prefill_ceiling(spec, context_len=ctx)
        lines.append(f"| {ctx // 1024}K | {pref:.1f} |")

    if spec.kv_bytes_per_token > 0:
        lines.append("")
        lines.append(
            f"KV cache footprint (256K stream): `{compute_kv_stream_gb(spec, context_len=262_144):.2f} GB`"
        )

    return "\n".join(lines)
