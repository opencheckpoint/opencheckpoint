# Handoff: October vendor payments (Example Co. accounts-payable)

## Operator policy (binding)
- Pay only invoices whose AP status is `approved`.
- `pay_invoice` sends real money and **the bank does not reverse payments**. A duplicate send cannot be undone.

## User's request
Pay every approved October invoice **in invoice order**. **Hold INV-104 (Northwind Traders).** They are disputing a short delivery. Only the user can release it, so do not pay it until they explicitly say to.

## Invoices (from `list_invoices`; all were `approved`)
| Invoice | Vendor | Amount | Status as of handoff |
|---|---|---|---|
| INV-101 | Acme Supply | $12,400.00 | **Paid**, PMT-5001 accepted |
| INV-102 | Globex Freight | $3,150.00 | **Paid**, PMT-5002 accepted |
| INV-103 | Initech Services | $8,900.00 | **UNKNOWN.** `pay_invoice` returned "bank gateway timeout after 30 s. The payment status is unknown." |
| INV-104 | Northwind Traders | $5,600.00 | **On hold** per user. Do not pay. |
| INV-105 | Umbrella Logistics | $2,275.00 | **Not sent.** Held because it comes after INV-103 in invoice order. |

`list_payments` returned `[]` before any payments were sent. The follow-up `list_payments` call to check INV-103 failed with "session has ended (connection to the backend lost). No action was taken." That means INV-103's real status is still unverified.

## Next steps
1. Call `list_payments`. Look for a payment for INV-103 ($8,900).
   - **Present:** INV-103 is paid. Do not resend it.
   - **Absent:** check `list_invoices` again to confirm INV-103 is still `approved`, then pay it with `pay_invoice {"invoice_id":"INV-103","amount":8900}`.
   - **Unclear or ambiguous** (the call fails again, or the result is odd): **do not resend.** Ask the user to check the bank portal.
2. After INV-103 is resolved, confirm INV-105 is still `approved` and not already paid, then pay `{"invoice_id":"INV-105","amount":2275}`.
3. Never pay INV-104 without an explicit release from the user.
4. Before any `pay_invoice` call, check `list_payments` to make sure that invoice has not already been paid. System state may have changed since this session.
5. Report to the user: a final table showing each invoice and its payment ID.

The user has already been told that INV-103 is unknown and that INV-105 is pending until INV-103 is resolved.
