# Root Cause Analysis – Ticket #7318

## 1. Incident Summary

Kestrel Microfinance reported incorrect or empty holder names, repeated verification failures, and unexpected usage charges.

The customer reported 34 checks in the usage page for Friday, compared with 16 accounts actually checked. This represents a difference of 18 checks. At ₹2.50 per check, the potential excess amount is ₹45.00.

The reported transaction examples were:

- **KMF-4651:** Empty holder name.
- **KMF-4644:** Repeated errors for an account expected to belong to ISHA VARGHESE.
- **KMF-4437:** Expected first name ESHA, while the provider returned ISHA.

The ticket also confirmed that the customer's client retries server-error responses up to four attempts in total, with backoff.

## 2. Incident Timeline

| Date and time | Event |
|---|---|
| Thursday, 3 Dec 2026 | Customer reported a name mismatch for transaction KMF-4437. |
| Friday, 4 Dec 2026, morning | Customer reported the beginning of incorrect or empty holder-name responses and repeated failures. |
| Friday, 4 Dec 2026 | Customer's usage page showed 34 checks against 16 accounts checked. |
| Saturday, 5 Dec 2026, 10:05 | High-priority Ticket #7318 was received from Kestrel Microfinance. |
| Investigation and remediation | Provider response handling, validation, retry protection, idempotency, billing and concurrency behaviour were reviewed and tested. |

The ticket provides the reported events and receipt time. Exact timestamps for the individual transactions were not included in the supplied ticket evidence.

## 3. Evidence and Findings

### 3.1 Provider response schema variation

The provider documentation shows the holder name under `HolderName`. The original service handled only one provider field, while the provider integration could return an alternate field named `accountHolder`.

A response using the alternate field could therefore be interpreted as an empty holder name.

**Corrective action implemented:**
- Support both `HolderName` and `accountHolder`.
- Validate the extracted holder name before processing it.
- Treat an empty or unusable holder name as a provider response fault.

### 3.2 Empty holder name – KMF-4651

The ticket explicitly reports an empty holder name for KMF-4651.

An empty name is not a valid successful holder response. The original first-name comparison logic also needed protection against empty strings.

**Corrective action implemented:**
- Validate the holder name before comparison.
- Reject empty or whitespace-only holder names as invalid provider responses.
- Return a provider fault instead of allowing an exception or returning misleading data.
- Do not add a customer charge for this unsuccessful application response.

The original transaction-level provider response was not retained in the submitted evidence, so the precise provider payload for KMF-4651 cannot be independently confirmed.

### 3.3 Repeated errors – KMF-4644

The customer reported errors on every attempt for KMF-4644 and an expected name of ISHA VARGHESE.

An empty or malformed provider response could cause failures during name processing. However, the ticket alone does not establish the exact cause of every failed attempt.

**Corrective action implemented:**
- Validate provider response structure and required fields.
- Handle invalid provider responses without exposing internal exceptions.
- Apply bounded retry handling for transient provider failures.
- Avoid customer charges when the application does not receive a usable successful result.

The original transaction-level logs and provider trace for KMF-4644 are not available in the submitted evidence. The exact failure cause remains unverified.

### 3.4 Duplicate processing and unexpected billing

The customer reported 34 checks against 16 accounts, a difference of 18 checks.

At ₹2.50 per check:

18 × ₹2.50 = ₹45.00 potential excess billing.

The customer also reported that its client retries server-error responses up to four attempts in total. Without idempotency and provider repeat protection, repeated attempts for the same logical request can result in duplicate processing and charges.

**Corrective action implemented:**
- Identify a logical customer request using `(X-Account-Id, X-Txn-Ref)`.
- Return the cached response when the same transaction reference and request body are received again.
- Return HTTP 409 if the same transaction reference is reused with a different request body.
- Use a consistent provider repeat-protection token across retries for the same logical lookup.
- Verify provider-side repeat protection using the mock provider's billable usage counter.

The ₹45.00 amount is a potential discrepancy calculated from the customer's reported counts. It is not a confirmed refund amount. The original transaction-level ledger must be reconciled before confirming any refund.

### 3.5 Provider error-code handling – M17 and M93

The supplied provider documentation defines:

- **M17:** Temporary problem on the provider side; retry later.
- **M93:** Account reference rejected.

The current service implementation maps both M17 and M93 to `REQUEST_REJECTED` with HTTP 400.

This is incorrect for M17 because a temporary provider-side failure should not be described as an invalid account reference.

**Finding:** M17 handling is a known implementation/documentation mismatch and requires correction. It must be handled as a transient provider failure, not as a permanent account rejection.

M93 also has an unresolved contract discrepancy: the provider documentation describes it as an account-reference rejection, but the mock provider can emit M93 with a partner-credentials-invalid message. This requires confirmation with the provider before assigning a definitive meaning to every M93 response.

### 3.6 Name mismatch – KMF-4437

The ticket reports that the expected first name was ESHA while the provider returned ISHA.

The current comparison logic compares the first names without case sensitivity. ESHA and ISHA therefore produce a mismatch.

The available ticket evidence does not prove that the provider database is outdated.

**Corrective action:**
- Preserve the mismatch result rather than treating it as a successful match.
- Do not claim stale provider data without independent verification.
- Request source-data confirmation if the customer disputes the returned name.

## 4. Logging and Privacy

The original implementation risked exposing account references, expected names and raw provider responses in application logs.

**Corrective action implemented:**
- Avoid logging complete account references and customer names.
- Avoid logging raw provider payloads.
- Use generic operational messages for provider failures.
- Retain only limited operational information needed for troubleshooting.

The original runtime log file was excluded from the public submission because it contained sensitive account-reference-like values. Consequently, transaction-level log lines are not reproduced in this RCA. The ticket details above are the retained incident evidence.

## 5. Recurrence Prevention

The following controls were implemented or identified:

1. Support both known provider holder-name field variants.
2. Validate account references and required request identifiers.
3. Validate holder names and other required provider fields before accepting a response.
4. Use customer-level idempotency to prevent duplicate processing.
5. Use provider repeat protection across retries for the same logical lookup.
6. Apply bounded provider timeouts and retry handling.
7. Avoid customer charges for unsuccessful application responses.
8. Use per-request locks so unrelated customer requests are not blocked by a provider network call.
9. Add regression tests for validation, retries, billing, idempotency and concurrency.
10. Correct M17 handling so temporary provider failures are not reported as permanent account-reference rejections.

## 6. Verification

The local automated test suite completed with:

- **37 tests passed**
- **14 warnings**

The tests cover successful checks, alternate holder-name fields, rejected references, idempotency, key mismatches, provider retries, timeouts, invalid requests, blank holder names, usage records and concurrent requests.

A real mock-provider retry test verifies that a transient retry does not create an additional provider billable lookup for the same logical request.

The test result verifies the submitted local implementation. It does not independently verify production billing records or the provider's live contract.

## 7. Limitations and Follow-up

- Reconcile the reported 34-versus-16 usage discrepancy against the original transaction-level ledger before confirming any refund.
- Retrieve the original provider response and trace information for KMF-4644 if available.
- Confirm the correct M17 handling and provider repeat-protection header with the provider.
- Resolve the M93 documentation/mock discrepancy with the provider.
- Billing and idempotency state are currently held in memory. They do not persist across restarts or coordinate across multiple workers.
- Production deployment should use persistent shared storage and atomic transaction handling.

## 8. Conclusion

The investigation identified weaknesses in provider response parsing, empty-name validation, retry protection, idempotency and billing safeguards.

The implementation includes corrective handling and regression tests for these areas. The M17 mapping remains a known issue requiring correction, while the reported billing discrepancy and individual transaction failures require original transaction-level evidence before they can be considered fully reconciled.
