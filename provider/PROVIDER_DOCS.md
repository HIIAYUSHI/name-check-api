# Meridian Ledgerworks Holder API v3 (partner docs, excerpt)

Base URL in this pack: `http://127.0.0.1:9000`

## Resolve an account holder

`POST /v3/holder/resolve`

Request body:

```json
{"acctRef": "30560018246KTPA"}
```

`acctRef` is the 11 digit account number followed by the 4 letter branch code.

Optional header `X-Repeat-Guard`: a unique key per logical lookup. A repeat of the same key returns the first answer and is not charged again. Keys are scoped to your partner account: we remember every key your account has sent, whichever of your own customers it was for. A lookup with no key, or with a new one, is a new billable lookup.

### Holder found (HTTP 200)

```json
{
  "verdict": "DONE",
  "holder": {"HolderName": "ISHA VARGHESE", "OpenedOn": "14/08/2012", "AcctState": "ACTIVE"},
  "traceNo": "MLW-3056KTPA",
  "vendor": "MeridianLedgerworks"
}
```

`OpenedOn` is `DD/MM/YYYY`.

### No holder on file (HTTP 200)

```json
{"verdict": "DONE", "holder": null, "note": "No holder on file", "vendor": "MeridianLedgerworks"}
```

### Errors

| HTTP | Body | Meaning |
|---|---|---|
| 200 | `{"verdict": "FAIL", "reason": "M17", "note": "..."}` | Temporary problem on our side, retry later |
| 200 | `{"verdict": "FAIL", "reason": "M93", "note": "..."}` | Account reference rejected |
| 429 | `{"verdict": "FAIL", "reason": "M29"}` plus `Retry-After` (seconds) | Throttled |
| 5xx | varies | Service problem |

## Billing

We bill every lookup that returns `"verdict": "DONE"`, including a no-holder answer, and every request we throttle with HTTP 429.

## Test controls (mock only)

- `POST /_mode/{mode}` sets a mode for all later calls: `normal`, `slow`, `ratelimit`, `malformed`, `outage`, `flaky`.
- Header `X-Mock-Mode: <mode>` overrides the mode for one call.
- `GET /_usage` shows how many billable lookups we have counted.
- `POST /_reset` restores the defaults.
- Env vars: `MOCK_SEED` (default `1729`), `MOCK_SLOW_SECONDS` (default `13`).
