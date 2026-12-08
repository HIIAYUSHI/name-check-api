# Ticket #7318: Name check returns wrong or empty holder names

**From:** Head of operations, Kestrel Microfinance (account id `cust_kestrel`), ops@kestrel-microfinance.example
**Received:** Saturday 5 Dec 2026, 10:05
**Priority:** High

Hello,

Since yesterday morning your name check API has been returning wrong or empty holder names. Some checks come back with a blank `holder_name`, others fail with errors, and on Thursday one came back as a mismatch for an account we know is correct. Our loan officers now have to call borrowers to confirm their bank details by hand.

Your bank data looks out of date. Please move us to a better data source, or tell us which accounts to stop trusting.

Billing is also off: your usage page shows 34 checks for Friday, but we only checked 16 accounts. Our client is standard: it retries a call up to 4 times in total, with backoff, when it gets a server error.

Examples:

- `txn_ref` KMF-4651, account 63350012784KTPA: empty holder name
- `txn_ref` KMF-4644, account 51270093318HVLB, expected name ISHA VARGHESE: errors on every try
- `txn_ref` KMF-4437 (Thursday), account 44020087531HVLB: you said the name did not match

Please fix this today and confirm we will not pay for checks that gave us nothing.

Regards,
Head of operations, Kestrel Microfinance
