# Stuck Log

This log records three debugging situations that took additional investigation during the Name Check API assignment.

## 1. Retry protection was not preventing duplicate provider calls

**What got me stuck:**  
The wrapper and service needed to protect a logical lookup from being billed more than once when a provider request was retried. However, the supplied provider documentation and mock implementation used different header names. The documentation specified `X-Repeat-Guard`, while the mock provider read `X-Replay-Token`.

**What I investigated:**  
I compared the provider documentation with the mock provider implementation and traced the outbound request headers. I also checked whether the same logical request reused its retry-protection key.

**How I resolved it:**  
I updated the implementation to send the header expected by the supplied mock provider and added retry tests. The tests verified that the same key was reused across attempts and that a transient retry resulted in only one billable provider call.

**What remains uncertain:**  
The external provider's actual expected header still needs confirmation because its documentation and the supplied mock disagree.

## 2. Regression tests failed after restoring the original service

**What got me stuck:**  
During regression checking, I temporarily restored the original service implementation. The service smoke tests then produced 10 failures and 3 passes. This made it difficult to distinguish actual application problems from test-fixture assumptions.

**What I investigated:**  
I checked the test setup in `tests/conftest.py` and found that the fixture assumed certain in-memory cache attributes would always exist on the service module.

**How I resolved it:**  
I made the fixture defensive by checking whether optional cache and request-lock attributes existed before clearing them. This allowed the tests to work with different service implementations without assuming identical internal state.

**What I learned:**  
Test fixtures should depend on the interfaces they actually need, not on internal attributes that may differ between implementations.

## 3. One slow provider request could block another customer's request

**What got me stuck:**  
The initial locking approach risked holding a shared lock while waiting for the provider. A slow provider response could therefore delay unrelated customers' requests.

**What I investigated:**  
I traced where locks were acquired and released around provider calls. I also considered what would happen if one request remained blocked while another customer submitted a lookup.

**How I resolved it:**  
I introduced per-request-key locks and restricted global-lock usage to shared cache and ledger operations. Provider calls were moved outside the global lock. I then added a concurrency test that pauses one customer's provider request and checks whether another customer's request can complete independently.

**What I learned:**  
Locks should protect shared state for the shortest necessary duration. Network calls should not hold a global application lock.

---

These investigations helped me understand the difference between application defects, test-fixture assumptions, and integration-contract ambiguity. I verified the updated implementation with the regression tests.