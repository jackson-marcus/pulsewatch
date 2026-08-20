"""Asyncio stream replayer: feed a historical series through the detector bank
at a configurable speedup, publishing scored points + alerts to the hub."""

from __future__ import annotations

import asyncio
import contextlib
import logging

import pandas as pd

from pulsewatch.alerts.engine import AlertEngine
from pulsewatch.alerts.store import AlertStore
from pulsewatch.detectors.bank import DetectorBank
from pulsewatch.streaming.hub import StreamHub

logger = logging.getLogger(__name__)


class ReplayEngine:
    def __init__(self, bank: DetectorBank, engine: AlertEngine, store: AlertStore, hub: StreamHub):
        self.bank = bank
        self.engine = engine
        self.store = store
        self.hub = hub
        self._task: asyncio.Task | None = None
        self.state: dict = {"running": False, "series": None, "position": 0, "total": 0}

    @property
    def running(self) -> bool:
        return self._task is not None and not self._task.done()

    async def start(self, series: str, df: pd.DataFrame, speedup: float = 60.0) -> None:
        await self.stop()
        self.bank.reset_series(series)
        self.state = {"running": True, "series": series, "position": 0, "total": len(df)}
        self._task = asyncio.create_task(self._run(series, df, speedup))

    async def stop(self) -> None:
        if self.running:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
        self.state["running"] = False

    async def _run(self, series: str, df: pd.DataFrame, speedup: float) -> None:
        timestamps = pd.to_datetime(df["timestamp"])
        values = df["value"].astype(float).to_numpy()
        # Median cadence -> sleep interval at the requested speedup.
        deltas = timestamps.diff().dt.total_seconds().dropna()
        interval = float(deltas.median() if len(deltas) else 1.0) / max(speedup, 1e-6)
        interval = min(max(interval, 0.005), 5.0)

        logger.info(
            "Replaying %s: %d points at %.0fx (%.3fs/pt)", series, len(values), speedup, interval
        )
        try:
            for i, (ts, value) in enumerate(zip(timestamps, values, strict=True)):
                point = self.bank.score(series, float(value), ts.timestamp())
                alerts = self.engine.process(point)
                for alert in alerts:
                    self.store.add(alert)
                message = {"type": "point", **point.as_dict()}
                if alerts:
                    message["alerts"] = [a.as_dict() for a in alerts]
                self.hub.publish(message)
                self.state["position"] = i + 1
                await asyncio.sleep(interval)
        finally:
            self.state["running"] = False
            self.hub.publish({"type": "replay_done", "series": series})
            logger.info("Replay of %s finished", series)
