\# Root Cause Analysis – Ticket #7318



\## 1. Incident Summary



Kestrel Microfinance reported blank or incorrect holder names, repeated verification failures, and unexpected charges. Their system retried failed requests multiple times, resulting in duplicate provider calls and customer charges.



\## 2. Root Causes Identified



\### 2.1 Provider Response Schema Drift



The provider returned holder names using two different field names:

\- `HolderName`

\- `accountHolder`



The existing service only read `HolderName`. When the provider returned `accountHolder`, the service treated the holder name as empty.



\*\*Impact:\*\* Some successful provider responses resulted in blank holder names.



\*\*Fix:\*\* Support both fields when extracting the holder name.



\### 2.2 Empty Name Handling Caused HTTP 500



The existing `first\_names\_match()` function accessed the first element of `actual.split()` without checking whether the actual name was empty.



When the holder name was missing, this raised an `IndexError`.



\*\*Impact:\*\* Requests failed with HTTP 500. Client retries caused additional provider calls and charges.



\*\*Fix:\*\* Check that both names contain at least one non-empty part before comparing them.



\### 2.3 Incorrect Billing for Rejected References



For provider responses containing reason `M93`, the existing service returned an error but still added a customer charge through its `finally` block.



Provider documentation identifies `M93` as a rejected account reference. It is not a billable provider outcome.



\*\*Impact:\*\* Customers were charged for rejected references.



\*\*Fix:\*\* Treat `M93` as `REQUEST\_REJECTED` and do not add a customer charge.



\### 2.4 Missing Idempotency Protection



The original service did not use `X-Txn-Ref` to identify repeated logical requests.



The customer retried failed requests up to four times. Each attempt could trigger another provider request and another customer charge.



\*\*Impact:\*\* Duplicate checks and charges for the same transaction.



\*\*Fix:\*\* Cache successful results using `(X-Account-Id, X-Txn-Ref)`. Return the cached result for matching retries without charging again. Reject reuse of the same transaction reference with a different request body.



\## 3. Investigation of Reported Mismatch



For transaction `KMF-4437`, the expected first name was `ESHA`, while the provider returned `ISHA`.



The existing service compares first names, so this result appears consistent with its comparison logic. The available logs do not establish that this mismatch was caused by a service defect.



\## 4. Logging and Privacy



The original logs included full account references, expected names, and raw provider responses.



\*\*Risk:\*\* Sensitive customer information was unnecessarily exposed in application logs.



\*\*Fix:\*\* Log transaction identifiers and operational metadata without logging full account references, customer names, or raw provider payloads.



\## 5. Corrective Actions



The updated service introduces:

\- Support for both provider holder-name field variants.

\- Safe handling of empty names.

\- Correct billing for rejected and failed requests.

\- Transaction-level idempotency and replay protection.

\- Provider repeat protection across retries.

\- Bounded provider timeouts and retry handling.

\- Reduced sensitive information in logs.



\## 6. Limitations



The current implementation uses in-memory billing and idempotency storage. These structures do not provide persistence across process restarts or coordination across multiple application workers. A production deployment should use shared persistent storage and atomic transactions.

