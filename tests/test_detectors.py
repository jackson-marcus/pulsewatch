"""Detector correctness on streams with known anomaly windows."""

import pytest

from pulsewatch.detectors.bank import DetectorBank
from pulsewatch.detectors.base import REGISTRY, Detector, z_to_score
from pulsewatch.detectors.ewma import EwmaDetector
from pulsewatch.detectors.robust import RobustMadDetector

CORE = ["ewma_z", "robust_mad", "seasonal_z"]


def _run(detector, df):
    return [
        detector.update(float(v), ts.timestamp())
        for ts, v in zip(df["timestamp"], df["value"], strict=True)
    ]


def test_core_detectors_registered():
    for name in CORE:
        assert name in REGISTRY
        assert isinstance(REGISTRY[name](), Detector)


def test_z_to_score_monotone_and_bounded():
    scores = [z_to_score(z, 4.0) for z in (0, 2, 4, 8, 100)]
    assert scores == sorted(scores)
    assert all(0 <= s <= 1 for s in scores)
    assert z_to_score(4.0, 4.0) >= 0.5  # threshold maps to alertable score


@pytest.mark.parametrize("name", CORE)
def test_quiet_on_clean_stream(name, clean_stream):
    detector = REGISTRY[name]()
    scores = _run(detector, clean_stream)
    high = [s for s in scores if s.warmed_up and s.score >= 0.7]
    assert len(high) <= len(clean_stream) * 0.01, f"{name} too noisy: {len(high)} highs"


@pytest.mark.parametrize("name", ["ewma_z", "robust_mad"])
def test_spike_detected_quickly(name, spike_stream):
    df, windows = spike_stream
    start, end = windows[0]
    detector = REGISTRY[name]()
    scores = _run(detector, df)
    window_scores = [scores[i].score for i in range(start, min(end + 5, len(scores)))]
    assert max(window_scores) >= 0.7, f"{name} missed the spike (max {max(window_scores):.2f})"


def test_level_shift_detected(shift_stream):
    df, windows = shift_stream
    start, _ = windows[0]
    detector = EwmaDetector()
    scores = _run(detector, df)
    after = [s.score for s in scores[start : start + 50]]
    assert max(after) >= 0.7


def test_warmup_never_fires():
    detector = RobustMadDetector(warmup=100)
    for i in range(100):
        score = detector.update(1000.0 if i % 2 else -1000.0, float(i))
        assert not score.warmed_up
        assert score.score == 0.0


def test_bank_scores_all_detectors(clean_stream):
    bank = DetectorBank(CORE)
    row = clean_stream.iloc[0]
    point = bank.score("s1", float(row["value"]), row["timestamp"].timestamp())
    assert set(point.scores) == set(CORE)
    assert point.max_score == 0.0  # all warming up


def test_bank_isolates_series(clean_stream):
    bank = DetectorBank(["ewma_z"])
    for i in range(200):
        bank.score("a", 100.0, float(i))
        bank.score("b", 0.0, float(i))
    pa = bank.score("a", 100.0, 999.0)
    pb = bank.score("b", 100.0, 999.0)  # 100 is wildly anomalous for series b only
    assert pb.max_score > pa.max_score
