"""Detector contract: strictly online, one point at a time.

A detector consumes (value, ts) and returns a Score in [0, 1] — the anomaly
likelihood of *this* point given everything seen so far. No lookahead, no
batch refits: every detector must be usable on a live stream.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@dataclass
class Score:
    score: float  # 0..1 anomaly likelihood
    detail: str = ""  # e.g. "z=6.2"
    warmed_up: bool = True


@runtime_checkable
class Detector(Protocol):
    name: str

    def update(self, value: float, ts: float) -> Score: ...

    def reset(self) -> None: ...


def z_to_score(z: float, threshold: float) -> float:
    """Map |z| to 0..1 with 0.5 at the threshold — smooth, monotone, bounded."""
    z = abs(z)
    if threshold <= 0:
        return 0.0
    ratio = z / threshold
    return min(ratio / (1 + ratio) * 1.5, 1.0)


REGISTRY: dict[str, type] = {}


def register(cls):
    REGISTRY[cls.name] = cls
    return cls
