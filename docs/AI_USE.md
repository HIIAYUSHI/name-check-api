# AI Usage Documentation

## 1. How AI Was Used

AI assistance was used during code review, debugging, test planning, and documentation. It helped identify possible issues and explain implementation concepts. All suggestions were checked against the supplied source code, provider documentation, and test results.

## 2. Representative Prompts

The main prompts used during the assignment included:

1. Review the FastAPI service and identify potential problems in provider response handling, billing, and idempotency.
2. Analyse the customer support ticket and identify possible causes of blank holder names, repeated failures, and duplicate charges.
3. Explain the difference between customer-level idempotency and provider-level repeat protection, and suggest a safe implementation.
4. Help design regression tests for retries, invalid inputs, provider failures, duplicate requests, and concurrent customers.

## 3. Example of an AI Suggestion That Was Wrong

During error-code analysis, an AI suggestion incorrectly treated provider code `M17` as an account-reference rejection.

I checked the supplied `PROVIDER_DOCS.md` instead of accepting that interpretation. The documentation defines:

- `M17`: Temporary provider-side problem; retry later.
- `M93`: Account reference rejected.

This showed that the suggested M17 interpretation was incorrect. I documented the discrepancy between the provider contract and the current application mapping rather than presenting the incorrect interpretation as fact.

This experience reinforced that AI-generated explanations must be verified against the actual implementation and authoritative documentation.

## 4. What I Verified Personally

- Inspected the service, wrapper, mock provider, and shared response-envelope implementation.
- Compared the provider documentation with the executable mock-provider behaviour.
- Checked request validation, billing, idempotency, and retry handling.
- Ran Python compilation checks.
- Ran the complete automated test suite.
- Verified retry behaviour using the mock provider's usage counter.
- Reviewed concurrency and regression test results.

The final recorded local test run completed with **37 passing tests and 14 warnings**.

## 5. Decisions and Responsibility

I reviewed and retained responsibility for the final implementation decisions, including:

- Separating customer-level idempotency from provider-level repeat protection.
- Avoiding customer charges for unsuccessful application responses.
- Using standardized error responses.
- Keeping provider network calls outside the global application lock.
- Documenting in-memory storage limitations.

## 6. Limitations

- The provider documentation and mock implementation disagree on the repeat-protection header.
- M17 handling requires a code correction before production use.
- M93 behaviour requires confirmation against the actual provider contract.
- In-memory billing and idempotency state is not persistent across restarts or shared across multiple workers.
- Local tests do not replace verification against a real provider environment.

AI was used as an assistance tool, not as a replacement for code inspection, testing, or engineering decisions. Final implementation choices and local verification remained my responsibility.