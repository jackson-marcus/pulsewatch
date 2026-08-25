# PulseWatch — Streaming Anomaly Detection (Reactive Event Bus Architecture)

<div align="center">

[![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.111-009688.svg?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Streamlit](https://img.shields.io/badge/Streamlit-App-FF4B4B.svg?logo=streamlit&logoColor=white)](https://streamlit.io/)
[![MLflow](https://img.shields.io/badge/MLflow-Registry-0194E2.svg?logo=mlflow&logoColor=white)](https://mlflow.org/)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED.svg?logo=docker&logoColor=white)](https://www.docker.com/)
[![Code style: ruff](https://img.shields.io/badge/code%20style-ruff-000000.svg)](https://github.com/astral-sh/ruff)
[![Tests: Pytest](https://img.shields.io/badge/tests-pytest-blue.svg?logo=pytest&logoColor=white)](https://pytest.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

</div>

> **Real-time streaming metric anomaly detection and incident alerting engine architected around a Reactive Publish-Subscribe Event Bus — decoupling streaming ingestion, online statistical detector banks, policy-driven alert management, and WebSocket fan-out.**

---

## 🏛️ Architecture Pattern: Reactive Observer / Pub-Sub Event Bus

In high-throughput telemetry streams, tight coupling between data ingestion, anomaly scoring, and alert routing causes bottleneck cascades and backpressure.

`pulsewatch` decouples these concerns using an **In-Memory Reactive Event Bus** with typed domain events and dedicated observers:

```mermaid
sequenceDiagram
    autonumber
    actor Producer as Metric Producer
    participant Bus as EventBus (Pub-Sub)
    participant Detector as DetectorBusObserver
    participant Alert as AlertEngineBusObserver
    participant Audit as AuditLogObserver
    participant WS as WebSocket Hub

    Producer->>Bus: publish(MetricStreamEvent)
    par Notify Observers
        Bus->>Detector: on_metric(MetricStreamEvent)
        Detector->>Detector: Score Point (EWMA, Welford, Robust Z)
        alt Score >= Threshold
            Detector->>Bus: publish(AnomalyDetectedEvent)
        end
    and
        Bus->>Audit: on_any_event(MetricStreamEvent)
    end

    opt When Anomaly Emitted
        Bus->>Alert: on_anomaly(AnomalyDetectedEvent)
        Alert->>Alert: Check Persistence & Cooldown Policy
        alt Alert Triggered
            Alert->>Bus: publish(AlertTriggeredEvent)
            Bus->>WS: Broadcast to Connected Dashboards
        end
    end
```

### Typed Domain Events
- **`MetricStreamEvent`**: Ingested time-series metric datapoints $(t, x_t)$.
- **`AnomalyDetectedEvent`**: Emitted when statistical detector scores breach dynamic z-score thresholds.
- **`AlertTriggeredEvent`**: Emitted when persistent anomalies breach configured cooldown and suppression policies.
- **`AlertResolvedEvent`**: Emitted when metric returns to nominal operating bounds.

### Module Organization
- **`bus/events.py`**: Immutable domain event dataclasses (`MetricStreamEvent`, `AnomalyDetectedEvent`, `AlertTriggeredEvent`).
- **`bus/bus.py`**: High-performance in-memory `EventBus` with type-based and topic-based dispatch.
- **`bus/observers.py`**: Domain observers (`DetectorBusObserver`, `AlertEngineBusObserver`, `AuditLogObserver`).
- **`detectors/`**: Online stream algorithms (Welford EWMA, Robust Median, Streaming River detectors).
- **`streaming/hub.py`**: Async WebSocket broadcasting hub with non-blocking client queues.

---

## 📡 Core Methodologies & Online Algorithms

### 1. Online Streaming EWMA & Welford's Algorithm
- Updates running mean $\mu_t$ and variance $\sigma_t^2$ in $O(1)$ time and $O(1)$ memory without storing sliding window arrays:
  $$\mu_t = \alpha x_t + (1 - \alpha)\mu_{t-1}$$
  $$z_t = \frac{|x_t - \mu_t|}{\sigma_t + \epsilon}$$

### 2. Multi-Stage Alert Engine
- Enforces minimum anomaly duration windows to filter out transient single-tick noise.
- Applies exponential cooldown suppression preventing alert fatigue during prolonged incidents.

---

## 🚀 Quickstart & Setup Guide

```bash
git clone https://github.com/jackson-marcus/pulsewatch.git
cd pulsewatch

$env:UV_CACHE_DIR = "D:\ml-projects\.uv-cache"
uv sync --group dev

# Run unit tests and event bus verification
uv run pytest -q
uv run ruff check .

# Launch FastAPI (port :8030) + Streamlit streaming dashboard (port :8531)
make api
make ui
```

---

## 📂 Repository Layout

```
pulsewatch/
├── configs/                      # Anomaly thresholds, alert cooldown settings
├── data/                         # NAB benchmark dataset streams
├── src/pulsewatch/               # Core Python package
│   ├── bus/                      # Reactive Event Bus: events, bus engine, observers
│   ├── detectors/                # Online statistical & ML detector bank
│   ├── alerts/                   # Alert engine, cooldowns, and SQLite store
│   ├── streaming/                # WebSocket hub and historical replay generator
│   ├── evaluation/               # NAB benchmark scoring harness
│   ├── api/                      # FastAPI REST and WebSocket routes
│   └── ui/                       # Streamlit live telemetry dashboard
├── tests/                        # Comprehensive Pytest suite covering event bus and detectors
├── docker-compose.yml
└── pyproject.toml
```

---

## 👤 Author & Contact

**Jackson Marcus**
- **Email:** [jackson.marcus.work@gmail.com](mailto:jackson.marcus.work@gmail.com)
- **Upwork:** [Jackson Marcus on Upwork](https://www.upwork.com/freelancers/~012235717501ad9c7b)
- **GitHub:** [@jackson-marcus](https://github.com/jackson-marcus)

---

## 👨‍💻 Author & Maintainer

<div align="center">

### **Jackson Marcus**
**Senior AI & Machine Learning Engineer**
*Building Production-Grade ML Systems, Agentic Architectures & Scalable Data Pipelines*

[![GitHub Profile](https://img.shields.io/badge/GitHub-jackson--marcus-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/jackson-marcus)
[![Upwork Portfolio](https://img.shields.io/badge/Upwork-Top%20Rated%20Plus-14A800?style=for-the-badge&logo=upwork&logoColor=white)](https://www.upwork.com/freelancers/~012235717501ad9c7b)
[![Email Contact](https://img.shields.io/badge/Email-wajahatanees41%40gmail.com-D14836?style=for-the-badge&logo=gmail&logoColor=white)](mailto:wajahatanees41@gmail.com)

📍 *Byron, GA, USA*

</div>
