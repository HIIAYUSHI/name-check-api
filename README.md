# Name Check API

A FastAPI-based name-check integration with customer-level idempotency, provider repeat protection, standardized response envelopes, request validation, and billing controls.

## Requirements

- Python 3.11+
- Dependencies listed in `requirements.txt`

## Setup (Windows CMD)

Create and activate a virtual environment:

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

**Terminal 3 – API wrapper**

```cmd
set PROVIDER_URL=http://127.0.0.1:9000
uvicorn wrapper.app:app --port 8001
```

## API endpoints

| Application | Endpoint | Purpose |
|---|---|---|
| Service | `POST /name-check` | Performs the name check |
| Service | `GET /fees` | Returns service billing records |
| Wrapper | `POST /v1/check` | Exposes the versioned name-check API |
| Wrapper | `GET /v1/usage` | Returns customer usage and billing information |

The wrapper and service use standardized response envelopes and validate required request values.

## Main features

- Customer-level idempotency for repeated logical requests.
- Provider repeat protection across transient retries.
- Per-request-key locking to reduce unnecessary blocking between customers.
- Standardized success and error responses.
- Account-reference and provider-response validation.
- Customer billing and usage tracking.
- Provider timeout and retry handling.
- Regression tests for validation, retry billing, concurrency, and response behavior.

## Retry behavior

For retries of the same logical customer request, reuse the same `X-Txn-Ref` value and request body.

The provider integration currently sends `X-Replay-Token` for repeat protection. The supplied provider documentation uses a different header name, `X-Repeat-Guard`; confirm the actual provider contract before production integration.

## Tests

Run the automated test suite from the project root:

```cmd
pytest -v
```

**Latest recorded verification:** 37 passed, 14 warnings.

The warnings were dependency deprecation warnings and did not cause test failures.

Compile-check the application files:

```cmd
python -m py_compile service\app.py wrapper\app.py
```

## Project structure

| Path | Description |
|---|---|
| `common/envelope.py` | Standard response envelope |
| `provider/` | Mock provider and provider documentation |
| `service/app.py` | Updated existing name-check service |
| `service/app_original.py` | Preserved original service implementation |
| `wrapper/app.py` | Versioned API wrapper |
| `tests/` | Automated regression and wrapper tests |
| `support/` | Customer ticket and service logs |
| `docs/` | RCA, API documentation, customer reply, and development notes |

## Design decisions

- Provider calls are made outside the global cache/ledger lock to avoid blocking unrelated customer requests.
- Request-level locks serialize requests sharing the same idempotency key.
- Invalid or unusable provider responses are treated as upstream failures rather than successful checks.
- Customer billing records and provider-side billing are treated as separate concerns.
- Generic error logging avoids exposing account and transaction values.

## Limitations and follow-up

- Billing records, idempotency caches, and request locks are in-memory and do not persist across restarts.
- In-memory state is not shared across multiple application workers.
- The real provider's repeat-protection header must be confirmed because the supplied documentation and mock implementation differ.
- The reported billing discrepancy requires transaction-level reconciliation before confirming any refund or adjustment.
- The meaning of the disputed M93 reference requires confirmation against authoritative provider evidence.

