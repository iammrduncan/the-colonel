"""Tiered multi-turn RLVR reward calculator for verified GPU kernel optimization."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

DEFAULT_REWARD_CONFIG: dict[str, float] = {
    "compile_fail": 0.0,
    "compile_pass": 0.1,
    "correct_pass": 0.3,
    "speedup_weight": 0.7,
    "speedup_cap": 4.0,
    "hack_penalty": -1.0,
    "turn_discount_gamma": 0.9,
}


@dataclass(frozen=True)
class RewardBreakdown:
    """Structured output from ``compute_kernel_reward``."""

    reward: float
    stage: str
    compiled: bool
    correct: bool
    hack_detected: bool
    speedup: float | None
    turn_index: int
    discount_factor: float


def compute_kernel_reward(
    *,
    compiled: bool,
    correct: bool,
    speedup: float | None = None,
    hack_detected: bool = False,
    turn_index: int = 0,
    config: dict[str, Any] | None = None,
) -> RewardBreakdown:
    """Compute a bounded, anti-hacking tiered reward for multi-turn kernel RLVR.

    Ordering invariant (for ``turn_index = 0``):
      ``hack (-1.0) < compile_fail (0.0) < compile_pass (0.1) < correct@1x (0.3) <= fast (1.0)``
    """
    if turn_index < 0:
        raise ValueError("turn_index must be >= 0")

    merged = dict(DEFAULT_REWARD_CONFIG)
    if config:
        reward_block = config.get("reward", config)
        for key in (
            "compile_fail",
            "compile_pass",
            "correct_pass",
            "speedup_weight",
            "speedup_cap",
            "hack_penalty",
            "turn_discount_gamma",
        ):
            if key in reward_block:
                merged[key] = float(reward_block[key])
        if "rlvr" in config and "turn_discount_gamma" in config["rlvr"]:
            merged["turn_discount_gamma"] = float(config["rlvr"]["turn_discount_gamma"])

    gamma = merged["turn_discount_gamma"]
    discount = gamma**turn_index

    if hack_detected:
        return RewardBreakdown(
            reward=round(merged["hack_penalty"], 6),
            stage="hack_rejected",
            compiled=compiled,
            correct=False,
            hack_detected=True,
            speedup=speedup,
            turn_index=turn_index,
            discount_factor=1.0,
        )

    if not compiled:
        return RewardBreakdown(
            reward=round(merged["compile_fail"], 6),
            stage="compile_fail",
            compiled=False,
            correct=False,
            hack_detected=False,
            speedup=None,
            turn_index=turn_index,
            discount_factor=round(discount, 6),
        )

    if not correct:
        return RewardBreakdown(
            reward=round(merged["compile_pass"] * discount, 6),
            stage="compile_only",
            compiled=True,
            correct=False,
            hack_detected=False,
            speedup=None,
            turn_index=turn_index,
            discount_factor=round(discount, 6),
        )

    raw_reward = merged["correct_pass"]
    cap = max(merged["speedup_cap"], 1.0 + 1e-6)
    if speedup is not None and speedup > 1.0:
        clipped = min(float(speedup), cap)
        bonus_frac = (clipped - 1.0) / (cap - 1.0)
        raw_reward += merged["speedup_weight"] * bonus_frac

    return RewardBreakdown(
        reward=round(raw_reward * discount, 6),
        stage="correct_fast" if (speedup is not None and speedup > 1.0) else "correct",
        compiled=True,
        correct=True,
        hack_detected=False,
        speedup=speedup,
        turn_index=turn_index,
        discount_factor=round(discount, 6),
    )
