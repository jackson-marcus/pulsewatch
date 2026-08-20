"""Detector bank: fan a stream point out to every detector for its series."""

from __future__ import annotations

from dataclasses import dataclass, field

# Importing modules triggers registration.
from pulsewatch.detectors import ewma, river_detectors, robust, seasonal  # noqa: F401
from pulsewatch.detectors.base import REGISTRY, Score


@dataclass
class ScoredPoint:
    series: str
    ts: float
    value: float
    scores: dict[str, Score] = field(default_factory=dict)

    @property
    def max_score(self) -> float:
        warmed = [s.score for s in self.scores.values() if s.warmed_up]
        return max(warmed, default=0.0)

    def as_dict(self) -> dict:
        return {
            "series": self.series,
            "ts": self.ts,
            "value": self.value,
            "max_score": self.max_score,
            "scores": {
                name: {"score": s.score, "detail": s.detail, "warmed_up": s.warmed_up}
                for name, s in self.scores.items()
            },
        }


class DetectorBank:
    """Per-series detector instances, created lazily from the registry."""

    def __init__(self, detector_names: list[str] | None = None):
        self.detector_names = detector_names or list(REGISTRY)
        self._instances: dict[str, dict[str, object]] = {}

    def _for_series(self, series: str) -> dict[str, object]:
        if series not in self._instances:
            self._instances[series] = {name: REGISTRY[name]() for name in self.detector_names}
        return self._instances[series]

    def score(self, series: str, value: float, ts: float) -> ScoredPoint:
        point = ScoredPoint(series=series, ts=ts, value=value)
        for name, detector in self._for_series(series).items():
            point.scores[name] = detector.update(value, ts)
        return point

    def reset_series(self, series: str) -> None:
        self._instances.pop(series, None)
