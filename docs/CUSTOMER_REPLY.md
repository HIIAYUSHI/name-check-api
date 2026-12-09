\# Customer Reply – Ticket #7318



\*\*Subject: Resolution update – Name Check API and billing concerns\*\*



Hello,



Thank you for reporting the name-check and billing issues.



We investigated the reported problems and identified issues in provider response handling, empty holder-name validation, and duplicate request processing.



We have made the following corrections:



\- Updated holder-name extraction to support the provider's alternate response field.

\- Added validation to prevent empty or unusable holder names from being treated as successful checks.

\- Improved error handling so unsuccessful checks are not charged to your account.

\- Added transaction-level idempotency and provider repeat protection to reduce duplicate processing during retries.

\- Improved logging to reduce exposure of sensitive account information.



\*\*Important retry guidance\*\*



When retrying the same logical name-check transaction, please send the same `X-Txn-Ref` value with every attempt. Do not generate a new transaction reference for each retry. The request body should also remain unchanged. Reusing the same transaction reference with a different request body will be rejected.



\*\*Billing review\*\*



Your ticket reports 34 recorded checks against 16 accounts. We have identified this as a discrepancy requiring transaction-level reconciliation. The difference represents 18 additional recorded checks, or ₹45.00 at the standard ₹2.50 fee.



We will use the transaction ledger to verify which entries represent duplicate charges before confirming any billing adjustment. Please do not treat the calculated difference as a confirmed refund until reconciliation is complete.



Regarding the reported name mismatch, the comparison result reflects the difference between the expected name and the name returned by the provider. We have not found sufficient evidence to conclude that the provider's underlying account data is stale.



We apologize for the inconvenience and appreciate your patience while these corrections are reviewed.



Regards,



Support Team

