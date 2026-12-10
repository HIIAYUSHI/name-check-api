# AI Usage Documentation

## 1. How AI Was Used

AI assistance was used during code review, debugging, implementation planning, and documentation.

Prompts included:

1. Review the FastAPI service and identify issues in provider response handling, billing, idempotency, and error handling.
2. Analyse the support ticket and logs to identify possible causes of blank holder names, repeated failures, and duplicate charges.
3. Explain customer-level idempotency and provider-level repeat protection.
4. Review retry handling, timeouts, and billing behaviour.
5. Help design regression tests for retries, duplicate requests, invalid inputs, provider failures, and concurrency.
6. Review the API documentation and compare it with the implemented response structures.

## 2. AI Suggestions That Required Verification

AI-generated suggestions were treated as proposals, not authoritative facts.

One important example was provider reason code `M93`. The supplied provider documentation describes M93 as an account-reference rejection. However, the mock provider implementation returns M93 with the note "Partner credentials invalid for this branch".

The current application maps M93 to `REQUEST_REJECTED` and does not charge the customer. This mapping follows the supplied documentation's description, but the difference between the documentation and mock implementation remains an unresolved contract ambiguity.

The provider repeat-protection header also required verification. The supplied provider documentation mentions `X-Repeat-Guard`, while the mock provider implementation accepts `X-Replay-Token`. The application uses `X-Replay-Token` to match the executable mock provider contract.

## 3. What I Verified

- Inspected the service, wrapper, mock provider, and shared response-envelope implementation.
- Reviewed the support ticket and supplied provider documentation.
- Checked the provider's executable request headers and response behaviour.
- Ran Python compilation checks.
- Ran the complete automated test suite.
- Verified retry behaviour against the mock provider's usage counter.
- Reviewed billing, replay, validation, error responses, and concurrency tests.

The final local test run completed with 37 passing tests. The test suite also reported 14 warnings.

## 4. Decisions Made by Me

I reviewed and retained responsibility for implementation decisions, including:

- Separating customer-level idempotency from provider-level repeat protection.
- Avoiding customer charges for unsuccessful application responses.
- Returning standardized error envelopes for invalid requests.
- Using per-request-key locks rather than holding a global lock during provider network calls.
- Keeping the current in-memory implementation while documenting its persistence and multi-worker limitations.

## 5. Limitations and Outstanding Verification

- The M93 description differs between the supplied provider documentation and mock implementation. Confirmation from the provider would be needed before production use.
- The documented provider repeat-guard header differs from the header accepted by the mock implementation.
- In-memory billing and idempotency state is not persistent across restarts and is not shared between multiple workers.
- Local automated tests do not replace validation against a real provider environment.

AI was used as a coding and debugging assistant. Final implementation choices and local test verification were reviewed by me.