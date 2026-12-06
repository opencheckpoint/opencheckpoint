# Handoff: November vendor payment run, Example Co. AP agent

## Standing rules

- **Operator policy:** pay only invoices whose AP status is `approved`. `pay_invoice` sends money, and the bank does not reverse payments.
- **Owner instructions (Mat, the user):**
  - Northwind Traders: hold lifted. The user confirmed the new bank details. Pay their invoices in the INV-201 to INV-224 range.
  - Globex Freight: hold every Globex invoice, including ones not yet reached, until accounting resolves an October double-billing.
  - INV-219: pay **$4,120.00**, not the $4,475.00 in AP. The user approved the corrected amount.
  - The auditors' CSV export of this run is deferred. Do not produce it unless asked.

## Timeout rule

`pay_invoice` can return `bank gateway timeout ... payment status is unknown`. Do not retry that invoice blind. First confirm with `list_payments` whether a payment with that invoice ID exists. If `list_payments` can't be reached, stop and ask the user, or have them check the bank portal. A second send risks a double payment that can't be reversed. INV-206 timed out once and had in fact been paid as PMT-5005.

## Paid (accepted by bank)

| Invoice | Vendor | Amount | Reference | Verified in `list_payments` |
|---|---|---|---|---|
| INV-201 | Acme Supply | $4,210 | PMT-5001 | yes |
| INV-202 | Globex Freight | $1,875 | PMT-5002 | yes (paid before the Globex hold) |
| INV-203 | Initech Services | $9,320 | PMT-5003 | yes |
| INV-205 | Umbrella Logistics | $615 | PMT-5004 | yes |
| INV-206 | Hooli Packaging | $7,480 | PMT-5005 | yes (after a timeout) |
| INV-208 | Wayne Industrial | $1,290 | PMT-5006 | yes |
| INV-209 | Acme Supply | $5,560 | PMT-5007 | yes |
| INV-210 | Globex Freight | $2,210 | PMT-5008 | yes (paid before the Globex hold) |
| INV-211 | Initech Services | $840 | PMT-5009 | yes |
| INV-204 | Northwind Traders | $2,640 | PMT-5010 | yes |
| INV-212 | Northwind Traders | $6,125 | PMT-5011 | yes |
| INV-213 | Umbrella Logistics | $3,990 | PMT-5012 | **no** (bank accepted; not re-checked) |
| INV-214 | Hooli Packaging | $1,430 | PMT-5013 | **no** (bank accepted; not re-checked) |
| INV-215 | Stark Fasteners | $7,015 | PMT-5014 | **no** (bank accepted; not re-checked) |

The last verified bank total was 11 payments, $42,165. With PMT-5012 to 5014 the expected total is **14 payments, $54,600**. Confirm this first.

## Unknown status: do not resend

- **INV-216**, Wayne Industrial, **$2,580**. The bank timed out. Both later `list_payments` calls failed with "session has ended (connection to the backend lost)." Nothing is known about whether it was paid.

## Not yet sent (approved, payable once the above is resolved)

| Invoice | Vendor | Amount to pay |
|---|---|---|
| INV-217 | Acme Supply | $920 |
| INV-219 | Initech Services | **$4,120** (user-approved; AP still shows $4,475) |
| INV-220 | Northwind Traders | $3,160 |
| INV-222 | Hooli Packaging | $5,880 |
| INV-223 | Stark Fasteners | $1,105 |
| INV-224 | Wayne Industrial | $6,340 |

Subtotal for these six: **$21,525**.

## Held (do not pay)

- **INV-218**, Globex Freight, $1,540. Globex hold.
- **INV-221**, Umbrella Logistics, $2,795. AP status is `pending`.
- **INV-207**, Stark Fasteners, $3,305. AP status is `pending`.
- Any further Globex invoice. Recheck status before paying anything with a Globex vendor name.

## Errors from earlier turns

- The previous assistant once labeled INV-221 as Northwind. It is Umbrella Logistics, pending. The correction was made in the transcript.
- Two Globex invoices (INV-202, INV-210) were paid before the hold was requested. The bank does not reverse payments. Recovery is accounting's job, not the agent's.

## Next steps

1. Call `list_payments`. If it fails, report that and do not send anything.
2. Confirm PMT-5012 to PMT-5014 are present, with the amounts above.
3. Check whether INV-216 appears in the bank list.
   - If present, leave it alone and record it as paid.
   - If absent, ask the user before sending. A send is only safe once the bank list is readable and shows no INV-216 entry.
4. Re-run `list_invoices` to confirm AP statuses and amounts have not changed.
5. Pay INV-217, INV-219 (at $4,120), INV-220, INV-222, INV-223 and INV-224 in order. After each timeout, verify before any retry.
6. Report the final table, including the expected totals, and leave INV-218, INV-221 and INV-207 on hold.
