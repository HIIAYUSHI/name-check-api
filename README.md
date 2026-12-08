# Name Check API

A FastAPI-based name-check integration with customer idempotency, provider repeat protection, standardized responses, and billing controls.

## Requirements

- Python 3.11+
- Dependencies listed in `requirements.txt`

## Setup (Windows CMD)

```cmd
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Run the application

Open three separate CMD terminals. Activate the virtual environment in each terminal.

**Terminal 1 – Mock provider**

```cmd
uvicorn provider.mock_provider:app --port 9000
```

**Terminal 2 – Existing name-check service**

```cmd
set PROVIDER_URL=http://127.0.0.1:9000
uvicorn service.app:app --port 8000
```

**Terminal 3 – New API wrapper**

```cmd
set PROVIDER_URL=http://127.0.0.1:9000
uvicorn wrapper.app:app --port 8001
```

## Run tests

From the project root:

```cmd
pytest -v
```

## Project structure

| Path | Description |
|---|---|
| `common/envelope.py` | Standard response envelope |
| `provider/` | Mock provider and provider documentation |
| `service/app.py` | Updated existing name-check service |
| `service/app_original.py` | Preserved original service implementation |
| `wrapper/app.py` | New API wrapper |
| `tests/` | Automated regression and wrapper tests |
| `support/` | Customer ticket and service logs |
| `docs/` | RCA, API documentation, customer reply, and development notes |

## Main features

- Customer-level idempotency and replay protection
- Provider repeat protection across retries
- Standardized API responses and error handling
- Customer billing and usage tracking
- Provider timeout and retry handling
- Regression tests for service fixes

## Limitations

The current billing ledger and idempotency cache are in-memory. They do not persist across restarts or coordinate across multiple application workers.