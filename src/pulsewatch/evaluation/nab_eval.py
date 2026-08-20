"""Benchmark detectors on the NAB subset: window-adjusted precision/recall/F1.

A detection inside a labeled anomaly window counts the whole window as caught
(point-adjust convention); detections outside every window are false positives
(bursts within a cooldown collapse into one FP). Results go to MLflow.

Usage:
    python -m pulsewatch.evaluation.nab_eval [--threshold 0.7]
"""

from __future__ import annotations

import argparse
import logging

import mlflow
import pandas as pd

from pulsewatch.data.catalog import anomaly_windows, list_series, load_series
from pulsewatch.detectors.bank import DetectorBank
from pulsewatch.settings import get_config, get_settings

logger = logging.getLogger(__name__)


def evaluate_series(
    detector_name: str, df: pd.DataFrame, windows: list, threshold: float, fp_merge_points: int = 60
) -> tuple[int, int, int]:
    """Returns (caught_windows, false_positive_events, total_windows)."""
    bank = DetectorBank([detector_name])
    caught: set[int] = set()
    fp_events = 0
    last_fp_idx = -(10**9)

    ts = pd.to_datetime(df["timestamp"])
    for i, (t, value) in enumerate(zip(ts, df["value"].astype(float), strict=True)):
        point = bank.score("eval", value, t.timestamp())
        score = point.scores[detector_name]
        if not score.warmed_up or score.score < threshold:
            continue
        inside = next((w for w, (start, end) in enumerate(windows) if start <= t <= end), None)
        if inside is not None:
            caught.add(inside)
        else:
            if i - last_fp_idx > fp_merge_points:
                fp_events += 1
            last_fp_idx = i
    return len(caught), fp_events, len(windows)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--threshold", type=float, default=0.7)
    args = parser.parse_args()

    mlflow.set_tracking_uri(get_settings().mlflow_tracking_uri)
    mlflow.set_experiment(get_config()["evaluation"]["experiment_name"])

    series_list = list_series()
    if not series_list:
        raise SystemExit("No NAB data. Run `python -m pulsewatch.data.download` first.")

    detector_names = ["ewma_z", "robust_mad", "seasonal_z"]
    with mlflow.start_run(run_name=f"nab-threshold-{args.threshold}"):
        mlflow.log_params({"threshold": args.threshold, "n_series": len(series_list)})
        for name in detector_names:
            tp = fp = total = 0
            for meta in series_list:
                df = load_series(meta["series"])
                windows = anomaly_windows(meta["series"])
                if not windows:
                    continue
                c, f, t = evaluate_series(name, df, windows, args.threshold)
                tp, fp, total = tp + c, fp + f, total + t
            recall = tp / max(total, 1)
            precision = tp / max(tp + fp, 1)
            f1 = 2 * precision * recall / max(precision + recall, 1e-9)
            mlflow.log_metrics(
                {f"{name}_recall": recall, f"{name}_precision": precision, f"{name}_f1": f1}
            )
            logger.info(
                "%s: caught %d/%d windows, %d FP events -> P=%.2f R=%.2f F1=%.2f",
                name,
                tp,
                total,
                fp,
                precision,
                recall,
                f1,
            )


if __name__ == "__main__":
    main()
