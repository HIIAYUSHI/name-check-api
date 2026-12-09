# Root Cause Analysis – Ticket #7318

## 1. Incident Summary

Kestrel Microfinance reported blank or incorrect holder names, repeated verification failures, and unexpected charges.

The ticket reported 34 checks in the usage page against 16 accounts checked by the customer. This is an excess of 18 recorded checks. At ₹2.50 per check, the corresponding potential excess billing is ₹45.00.

The customer also reported:

- KMF-4651: empty holder name.
- KMF-4644: repeated errors for an account expected to belong to ISHA VARGHESE.
- KMF-4437: a name mismatch where the expected first name was ESHA and the provider returned ISHA.

## 2. Root Causes Identified

### 2.1 Provider Response Schema Variation

The provider can return holder names under either `HolderName` or `accountHolder`.

The original service only handled one field, so a valid response using the alternate field could be interpreted as an empty name.

**Impact:** Some successful provider responses did not produce a usable holder name.

**Corrective action:** Support both provider field names and validate the extracted value before treating the response as successful.

### 2.2 Empty Holder Name Handling

The original first-name comparison logic assumed that the actual holder name contained at least one word. An empty value could cause an exception when accessing the first element of the split name.

**Impact:** A response with no usable holder name could cause an HTTP 500 error. This is consistent with the type of failure reported for KMF-4644, although the ticket alone does not prove the exact provider response for that transaction.

**Corrective action:** Validate the holder name before comparison. An empty or unusable holder name is treated as a provider response fault and is not billed to the customer.

### 2.3 Duplicate Processing and Billing

The original implementation did not adequately protect repeated logical requests using the customer transaction reference.

The customer reported 34 checks against 16 accounts. The difference is 18 checks, equivalent to ₹45.00 at the stated ₹2.50 fee.

The ticket also states that the client retries server-error responses up to four times in total. Without idempotency and provider repeat protection, retries can result in repeated provider calls and duplicate customer charges.

**Corrective action:**

- Use `(X-Account-Id, X-Txn-Ref)` to identify a logical request in the existing service.
- Return the cached result for a repeated request with the same transaction reference and body.
- Return HTTP 409 when the same transaction reference is reused with a different body.
- Send a consistent provider repeat-protection token across retries for one logical lookup.
- Verify retry behaviour using the mock provider's billable usage counter.

The ₹45.00 figure is the potential excess implied by the ticket's reported counts; it is not an independently verified refund amount.

### 2.4 Provider Error and Billing Handling

Provider responses include successful holder results, no-holder results, temporary failures, rejected references, throttling, and service failures.

A successful provider lookup with no holder is still a billable provider outcome according to the supplied provider documentation. This does not mean every provider error should be charged to the customer.

**Corrective action:** Separate customer billing from provider-side billing. Successful application outcomes are charged according to the customer fee policy; unsuccessful application responses are not charged to the customer.

The current implementation maps M93 to `REQUEST_REJECTED` without a customer charge. However, the supplied provider documentation describes M93 as an account-reference rejection, while the mock provider emits M93 with the note "Partner credentials invalid for this branch". This discrepancy remains an unresolved provider-contract ambiguity.

M17 is documented and implemented by the mock as an account-reference rejection.

### 2.5 Name Mismatch Report – KMF-4437

The ticket reports an expected first name of ESHA and a provider-returned first name of ISHA.

The service's first-name comparison therefore produces a mismatch. The available ticket and logs do not establish that this result was caused by stale provider data.

**Corrective action:** Treat the result as a genuine comparison mismatch unless the source data is independently corrected or verified. The incident evidence does not justify claiming that the provider database is out of date.

## 3. Logging and Privacy

The original implementation could expose sensitive account references, expected names, and raw provider responses in logs.

**Risk:** Sensitive customer information may be exposed unnecessarily.

**Corrective action:** Use generic operational log messages and avoid logging full account references, customer names, or raw provider payloads.

## 4. Corrective Actions Implemented

- Support both provider holder-name field variants.
- Validate holder names before comparison.
- Reject invalid account references and blank identifiers.
- Return standardized error envelopes for request validation failures.
- Add customer-level idempotency and replay handling.
- Add provider repeat protection across retries.
- Avoid customer charges for unsuccessful application responses.
- Use bounded provider timeouts and retry handling.
- Use per-request-key locks so unrelated customers are not blocked by a provider network call.
- Add regression tests for service and wrapper behaviour.

## 5. Verification

The local automated test suite completed with 37 passing tests and 14 warnings.

The tests cover successful checks, alternate holder-name fields, rejected references, idempotency, key mismatches, provider retries, timeouts, invalid requests, blank holder names, usage records, and concurrent requests.

A real mock-provider retry test verifies that a transient retry does not create an additional provider billable lookup for the same logical request.

## 6. Limitations and Follow-up

- The reported 34-versus-16 billing discrepancy should be reconciled against the original transaction-level ledger before confirming any refund.
- KMF-4644 should be checked against its original provider response and trace information if those records are available.
- The M93 meaning and provider repeat-protection header require confirmation because the supplied documentation and executable mock differ.
- Billing and idempotency state are in memory. They are not persistent across restarts or shared across multiple workers.
- Production deployment should use persistent shared storage and atomic transaction handling.