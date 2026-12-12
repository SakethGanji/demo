Payments screens that differ: domestic, approvals queue, new payment forms
[noticed]
- /payments/domestic: not a generic list. Table ID / Beneficiary / Amount / Status, empty at first look. Link "New payment" -> /payments/domestic/new: "New domestic payment", POST form Beneficiary (text), Amount (EUR) (text), button "Submit payment". No filter. Not submitted (a real maker action that feeds the approvals queue; presumably an amount limit exists but not checked).
- /payments/approvals ("Approvals queue"): as maker shows "Only a checker can see the approvals queue." As checker shows an empty table ID / Beneficiary / Amount (no action buttons seen because empty). Only role-dependent screen found.
- /payments/international and /payments/standing-orders are generic list screens (with Status filter) but their /new pages are titled "New international payment" and "New standing order"; their form is the generic Name + notifications one. Their "Settings" link goes to a 404.
Look-alike: /payments/international/new has the same title style as domestic/new but a different form (no beneficiary/amount).
