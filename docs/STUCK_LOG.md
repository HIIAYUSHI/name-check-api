# Investigation and Stuck Log

## 1. Initial investigation

Reviewed the service, wrapper, mock provider, tests, API documentation, and support ticket.

The investigation focused on:
- Duplicate provider calls and billing during retries.
- Incorrect success and usage response structures.
- Request validation and error response consistency.
- Lock contention during provider requests.
- Invalid or empty provider response fields.
- Regression-test compatibility.

## 2. Issues identified and corrections

### Retry and duplicate billing

The wrapper and service used a repeat-protection header that did not match the mock provider implementation.

- Updated outbound provider requests to use `X-Replay-Token`.
- Added retry integration tests against the mock provider.
- Verified that a transient retry results in only one billable provider call.
- Verified that a repeated logical request is served without an additional charge.

**Remaining ambiguity:** `provider/PROVIDER_DOCS.md` documents `X-Repeat-Guard`, while the supplied mock provider reads `X-Replay-Token`. The implementation follows the mock provider contract. The actual external provider's expected header must be confirmed before production integration.

### Response structure

Updated `/v1/check` to return `account_masked` in the documented format, retaining the last seven account-reference characters.

Updated `/v1/usage` to return an object containing:
- `account_id`
- `currency`
- `total`
- `items`

Each usage item includes its idempotency key, result code, and amount.

### Concurrency and locking

The original global-lock approach could block unrelated customer requests while waiting for the provider.

- Added per-request-key locks.
- Limited global-lock usage to shared cache and ledger operations.
- Kept provider calls outside the global lock.
- Added concurrency tests verifying that a second customer's request can complete while the first customer's provider call is paused.

### Validation and provider responses

Added consistent 400 error-envelope handling for malformed requests and missing or invalid required values.

Added checks for:
- Invalid account-reference format.
- Blank account IDs and transaction references.
- Blank idempotency keys.
- Missing or blank holder names.
- Missing or blank account metadata.

Invalid provider responses are handled as upstream failures rather than successful checks. Sensitive account and transaction values are not included in the new generic error log messages.

## 3. Support-ticket findings

### Ticket #7318 – Usage discrepancy

The ticket reports 34 recorded checks against 16 accounts.

- Difference: 18 checks.
- Potential amount at ₹2.50 per check: ₹45.00.

This is a calculated discrepancy, not a confirmed duplicate-charge or refund amount. Transaction-level reconciliation is required.

### KMF-4651 – Empty holder name

An empty holder-name response can cause downstream processing problems. Validation was added to reject blank holder names.

### KMF-4644 – Repeated errors

The ticket describes repeated errors. The available evidence does not conclusively establish their root cause or prove that every occurrence resulted in a duplicate charge.

### KMF-4437 – Name mismatch

The reported expected name was ESHA, while the returned name was ISHA. The mismatch is consistent with a difference between the expected and provider-returned names. There is insufficient evidence to conclude that stale provider data caused it.

## 4. Edge cases and evidence

- Provider response fields may use different names, including `HolderName` and `accountHolder`.
- Empty-name handling must not assume a non-empty string or split a blank value.
- A permanent provider rejection such as M17 must not be retried as a transient failure.
- A valid JSON failure response should be returned without unnecessary retries.
- A provider throttle response may affect provider-side billing differently from customer-side billing. These are separate accounting concerns.
- M29 and M93 require careful interpretation against the supplied ticket and provider evidence. The M93 reference has conflicting documentation and mock-provider evidence; it has not been treated as conclusively rejected.

## 5. Regression testing

The original service implementation was temporarily restored for a regression check. The service smoke-test file produced 10 failures and 3 passes. The updated service implementation was then restored.

The test fixture was made defensive so it does not assume that every service implementation exposes the same in-memory cache attributes.

Additional tests cover:
- Provider retry billing.
- Concurrent requests from different customers.
- Invalid and missing request values.
- Whitespace-only account IDs and transaction references.
- Whitespace-only holder names.
- No customer charge for invalid provider responses.

## 6. Final verification

Latest full test run:

- **37 tests passed**
- **14 warnings**
- Runtime: approximately 33 seconds.

The warnings were deprecation warnings from the test-client dependency stack; they