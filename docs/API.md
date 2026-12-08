\# API Documentation



\## 1. Account Verification Wrapper API



\### POST /v1/check



Checks an account reference through the provider and returns a standardized response.



\*\*Required header\*\*

\- `X-Account-Id`: Customer account identifier.



\*\*Optional header\*\*

\- `Idempotency-Key`: Identifies a logical request and prevents duplicate processing.



\*\*Request body\*\*

```json

{

&#x20; "account\_ref": "30560018246KTPA"

}

```



The account reference is trimmed, converted to uppercase, and validated before calling the provider. Its format must contain 11 digits followed by 4 uppercase letters.

The account reference in the successful response is masked for privacy. Only the last four characters are visible.



\*\*Successful response – Holder found (200)\*\*



```json

{

&#x20; "status": "success",

&#x20; "error\_code": null,

&#x20; "message": "Holder found.",

&#x20; "data": {

&#x20;   "account\_ref": "\*\*\*\*\*\*\*\*\*\*\*KTPA",

&#x20;   "holder\_name": "ISHA VARGHESE",

&#x20;   "opened\_on": "2012-08-14",

&#x20;   "account\_status": "ACTIVE"

&#x20; },

&#x20; "billed": true

}

```



\*\*Possible error responses\*\*



| HTTP status | Error code | Meaning |

|---|---|---|

| 400 | REQUEST\_REJECTED | Invalid or rejected account reference |

| 409 | KEY\_MISMATCH | Same idempotency key used with a different request |

| 429 | SLOW\_DOWN | Provider throttling |

| 502 | FEED\_FAULT | Unusable provider response |

| 503 | FEED\_OFFLINE | Provider unavailable |

| 504 | FEED\_TIMEOUT | Provider timeout |



Successful requests, including `HOLDER\_UNKNOWN`, are billed ₹2.50. Replayed successful requests return `billed: false` and `replayed: true`. Unsuccessful requests are not charged.



\### GET /v1/usage



Returns the billing ledger for the authenticated customer.



\*\*Required header\*\*

\- `X-Account-Id`



\*\*Response example\*\*



```json

\[

&#x20; {

&#x20;   "account\_id": "cust\_demo",

&#x20;   "amount": "2.50"

&#x20; }

]

```



\## 2. Existing Name Check Service API



\### POST /name-check



Checks the holder name and optionally compares it with the expected name.



\*\*Required header\*\*

\- `X-Account-Id`



\*\*Optional header\*\*

\- `X-Txn-Ref`: Transaction reference used for idempotency.



\*\*Request body\*\*



```json

{

&#x20; "account\_ref": "30560018246KTPA",

&#x20; "expected\_name": "ISHA VARGHESE"

}

```



\*\*Successful response (200)\*\*



```json

{

&#x20; "status": "success",

&#x20; "error\_code": null,

&#x20; "message": "Holder found.",

&#x20; "data": {

&#x20;   "account\_ref": "30560018246KTPA",

&#x20;   "holder\_name": "ISHA VARGHESE",

&#x20;   "name\_match": true,

&#x20;   "opened\_on": "14/08/2012",

&#x20;   "account\_status": "ACTIVE"

&#x20; },

&#x20; "billed": true

}

```



`name\_match` is `true`, `false`, or `null` when no expected name is supplied.

The `opened\_on` field retains the provider's original DD/MM/YYYY date format to preserve the existing API response structure.



\### GET /fees



Returns the fee ledger for the authenticated customer.



\*\*Required header\*\*

\- `X-Account-Id`



\*\*Response:\*\* JSON array containing that customer's fee entries.



\## 3. Billing and Idempotency



\- Customer charge per successful logical check: ₹2.50.

\- Successful responses are cached when an idempotency key is provided.

\- Repeated requests with the same key and same body return the cached result without another charge.

\- Reusing a key with a different request body returns HTTP 409.

\- Failed requests are not cached as successful results.

\- Provider repeat protection uses the same logical lookup identifier across retries.



\## 4. Reliability



\- Provider attempt timeout: 2 seconds.

\- Overall retry budget: 8 seconds.

\- Temporary provider failures are retried using the same provider repeat-guard key.

\- Provider throttling is returned without customer billing.

\- Provider timeouts and connection failures are handled with standardized error responses.

