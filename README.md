# Name Check API

A FastAPI-based name-check integration with customer-level idempotency, provider repeat protection, standardized response envelopes, request validation, and billing controls.

## Requirements

- Python 3.11+
- Dependencies listed in `requirements.txt`

## Time Spent

Approximately several hours across multiple development, debugging, testing, and documentation sessions.

## Setup

### Windows (CMD)

Create and activate a virtual environment:

```cmd
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### Linux / macOS (Bash)

Create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Run the Application

Run the mock provider, service, and wrapper in three separate terminals. Activate the virtual environment in each terminal.

### Terminal 1 – Mock Provider

```bash
uvicorn provider.mock_provider:app --host 127.0.0.1 --port 9000
```

### Terminal 2 – Existing Name-Check Service

Windows CMD:

```cmd
set PROVIDER_URL=http://127.0.0.1:9000
uvicorn service.app:app --port 8000
```

Linux / macOS:

```bash
export PROVIDER_URL=http://127.0.0.1:9000
uvicorn service.app:app --host 127.0.0.1 --port 8000
```

### Terminal 3 – API Wrapper

Windows CMD:

```cmd
set PROVIDER_URL=http://127.0.0.1:9000
uvicorn wrapper.app:app --port 8001
```

Linux / macOS:

```bash
export PROVIDER_URL=http://127.0.0.1:9000
uvicorn wrapper.app:app --host 127.0.0.1 --port 8001
```

## API Endpoints

| Application | Method | Endpoint | Purpose |
|---|---|---|---|
| Service | POST | `/name-check` | Performs a name check |
| Service | GET | `/fees` | Returns service billing records |
| Wrapper | POST | `/v1/check` | Exposes the versioned name-check API |
| Wrapper | GET | `/v1/usage` | Returns customer usage and billing information |

The wrapper and service use standardized response envelopes and validate required request values.

## Main Features

- Customer-level idempotency for repeated logical requests.
- Provider repeat protection across transient retries.
- Per-request-key locking to reduce unnecessary blocking between customers.
- Standardized success and error responses.
- Account-reference and provider-response validation.
- Customer billing and usage tracking.
- Provider timeout and retry handling.
- Regression tests for validation, retry billing, concurrency, and response behavior.

## Retry Behaviour

For retries of the same logical customer request, reuse the same `X-Txn-Ref` value and request body.

The provider integration currently sends `X-Replay-Token` for repeat protection. However, the supplied provider documentation specifies `X-Repeat-Guard`. The actual provider contract must be confirmed before production integration.

## Testing

Run the automated test suite from the project root:

Windows:

```cmd
pytest -v
```

Linux / macOS:

```bash
pytest -v
```

### Before and After Verification

During debugging, an intermediate regression run after restoring the original service implementation reported:

- 3 tests passed
- 10 tests failed

The test-fixture assumptions and implementation differences were investigated and addressed.

Final recorded verification:

- **37 tests passed**
- **14 warnings**

The warnings were dependency deprecation warnings and did not cause test failures.

Compile-check the application files:

Windows:

```cmd
python -m py_compile service\app.py wrapper\app.py
```

Linux / macOS:

```bash
python -m py_compile service/app.py wrapper/app.py
```

## Project Structure

| Path | Description |
|---|---|
| `common/envelope.py` | Standard response envelope |
| `provider/` | Mock provider and provider documentation |
| `service/app.py` | Updated existing name-check service |
| `service/app_original.py` | Preserved original service implementation |
| `wrapper/app.py` | Versioned API wrapper |
| `tests/` | Automated regression and wrapper tests |
| `support/ticket.md` | Original customer support ticket |
| `docs/` | RCA, API documentation, customer reply, and development notes |

## Design Decisions

- Provider calls are made outside the global cache/ledger lock to avoid blocking unrelated customer requests.
- Request-level locks serialize requests sharing the same idempotency key.
- Invalid or unusable provider responses are treated as upstream failures rather than successful checks.
- Customer billing records and provider-side billing are treated as separate concerns.
- Generic error logging avoids exposing account and transaction values.

## Limitations and Follow-up

- Billing records, idempotency caches, and request locks are in-memory and do not persist across restarts.
- In-memory state is not shared across multiple application workers.
- The real provider's repeat-protection header must be confirmed because the supplied documentation and mock implementation differ.
- The reported billing discrepancy requires transaction-level reconciliation before confirming any refund or adjustment.
- The meaning of the disputed M93 reference requires confirmation against authoritative provider evidence.
