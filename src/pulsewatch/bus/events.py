"""Reactive Event Bus Architecture - Domain Events.

Typed, immutable domain events flowing through the reactive pub-sub bus.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime


def _utc_now() -> str:
    return datetime.now(UTC).isoformat()


@dataclass(frozen=True)
class Event:
    """Base domain event with timestamp and unique metadata."""

    timestamp: str = field(default_factory=_utc_now)


@dataclass(frozen=True)
class MetricStreamEvent(Event):
    """Raw time-series metric value ingested from streaming producer."""

    metric_name: str = ""
    timestamp_idx: int = 0
    value: float = 0.0
    is_anomaly_label: int = 0


@dataclass(frozen=True)
class AnomalyDetectedEvent(Event):
    """Emitted by detector bank when anomaly score exceeds threshold."""

    metric_name: str = ""
    timestamp_idx: int = 0
    value: float = 0.0
    detector_name: str = ""
    score: float = 0.0
    threshold: float = 0.0
    severity: str = "warning"  # "warning" | "critical"


@dataclass(frozen=True)
class AlertTriggeredEvent(Event):
    """Emitted by alert engine when consecutive anomalies breach alert policy."""

    alert_id: str = ""
    metric_name: str = ""
    detector_name: str = ""
    trigger_value: float = 0.0
    severity: str = "critical"
    message: str = ""


@dataclass(frozen=True)
class AlertResolvedEvent(Event):
    """Emitted when metric returns to nominal operating bounds."""

    alert_id: str = ""
    metric_name: str = ""
    resolved_at: str = field(default_factory=_utc_now)
