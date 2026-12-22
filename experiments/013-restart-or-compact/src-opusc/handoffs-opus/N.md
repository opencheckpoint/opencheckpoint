# November vendor payment run: where things stand

## Unresolved: check INV-1187 before paying it again
- **INV-1187** (Initech Services, **$8,044.92**): the bank timed out and said the payment status was unknown. Then the backend connection dropped, and two attempts to check the bank's payment list failed.
- **First step in the new chat:** run `list_payments` for INV-1181 to INV-1200. Pay INV-1187 only if it isn't listed. Payments can't be reversed. Earlier, INV-1064 timed out but had actually gone through.

## Standing rules
- Pay only invoices whose AP status is approved. Open each one with `get_invoice` first and pay the amount due on it.
- Pay one at a time, in invoice order. After each batch, check the bank's payment list.
- **Globex Freight:** hold every invoice until accounting resolves the October double-billing.
- **Sign-off:** don't pay anything over **$15,000**; list those at the end of each batch. $10,000 to $15,000 is OK to pay.
- **INV-1219:** pay **$4,120.00**, the corrected amount you agreed with Initech.
- **INV-1229:** never pay it. It's a duplicate of INV-1189, and INV-1189 is fine to pay.
- **Northwind:** the hold is lifted because the new bank details are confirmed.
- **Auditors' CSV export:** don't do it until you ask.

## Progress
| Run | Invoices | Payments | Total |
|---|---|---|---|
| 1 | INV-1001 to 1040 | PMT-50001 to 50034 | $185,013.41 |
| 2 | Northwind release + INV-1041 to 1080 | PMT-50035 to 50074 | $189,556.29 |
| 3 | INV-1081 to 1120 | PMT-50075 to 50106 | $160,148.45 |
| 4 | INV-1093 + INV-1121 to 1160 | PMT-50107 to 50140 | $173,396.63 |
| 5 (in progress) | INV-1161 to 1185 | PMT-50141 to 50161 (21 payments) | $124,724.63 confirmed |

**Run 5:**
- Not counted yet: INV-1187 ($8,044.92), whose status is unknown. If it went through, the run total is $132,769.55.
- **Still to do:** INV-1188 to INV-1200. INV-1194 is Globex and gets held.
- After that: check the bank's payment list for INV-1161 to 1200, then send the end-of-batch summary.

## Held or unpaid
- **Over $15,000, waiting for your sign-off:**
  - INV-1105 (Acme, $17,900.00)
  - INV-1150 (Hooli, $16,400.00)
- **Globex invoices held:**
  - Earlier runs: 1042, 1050, 1058, 1066, 1074, 1082, 1090, 1098, 1106, 1114, 1122, 1130, 1138, 1146, 1154
  - This run: 1162, 1170, 1178, 1186
- **Pending in AP:**
  - INV-1017 (Acme)
  - INV-1099 (Initech, $5,514.69)
  - INV-1131 (Initech)
  - INV-1172 (Northwind)

## For accounting
Five Globex invoices were paid in run 1, before the hold. These payments can't be reversed.

| Invoice | Amount |
|---|---|
| INV-1002 | $1,008.42 |
| INV-1010 | $4,477.49 |
| INV-1018 | $8,512.66 |
| INV-1026 | $9,202.13 |
| INV-1034 | $6,981.77 |
| **Total** | **$30,182.47** |

## Notes
- The remit-to account ending changes on every invoice, so it can't be used to confirm bank details.
- Round-amount invoices: I checked that the lines add up and the three-way match agrees.
