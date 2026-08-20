"""Seasonal-residual detector: z-score against the same phase of the cycle.

Keeps per-phase running mean/variance (e.g. "Mondays 14:05"); anomalies are
deviations from the *seasonal* expectation, so a nightly dip never alarms.
"""

from __future__ import annotations

import math

from pulsewatch.detectors.base import Score, register, z_to_score
from pulsewatch.settings import get_config


@register
class SeasonalResidualDetector:
    name = "seasonal_z"

    def __init__(
        self, period: int | None = None, z_threshold: float | None = None, min_cycles: int = 3
    ):
        cfg = get_config()["detectors"]
        self.period = cfg["seasonal"]["period"] if period is None else period
        self.z_threshold = cfg["seasonal"]["z_threshold"] if z_threshold is None else z_threshold
        self.min_cycles = min_cycles
        self.reset()

    def reset(self) -> None:
        self.i = 0
        self.counts = [0] * self.period
        self.means = [0.0] * self.period
        self.m2s = [0.0] * self.period
        # Global residual spread: floors the per-phase std, which is noisy
        # while a phase has only been seen a handful of times.
        self._g_n = 0
        self._g_mean = 0.0
        self._g_m2 = 0.0

    def update(self, value: float, ts: float) -> Score:
        phase = self.i % self.period
        self.i += 1
        n, mean, m2 = self.counts[phase], self.means[phase], self.m2s[phase]

        if n >= self.min_cycles:
            phase_std = math.sqrt(max(m2 / max(n - 1, 1), 1e-12))
            residual = value - mean
            g_std = math.sqrt(max(self._g_m2 / max(self._g_n - 1, 1), 1e-12))
            # A phase's own std needs many cycles to stabilize; until the
            # global residual spread dominates, it acts as the floor.
            std = max(phase_std, g_std, 1e-9)
            z = residual / std
            result = Score(
                score=round(z_to_score(z, self.z_threshold), 4),
                detail=f"z={z:+.2f} phase={phase}",
            )
        else:
            residual = None
            result = Score(score=0.0, detail="warmup", warmed_up=False)

        # Welford update for this phase.
        n += 1
        delta = value - mean
        mean += delta / n
        m2 += delta * (value - mean)
        self.counts[phase], self.means[phase], self.m2s[phase] = n, mean, m2

        # Global residual stats (only once the phase mean is meaningful).
        if residual is not None:
            self._g_n += 1
            g_delta = residual - self._g_mean
            self._g_mean += g_delta / self._g_n
            self._g_m2 += g_delta * (residual - self._g_mean)
        return result
