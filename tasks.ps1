# PowerShell task runner mirroring the Makefile.
# Usage: .\tasks.ps1 <task>   e.g. .\tasks.ps1 test
param([Parameter(Mandatory = $true)][string]$Task)

switch ($Task) {
    "install"    { uv sync --group dev }
    "lint"       { uv run ruff check .; uv run ruff format --check . }
    "format"     { uv run ruff check --fix .; uv run ruff format . }
    "test"       { uv run pytest --cov }
    "data"       { uv run python -m pulsewatch.data.download }
    "benchmark"  { uv run python -m pulsewatch.evaluation.nab_eval }
    "api"        { uv run uvicorn pulsewatch.api.main:app --port 8030 }
    "ui"         { $env:PULSEWATCH_API_URL = "http://localhost:8030"; uv run streamlit run src/pulsewatch/ui/app.py --server.port 8531 }
    "simulate"   { uv run python scripts/simulate_stream.py }
    "mlflow"     { uv run mlflow ui --backend-store-uri sqlite:///mlflow.db --port 5003 }
    "docker-up"  { docker compose up --build -d }
    "docker-down"{ docker compose down }
    default      { Write-Host "Unknown task: $Task" }
}
