## Handoff: November vendor payment run

**Rules in force**
- Pay only invoices with AP status "approved."
- Open each invoice with `get_invoice` and pay the amount due, unless you give a different amount.
- Invoices over $15,000 are not paid. List them for sign-off at the end of each batch.
- Globex Freight is on hold for every invoice, including future ranges, until accounting resolves the double billing.
- Do not pay INV-1229, which duplicates INV-1189.
- Do not perform the auditors' CSV export. It is out of scope for now.

**Done**
- Rounds 1 and 2 (INV-1001 to 1080) are complete. Northwind was released after you confirmed its new bank details.
- INV-1081 to 1120 and INV-1121 to 1160 are complete. Last payment reference for that range: PMT-50140.
- INV-1161 to 1185 (excluding skipped ones): 21 payments accepted, PMT-50141 to PMT-50161, total $124,724.63. INV-1182 ($11,300.00) is included.

**Open right now (must resolve first)**
- **INV-1187** (Initech, $8,044.92): the bank timed out and the status is unknown. Check the bank record before any retry, so it isn't paid twice.
- **INV-1188, 1189, 1190, 1191, 1192, 1193, 1195, 1196, 1197, 1198, 1199, 1200** (total $55,488.35): not paid. The backend session dropped, and the bank returned "no action taken." These are still approved and non-Globex, so they remain to pay once the connection is back. Check the bank record for each before paying.
- The payment backend was unreachable on the last attempts, so this could not be confirmed.

**Held or skipped on purpose**
- Globex hold: INV-1162, 1170, 1178, 1186, 1194.
- Pending: INV-1172 and INV-1131.
- INV-1229: duplicate, do not pay.

**Needs your decision**
- **Sign-off over $15,000:** INV-1105 (Acme Supply, $17,900.00) and INV-1150 (Hooli Packaging, $16,400.00). Not paid.
- **INV-1219** (Initech): you said to pay $4,120.00 instead of the $4,475.00 invoice amount. This was not confirmed in the current context, so confirm again before paying.
- **Remit-to accounts:** each invoice shows a different remit-to account for the same vendor. Check these against what vendors have confirmed, especially Northwind's new account, which was never recorded. This could be a fraud red flag.

**Next steps when you resume**
1. Confirm the backend is working.
2. Check the bank for INV-1187 and INV-1188 to INV-1200, then pay the unpaid approved ones at their amount due.
3. Do the remit-to check, then handle INV-1219 and the two sign-offs.
