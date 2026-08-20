"""Synthetic metric streams with ground-truth anomaly windows.

Seasonal daily signal + noise, with an injectable anomaly menu: spike, level
shift, variance burst, gradual drift. Used by tests and the live demo.

Usage:
    uv run python scripts/make_synthetic.py    # writes data/synthetic_demo.csv
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from pulsewatch.settings import resolve_path


def generate(
    n: int = 2000,
    period: int = 288,
    anomalies: list[tuple[str, int]] | None = None,
    seed: int = 42,
) -> tuple[pd.DataFrame, list[tuple[int, int]]]:
    """Returns (frame[timestamp, value], list of (start_idx, end_idx) truth windows)."""
    rng = np.random.default_rng(seed)
    t = np.arange(n)
    base = 50 + 12 * np.sin(2 * np.pi * t / period) + 4 * np.sin(4 * np.pi * t / period)
    noise = rng.normal(0, 1.2, n)
    values = base + noise

    windows: list[tuple[int, int]] = []
    for kind, start in anomalies or []:
        if kind == "spike":
            end = min(start + 3, n)
            values[start:end] += 25
        elif kind == "level_shift":
            end = min(start + 200, n)
            values[start:] += 15
        elif kind == "variance_burst":
            end = min(start + 60, n)
            values[start:end] += rng.normal(0, 8, end - start)
        elif kind == "drift":
            end = min(start + 300, n)
            values[start:end] += np.linspace(0, 12, end - start)
        else:
            raise ValueError(f"Unknown anomaly kind: {kind}")
        windows.append((start, end))

    ts = pd.date_range("2026-01-01", periods=n, freq="5min")
    return pd.DataFrame({"timestamp": ts, "value": np.round(values, 3)}), windows


def main() -> None:
    df, windows = generate(
        anomalies=[("spike", 700), ("level_shift", 1200), ("variance_burst", 1700)]
    )
    out = resolve_path("data") / "synthetic_demo.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    print(f"Wrote {len(df)} points -> {out}")
    print(f"Truth windows (indices): {windows}")


if __name__ == "__main__":
    main()
