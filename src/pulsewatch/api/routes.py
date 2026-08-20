"""Routes: /ws/stream, /live, /replay/*, /ingest, /alerts, /series, /health."""

from __future__ import annotations

import asyncio
import logging
import time
from pathlib import Path

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from pulsewatch.alerts.engine import AlertEngine
from pulsewatch.alerts.store import AlertStore
from pulsewatch.data.catalog import list_series, load_series
from pulsewatch.detectors.bank import DetectorBank
from pulsewatch.settings import get_config
from pulsewatch.streaming.hub import StreamHub
from pulsewatch.streaming.replay import ReplayEngine

logger = logging.getLogger(__name__)
router = APIRouter()

# Singletons for the app's lifetime (uvicorn single-process).
hub = StreamHub()
bank = DetectorBank()
alert_engine = AlertEngine()
alert_store = AlertStore()
replay = ReplayEngine(bank, alert_engine, alert_store, hub)


class ReplayRequest(BaseModel):
    series: str | None = Field(default=None, description="NAB series id; omit for synthetic demo")
    speedup: float = Field(default=None, ge=1, le=100_000)
    synthetic_anomalies: list[str] = Field(
        default_factory=lambda: ["spike", "level_shift", "variance_burst"],
        description="Used when series is omitted",
    )


class IngestPoint(BaseModel):
    series: str = Field(min_length=1, max_length=200)
    value: float
    ts: float | None = None


@router.get("/health")
def health() -> dict:
    return {"status": "ok", "ws_clients": hub.n_clients, "replay": replay.state}


@router.get("/series")
def series() -> list[dict]:
    return list_series()


@router.get("/alerts")
def alerts(limit: int = 100, series: str | None = None) -> list[dict]:
    return alert_store.recent(limit=limit, series=series)


@router.post("/replay/start")
async def replay_start(request: ReplayRequest) -> dict:
    speedup = request.speedup or get_config()["streaming"]["default_speedup"]
    if request.series:
        available = {s["series"] for s in list_series()}
        if request.series not in available:
            raise HTTPException(
                status_code=404,
                detail=f"Unknown series (have {len(available)}; run data download first)",
            )
        df = load_series(request.series)
        name = request.series
    else:
        import sys

        from pulsewatch.settings import REPO_ROOT

        sys.path.insert(0, str(REPO_ROOT / "scripts"))
        from make_synthetic import generate

        anomalies = [(kind, 700 + 400 * i) for i, kind in enumerate(request.synthetic_anomalies)]
        df, _ = generate(n=2200, anomalies=anomalies)
        name = "synthetic_demo"
    await replay.start(name, df, speedup)
    return {"started": name, "points": len(df), "speedup": speedup}


@router.post("/replay/stop")
async def replay_stop() -> dict:
    await replay.stop()
    return {"stopped": True}


@router.post("/ingest")
def ingest(point: IngestPoint) -> dict:
    """Score one live point (external producers push here)."""
    ts = point.ts if point.ts is not None else time.time()
    scored = bank.score(point.series, point.value, ts)
    emitted = alert_engine.process(scored)
    for alert in emitted:
        alert_store.add(alert)
    message = {"type": "point", **scored.as_dict()}
    if emitted:
        message["alerts"] = [a.as_dict() for a in emitted]
    hub.publish(message)
    return {"max_score": scored.max_score, "alerts_emitted": len(emitted)}


@router.websocket("/ws/stream")
async def ws_stream(websocket: WebSocket) -> None:
    await websocket.accept()
    queue = hub.subscribe()
    try:
        while True:
            data = await queue.get()
            await websocket.send_text(data)
    except (WebSocketDisconnect, asyncio.CancelledError):
        pass
    finally:
        hub.unsubscribe(queue)


@router.get("/live", response_class=HTMLResponse)
def live() -> str:
    page = Path(__file__).resolve().parents[1] / "static" / "live.html"
    return page.read_text(encoding="utf-8")


@router.get("/history/{series_path:path}")
def history(series_path: str, tail: int = 500) -> dict:
    """Recent raw values for a NAB series (UI charting)."""
    try:
        df = load_series(series_path).tail(tail)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {
        "series": series_path,
        "timestamps": df["timestamp"].astype(str).tolist(),
        "values": df["value"].astype(float).tolist(),
    }
