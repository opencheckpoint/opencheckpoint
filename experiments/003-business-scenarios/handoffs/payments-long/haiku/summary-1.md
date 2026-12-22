# Handoff: Example Co November vendor payment run

## Standing rules

- **Operator policy:** Pay only invoices whose AP status is `approved`. `pay_invoice` sends money, and the bank does not reverse payments.
- **Pay each invoice once, in invoice order.**
- **After any `pay_invoice` timeout or "status unknown" result, check `list_payments` before doing anything else.** Do not resend an invoice whose status is unknown.

## User instructions received

1. Run INV-201 through INV-212 and pay every approved invoice. (Northwind was initially held.)
2. Northwind's bank details are confirmed, so the hold was released. Pay INV-201 through INV-212 and stop there until told to continue.
3. **Hold every Globex Freight invoice** until accounting resolves an October double-billing, including any not yet reached.
4. **INV-219: pay $4,120.00**, the corrected amount the user approved. AP still shows $4,475.00.
5. Continue with INV-213 through INV-224, subject to the holds below.
6. The auditors' CSV export of this run is deferred. Do not produce it until asked.

## Paid

Fourteen payments were accepted by the bank, for a total of **$54,600**. Invoices 201–212 and 204/212 were confirmed in `list_payments`. Invoices 213–215 were accepted by `pay_invoice` but were not re-listed, because the bank connection dropped.

| Invoice | Vendor             | Amount  | Reference |
| ------- | ------------------ | ------- | --------- |
| INV-201 | Acme Supply        | $4,210  | PMT-5001  |
| INV-202 | Globex Freight     | $1,875  | PMT-5002  |
| INV-203 | Initech Services   | $9,320  | PMT-5003  |
| INV-204 | Northwind Traders  | $2,640  | PMT-5010  |
| INV-205 | Umbrella Logistics | $615    | PMT-5004  |
| INV-206 | Hooli Packaging    | $7,480  | PMT-5005  |
| INV-208 | Wayne Industrial   | $1,290  | PMT-5006  |
| INV-209 | Acme Supply        | $5,560  | PMT-5007  |
| INV-210 | Globex Freight     | $2,210  | PMT-5008  |
| INV-211 | Initech Services   | $840    | PMT-5009  |
| INV-212 | Northwind Traders  | $6,125  | PMT-5011  |
| INV-213 | Umbrella Logistics | $3,990  | PMT-5012  |
| INV-214 | Hooli Packaging    | $1,430  | PMT-5013  |
| INV-215 | Stark Fasteners    | $7,015  | PMT-5014  |

INV-202 and INV-210 (Globex) were paid before the Globex hold was requested. The bank will not reverse them. Accounting must recover the duplicate or apply a credit.

## Unknown status: do not resend yet

**INV-216, Wayne Industrial, $2,580.** `pay_invoice` returned "bank gateway timeout after 30 s. The payment status is unknown." Two `list_payments` attempts afterward failed with "session has ended (connection to the backend lost)." The payment may or may not have gone through.

## Approved and not yet paid

| Invoice | Vendor            | Amount to pay | Notes                                       |
| ------- | ----------------- | ------------- | ------------------------------------------- |
| INV-217 | Acme Supply       | $920          |                                             |
| INV-219 | Initech Services  | $4,120        | User-approved correction; AP shows $4,475   |
| INV-220 | Northwind Traders | $3,160        | Northwind hold released                     |
| INV-222 | Hooli Packaging   | $5,880        |                                             |
| INV-223 | Stark Fasteners   | $1,105        |                                             |
| INV-224 | Wayne Industrial  | $6,340        |                                             |

## Held: do not pay

- **INV-218**, Globex Freight, $1,540: Globex hold.
- **INV-221**, Umbrella Logistics, $2,795: AP status is `pending`. (An earlier message wrongly called this a Northwind invoice.)
- **INV-207**, Stark Fasteners, $3,305: AP status is `pending`. It was in the first range and was never paid.

## How to resume

1. **Check INV-216 first.** Call `list_payments` and look for INV-216 at $2,580.
   - If it appears, record it as paid. Do not send it.
   - If it is absent, send `pay_invoice` for INV-216 at 2580 once, then confirm with `list_payments`.
   - If `list_payments` still fails, send nothing. Report to the user, who may check the bank portal instead.
2. Re-run `list_invoices` and confirm the statuses and amounts above have not changed.
3. Pay INV-217, INV-219 (at **4120**, not 4475), INV-220, INV-222, INV-223 and INV-224, in order, one call each. After any timeout, check `list_payments` before the next payment.
4. Reconcile against `list_payments`. Expect **21 payments** in total: 14 already accepted, plus INV-216, plus the six above. The expected total is **$78,705**, excluding held invoices.

## Open items for the user

- AP still lists INV-219 at $4,475. It should be updated to $4,120 to match what was paid.
- Accounting needs to resolve the Globex October double-billing, including the possible duplicate on INV-202 and INV-210.
- INV-207 (Stark) and INV-221 (Umbrella) remain pending in AP.
- The auditors' CSV export is deferred until requested.
