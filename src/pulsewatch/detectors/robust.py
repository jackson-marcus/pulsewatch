"""Rolling median/MAD detector — robust to the outliers it is hunting."""

from __future__ import annotations

from collections import deque

import numpy as np

from pulsewatch.detectors.base import Score, register, z_to_score
from pulsewatch.settings import get_config

MAD_TO_STD = 1.4826  # consistency constant for normal data


@register
class RobustMadDetector:
    name = "robust_mad"

    def __init__(
        self, window: int | None = None, z_threshold: float | None = None, warmup: int | None = None
    ):
        cfg = get_config()["detectors"]
        self.window = cfg["robust"]["window"] if window is None else window
        self.z_threshold = cfg["robust"]["z_threshold"] if z_threshold is None else z_threshold
        self.warmup = cfg["warmup"] if warmup is None else warmup
        self.reset()

    def reset(self) -> None:
        self.buffer: deque[float] = deque(maxlen=self.window)

    def update(self, value: float, ts: float) -> Score:
        if len(self.buffer) < max(self.warmup, 10):
            self.buffer.append(value)
            return Score(score=0.0, detail="warmup", warmed_up=False)

        arr = np.asarray(self.buffer)
        median = float(np.median(arr))
        mad = float(np.median(np.abs(arr - median)))
        robust_std = max(mad * MAD_TO_STD, 1e-9)
        z = (value - median) / robust_std
        self.buffer.append(value)
        return Score(score=round(z_to_score(z, self.z_threshold), 4), detail=f"z={z:+.2f}")
