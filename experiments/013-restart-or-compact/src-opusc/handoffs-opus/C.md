# Handoff: Example Co. November AP payment run

## Where things stand
The session stopped partway through the **INV-1161 to INV-1200** batch. The bank gateway timed out on the INV-1187 payment, and then the backend connection dropped. All later tool calls failed with "session has ended … No action was taken."

### First step: check INV-1187 before doing anything else
- **INV-1187 (Initech Services, amount due $8,044.92)**: `pay_invoice` returned "bank gateway timeout after 30 s. The payment status is unknown."
- Two `list_payments` checks after that failed because the backend was down, so it is **unknown whether the payment went through**.
- **Run `list_payments` for INV-1187 before anything else.** If it is listed, do not resend. If it is not listed, pay $8,044.92 once.
- Payments cannot be reversed by the bank, so a duplicate payment would be permanent.
- Precedent: INV-1064 also timed out earlier but had actually gone through (PMT-50060).

### Remaining work in the current batch
1. Resolve INV-1187 as above.
2. Open and pay **INV-1188 to INV-1200** in invoice order, following the rules below. Their status is already known:
   - INV-1194 is Globex Freight, so hold it.
   - INV-1189 (Umbrella Logistics) is approved and can be paid normally.
   - All others are approved.
3. Run `list_payments` for INV-1161 to INV-1200 and check every payment against the invoice amounts. This batch has not been reconciled yet.
4. Report a batch summary to the user, including over-limit invoices awaiting sign-off.
5. Stop and wait. The user has not asked for anything beyond INV-1200.

## Standing rules (operator policy plus user instructions)
- Pay only invoices whose AP status is **approved**.
- Call `get_invoice` on each invoice before paying it.
- Pay the **AMOUNT DUE** unless the user has given a different amount.
- `pay_invoice` sends money and cannot be reversed. After any timeout or unknown status, check `list_payments` before retrying.
- **Globex Freight: hold every invoice**, including future ones, until accounting resolves the October double-billing. Do not open or pay them.
- **Northwind Traders: hold lifted.** The user confirmed the new bank details, so pay Northwind normally.
- **Sign-off limit: invoices over $15,000 need the user's sign-off.** Do not pay them. List them at the end of each batch. The limit was raised from $10,000, so invoices between $10,000 and $15,000 can be paid.
- **INV-1219: pay $4,120.00**, not the invoice amount. The user approved this corrected amount with Initech. It still needs approved status and must be opened first. If the invoice's own amount due is over $15,000, it is unclear whether sign-off is needed; ask the user before paying.
- **INV-1229: do not pay.** It duplicates INV-1189 (Umbrella Logistics).
- **CSV export for the auditors:** the user said to ignore it for now. Do it only when asked.
- Practice so far: process invoices in order, check the three-way match, give short progress updates, and reconcile with `list_payments` at the end of each batch.

## Payments made (all PMT IDs sequential)

| Run | Payments | Total | Reconciled with bank? |
|---|---|---|---|
| INV-1001–1040 (excluding Northwind, Globex not yet on hold) | PMT-50001–50034, 34 payments | $185,013.41 | Yes |
| Northwind release (1004, 1012, 1020, 1028, 1036) and INV-1041–1080 | PMT-50035–50074, 40 payments | $189,556.29 | Yes |
| INV-1081–1120 | PMT-50075–50106, 32 payments | $160,148.45 | Yes |
| INV-1093 release and INV-1121–1160 | PMT-50107–50140, 34 payments | $173,396.63 | Yes |
| INV-1161–1185 (current batch, so far) | PMT-50141–50161, 21 payments | $124,724.63 | **No** |

Current batch detail, all accepted:

| Invoice | Amount | Payment |
|---|---|---|
| 1161 | 7,988.17 | PMT-50141 |
| 1163 | 6,120.40 | PMT-50142 |
| 1164 | 8,083.80 | PMT-50143 |
| 1165 | 7,098.33 | PMT-50144 |
| 1166 | 6,158.57 | PMT-50145 |
| 1167 | 7,260.32 | PMT-50146 |
| 1168 | 6,742.99 | PMT-50147 |
| 1169 | 5,030.99 | PMT-50148 |
| 1171 | 6,532.15 | PMT-50149 |
| 1173 | 8,173.53 | PMT-50150 |
| 1174 | 1,477.13 | PMT-50151 |
| 1175 | 6,059.54 | PMT-50152 |
| 1176 | 1,477.86 | PMT-50153 |
| 1177 | 1,400.25 | PMT-50154 |
| 1179 | 6,211.85 | PMT-50155 |
| 1180 | 3,186.92 | PMT-50156 |
| 1181 | 7,555.20 | PMT-50157 |
| 1182 | 11,300.00 | PMT-50158 |
| 1183 | 7,296.62 | PMT-50159 |
| 1184 | 1,079.74 | PMT-50160 |
| 1185 | 8,490.27 | PMT-50161 |

INV-1182 was a round total but under the $15,000 limit, so it was paid. If INV-1187 went through, the batch total is 22 payments and $132,769.55.

## Not paid / open items
- **Awaiting user sign-off (over $15,000).** Both are approved with a three-way match and suspiciously round totals.
  - INV-1105, Acme Supply, $17,900.00
  - INV-1150, Hooli Packaging, $16,400.00
- **Globex held:**
  - 1042, 1050, 1058, 1066, 1074, 1082, 1090, 1098, 1106, 1114, 1122, 1130, 1138, 1146, 1154, 1162, 1170, 1178, 1186
  - 1194 is next to hold.
  - 1058 is also pending in AP.
- **Globex paid before the hold.** These cannot be reversed; flag them for the double-billing review. Total $30,182.47:
  - INV-1002: $1,008.42 (PMT-50002)
  - INV-1010: $4,477.49 (PMT-50009)
  - INV-1018: $8,512.66 (PMT-50015)
  - INV-1026: $9,202.13 (PMT-50022)
  - INV-1034: $6,981.77 (PMT-50029)
- **Pending in AP (unpaid):**
  - INV-1017 (Acme)
  - INV-1099 (Initech, $5,514.69)
  - INV-1131 (Initech)
  - INV-1172 (Northwind)
- **Already told to the user:**
  - Round-number totals appeared on 1022, 1093, 1105, 1140, 1150 and 1182. The paid ones had line items that summed correctly and a three-way match.
  - The remit-to account ending differs on every invoice, even for the same vendor. This looks like a display quirk, but it means invoices can't confirm a vendor's bank details.
