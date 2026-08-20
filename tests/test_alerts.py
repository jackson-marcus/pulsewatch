"""Alert engine: severity mapping, dedup, cooldown, escalation."""

from pulsewatch.alerts.engine import AlertEngine
from pulsewatch.detectors.bank import ScoredPoint
from pulsewatch.detectors.base import Score


def _point(series="s1", detector="ewma_z", score=0.95, ts=0.0):
    p = ScoredPoint(series=series, ts=ts, value=42.0)
    p.scores[detector] = Score(score=score, detail="z=+9.0")
    return p


def _engine():
    return AlertEngine(warn_score=0.7, critical_score=0.9, cooldown_seconds=60)


def test_severity_thresholds():
    engine = _engine()
    assert engine.process(_point(score=0.5)) == []
    warn = engine.process(_point(score=0.75, detector="d1"))
    assert warn[0].severity == "warn"
    critical = engine.process(_point(score=0.95, detector="d2"))
    assert critical[0].severity == "critical"


def test_burst_dedups_into_one_alert():
    engine = _engine()
    first = engine.process(_point(score=0.95, ts=0.0))
    assert len(first) == 1
    for ts in range(1, 30):
        assert engine.process(_point(score=0.95, ts=float(ts))) == []
    # The folded alert kept counting.
    assert first[0].count == 30


def test_cooldown_expiry_reemits():
    engine = _engine()
    assert engine.process(_point(score=0.95, ts=0.0))
    assert engine.process(_point(score=0.95, ts=30.0)) == []
    assert engine.process(_point(score=0.95, ts=120.0))  # past cooldown


def test_escalation_fires_immediately():
    engine = _engine()
    assert engine.process(_point(score=0.75, ts=0.0))[0].severity == "warn"
    # Same series/detector escalates to critical inside the warn cooldown:
    critical = engine.process(_point(score=0.95, ts=5.0))
    assert critical and critical[0].severity == "critical"


def test_warmup_scores_ignored():
    engine = _engine()
    p = ScoredPoint(series="s", ts=0.0, value=1.0)
    p.scores["d"] = Score(score=0.99, warmed_up=False)
    assert engine.process(p) == []


def test_distinct_series_do_not_dedup():
    engine = _engine()
    assert engine.process(_point(series="a", ts=0.0))
    assert engine.process(_point(series="b", ts=1.0))  # different key
