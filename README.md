# PulseWatch — Real-Time Streaming Anomaly Detection & Alert Engine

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

> **Real-time streaming anomaly detection platform running online sliding-window statistical detectors and Isolation Forests over live WebSockets, with multi-stage alert deduplication and NAB benchmark scoring.**

---

## 📖 Executive Summary & Value Proposition

**`pulsewatch`** is a production-grade, end-to-end machine learning system built with strict engineering discipline, reproducible pipelines, and enterprise MLOps best practices. It bridges the gap between theoretical statistical rigor and high-availability operational microservices.

## 📡 Core Methodologies & Streaming Architecture

### 1. Online Real-Time Anomaly Detectors
- **Streaming EWMA & Welford's Algorithm:** Computes streaming mean and variance in $O(1)$ memory without storing historical windows.
- **Dynamic Z-Score Thresholding:** Automatically adjusts sensitivity envelopes based on local volatility.
- **Streaming Isolation Forest:** Unsupervised multivariate anomaly isolation over metric buffers.

### 2. Multi-Stage Alert Engine
- Severity categorization (Info, Warning, Critical) based on anomaly persistence and deviation magnitude.
- Deduplication windows, alert cooldowns, and automatic recovery event triggers preventing alert fatigue.

### 3. Numenta Anomaly Benchmark (NAB) Scoring
- Evaluated on standardized NAB metric streams measuring detection delay, false positive penalties, and windowed anomaly catch rates.

## 📊 Architecture & Pipeline

```mermaid
flowchart LR
    Stream[Live WebSocket Metric Stream] --> Welford[Welford Online Statistics & EWMA]
    Stream --> iForest[Streaming Isolation Forest]
    Welford & iForest --> Alerts[Alert Engine<br/>Dedup, Cooldown, Severity]
    Alerts --> WS[WebSocket Live Dashboard :8531]
    Alerts --> API[FastAPI :8030]
```

## 🛠️ Tech Stack & Engineering Standards
- **Streaming Engine:** Python 3.12, NumPy, SciPy, Scikit-Learn, WebSockets
- **Serving & UI:** FastAPI, Streamlit, MLflow
- **Testing:** Pytest coverage for streaming estimators, alert state transitions, and NAB scoring


---

## 🚀 Quickstart & Setup Guide

### 1. Prerequisites & Environment Setup
Using **[uv](https://docs.astral.sh/uv/)** for lightning-fast, reproducible dependency resolution:

```bash
# Clone the repository
git clone https://github.com/jackson-marcus/pulsewatch.git
cd pulsewatch

# Install dependencies and pre-commit hooks
uv sync --group dev
```

### 2. Run Test Suite & Code Quality Checks
```bash
# Run unit & integration tests with coverage
uv run pytest --cov

# Run ruff linter and formatting checks
uv run ruff check .
uv run ruff format --check .
```

### 3. Launch Services Locally
```bash
# Start FastAPI REST API (listening on port :8030)
make api
# Or: uv run uvicorn pulsewatch.api.main:app --reload --port 8030

# Start interactive Streamlit dashboard (listening on port :8531)
make ui

# Launch local MLflow Experiment Tracking UI (listening on port :5003)
make mlflow
```

### 4. Run with Docker Compose
```bash
# Spin up the complete microservice stack
docker compose up --build
```

---

## 📂 Repository Layout

```
pulsewatch/
├── .github/workflows/ci.yml       # GitHub Actions CI pipeline (lint, test, build)
├── configs/                      # Configuration files and hyperparameters
├── data/                         # Data directory (raw, interim, processed)
├── scripts/                      # Data generators and operational scripts
├── src/pulsewatch/               # Core Python package
│   ├── api/                      # FastAPI routes, schemas, and endpoints
│   ├── models/                   # Statistical models, ML algorithms, and estimators
│   ├── ui/                       # Streamlit interactive application
│   └── settings.py               # Centralized configuration & environment loader
├── tests/                        # Comprehensive Pytest suite
├── docker-compose.yml            # Multi-service container orchestration
├── Dockerfile                    # Container definition for API service
├── Makefile                      # Standardized project tasks
└── pyproject.toml                # Pinned dependencies and tool configs
```

---

## 👤 Author & Contact

**Jackson Marcus**
- **Email:** [jackson.marcus.work@gmail.com](mailto:jackson.marcus.work@gmail.com)
- **Upwork:** [Jackson Marcus on Upwork](https://www.upwork.com/freelancers/~012235717501ad9c7b)
- **GitHub:** [@jackson-marcus](https://github.com/jackson-marcus)

*Available for machine learning engineering, MLOps, data science, and AI system architecture consulting and contract engagements.*

