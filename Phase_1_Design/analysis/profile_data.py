"""Phase 1 data profiling: counts, anomalies and functional-dependency checks on the raw CSV.
Run: python -I Phase_1_Design/analysis/profile_data.py  (from Kodes_Retail/)"""
import csv
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "dataset" / "online_retail_data(in).csv"

rows = []
with open(SRC, encoding="utf-8-sig", newline="") as f:
    for r in csv.DictReader(f):
        rows.append(r)

cols = ["Invoice", "StockCode", "Description", "Quantity", "InvoiceDate", "Price", "Customer ID", "Country"]
print("rows:", len(rows))
print("blank per column:", {c: sum(1 for r in rows if not r[c].strip()) for c in cols})

dupes = sum(n - 1 for n in Counter(tuple(r[c] for c in cols) for r in rows).values() if n > 1)
print("exact duplicate rows (extra copies):", dupes)

inv_prefix = Counter(r["Invoice"][0] if not r["Invoice"][0].isdigit() else "digit" for r in rows)
print("invoice prefix:", inv_prefix)

qty = [int(r["Quantity"]) for r in rows]
price = [float(r["Price"]) for r in rows]
print("qty<0:", sum(q < 0 for q in qty), "qty==0:", sum(q == 0 for q in qty))
print("price<0:", sum(p < 0 for p in price), "price==0:", sum(p == 0 for p in price))
print("neg qty on non-C invoices:", sum(1 for r, q in zip(rows, qty) if q < 0 and not r["Invoice"].startswith("C")))
print("pos qty on C invoices:", sum(1 for r, q in zip(rows, qty) if q > 0 and r["Invoice"].startswith("C")))

dates = [datetime.strptime(r["InvoiceDate"], "%m/%d/%Y %H:%M") for r in rows]
print("date range:", min(dates), max(dates))

def fd(lhs, rhs, norm=lambda v: v):
    """Count LHS values that map to more than one RHS value (FD violations)."""
    m = defaultdict(set)
    for r in rows:
        m[norm(r[lhs])].add(r[rhs] if isinstance(rhs, str) else tuple(r[c] for c in rhs))
    bad = {k: v for k, v in m.items() if len(v) > 1}
    return len(m), len(bad), list(bad.items())[:3]

print("distinct invoices / codes / customers / countries:",
      len({r["Invoice"] for r in rows}), len({r["StockCode"] for r in rows}),
      len({r["Customer ID"] for r in rows if r["Customer ID"]}), len({r["Country"] for r in rows}))
print("codes after trim+upper:", len({r["StockCode"].strip().upper() for r in rows}))
for lhs, rhs in [("Invoice", "InvoiceDate"), ("Invoice", "Customer ID"), ("Invoice", "Country"),
                 ("Customer ID", "Country"), ("StockCode", "Description"), ("StockCode", "Price")]:
    n, bad, ex = fd(lhs, rhs)
    print(f"FD {lhs} -> {rhs}: {n} keys, {bad} violate; e.g. {ex}")

blank_desc_codes = {r["StockCode"] for r in rows if not r["Description"].strip()}
print("codes with a blank description somewhere:", len(blank_desc_codes))
print("rows with blank customer:", sum(1 for r in rows if not r["Customer ID"]))
print("non-numeric stock codes (sample):",
      sorted({r["StockCode"] for r in rows if not r["StockCode"][:5].isdigit()})[:40])
print("countries:", sorted({r["Country"] for r in rows}))
last = rows[-1]["Invoice"]
print("last invoice:", last, "lines:", sum(1 for r in rows if r["Invoice"] == last))
# (Invoice, StockCode) is not unique -> a line number is needed for the line PK
pair = Counter((r["Invoice"], r["StockCode"]) for r in rows)
print("(Invoice,StockCode) pairs repeated:", sum(1 for n in pair.values() if n > 1))

# --- invoice-level checks behind report chapters 2-3 ---
inv = defaultdict(list)
for r, q, p, d in zip(rows, qty, price, dates):
    inv[r["Invoice"]].append((q, p, d, r["Customer ID"]))

def kind(no):
    if no[0] in "CA":
        return {"C": "Return", "A": "Adjustment"}[no[0]]
    return "WriteOff" if all(q < 0 for q, *_ in inv[no]) else "Sale"

types = {no: kind(no) for no in inv}
assert sum(Counter(types.values()).values()) == len(inv)
print("invoices per type:", Counter(types.values()))
print("lines per type:", Counter(types[r["Invoice"]] for r in rows))
wo = [x for no, v in inv.items() if types[no] == "WriteOff" for x in v]
print("write-off lines with a price / a customer:", sum(p != 0 for _, p, _, _ in wo), sum(bool(c) for *_, c in wo))
print("adjustment prices:", sorted(x[1] for no, v in inv.items() if types[no] == "Adjustment" for x in v))
print("price-0 lines per type:", Counter(types[r["Invoice"]] for r, p in zip(rows, price) if p == 0))
print("price-0 sale lines without customer:",
      sum(1 for r, p in zip(rows, price) if p == 0 and types[r["Invoice"]] == "Sale" and not r["Customer ID"]))
print("timestamp gap in minutes, split invoices:", Counter(
    (max(x[2] for x in v) - min(x[2] for x in v)).seconds // 60 for v in inv.values() if len({x[2] for x in v}) > 1))
print("average lines per invoice:", round(len(rows) / len(inv), 1))
cc = defaultdict(set)
for r in rows:
    if r["Customer ID"]:
        cc[r["Customer ID"]].add(r["Country"])
print("customers with >1 country:", sum(len(v) > 1 for v in cc.values()))
home = defaultdict(set)
for r in rows:
    if r["Customer ID"] == "12417":
        home[r["Country"]].add(r["Invoice"])
print("customer 12417 invoices per country:", {k: len(v) for k, v in home.items()})
for label, norm in [("raw codes", str), ("cleaned codes", lambda c: c.strip().upper())]:
    names, prices = defaultdict(set), defaultdict(set)
    for r in rows:
        if r["Description"].strip():
            names[norm(r["StockCode"])].add(" ".join(r["Description"].split()))
        prices[norm(r["StockCode"])].add(float(r["Price"]))
    print(f"{label}: >1 non-blank description {sum(len(v) > 1 for v in names.values())}, "
          f">1 price {sum(len(v) > 1 for v in prices.values())}")
