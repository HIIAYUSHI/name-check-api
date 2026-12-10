# API Documentation

## 1. Account Verification Wrapper API

### POST /v1/check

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

The account reference is trimmed, converted to uppercase, and validated. It must contain 11 digits followed by 4 uppercase letters.

**Successful response – Holder found (200)**

```json
{
  "status": "success",
  "error_code": null,
  "message": "Holder found.",
  "data": {
    "account_masked": "XXXXXXXX246KTPA",
    "holder_name": "ISHA VARGHESE",
    "opened_on": "14/08/2012",
    "account_status": "ACTIVE"
  },
  "billed": true
}
```

The wrapper masks the account reference by retaining its last 7 characters and prefixing them with `XXXXXXXX`.

**Possible error responses**

| HTTP status | Error code | Meaning |
|---|---|---|
| 400 | REQUEST_REJECTED | Invalid or rejected request/account reference |
| 409 | KEY_MISMATCH | Same idempotency key reused with a different request body |
| 429 | SLOW_DOWN | Provider throttling |
| 502 | FEED_FAULT | Unusable provider response |
| 503 | FEED_OFFLINE | Provider unavailable |
| 504 | FEED_TIMEOUT | Provider timeout |

Successful provider outcomes, including `HOLDER_UNKNOWN`, are billed ₹2.50. Replayed successful requests return `billed: false` and `replayed: true`. Unsuccessful application responses are not charged to the customer.

### GET /v1/usage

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

The `total` is the sum of the customer's recorded charges. The `items` array contains the idempotency key, result code, and amount for each ledger entry.

## 2. Existing Name Check Service API

### POST /name-check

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

`name_match` is `true` or `false` when an expected name is supplied, and `null` when no expected name is supplied.

The service retains the provider's original `DD/MM/YYYY` date format in `opened_on`.

### GET /fees

Returns the fee ledger entries for the customer identified by `X-Account-Id`.

**Required header**

- `X-Account-Id`

**Response example**

```json
[
  {
    "account_id": "cust_demo",
    "txn_ref": "TXN-001",
    "amount": "2.50"
  }
]
```

## 3. Billing and Idempotency

- Customer charge per successful logical check: ₹2.50.
- The service uses `(X-Account-Id, X-Txn-Ref)` to identify repeated logical requests.
- The wrapper uses `(X-Account-Id, Idempotency-Key)` for customer-level idempotency.
- Matching repeated requests return the cached result without another customer charge.
- Reusing the same key with a different request body returns HTTP 409.
- Failed application responses are not charged to the customer.
- Provider repeat protection uses `X-Replay-Token` in the current mock integration to avoid duplicate provider billing across retries.

## 4. Error codes

| HTTP | error_code | Meaning | Charged |
|---|---|---|---|
| 400 | `REQUEST_REJECTED` | Bad header, body or reference, or the provider rejected the reference | No |
| 409 | `KEY_MISMATCH` | Same key sent with a different body | No |
| 429 | `SLOW_DOWN` | Provider throttled us | No |
| 502 | `FEED_FAULT` | Provider error or unusable response | No |
| 503 | `FEED_OFFLINE` | The provider could not be reached within the budget | No |
| 504 | `FEED_TIMEOUT` | The provider did not answer in time | No |

## 5. Reliability and Error Handling

- Provider attempts use bounded timeouts.
- Temporary provider failures are retried within an overall retry budget.
- The same provider repeat-protection token is reused across retries for one logical lookup.
- Provider throttling is returned without a customer charge.
- Provider timeouts and connection failures are converted into standardized error responses.
- Invalid account references, missing required headers, blank identifiers, and invalid JSON are rejected before a successful provider lookup.

## 6. Implementation Limitations

The billing ledger and idempotency cache are stored in memory. They do not persist across process restarts and are not shared between multiple application workers. A production deployment should use persistent shared storage and atomic transactions.

The supplied provider documentation and mock implementation disagree about the repeat-protection header and the meaning of M93. These contract ambiguities require provider confirmation before production integration.