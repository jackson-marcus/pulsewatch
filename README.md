<div align="center">

<img src="docs/brand/banner.svg" alt="PulseWatch — Streaming Anomaly Detection" width="720">

</div>

# PulseWatch — Streaming Anomaly Detection

**Catch anomalies as they arrive, one point at a time.** PulseWatch scores a live metric stream against a bank of strictly online detectors, folds their signals through an alert engine that dedupes and cooldowns noisy incidents, and fans scored points out to browser dashboards over WebSockets. Every detector is online by contract — no lookahead, no batch refit — so the same code runs on a replayed benchmark and on a live feed.

<div align="center">

[![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/API-FastAPI-009688.svg?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Tests: pytest](https://img.shields.io/badge/tests-pytest-0A9EDC.svg?logo=pytest&logoColor=white)](https://pytest.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](https://opensource.org/licenses/MIT)

</div>

> **Portfolio project.** Built to demonstrate online anomaly-detection algorithms and an event-driven streaming architecture on the NAB benchmark and synthetic data. Not hardened for production use.

---

## The problem

Anomaly detection on operational metrics has an awkward constraint: you have to decide whether *this* point is weird using only the points you have already seen. Anything that peeks ahead, or re-fits a model over the whole history, cannot run on a live stream. On top of that, a raw "is this point anomalous" signal is far too twitchy to page a human with — a single spike, a nightly dip, or a detector that fires on every tick during an outage all produce noise, not incidents.

PulseWatch treats both halves as first-class. Detection is **strictly online** — each detector consumes one `(value, timestamp)` and returns an anomaly likelihood in `[0, 1]` from `O(1)` state. Alerting is a **separate policy layer** — severity thresholds, per-stream deduplication, and cooldowns turn a stream of point scores into a manageable stream of incidents.

## What it does

- Runs several complementary **online detectors** per stream and takes the strongest signal.
- Converts point scores into **warn / critical alerts** with dedup and cooldown so one incident is one alert, not a thousand.
- **Replays** historical series (real NAB data or a synthetic generator) through the live pipeline at a configurable speedup, or accepts pushed points on `POST /ingest`.
- **Broadcasts** every scored point and alert to connected dashboards over WebSockets, with a self-contained live page and a Streamlit control room.
- **Evaluates** detectors against labelled anomaly windows and logs the run to MLflow.

## How it works

A point enters the system (replayed from a series, or pushed to `/ingest`), gets scored by every detector registered for its stream, is handed to the alert engine, and — along with any alerts — is broadcast to every connected client. This is the actual runtime path:

```mermaid
flowchart LR
    subgraph Producers
        R["ReplayEngine<br/>(async, speedup)"]
        I["POST /ingest"]
    end
    R --> BANK
    I --> BANK
    BANK["DetectorBank<br/>(per-stream detectors)"] --> SP["ScoredPoint<br/>max score over detectors"]
    SP --> AE["AlertEngine<br/>severity, dedup, cooldown"]
    AE --> STORE["AlertStore<br/>ring buffer + JSONL"]
    SP --> HUB
    AE --> HUB["StreamHub<br/>non-blocking fan-out"]
    HUB --> WS["/ws/stream + /live"]
    HUB --> UI["Streamlit control room"]
```

### Event-driven core

Alongside the runtime pipeline, the codebase models the same detect-then-alert flow as a decoupled **publish-subscribe event bus** (`bus/`). Immutable, typed domain events — `MetricStreamEvent`, `AnomalyDetectedEvent`, `AlertTriggeredEvent`, `AlertResolvedEvent` — flow through an `EventBus` that dispatches by event *type* (with `isinstance` matching, so an `Event`-level observer sees everything) and by named topic. Observers react autonomously:

| Observer | Listens for | Reacts by |
|---|---|---|
| `DetectorBusObserver` | `MetricStreamEvent` | Scoring the point and publishing `AnomalyDetectedEvent` when it breaches threshold |
| `AlertEngineBusObserver` | `AnomalyDetectedEvent` | Applying alert policy and publishing `AlertTriggeredEvent` |
| `AuditLogObserver` | every `Event` | Appending to an in-memory audit trail |

The bus keeps ingestion, scoring, and alert routing independent — a new observer subscribes without touching the others — and is exercised directly by `tests/test_event_bus.py`. The live FastAPI app wires the same stages together as a direct in-process pipeline for the WebSocket path.

## The detector bank

Every detector satisfies one contract (`detectors/base.py`): `update(value, ts) -> Score`, where a `Score` carries a likelihood in `[0, 1]`, a short human-readable detail (e.g. `z=+6.2`), and a `warmed_up` flag. Detectors self-register into a `REGISTRY`; the `DetectorBank` lazily instantiates the full set *per stream* so each series keeps its own state.

| Detector | Idea | State |
|---|---|---|
| `ewma_z` | Exponentially-weighted mean/variance, Welford warmup | `O(1)` |
| `robust_mad` | Rolling median / MAD — robust to the outliers it hunts | Bounded window |
| `seasonal_z` | Deviation from the same phase of the cycle | Per-phase mean/variance |
| `half_space_trees` | River `HalfSpaceTrees` (optional) | Registers only if `river` is installed |

**EWMA z-score.** Tracks a running mean and variance and scores each point against the estimate *before* updating (so a point never inflates its own baseline):

$$\mu_t = (1-\alpha)\,\mu_{t-1} + \alpha\, x_t \qquad \sigma_t^2 = (1-\alpha)\,\sigma_{t-1}^2 + \alpha\,(x_t - \mu_{t-1})^2$$

$$z_t = \frac{x_t - \mu_{t-1}}{\sigma_{t-1} + \epsilon}$$

A short Welford warmup seeds $\mu$ and $\sigma^2$ before the detector is allowed to fire.

**Robust MAD.** Over a rolling window, uses the median and the median absolute deviation, scaled by the normal-consistency constant $1.4826$, so a handful of extreme points don't blow up the spread they are measured against:

$$z = \frac{x_t - \mathrm{median}}{1.4826 \cdot \mathrm{MAD} + \epsilon}$$

**Seasonal residual.** Keeps per-phase running statistics over a fixed period (default `288`, one day of 5-minute samples) and scores the residual from that phase's expectation — so a predictable nightly dip is normal, not an anomaly. Because a single phase is noisy until it has been seen many times, the per-phase standard deviation is floored by the global residual spread.

**From z to a comparable score.** Each detector maps its raw z-score through a smooth, monotone, bounded transform into `[0, 1]` that saturates at 1, so scores are comparable across detectors and can share one alert threshold. A `ScoredPoint`'s headline signal is the **max** over all warmed-up detectors — one confident detector is enough to raise the point.

## The alert engine

The alert engine (`alerts/engine.py`) is deliberately pure logic — no I/O — so every rule is unit-testable:

- **Severity** — `score >= critical_score` (default `0.9`) is `critical`; `>= warn_score` (default `0.7`) is `warn`; below that, nothing.
- **Dedup + cooldown** — repeated alerts with the same `(series, detector, severity)` inside the cooldown window (default `900 s`) fold into the active alert and bump its `count` instead of firing again.
- **Escalation** — a `critical` has a different key than a `warn`, so an escalation during an ongoing warn fires immediately rather than being suppressed.

Emitted alerts land in an `AlertStore`: an in-memory ring buffer for the dashboard plus an append-only JSONL log for durability.

## Getting started

```bash
uv sync --group dev          # install (add --extra river for HalfSpaceTrees)
make test                    # run the test suite

make api                     # FastAPI on http://localhost:8030
make ui                      # Streamlit control room on http://localhost:8531
```

With the API running, open the self-contained live page at `http://localhost:8030/live`, then start a replay:

```bash
# Synthetic demo — no data download required
curl -X POST http://localhost:8030/replay/start \
     -H 'content-type: application/json' -d '{}'
```

Or push points from an external producer:

```bash
make simulate                # scripts/simulate_stream.py -> POST /ingest
```

Other targets: `make data` (download the NAB series), `make benchmark` (evaluate on NAB), `make mlflow` (MLflow UI on `http://localhost:5003`), `make docker-up` / `make docker-down`.

## API

| Method | Route | Purpose |
|---|---|---|
| `GET` | `/health` | Liveness, connected WS clients, replay state |
| `GET` | `/series` | Available NAB series |
| `GET` | `/alerts` | Recent alerts (`limit`, optional `series`) |
| `POST` | `/replay/start` | Replay a NAB series, or a synthetic demo when `series` is omitted |
| `POST` | `/replay/stop` | Stop the active replay |
| `POST` | `/ingest` | Score one pushed point and broadcast it |
| `GET` | `/history/{series}` | Recent raw values for a series (charting) |
| `GET` | `/live` | Self-contained WebSocket dashboard page |
| `WS` | `/ws/stream` | Live scored-point + alert stream |

### Illustrative output shape

A scored point broadcast over `/ws/stream` looks like the following. This is an *illustrative example of the message shape on synthetic data*, not a benchmark result:

```json
{
  "type": "point",
  "series": "synthetic_demo",
  "ts": 1724900000.0,
  "value": 91.4,
  "max_score": 0.94,
  "scores": {
    "ewma_z":     {"score": 0.94, "detail": "z=+6.11", "warmed_up": true},
    "robust_mad": {"score": 0.88, "detail": "z=+5.20", "warmed_up": true},
    "seasonal_z": {"score": 0.41, "detail": "z=+2.10 phase=137", "warmed_up": true}
  },
  "alerts": [
    {"series": "synthetic_demo", "detector": "ewma_z", "severity": "critical",
     "score": 0.94, "count": 1, "detail": "z=+6.11"}
  ]
}
```

## Evaluation

`make benchmark` scores the detectors on a subset of the [Numenta Anomaly Benchmark](https://github.com/numenta/NAB) (real operational metrics with labelled anomaly windows). It uses a **point-adjust / window-adjusted** convention: a detection anywhere inside a labelled window counts the whole window as caught, and detections outside every window are false positives (bursts within a cooldown collapse into one FP). It reports precision, recall, and F1 per detector and logs them to MLflow:

```bash
make data                    # download the NAB series first
make benchmark               # uv run python -m pulsewatch.evaluation.nab_eval
# optional: make benchmark ... --threshold 0.7
```

Numbers are intentionally omitted here — they depend on the series subset, detector thresholds, and the score threshold — so run the harness to produce them for your configuration and inspect the runs with `make mlflow`.

## Testing

```bash
make test                    # uv run pytest --cov
```

- `test_event_bus.py` — pub-sub dispatch by type and topic, observer wiring
- `test_detectors.py` — online detector scoring and warmup behaviour
- `test_alerts.py` — severity, dedup, cooldown, escalation
- `test_api.py` — HTTP contract tests

## Limitations

- Detectors are univariate and threshold-driven; correlated multi-metric anomalies are out of scope.
- Thresholds and the seasonal period are tuned for NAB-style 5-minute data and would need recalibration on other cadences.
- The synthetic generator has known ground-truth windows for demos; real-world evaluation is limited to the bundled NAB subset.
- Runtime state (detector estimates, active alerts) lives in a single process — there is no persistence or horizontal scaling.

## Project structure

```
src/pulsewatch/
├── detectors/    # Online detector bank: base contract, EWMA, robust MAD, seasonal, river
├── alerts/       # Pure alert engine (severity/dedup/cooldown) + ring-buffer/JSONL store
├── streaming/    # WebSocket broadcast hub and async replay engine
├── bus/          # Reactive pub-sub EventBus: typed events + observers
├── evaluation/   # NAB window-adjusted precision/recall/F1 harness (MLflow)
├── api/          # FastAPI app (main:app), routes, WebSocket, /live page
└── ui/           # Streamlit control room
```

## License

MIT

---

<div align="center">

**Jackson Marcus** · Senior AI & Machine Learning Engineer

[![GitHub](https://img.shields.io/badge/GitHub-jackson--marcus-181717?logo=github&logoColor=white)](https://github.com/jackson-marcus)
[![Email](https://img.shields.io/badge/Email-contact-D14836?logo=gmail&logoColor=white)](mailto:wajahatanees41@gmail.com)

</div>
