"""Optional river-based detectors (HalfSpaceTrees) — used only if river installs.

The core system never depends on these; they register themselves only when the
import succeeds. Install with: uv sync --extra river
"""

from __future__ import annotations

from pulsewatch.detectors.base import Score, register

try:
    from river import anomaly as river_anomaly

    RIVER_AVAILABLE = True
except ImportError:  # pragma: no cover - environment-dependent
    RIVER_AVAILABLE = False


if RIVER_AVAILABLE:

    @register
    class HalfSpaceTreesDetector:
        name = "half_space_trees"

        def __init__(self, warmup: int = 60):
            self.warmup = warmup
            self.reset()

        def reset(self) -> None:
            self.n = 0
            self.model = river_anomaly.HalfSpaceTrees(seed=42)

        def update(self, value: float, ts: float) -> Score:
            self.n += 1
            x = {"value": value}
            score = float(self.model.score_one(x))
            self.model.learn_one(x)
            if self.n <= self.warmup:
                return Score(score=0.0, detail="warmup", warmed_up=False)
            return Score(score=round(score, 4), detail="hst")
