"""External producer demo: push synthetic points to POST /ingest.

Usage:
    uv run python scripts/simulate_stream.py [--api http://localhost:8030] [--n 600] [--anomaly spike]
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from make_synthetic import generate


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", default="http://localhost:8030")
    parser.add_argument("--n", type=int, default=600)
    parser.add_argument("--series", default="producer_demo")
    parser.add_argument(
        "--anomaly",
        choices=["spike", "level_shift", "variance_burst", "drift", "none"],
        default="spike",
    )
    parser.add_argument("--delay", type=float, default=0.02)
    args = parser.parse_args()

    anomalies = None if args.anomaly == "none" else [(args.anomaly, int(args.n * 0.7))]
    df, windows = generate(n=args.n, anomalies=anomalies)
    print(f"Pushing {len(df)} points (truth windows: {windows})")

    alerts = 0
    with httpx.Client(timeout=30) as client:
        for i, row in df.iterrows():
            r = client.post(
                f"{args.api}/ingest",
                json={
                    "series": args.series,
                    "value": float(row["value"]),
                    "ts": row["timestamp"].timestamp(),
                },
            )
            r.raise_for_status()
            alerts += r.json()["alerts_emitted"]
            print(f"{i + 1}/{len(df)}  alerts so far: {alerts}", end="\r")
            time.sleep(args.delay)
    print(f"\nDone. {alerts} alert(s) emitted.")


if __name__ == "__main__":
    main()
