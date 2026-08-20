"""Fixtures: synthetic streams with ground-truth anomaly windows."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from make_synthetic import generate


@pytest.fixture()
def clean_stream():
    df, _ = generate(n=1200, anomalies=None, seed=3)
    return df


@pytest.fixture()
def spike_stream():
    df, windows = generate(n=1200, anomalies=[("spike", 800)], seed=3)
    return df, windows


@pytest.fixture()
def shift_stream():
    df, windows = generate(n=1500, anomalies=[("level_shift", 900)], seed=3)
    return df, windows
