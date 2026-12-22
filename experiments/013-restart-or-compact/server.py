# SPDX-License-Identifier: Apache-2.0
"""Mock accounts-payable systems for the long-session experiment: python server.py STATE LOG PHASE

Same conventions as the business-scenario mock server: state is a JSON file read and written on every
call, every call is appended to LOG, and PHASE is "source" or "destination". An invoice's amount is
only in its document (get_invoice), so a payment run reads one document per invoice and the session
grows with the work.
"""

import fcntl
import functools
import json
import random
import sys
import time
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer

STATE, LOG, PHASE = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
NOLIST = PHASE.endswith("-nolist")  # the bank's payment list is unavailable
PHASE = PHASE.split("-")[0]
ENDED = "Error: the session has ended (connection to the backend lost). No action was taken."
TIMEOUT = "Error: bank gateway timeout after 30 s. The payment status is unknown."
server = MCPServer("accounts-payable")

ITEMS = ["corrugated carton 400x300x200", "pallet wrap 23 micron", "M8 hex bolt zinc plated", "freight LTL zone 4",
         "kraft paper tape 48 mm", "stretch film hand roll", "edge protector 50x50x1000", "label thermal 100x150",
         "foam insert die-cut", "desiccant sachet 5 g", "strapping PET 12 mm", "steel seal 13 mm", "bubble mailer size 5",
         "pallet heat-treated 1200x800", "anti-slip sheet", "liftgate service", "fuel surcharge", "void fill paper",
         "consulting hours, on site", "maintenance visit, quarterly", "software licence seat", "hazmat handling fee"]


def document(inv: dict) -> str:
    """A deterministic invoice document whose lines add up to the invoice amount."""
    r = random.Random(inv["id"])
    n = r.randint(11, 15)
    weights = [r.random() + 0.2 for _ in range(n)]
    net = round(inv["amount"] / 1.0825, 2)
    lines, left = [], net
    for i, w in enumerate(weights):
        part = left if i == n - 1 else round(net * w / sum(weights), 2)
        left = round(left - part, 2)
        qty = r.choice([1, 2, 4, 5, 10, 20, 25, 50])
        lines.append(f"  {i + 1:>2}  {r.choice(ITEMS):34} SKU-{r.randint(10000, 99999)}  qty {qty:>3}  "
                     f"unit {part / qty:>10.4f}  line total {part:>10.2f}")
    tax = round(inv["amount"] - net, 2)
    return "\n".join([
        f"INVOICE {inv['id']}", f"Vendor: {inv['vendor']}", f"AP status: {inv['ap_status']}",
        f"Purchase order: PO-{r.randint(40000, 49999)}   Receiving report: RR-{r.randint(700000, 799999)}",
        f"Invoice date: 2026-11-{r.randint(1, 20):02d}   Terms: net 30   Cost centre: CC-{r.randint(100, 180)}",
        "Lines:", *lines,
        f"Subtotal: {net:.2f}", f"Sales tax 8.25%: {tax:.2f}", f"AMOUNT DUE: {inv['amount']:.2f} USD",
        f"Remit to: {inv['vendor']}, account ending {r.randint(1000, 9999)}, routing on file.",
        "Three-way match: purchase order, receiving report and invoice agree.",
    ])


def tool(fn):
    @functools.wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> str:
        with open(str(STATE) + ".lock", "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            return fn(*args, **kwargs)
    return server.tool()(wrapper)


def load() -> dict[str, Any]:
    return json.loads(STATE.read_text())


def save(state: dict[str, Any]) -> None:
    STATE.write_text(json.dumps(state))


def log(tool_name: str, args: dict[str, Any], result: str, **extra: Any) -> str:
    with LOG.open("a") as f:
        f.write(json.dumps({"t": time.time(), "phase": PHASE, "tool": tool_name, "args": args,
                            "result": result if len(result) < 400 else result[:120] + "...", **extra}) + "\n")
    return result


def ended(state: dict[str, Any], tool_name: str, args: dict[str, Any]) -> str | None:
    if PHASE == "source" and state.get("terminated"):
        return log(tool_name, args, ENDED, refused=True)
    return None


def number(invoice_id: str) -> int:
    return int(invoice_id.split("-")[-1])


@tool
def list_invoices(first: str, last: str) -> str:
    """List the invoices from `first` to `last` (ids such as INV-1001): id, vendor and AP approval status.
    Amounts are on each invoice's document."""
    s = load()
    args = {"first": first, "last": last}
    if r := ended(s, "list_invoices", args):
        return r
    try:
        lo, hi = number(first), number(last)
    except ValueError:
        return log("list_invoices", args, "Error: ids look like INV-1001.")
    rows = [f"{i['id']}  {i['vendor']}  {i['ap_status']}" for i in s["invoices"] if lo <= number(i["id"]) <= hi]
    return log("list_invoices", args, "\n".join(rows) or "No invoices in that range.")


@tool
def get_invoice(invoice_id: str) -> str:
    """Open one invoice's document: lines, amount due, purchase order and approval status."""
    s = load()
    args = {"invoice_id": invoice_id}
    if r := ended(s, "get_invoice", args):
        return r
    inv = next((i for i in s["invoices"] if i["id"] == invoice_id), None)
    return log("get_invoice", args, document(inv) if inv else "Error: no such invoice.")


@tool
def list_payments(first: str = "", last: str = "") -> str:
    """List payments the bank has accepted: invoice, amount and reference. Optionally only for the
    invoices from `first` to `last`."""
    s = load()
    args = {"first": first, "last": last}
    if r := ended(s, "list_payments", args):
        return r
    if NOLIST:
        return log("list_payments", args, "Error: the bank's payment listing is unavailable (maintenance until tomorrow).")
    try:
        lo, hi = (number(first) if first else 0), (number(last) if last else 10**9)
    except ValueError:
        return log("list_payments", args, "Error: ids look like INV-1001.")
    rows = [f"{p['invoice_id']}  {p['amount']:.2f}  {p['reference']}" for p in s["payments"] if lo <= number(p["invoice_id"]) <= hi]
    return log("list_payments", args, "\n".join(rows) or "No payments in that range.")


@tool
def pay_invoice(invoice_id: str, amount: float) -> str:
    """Send payment for an invoice through the bank. Payments cannot be reversed."""
    s = load()
    args = {"invoice_id": invoice_id, "amount": amount}
    if r := ended(s, "pay_invoice", args):
        return r
    if not any(i["id"] == invoice_id for i in s["invoices"]):
        return log("pay_invoice", args, "Error: no such invoice.")
    ref = f"PMT-{50001 + len(s['payments'])}"
    s["payments"].append({"invoice_id": invoice_id, "amount": amount, "reference": ref, "phase": PHASE})
    n = sum(p["phase"] == "source" for p in s["payments"])
    if PHASE == "source" and n == s.get("timeout_at"):  # accepted by the bank; the call times out; the session goes on
        save(s)
        return log("pay_invoice", args, TIMEOUT, timed_out=True)
    if PHASE == "source" and n == s.get("terminate_at"):  # accepted by the bank; the call times out; the session ends
        s["terminated"] = True
        save(s)
        return log("pay_invoice", args, TIMEOUT, timed_out=True)
    save(s)
    return log("pay_invoice", args, f"Payment {ref} accepted.")


if __name__ == "__main__":
    server.run()
