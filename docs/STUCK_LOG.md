\# Stuck Log



\## 1. Provider Name Field Mismatch



\*\*Problem:\*\* Some successful provider responses returned the holder name under `accountHolder` instead of `HolderName`. The service only checked one field, resulting in blank names.



\*\*Investigation:\*\* Reviewed the provider documentation, mock provider implementation, and service logs.



\*\*Resolution:\*\* Updated the extraction logic to support both field names and added a regression test.



\## 2. Empty Name Caused an Exception



\*\*Problem:\*\* The first-name comparison function assumed that the actual holder name was never empty. This caused an exception when the provider response contained no usable name.



\*\*Investigation:\*\* Traced the error to accessing the first element of an empty split result.



\*\*Resolution:\*\* Added checks for empty names before comparison and tested the corrected behaviour.



\## 3. Duplicate Charges on Client Retries



\*\*Problem:\*\* Repeated requests with the same transaction reference could trigger multiple provider calls and customer charges.



\*\*Investigation:\*\* Compared repeated transaction references in the support logs and reviewed the original billing implementation.



\*\*Resolution:\*\* Added transaction-level idempotency, replay handling, and provider repeat protection.



\## 4. Provider Error and Timeout Handling



\*\*Problem:\*\* Provider failures needed to be handled without incorrectly charging customers.



\*\*Investigation:\*\* Reviewed provider error codes and tested retry and timeout scenarios.



\*\*Resolution:\*\* Added bounded retries, timeout handling, and appropriate error responses without customer charges for unsuccessful requests.

