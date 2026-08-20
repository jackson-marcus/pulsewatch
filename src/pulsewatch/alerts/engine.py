"""Alert engine: pure logic — thresholds, dedup, cooldown, escalation.

Deliberately free of I/O so every behavior is unit-testable:
- score >= critical -> CRITICAL, >= warn -> WARN
- consecutive identical (series, detector, severity) alerts within the
  cooldown collapse into the first one (its `count` increments)
- an escalation (WARN -> CRITICAL) always fires immediately
"""

from __future__ import annotations

from dataclasses import dataclass, field

from pulsewatch.detectors.bank import ScoredPoint
from pulsewatch.settings import get_config


@dataclass
class Alert:
    series: str
    detector: str
    severity: str  # warn | critical
    ts: float
    value: float
    score: float
    detail: str
    count: int = 1  # deduped occurrences folded into this alert
    first_ts: float = field(default=0.0)

    def key(self) -> tuple[str, str, str]:
        return (self.series, self.detector, self.severity)

    def as_dict(self) -> dict:
        return {
            "series": self.series,
            "detector": self.detector,
            "severity": self.severity,
            "ts": self.ts,
            "value": self.value,
            "score": self.score,
            "detail": self.detail,
            "count": self.count,
        }


class AlertEngine:
    def __init__(
        self,
        warn_score: float | None = None,
        critical_score: float | None = None,
        cooldown_seconds: float | None = None,
    ):
        cfg = get_config()["alerts"]
        self.warn_score = cfg["warn_score"] if warn_score is None else warn_score
        self.critical_score = cfg["critical_score"] if critical_score is None else critical_score
        self.cooldown = cfg["cooldown_seconds"] if cooldown_seconds is None else cooldown_seconds
        self._active: dict[tuple, Alert] = {}

    def _severity(self, score: float) -> str | None:
        if score >= self.critical_score:
            return "critical"
        if score >= self.warn_score:
            return "warn"
        return None

    def process(self, point: ScoredPoint) -> list[Alert]:
        """Returns alerts that should be EMITTED for this point (post-dedup)."""
        emitted: list[Alert] = []
        for detector, score in point.scores.items():
            if not score.warmed_up:
                continue
            severity = self._severity(score.score)
            if severity is None:
                continue
            alert = Alert(
                series=point.series,
                detector=detector,
                severity=severity,
                ts=point.ts,
                value=point.value,
                score=score.score,
                detail=score.detail,
                first_ts=point.ts,
            )
            key = alert.key()
            active = self._active.get(key)
            if active is not None and (point.ts - active.ts) <= self.cooldown:
                # Duplicate within cooldown: fold into the active alert.
                active.count += 1
                active.ts = point.ts
                active.score = max(active.score, score.score)
                continue
            self._active[key] = alert
            emitted.append(alert)
        return emitted
