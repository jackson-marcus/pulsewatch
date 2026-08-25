"""Reactive Event Bus Architecture - Concrete Observers.

Domain observers that listen to the event bus and react autonomously.
"""

from __future__ import annotations

import logging
from typing import Protocol

from pulsewatch.bus.bus import EventBus
from pulsewatch.bus.events import (
    AlertTriggeredEvent,
    AnomalyDetectedEvent,
    Event,
    MetricStreamEvent,
)

logger = logging.getLogger(__name__)


class EventObserver(Protocol):
    """Protocol for event observers registering with the bus."""

    def register(self, bus: EventBus) -> None: ...


class DetectorBusObserver:
    """Observer listening for MetricStreamEvent to trigger detector bank evaluations."""

    def __init__(self, detector_bank, bus: EventBus | None = None) -> None:
        self.detector_bank = detector_bank
        self.bus = bus

    def register(self, bus: EventBus) -> None:
        self.bus = bus
        bus.subscribe(MetricStreamEvent, self.on_metric)

    def on_metric(self, event: MetricStreamEvent) -> None:
        scores = self.detector_bank.score_point(event.timestamp_idx, event.value)
        for d_name, d_score in scores.items():
            threshold = getattr(self.detector_bank, "threshold", 3.0)
            if d_score >= threshold:
                anomaly_evt = AnomalyDetectedEvent(
                    metric_name=event.metric_name,
                    timestamp_idx=event.timestamp_idx,
                    value=event.value,
                    detector_name=d_name,
                    score=d_score,
                    threshold=threshold,
                    severity="critical" if d_score >= threshold * 1.5 else "warning",
                )
                if self.bus:
                    self.bus.publish(anomaly_evt)


class AlertEngineBusObserver:
    """Observer listening for AnomalyDetectedEvent to enforce alert duration & cooldown policies."""

    def __init__(self, alert_engine, bus: EventBus | None = None) -> None:
        self.alert_engine = alert_engine
        self.bus = bus

    def register(self, bus: EventBus) -> None:
        self.bus = bus
        bus.subscribe(AnomalyDetectedEvent, self.on_anomaly)

    def on_anomaly(self, event: AnomalyDetectedEvent) -> None:
        alert = self.alert_engine.process_point(
            event.timestamp_idx, event.value, event.score, is_anomaly=True
        )
        if alert is not None and self.bus:
            alert_evt = AlertTriggeredEvent(
                alert_id=alert.id,
                metric_name=event.metric_name,
                detector_name=event.detector_name,
                trigger_value=event.value,
                severity=event.severity,
                message=f"Anomaly detected by {event.detector_name}: score {event.score:.2f} >= threshold {event.threshold:.2f}",
            )
            self.bus.publish(alert_evt)


class AuditLogObserver:
    """Observer recording an append-only audit trail of all domain events."""

    def __init__(self) -> None:
        self.logs: list[Event] = []

    def register(self, bus: EventBus) -> None:
        bus.subscribe(Event, self.on_any_event)

    def on_any_event(self, event: Event) -> None:
        self.logs.append(event)
        logger.info("AUDIT LOG [%s]: %r", event.timestamp, event)
