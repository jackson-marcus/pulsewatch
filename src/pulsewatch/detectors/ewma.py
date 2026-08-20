"""EWMA z-score detector: exponentially-weighted mean/variance, Welford warmup."""

from __future__ import annotations

import math

from pulsewatch.detectors.base import Score, register, z_to_score
from pulsewatch.settings import get_config


@register
class EwmaDetector:
    name = "ewma_z"

    def __init__(
        self,
        alpha: float | None = None,
        z_threshold: float | None = None,
        warmup: int | None = None,
    ):
        cfg = get_config()["detectors"]
        self.alpha = cfg["ewma"]["alpha"] if alpha is None else alpha
        self.z_threshold = cfg["ewma"]["z_threshold"] if z_threshold is None else z_threshold
        self.warmup = cfg["warmup"] if warmup is None else warmup
        self.reset()

    def reset(self) -> None:
        self.n = 0
        self._welford_mean = 0.0
        self._welford_m2 = 0.0
        self.ew_mean = 0.0
        self.ew_var = 0.0

    def update(self, value: float, ts: float) -> Score:
        self.n += 1
        if self.n <= self.warmup:
            delta = value - self._welford_mean
            self._welford_mean += delta / self.n
            self._welford_m2 += delta * (value - self._welford_mean)
            if self.n == self.warmup:
                self.ew_mean = self._welford_mean
                self.ew_var = self._welford_m2 / max(self.n - 1, 1)
            return Score(score=0.0, detail="warmup", warmed_up=False)

        # Score against the pre-update estimates (never against itself).
        std = math.sqrt(max(self.ew_var, 1e-12))
        z = (value - self.ew_mean) / max(std, 1e-9)
        score = z_to_score(z, self.z_threshold)

        self.ew_var = (1 - self.alpha) * self.ew_var + self.alpha * (value - self.ew_mean) ** 2
        self.ew_mean = (1 - self.alpha) * self.ew_mean + self.alpha * value
        return Score(score=round(score, 4), detail=f"z={z:+.2f}")
