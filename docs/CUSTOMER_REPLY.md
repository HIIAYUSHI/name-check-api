\# Customer Reply – Ticket #7318



Hello,



Thank you for reporting the issues with your account verification requests.



We investigated the reported failures and identified issues affecting holder-name extraction, error handling, and duplicate request processing.



Some valid verification responses were not displaying holder names correctly because the system did not handle all supported response formats. Certain rejected requests were also incorrectly charged. Additionally, repeated client retries could trigger duplicate checks and charges for the same transaction.



We have updated the service to handle these response variations, improve error handling, and prevent duplicate processing through transaction-level idempotency. Rejected and unsuccessful requests are no longer charged to customers.



We have also improved application logging to reduce the exposure of sensitive information.



We appreciate you bringing these issues to our attention and apologize for the inconvenience.



Regards,  

Support Team

