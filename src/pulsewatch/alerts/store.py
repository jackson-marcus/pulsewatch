"""Alert persistence: in-memory ring buffer + append-only JSONL log."""

from __future__ import annotations

import json
from collections import deque

from pulsewatch.alerts.engine import Alert
from pulsewatch.settings import get_config, resolve_path


class AlertStore:
    def __init__(self, ring_size: int | None = None, log_path=None):
        cfg = get_config()["alerts"]
        self.ring: deque[Alert] = deque(maxlen=cfg["ring_size"] if ring_size is None else ring_size)
        self.log_path = resolve_path(cfg["log_path"]) if log_path is None else log_path

    def add(self, alert: Alert) -> None:
        self.ring.append(alert)
        try:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(alert.as_dict()) + "\n")
        except OSError:  # never let logging break the stream
            pass

    def recent(self, limit: int = 100, series: str | None = None) -> list[dict]:
        alerts = [a for a in reversed(self.ring) if series is None or a.series == series]
        return [a.as_dict() for a in alerts[:limit]]
