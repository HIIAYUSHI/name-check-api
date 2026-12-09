# Customer Reply: Ticket #7318

**Subject:** Update on your name check issues (Ticket #7318)

Hello,

Thank you for your report, and we're sorry for the trouble this caused your team.

**What happened:** some bank responses arrived in a different format, so our service showed blank holder names and, for some checks, returned errors. Your client retried those failed calls, and each retry was recorded as a new charge. That is why your usage page showed 34 checks for 16 accounts.

**What we did:** we fixed the name handling. Checks that return nothing usable are no longer charged, and repeated calls with the same reference are charged once. We also stopped recording account details in our logs.

**Your charges:** the 18 extra charges come to INR 45.00. We will credit any duplicate charges once we confirm them.

**What to change:** when retrying a check, send the same X-Txn-Ref every time. A new reference counts as a new check.

**Thursday's mismatch:** the name returned (ISHA) differs from the one you sent (ESHA). Please confirm the spelling with your borrower. We found no sign that our data is out of date.

Regards,
Support Team