"""Phase 2 tests: the import is complete and every constraint in schema.sql rejects bad data.

Run from Kodes_Retail/ after schema.sql:  python -I Phase_2_Schema/tests/test_schema.py
Every write runs inside START TRANSACTION ... ROLLBACK, so the database is left unchanged.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MYSQL = r"C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe"
CNF = ROOT / "setup" / "kodes_dev.cnf"


def run(sql):
    p = subprocess.run([MYSQL, f"--defaults-extra-file={CNF}", "--default-character-set=utf8mb4", "-N", "-B", "kodes_retail", "-e", sql],
                       capture_output=True, text=True, encoding="utf-8")
    return p.returncode, p.stdout.strip(), p.stderr.strip()


# (name, query, expected single-value output)
VALUES = [
    ("country rows", "SELECT COUNT(*) FROM country", "43"),
    ("customer rows", "SELECT COUNT(*) FROM customer", "5924"),
    ("product rows", "SELECT COUNT(*) FROM product", "5130"),
    ("invoice rows", "SELECT COUNT(*) FROM invoice", "52961"),
    ("invoice_line rows (all CSV rows)", "SELECT COUNT(*) FROM invoice_line", "1048575"),
    ("invoice types", "SELECT GROUP_CONCAT(invoice_type, '=', n ORDER BY invoice_type) FROM "
     "(SELECT invoice_type, COUNT(*) n FROM invoice GROUP BY invoice_type) t",
     "Sale=41378,Return=8204,WriteOff=3373,Adjustment=6"),
    ("guest lines (blank Customer ID)", "SELECT COUNT(*) FROM invoice_line l JOIN invoice i USING (invoice_no) "
     "WHERE i.customer_id IS NULL", "236682"),
    ("service products", "SELECT COUNT(*) FROM product WHERE is_stock_item = 0", "26"),
    ("UK id", "SELECT country_id FROM country WHERE country_name = 'United Kingdom'", "41"),
    ("85048 list price", "SELECT unit_price FROM product WHERE stock_code = '85048'", "7.950"),
    ("21232 canonical name", "SELECT description FROM product WHERE stock_code = '21232'",
     "STRAWBERRY CERAMIC TRINKET BOX"),
    ("pound sign fixed", "SELECT description FROM product WHERE stock_code = '22016'",
     "Dotcomgiftshop Gift Voucher £100.00"),
    ("12417 home = Belgium", "SELECT c.country_name FROM customer JOIN country c USING (country_id) "
     "WHERE customer_id = 12417", "Belgium"),
    ("492807 earliest time", "SELECT invoice_date FROM invoice WHERE invoice_no = '492807'", "2009-12-20 12:28:00"),
    ("47503J merged", "SELECT COUNT(*) FROM product WHERE stock_code LIKE '47503J%'", "1"),
    ("opening stock", "SELECT COUNT(*) FROM product WHERE is_stock_item = 1 AND stock_qty <> 100", "0"),
    ("FK/CHECK count", "SELECT COUNT(*) FROM information_schema.TABLE_CONSTRAINTS "
     "WHERE TABLE_SCHEMA = 'kodes_retail' AND CONSTRAINT_TYPE IN ('FOREIGN KEY', 'CHECK')", "16"),  # 5 FK + 11 CHECK
]

# (name, statement, expected MySQL error code)
REJECTS = [
    ("negative list price", "INSERT INTO product (stock_code, unit_price) VALUES ('T1', -1)", 3819),
    ("negative stock", "INSERT INTO product (stock_code, stock_qty) VALUES ('T1', -5)", 3819),
    ("service item with stock", "INSERT INTO product (stock_code, stock_qty, is_stock_item) VALUES ('T1', 5, 0)", 3819),
    ("untrimmed stock code", "INSERT INTO product (stock_code) VALUES (' T1')", 3819),
    ("zero quantity", "INSERT INTO invoice_line VALUES ('489434', 99, '85048', 0, 1)", 3819),
    ("negative price on goods", "INSERT INTO invoice_line VALUES ('489434', 99, '85048', 1, -1)", 3819),
    ("line for unknown product", "INSERT INTO invoice_line VALUES ('489434', 99, 'NOPE', 1, 1)", 1452),
    ("line for unknown invoice", "INSERT INTO invoice_line VALUES ('999999', 1, '85048', 1, 1)", 1452),
    ("line_no 0", "INSERT INTO invoice_line VALUES ('489434', 0, '85048', 1, 1)", 3819),
    ("duplicate line key", "INSERT INTO invoice_line VALUES ('489434', 1, '85048', 1, 1)", 1062),
    ("invoice for unknown customer", "INSERT INTO invoice (invoice_no, customer_id, country_id) VALUES ('999999', 1, 41)", 1452),
    ("invoice for unknown country", "INSERT INTO invoice (invoice_no, country_id) VALUES ('999999', 999)", 1452),
    ("invoice without country", "INSERT INTO invoice (invoice_no, country_id) VALUES ('999999', NULL)", 1048),
    ("bad invoice number", "INSERT INTO invoice (invoice_no, country_id) VALUES ('X12345', 41)", 3819),
    ("C invoice typed as Sale", "INSERT INTO invoice (invoice_no, country_id, invoice_type) VALUES ('C999999', 41, 'Sale')", 3819),
    ("unknown invoice type", "INSERT INTO invoice (invoice_no, country_id, invoice_type) VALUES ('999999', 41, 'Refund')", 1265),
    ("unknown status", "UPDATE invoice SET status = 'Lost' WHERE invoice_no = '489434'", 1265),
    ("duplicate country", "INSERT INTO country (country_name) VALUES ('Germany')", 1062),
    ("blank country", "INSERT INTO country (country_name) VALUES ('  ')", 3819),
    ("customer id 0", "INSERT INTO customer VALUES (0, 41)", 3819),
    ("rename sold stock code", "UPDATE product SET stock_code = '85048X' WHERE stock_code = '85048'", 1451),
    ("delete sold product", "DELETE FROM product WHERE stock_code = '85048'", 1451),
    ("delete customer with invoices", "DELETE FROM customer WHERE customer_id = 13085", 1451),
    ("delete invoice with lines", "DELETE FROM invoice WHERE invoice_no = '489434'", 1451),
    ("delete used country", "DELETE FROM country WHERE country_id = 41", 1451),
]

# writes that must succeed, checked inside a rolled-back transaction (statement; check query; expected)
ACCEPTS = [
    ("defaults on new invoice",
     "INSERT INTO invoice (invoice_no, country_id) VALUES ('999999', 41)",
     "SELECT CONCAT(invoice_type, ',', status, ',', invoice_date IS NOT NULL, ',', customer_id IS NULL) "
     "FROM invoice WHERE invoice_no = '999999'", "Sale,Completed,1,1"),
    ("ON UPDATE CASCADE country id",
     "UPDATE country SET country_id = 99 WHERE country_id = 41",
     "SELECT (SELECT COUNT(*) FROM invoice WHERE country_id = 99) > 0 AND "
     "(SELECT COUNT(*) FROM invoice WHERE country_id = 41) = 0", "1"),
    ("ON UPDATE CASCADE invoice no",
     "UPDATE invoice SET invoice_no = '999999' WHERE invoice_no = '489434'",
     "SELECT COUNT(*) FROM invoice_line WHERE invoice_no = '999999'", "8"),
    ("bad-debt line may be negative",
     "INSERT INTO invoice_line VALUES ('A506401', 2, 'B', 1, -5)",
     "SELECT unit_price FROM invoice_line WHERE invoice_no = 'A506401' AND line_no = 2", "-5.000"),
]


def main():
    failed = 0

    def report(ok, name, detail=""):
        nonlocal failed
        failed += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {name}{'' if ok else '  -> ' + detail}")

    for name, sql, want in VALUES:
        rc, out, err = run(sql)
        report(rc == 0 and out == want, name, f"got {out or err!r}, want {want!r}")

    for name, sql, code in REJECTS:
        rc, out, err = run(f"START TRANSACTION; {sql}; ROLLBACK;")
        report(rc != 0 and f"ERROR {code}" in err, f"rejects: {name}", f"rc={rc} {err!r}, want error {code}")

    for name, sql, check, want in ACCEPTS:
        rc, out, err = run(f"START TRANSACTION; {sql}; {check}; ROLLBACK;")
        report(rc == 0 and out == want, f"accepts: {name}", f"got {out or err!r}, want {want!r}")

    total = len(VALUES) + len(REJECTS) + len(ACCEPTS)
    print(f"\n{total - failed}/{total} passed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
