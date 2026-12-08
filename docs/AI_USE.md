\# AI Usage Documentation



\## 1. Prompts Used



1\. "Review the FastAPI service code and identify bugs in provider response handling, billing, and error handling."

2\. "Analyse the service logs and identify the root causes behind blank holder names, repeated failures, and duplicate charges."

3\. "Help implement idempotency using the customer account ID and transaction reference. Explain how replay requests should behave."

4\. "Review the retry logic to ensure provider calls use bounded timeouts and do not create duplicate charges."

5\. "Help write regression tests for provider failures, rejected references, idempotency, and timeout handling."



\## 2. AI Mistake or Risk Identified



AI-generated suggestions can make assumptions about provider behaviour. I checked the provider documentation and mock implementation before deciding which responses should be billable.



For example, provider reason `M93` represents a rejected account reference and should not result in a customer charge. I verified this against the provider documentation rather than relying only on an AI suggestion.



\## 3. What I Verified Myself



\- Read the provider documentation and mock provider implementation.

\- Inspected the support ticket and service logs.

\- Ran Python compilation checks.

\- Executed the test suite and reviewed failures.

\- Checked response status codes, billing flags, replay behaviour, and ledger entries.



\## 4. What I Did Not Delegate to AI



I did not delegate final testing, verification of provider behaviour, or acceptance of implementation decisions. I reviewed the code and test results to understand the changes and their limitations.



AI was used as a coding and debugging assistant, not as a substitute for understanding or verification.

