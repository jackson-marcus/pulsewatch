"""Unit tests for the Reactive Event Bus Architecture in PulseWatch."""

from pulsewatch.bus.bus import EventBus
from pulsewatch.bus.events import (
    AlertTriggeredEvent,
    AnomalyDetectedEvent,
    MetricStreamEvent,
)
from pulsewatch.bus.observers import AuditLogObserver, DetectorBusObserver


class FakeDetectorBank:
    threshold = 3.0

    def score_point(self, timestamp_idx: int, value: float) -> dict[str, float]:
        if value > 50.0:
            return {"ewma": 4.5, "robust": 2.1}
        return {"ewma": 0.5, "robust": 0.2}


def test_event_bus_pub_sub_by_type():
    bus = EventBus()
    received = []

    def handler(evt: MetricStreamEvent):
        received.append(evt)

    bus.subscribe(MetricStreamEvent, handler)
    bus.publish(MetricStreamEvent(metric_name="cpu_load", timestamp_idx=1, value=42.0))

    assert len(received) == 1
    assert received[0].metric_name == "cpu_load"
    assert received[0].value == 42.0


def test_topic_subscription():
    bus = EventBus()
    topic_received = []

    bus.subscribe_topic("alerts.critical", lambda e: topic_received.append(e))
    alert = AlertTriggeredEvent(alert_id="ALT-1", metric_name="memory", severity="critical")
    bus.publish(alert, topic="alerts.critical")

    assert len(topic_received) == 1
    assert topic_received[0].alert_id == "ALT-1"


def test_detector_bus_observer_triggers_anomaly():
    bus = EventBus()
    detector_bank = FakeDetectorBank()
    observer = DetectorBusObserver(detector_bank, bus)
    observer.register(bus)

    anomalies = []
    bus.subscribe(AnomalyDetectedEvent, lambda e: anomalies.append(e))

    # Nominal point -> no anomaly event
    bus.publish(MetricStreamEvent(metric_name="req_latency", timestamp_idx=1, value=10.0))
    assert len(anomalies) == 0

    # Spiking point -> triggers anomaly event from EWMA (score 4.5 >= threshold 3.0)
    bus.publish(MetricStreamEvent(metric_name="req_latency", timestamp_idx=2, value=99.0))
    assert len(anomalies) == 1
    assert anomalies[0].detector_name == "ewma"
    assert anomalies[0].score == 4.5
    assert anomalies[0].severity == "critical"


def test_audit_log_observer_catches_all_events():
    bus = EventBus()
    audit = AuditLogObserver()
    audit.register(bus)

    bus.publish(MetricStreamEvent(metric_name="disk_io", timestamp_idx=1, value=12.0))
    bus.publish(AlertTriggeredEvent(alert_id="A-99", metric_name="disk_io"))

    assert len(audit.logs) == 2
