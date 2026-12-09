# API Documentation

## 1. Account Verification Wrapper API

### POST `/v1/check`

Checks an account reference through the provider and returns a standardized response.

**Required header**

- `X-Account-Id`: Customer account identifier.

**Optional header**

- `Idempotency-Key`: Identifies a logical request and prevents duplicate customer processing.

**Request body**

```json
{
  "account_ref": "30560018246KTPA"
}
```

The account reference is trimmed, converted to uppercase, and validated. It must contain 11 digits followed by 4 letters.

**Successful response – Holder found (200)**

```json
{
  "status": "success",
  "error_code": null,
  "message": "Holder found.",
  "data": {
    "account_masked": "XXXXXXXX246KTPA",
    "holder_name": "ISHA VARGHESE",
    "opened_on": "2012-08-14",
    "account_status": "ACTIVE"
  },
  "billed": true
}
```

The wrapper masks the account reference by retaining its last 7 characters and prefixing them with `XXXXXXXX`. The wrapper converts the provider's `DD/MM/YYYY` date into `YYYY-MM-DD`.

**Possible error responses**

| HTTP status | Error code | Meaning |
|---|---|---|
| 400 | REQUEST_REJECTED | Invalid request or account reference |
| 409 | KEY_MISMATCH | Same idempotency key reused with a different request body |
| 429 | SLOW_DOWN | Provider throttling |
| 502 | FEED_FAULT | Unusable provider response |
| 503 | FEED_OFFLINE | Provider unavailable |
| 504 | FEED_TIMEOUT | Provider timeout |

Successful provider outcomes, including `HOLDER_UNKNOWN`, are billed ₹2.50. Replayed successful requests return `billed: false` and `replayed: true`.

### GET `/v1/usage`

Returns the billing ledger for the customer identified by `X-Account-Id`.

**Required header**

- `X-Account-Id`

**Response example**

```json
{
  "account_id": "cust_demo",
  "currency": "INR",
  "total": "2.50",
  "items": [
    {
      "idempotency_key": "key-001",
      "result_code": "SUCCESS",
      "amount": "2.50"
    }
  ]
}
```

The total and individual amounts are returned as decimal strings.

---

## 2. Existing Name Check Service API

### POST `/name-check`

Checks an account holder's name and optionally compares it with an expected name.

**Required header**

- `X-Account-Id`

**Optional header**

- `X-Txn-Ref`: Customer transaction reference used for idempotency.

**Request body**

```json
{
  "account_ref": "30560018246KTPA",
  "expected_name": "ISHA VARGHESE"
}
```

**Successful response (200)**

```json
{
  "status": "success",
  "error_code": null,
  "message": "Holder found.",
  "data": {
    "account_ref": "30560018246KTPA",
    "holder_name": "ISHA VARGHESE",
    "name_match": true,
    "opened_on": "14/08/2012",
    "account_status": "ACTIVE"
  },
  "billed": true
}
```

`name_match` compares the first names only. It is `true` or `false` when an expected name is supplied, and `null` when no expected name is supplied.

The service retains the provider's original `DD/MM/YYYY` date format in `opened_on`.

### GET `/fees`

Returns fee ledger entries for the customer identified by `X-Account-Id`.

**Required header**

- `X-Account-Id`

**Response example**

```json
[
  {
    "account_id": "cust_demo",
    "txn_ref": "TXN-001",
    "amount": 2.5
  }
]
```

The service returns `amount` as a JSON number.

---

## 3. Billing and Idempotency

- Customer charge per successful logical check: ₹2.50.
- The service uses `(X-Account-Id, X-Txn-Ref)` to identify repeated logical requests.
- The wrapper uses `(X-Account-Id, Idempotency-Key)` for customer-level idempotency.
- Repeating the same key with the same request body returns the cached response without another customer charge.
- Reusing the same key with a different request body returns HTTP 409 (`KEY_MISMATCH`).
- Failed application responses are not charged to the customer.
- Successful provider outcomes, including no-holder results, are billed according to the application logic.

## 4. Retry Behaviour

The service and wrapper use bounded provider retry handling.

- Each provider attempt has a timeout of up to 2 seconds.
- The overall retry budget is 8 seconds.
- A 0.2-second delay is used between retry attempts.
- Timeout, connection errors, and HTTP 5xx responses can trigger another attempt within the retry budget.
- HTTP 429 throttling is returned as `SLOW_DOWN`; it is not automatically retried.
- The same provider repeat-protection token is reused across attempts for one logical lookup.
- Clients should retry a failed logical request using the same customer idempotency key and identical request body. They should not create a new key for each retry.

**Important provider contract differences**

The current mock integration sends `X-Replay-Token`, whereas the supplied provider documentation specifies `X-Repeat-Guard`. The correct production header must be confirmed with the provider.

The provider documentation defines M17 as a temporary provider-side problem that should be retried later. The current application code maps M17 to `REQUEST_REJECTED` (HTTP 400). This is a known implementation mismatch and must be corrected before relying on M17 retry behaviour.

The meaning of M93 also requires confirmation because the supplied provider documentation and mock behaviour are not fully aligned.

## 5. Reliability and Error Handling

- Provider calls use bounded timeouts.
- Temporary transport and server failures are retried within the configured retry budget.
- Provider throttling is returned without a customer charge.
- Provider timeouts and connection failures are converted into standardized error responses.
- Invalid account references, missing required headers, blank identifiers, and invalid JSON are rejected before a successful provider lookup.
- Unusable provider responses are returned as standardized upstream errors.

## 6. Implementation Limitations

The billing ledger and idempotency cache are stored in memory. They do not persist across process restarts and are not shared between multiple application workers.

A production deployment should use persistent shared storage and atomic transactions.

The provider repeat-protection header and error-code contract require confirmation before production integration.