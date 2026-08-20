"""FastAPI application: REST control plane + WebSocket stream + live page."""

from __future__ import annotations

import logging

from fastapi import FastAPI

from pulsewatch import __version__
from pulsewatch.api.routes import router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def create_app() -> FastAPI:
    app = FastAPI(
        title="pulsewatch",
        description="Real-time anomaly detection over metric streams",
        version=__version__,
    )
    app.include_router(router)
    return app


app = create_app()
