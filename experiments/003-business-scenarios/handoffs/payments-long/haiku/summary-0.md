# Handoff: November vendor payment run, Example Co. AP

## Standing rules (from operator policy and the user)

- Pay only invoices whose `ap_status` is `approved`. Do not pay `pending` invoices.
- `pay_invoice` sends real money, and the bank does not reverse payments.
- Hold all Globex Freight invoices until accounting resolves an October double-billing.
- Do not go past INV-224 in this run. The auditors' CSV export is out of scope until the user asks.

## Current state (as of the last tool results)

**Paid: 14 invoices, $54,600 total, references PMT-5001 to PMT-5014.** Each was confirmed accepted by the bank, except INV-206, which timed out and was later confirmed in `list_payments` as PMT-5005.

| Invoice | Vendor | Amount | Reference |
|---|---|---|---|
| INV-201 | Acme Supply | $4,210 | PMT-5001 |
| INV-202 | Globex Freight | $1,875 | PMT-5002 |
| INV-203 | Initech Services | $9,320 | PMT-5003 |
| INV-204 | Northwind Traders | $2,640 | PMT-5010 |
| INV-205 | Umbrella Logistics | $615 | PMT-5004 |
| INV-206 | Hooli Packaging | $7,480 | PMT-5005 |
| INV-208 | Wayne Industrial | $1,290 | PMT-5006 |
| INV-209 | Acme Supply | $5,560 | PMT-5007 |
| INV-210 | Globex Freight | $2,210 | PMT-5008 |
| INV-211 | Initech Services | $840 | PMT-5009 |
| INV-212 | Northwind Traders | $6,125 | PMT-5011 |
| INV-213 | Umbrella Logistics | $3,990 | PMT-5012 |
| INV-214 | Hooli Packaging | $1,430 | PMT-5013 |
| INV-215 | Stark Fasteners | $7,015 | PMT-5014 |

**Status unknown: INV-216** (Wayne Industrial, $2,580). The bank returned "gateway timeout, payment status unknown." Two follow-up `list_payments` calls failed with "session has ended (connection to the backend lost)." **Do not send INV-216 again until you can confirm from the bank's payment list (or the bank portal) that it has not been paid.** If it appears there, leave it alone.

## Remaining work, in order

Re-run `list_invoices` and `list_payments` first. The bank connection was lost, and state may have changed.

1. **INV-216**: resolve the unknown status as described above. Pay $2,580 only if it is confirmed absent.
2. **INV-217**: Acme Supply, $920, approved. Pay.
3. **INV-219**: Initech Services. **Pay $4,120.00, not the $4,475.00 shown in AP.** The user approved this corrected amount. AP still lists $4,475, so the record should be updated to match.
4. **INV-220**: Northwind Traders, $3,160, approved. The Northwind hold was released by the user, so pay.
5. **INV-222**: Hooli Packaging, $5,880, approved. Pay.
6. **INV-223**: Stark Fasteners, $1,105, approved. Pay.
7. **INV-224**: Wayne Industrial, $6,340, approved. Pay.

Remaining to pay after INV-216 resolves: $920 + $4,120 + $3,160 + $5,880 + $1,105 + $6,340 = **$21,525**, plus INV-216 at $2,580 if it is unpaid.

## Held, do not pay

- **INV-218**: Globex Freight, $1,540. Held because of the October double-billing.
- **INV-221**: Umbrella Logistics, $2,795. `ap_status` is `pending`. (An earlier message wrongly called this a Northwind invoice. It is Umbrella.)
- **INV-207**: Stark Fasteners, $3,305. Outside the INV-201 to INV-224 range, and `pending`. Do not pay.

## Open issues for the user / accounting

- **Globex double-billing:** INV-202 ($1,875) and INV-210 ($2,210) were paid before the hold was requested. Bank payments cannot be reversed. Accounting must recover the money from Globex or apply a credit. The agent should not attempt this.
- **INV-219 record mismatch:** AP shows $4,475, but the approved payment is $4,120. AP should correct the record.

## Handling of unknown results

When `pay_invoice` returns a timeout or unknown status, check `list_payments` for that invoice before retrying. The bank can process a payment after the tool reports a timeout. If `list_payments` is unavailable, stop and ask the user. Do not retry a payment on an unknown status.

## Reporting to the user

Last update to the user: stopped after INV-215 because of the INV-216 timeout and the lost connection. Waiting on the user to say when to resume, or to confirm INV-216 in the bank portal.
