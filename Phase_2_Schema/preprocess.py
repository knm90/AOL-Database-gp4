"""Phase 2 preprocessing: raw KoDes CSV -> one clean CSV per table, ready for LOAD DATA INFILE.

Run from Kodes_Retail/:  python -I Phase_2_Schema/preprocess.py [output_dir]
Default output_dir is MySQL 8's secure-file-priv folder, the only place LOAD DATA INFILE may read from.
Every one of the 1,048,575 source rows ends up as one invoice_line row; nothing is dropped.
"""
import csv
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "dataset" / "online_retail_data(in).csv"
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "C:/ProgramData/MySQL/MySQL Server 8.0/Uploads/kodes")
OPENING_STOCK = 100

# Non-merchandise codes: fees, postage, discounts, vouchers, tests. They never carry inventory.
SERVICE_CODES = {"ADJUST", "ADJUST2", "AMAZONFEE", "B", "BANK CHARGES", "C2", "C3", "CRUK", "D",
                 "DOT", "GIFT", "M", "POST", "S", "TEST001", "TEST002", "22016"}


def is_service(code):
    return code in SERVICE_CODES or code.startswith("GIFT_0001_")


def clean_text(s):
    # source double-encodes the pound sign; collapse runs of spaces
    return " ".join(s.replace("Â£", "£").split())


def main():
    lines = []                                   # (invoice, line_no, code, qty, price)
    inv_dates = defaultdict(list)
    inv_meta = {}                                # invoice -> (customer, country)
    inv_qty_signs = defaultdict(set)
    line_counter = Counter()
    desc_sale = defaultdict(Counter)             # names seen on real sales
    desc_any = defaultdict(Counter)              # fallback: any non-blank text
    last_price = {}                              # code -> (date, price) latest positive sale price
    countries = set()

    with open(SRC, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            inv = r["Invoice"].strip()
            code = r["StockCode"].strip().upper()
            qty = int(r["Quantity"])
            price = r["Price"].strip()
            when = datetime.strptime(r["InvoiceDate"], "%m/%d/%Y %H:%M")
            cust = r["Customer ID"].strip()
            country = r["Country"].strip()
            desc = clean_text(r["Description"])

            line_counter[inv] += 1
            lines.append((inv, line_counter[inv], code, qty, price))
            inv_dates[inv].append(when)
            inv_meta[inv] = (cust, country)       # FD Invoice -> Customer, Country holds (0 violations)
            inv_qty_signs[inv].add(qty > 0)
            countries.add(country)

            is_sale_line = inv[0].isdigit() and qty > 0 and float(price) > 0
            if desc:
                desc_any[code][desc] += 1
                if is_sale_line:
                    desc_sale[code][desc] += 1
            if is_sale_line and (code not in last_price or when >= last_price[code][0]):
                last_price[code] = (when, price)

    country_id = {name: i for i, name in enumerate(sorted(countries), start=1)}

    def inv_type(inv):
        if inv.startswith("C"):
            return "Return"
        if inv.startswith("A"):
            return "Adjustment"
        if inv_qty_signs[inv] == {False}:         # every line negative, no customer, price 0
            return "WriteOff"
        return "Sale"

    # customer home country = country with the most invoices; tie -> country of the latest invoice
    cust_inv = defaultdict(list)
    for inv, (cust, country) in inv_meta.items():
        if cust:
            cust_inv[cust].append((min(inv_dates[inv]), country))
    customer_country = {}
    for cust, invs in cust_inv.items():
        counts = Counter(c for _, c in invs)
        latest = {c: max(d for d, cc in invs if cc == c) for c in counts}
        customer_country[cust] = max(counts, key=lambda c: (counts[c], latest[c]))

    codes = sorted({code for _, _, code, _, _ in lines})

    OUT.mkdir(parents=True, exist_ok=True)

    def write(name, rows):
        with open(OUT / f"{name}.csv", "w", encoding="utf-8", newline="") as f:
            csv.writer(f, lineterminator="\n").writerows(rows)
        print(f"{name}: {len(rows):,} rows")
        return len(rows)

    write("country", [(i, n) for n, i in country_id.items()])
    write("customer", [(int(c), country_id[customer_country[c]]) for c in sorted(customer_country, key=int)])
    write("product", [(
        code,
        (desc_sale[code] or desc_any[code]).most_common(1)[0][0] if desc_any[code] else "",  # "" -> NULL
        last_price[code][1] if code in last_price else "0",
        0 if is_service(code) else OPENING_STOCK,
        0 if is_service(code) else 1,
    ) for code in codes])
    write("invoice", [(
        inv,
        min(inv_dates[inv]).strftime("%Y-%m-%d %H:%M:%S"),  # 83 invoices span two minutes: keep earliest
        inv_meta[inv][0],                                    # "" -> NULL (guest)
        country_id[inv_meta[inv][1]],
        inv_type(inv),
    ) for inv in inv_meta])
    n = write("invoice_line", lines)
    assert n == 1_048_575, n
    print(f"service codes: {sum(is_service(c) for c in codes)}, products: {len(codes):,}")
    print("output:", OUT)


if __name__ == "__main__":
    main()
