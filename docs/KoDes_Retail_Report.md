# KoDes Retail: Relational Database Design Report

**Project:** Database overhaul for KoDes Retail
**DBMS:** MySQL 8.0 · **ERD tool:** MySQL Workbench 8.0 (EER diagram, Crow's Foot notation)
**Source data:** `dataset/online_retail_data(in).csv`

| File | Purpose |
|---|---|
| `Phase_1_Design/analysis/profile_data.py` | Reproduces the dataset figures in Chapters 1–3 (`python -I Phase_1_Design/analysis/profile_data.py`) |
| `Phase_1_Design/erd/kodes_model.sql` | Logical model (CREATE TABLE statements) that the diagram is generated from |
| `Phase_1_Design/erd/kodes_erd.mwb` | MySQL Workbench model (open it to edit the diagram) |
| `Phase_1_Design/erd/kodes_erd.png` | Exported ERD image |

---

## Chapter 1: Case Description and Performance Problems

KoDes Retail is an Indonesian retailer of all-occasion gifts. The data contains 43 country values, two of which (`Unspecified`, `European Community`) are not countries. For several years it has kept its business data by exporting every transaction into a single CSV file. Each row of that file is one product line of one invoice, and invoice, customer, country and product data are repeated on every line.

The file now holds **1,048,575 lines** covering **52,961 invoices** between **1 Dec 2009 and 4 Dec 2011**. Its size and flat structure cause these problems:

| Problem | Cause in the flat file |
|---|---|
| **Slow reports** | Every report (sales per country, best customers, product performance) must scan and re-group about one million text rows. There are no keys or indexes and no pre-separated entities. |
| **Inconsistent data** | The same fact is typed many times, and the copies drift apart: 1,176 products appear with more than one (non-blank) description, and 83 invoices carry two different timestamps. |
| **Costly updates** | Renaming one product means editing every line it was ever sold on (up to thousands of rows). A missed row leaves the data contradictory. |
| **No integrity rules** | Nothing stops a negative price, a missing customer, a misspelled country or a duplicated line. |
| **File limit reached** | 1,048,575 data rows + 1 header = 1,048,576, exactly Excel's maximum row count. The export was therefore probably cut off at that limit, although the file itself cannot prove it. A spreadsheet has no room for any further rows. |

**Objective:** replace the flat file with a normalized (3NF) relational database in MySQL that enforces integrity with keys and constraints, stores each fact once, and answers business queries efficiently.

---

## Chapter 2: Sample Data in Un-normalized Form (UNF)

### 2.1 Source columns

| Column | Meaning | Example |
|---|---|---|
| `Invoice` | Invoice number. Prefix `C` = cancellation/return, `A` = accounting adjustment | `489434`, `C527339`, `A506401` |
| `StockCode` | Product code | `85048` |
| `Description` | Product name, or a free-text note | `15CM CHRISTMAS GLASS BALL 20 LIGHTS` |
| `Quantity` | Units on the line, negative for returns and write-offs | `12`, `-96` |
| `InvoiceDate` | Date and time of the invoice (`M/D/YYYY H:MM`) | `12/1/2009 7:45` |
| `Price` | Unit price charged on this line (the file states no currency; the project brief uses `$`, while voucher names use `£`) | `6.95` |
| `Customer ID` | Customer number, blank for guest/unknown buyers | `13085` |
| `Country` | Country the order belongs to | `United Kingdom` |

### 2.2 Dataset profile

| Measure | Value |
|---|---|
| Lines (rows) | 1,048,575 |
| Distinct invoices | 52,961 (41,378 sales · 8,204 returns `C` · 3,373 stock write-offs · 6 adjustments `A`) |
| Distinct stock codes | 5,304 as typed → **5,130** after trimming spaces and upper-casing |
| Distinct customers | 5,924 (+ 236,682 lines with no customer, 22.6 %) |
| Distinct countries | 43 |
| Date range | 2009-12-01 07:45 → 2011-12-04 13:15 |

### 2.3 Sample rows (as found in the CSV)

| Invoice | StockCode | Description | Qty | InvoiceDate | Price | Customer ID | Country |
|---|---|---|---|---|---|---|---|
| 489434 | 85048 | 15CM CHRISTMAS GLASS BALL 20 LIGHTS | 12 | 12/1/2009 7:45 | 6.95 | 13085 | United Kingdom |
| 489434 | 79323P | PINK CHERRY LIGHTS | 12 | 12/1/2009 7:45 | 6.75 | 13085 | United Kingdom |
| 489434 | 79323W | ␣WHITE CHERRY LIGHTS | 12 | 12/1/2009 7:45 | 6.75 | 13085 | United Kingdom |
| 489434 | 21232 | STRAWBERRY CERAMIC TRINKET BOX | 24 | 12/1/2009 7:45 | 1.25 | 13085 | United Kingdom |
| 489464 | 21733 | 85123a mixed | -96 | 12/1/2009 10:52 | 0 | | United Kingdom |
| 489525 | 85226C | BLUE PULL BACK RACING CAR | 1 | 12/1/2009 11:49 | 0.55 | | United Kingdom |
| 489525 | 85227 | SET/6 3D KIT CARDS FOR KIDS | 1 | 12/1/2009 11:49 | 0.85 | | United Kingdom |
| A506401 | B | Adjust bad debt | 1 | 4/29/2010 13:36 | -53594.36 | | United Kingdom |
| C527339 | M | Manual | -1 | 10/15/2010 15:35 | 830.12 | 13085 | United Kingdom |

(␣ marks a leading space that exists in the source. Excerpt: invoice 489434 has 8 lines, of which lines 1, 2, 3 and 5 are used in the examples of Chapters 2–4.)

### 2.4 The data in UNF

Viewed as business documents, the file is a set of invoices, each with a **repeating group** of product lines:

```
INVOICE ( Invoice, InvoiceDate, CustomerID, Country,
          { StockCode, Description, Quantity, Price } )      ← repeating group
```

| Invoice | InvoiceDate | Customer ID | Country | StockCode | Description | Qty | Price |
|---|---|---|---|---|---|---|---|
| 489434 | 12/1/2009 7:45 | 13085 | United Kingdom | 85048<br>79323P<br>79323W<br>21232 | 15CM CHRISTMAS GLASS BALL 20 LIGHTS<br>PINK CHERRY LIGHTS<br>WHITE CHERRY LIGHTS<br>STRAWBERRY CERAMIC TRINKET BOX | 12<br>12<br>12<br>24 | 6.95<br>6.75<br>6.75<br>1.25 |
| 489525 | 12/1/2009 11:49 | | United Kingdom | 85226C<br>85227 | BLUE PULL BACK RACING CAR<br>SET/6 3D KIT CARDS FOR KIDS | 1<br>1 | 0.55<br>0.85 |
| C527339 | 10/15/2010 15:35 | 13085 | United Kingdom | M | Manual | -1 | 830.12 |

The table is un-normalized: one invoice cell holds several product values, so the data cannot be keyed or queried line by line.

---

## Chapter 3: Anomalies and Functional Dependencies

### 3.1 Modification anomalies of the flat file

| Anomaly | Example from KoDes data |
|---|---|
| **Insertion** | A new product (or a new country) cannot be recorded until someone buys it, because every row must be an invoice line. A customer cannot be registered before their first order. |
| **Update** | Renaming product `21232` means changing every line it appears on. This already went wrong: the same code is recorded as both *STRAWBERRY CERAMIC TRINKET BOX* and *…TRINKET POT*. |
| **Deletion** | Deleting the only invoice that sold a product also deletes the only record that the product and its description exist. Deleting customer 13085's invoices loses the customer completely. |
| **Redundancy** | Invoice date, customer and country are stored once per *line* (about 20 times per invoice on average) instead of once per invoice. |

### 3.2 Data-quality anomalies found by profiling

| # | Finding | Rows / keys affected | Design response |
|---|---|---|---|
| 1 | Missing `Customer ID` | 236,682 lines | `invoice.customer_id` is **nullable** (guest sale); the order is kept |
| 2 | Missing `Description` | 4,372 lines | `product.description` nullable; filled from the code's most frequent name |
| 3 | Same code, several non-blank descriptions | 1,176 of 5,130 cleaned codes (2,834 of 5,304 raw codes if blanks and spacing differences are counted) | one canonical description per product (most frequent non-blank) |
| 4 | Code spelled with spaces or lower case (`'47503J '`, `15056bl`) | 5,304 → 5,130 codes | codes trimmed and upper-cased before loading |
| 5 | Same invoice, two timestamps (e.g. 492807) | 83 invoices: 80 are one minute apart, the others 2, 4 and 9 minutes | invoice date = earliest timestamp |
| 6 | Same customer, different countries (e.g. 12417: Spain and Belgium) | 13 customers | country is stored **per invoice** (ship-to); the customer keeps a home country |
| 7 | Returns: `C` invoices; every line is negative except one | 8,204 invoices / 19,261 lines | `invoice_type = 'Return'` |
| 8 | No prefix, all lines negative, price 0, no customer, notes such as *damaged* or *missing* (most have no note); interpreted as stock write-offs | 3,373 invoices / 3,437 lines | `invoice_type = 'WriteOff'` |
| 9 | Accounting adjustments `A…` (bad-debt, code `B`) | 6 invoices: 5 with a negative price, 1 positive (A563185) | `invoice_type = 'Adjustment'` |
| 10 | Non-merchandise codes (`POST`, `DOT`, `M`, `BANK CHARGES`, `AMAZONFEE`, `B`, …) | 26 codes | `product.is_stock_item = 0`, so they never affect inventory |
| 11 | Price 0 | 6,166 lines: 3,437 on write-offs, 2,729 on invoices typed as sales | allowed. 2,658 of the 2,729 have no customer and may be stock corrections rather than real sales; they add nothing to revenue but do count as `Sale` lines |
| 12 | Exact duplicate lines | 34,150 extra copies | kept; each line gets its own `line_no` |
| 13 | Same product twice in one invoice | 42,240 (invoice, code) pairs | `(invoice_no, stock_code)` cannot be the key, so a `line_no` is added |
| 14 | Row count equals Excel's limit, so later rows are probably missing | last invoice in the file: 580502 | documented; imported as-is |

All 1,048,575 rows are kept. Irregular rows are modelled (invoice type, nullable customer, service-item flag) instead of deleted.

### 3.3 Functional dependencies

Verified against the full dataset (`Phase_1_Design/analysis/profile_data.py`):

| FD | Holds? | Consequence |
|---|---|---|
| `Invoice → CustomerID` | Yes (0 violations) | invoice-level attribute |
| `Invoice → Country` | Yes (0 violations) | invoice-level attribute |
| `Invoice → InvoiceDate` | Yes once the 83 timestamp differences are resolved | invoice-level attribute |
| `CustomerID → Country` | **No** (13 customers) | Country cannot be moved to customer only; the order's country belongs to the invoice |
| `StockCode → Description` | Yes once each code gets one canonical name | product-level attribute |
| `StockCode → Price` | **No** (4,702 codes have several prices) | the charged price belongs to the **line**; the product keeps a current list price |
| `Country (name) → CountryID` | Yes (new surrogate) | lookup table |
| `{Invoice, LineNo} → StockCode, Quantity, Price` | Yes | key of a line |

---

## Chapter 4: Normalization, Step by Step

### 4.1 UNF → 1NF: remove the repeating group

**Rule:** every cell holds one atomic value, and every row is identified by a key.

Each product line becomes its own row. `(Invoice, StockCode)` is not unique (42,240 repeats), so the line's position in the invoice, **LineNo**, is added. Text values are cleaned so that they are atomic and consistent (codes trimmed and upper-cased, dates parsed to `DATETIME`).

```
SALES_1NF ( Invoice, LineNo, InvoiceDate, CustomerID, Country,
            StockCode, Description, Quantity, Price )
PK = (Invoice, LineNo)
```

| <u>Invoice</u> | <u>LineNo</u> | InvoiceDate | CustomerID | Country | StockCode | Description | Qty | Price |
|---|---|---|---|---|---|---|---|---|
| 489434 | 1 | 2009-12-01 07:45 | 13085 | United Kingdom | 85048 | 15CM CHRISTMAS GLASS BALL 20 LIGHTS | 12 | 6.95 |
| 489434 | 2 | 2009-12-01 07:45 | 13085 | United Kingdom | 79323P | PINK CHERRY LIGHTS | 12 | 6.75 |
| 489434 | 3 | 2009-12-01 07:45 | 13085 | United Kingdom | 79323W | WHITE CHERRY LIGHTS | 12 | 6.75 |
| 489434 | 5 | 2009-12-01 07:45 | 13085 | United Kingdom | 21232 | STRAWBERRY CERAMIC TRINKET BOX | 24 | 1.25 |
| 489525 | 1 | 2009-12-01 11:49 | NULL | United Kingdom | 85226C | BLUE PULL BACK RACING CAR | 1 | 0.55 |
| 489525 | 2 | 2009-12-01 11:49 | NULL | United Kingdom | 85227 | SET/6 3D KIT CARDS FOR KIDS | 1 | 0.85 |
| C527339 | 1 | 2010-10-15 15:35 | 13085 | United Kingdom | M | Manual | -1 | 830.12 |

The table is in 1NF, but invoice and product facts are still repeated on every line.

### 4.2 1NF → 2NF: remove partial dependencies

**Rule:** every non-key attribute depends on the *whole* primary key `(Invoice, LineNo)`.

| Attribute | Depends on | Type |
|---|---|---|
| InvoiceDate, CustomerID, Country | `Invoice` only | **partial**, so move to INVOICE |
| StockCode, Quantity, Price | `(Invoice, LineNo)` | full |
| Description | `StockCode` (a non-key) | transitive (handled in 3NF) |

```
INVOICE_2NF      ( Invoice, InvoiceDate, CustomerID, Country )            PK = Invoice
INVOICE_LINE_2NF ( Invoice, LineNo, StockCode, Description, Quantity, Price )
                   PK = (Invoice, LineNo), FK Invoice → INVOICE_2NF
```

**INVOICE_2NF**

| <u>Invoice</u> | InvoiceDate | CustomerID | Country |
|---|---|---|---|
| 489434 | 2009-12-01 07:45 | 13085 | United Kingdom |
| 489525 | 2009-12-01 11:49 | NULL | United Kingdom |
| C527339 | 2010-10-15 15:35 | 13085 | United Kingdom |

**INVOICE_LINE_2NF**

| <u>Invoice</u> | <u>LineNo</u> | StockCode | Description | Qty | Price |
|---|---|---|---|---|---|
| 489434 | 1 | 85048 | 15CM CHRISTMAS GLASS BALL 20 LIGHTS | 12 | 6.95 |
| 489434 | 2 | 79323P | PINK CHERRY LIGHTS | 12 | 6.75 |
| 489434 | 3 | 79323W | WHITE CHERRY LIGHTS | 12 | 6.75 |
| 489434 | 5 | 21232 | STRAWBERRY CERAMIC TRINKET BOX | 24 | 1.25 |
| 489525 | 1 | 85226C | BLUE PULL BACK RACING CAR | 1 | 0.55 |
| 489525 | 2 | 85227 | SET/6 3D KIT CARDS FOR KIDS | 1 | 0.85 |
| C527339 | 1 | M | Manual | -1 | 830.12 |

### 4.3 2NF → 3NF: remove transitive dependencies

**Rule:** no non-key attribute depends on another non-key attribute.

| Transitive dependency | Resolution |
|---|---|
| `(Invoice, LineNo) → StockCode → Description` | new table **PRODUCT** (StockCode, Description). The line keeps only StockCode (FK). |
| Country name repeated as free text on every invoice | new lookup **COUNTRY** (CountryID, CountryName). Each spelling is stored once and referenced by ID. |
| Customers exist only as an ID on invoices; home country is added, derived from their invoices at import | new table **CUSTOMER** (CustomerID, CountryID). INVOICE keeps CustomerID (FK, nullable). |

`Price` stays on the line because `StockCode → Price` does **not** hold: the price charged changes over time and is a fact of the sale.

### 4.4 Final 3NF relations

```
COUNTRY      ( country_id PK, country_name UNIQUE )
CUSTOMER     ( customer_id PK, country_id FK → COUNTRY )
PRODUCT      ( stock_code PK, description, unit_price, stock_qty, is_stock_item )
INVOICE      ( invoice_no PK, invoice_date, customer_id FK → CUSTOMER (nullable),
               country_id FK → COUNTRY, invoice_type, status )
INVOICE_LINE ( invoice_no PK/FK → INVOICE, line_no PK, stock_code FK → PRODUCT,
               quantity, unit_price )
```

**COUNTRY** (IDs follow the alphabetical order of the 43 names)

| <u>country_id</u> | country_name |
|---|---|
| 1 | Australia |
| 4 | Belgium |
| … | … |
| 41 | United Kingdom |

**CUSTOMER**

| <u>customer_id</u> | country_id |
|---|---|
| 13085 | 41 |
| 12417 | 4 (Belgium: 24 invoices, vs 2 shipped to Spain) |

**PRODUCT** (`unit_price` = latest positive price on a sale; `stock_qty` = opening stock set in Phase 2)

| <u>stock_code</u> | description | unit_price | stock_qty | is_stock_item |
|---|---|---|---|---|
| 85048 | 15CM CHRISTMAS GLASS BALL 20 LIGHTS | 7.95 | 100 | 1 |
| 21232 | STRAWBERRY CERAMIC TRINKET BOX | 2.46 | 100 | 1 |
| M | Manual | 0.08 | 0 | 0 |

**INVOICE**

| <u>invoice_no</u> | invoice_date | customer_id | country_id | invoice_type | status |
|---|---|---|---|---|---|
| 489434 | 2009-12-01 07:45 | 13085 | 41 | Sale | Completed |
| 489464 | 2009-12-01 10:52 | NULL | 41 | WriteOff | Completed |
| 489525 | 2009-12-01 11:49 | NULL | 41 | Sale | Completed |
| A506401 | 2010-04-29 13:36 | NULL | 41 | Adjustment | Completed |
| C527339 | 2010-10-15 15:35 | 13085 | 41 | Return | Completed |

**INVOICE_LINE**

| <u>invoice_no</u> | <u>line_no</u> | stock_code | quantity | unit_price |
|---|---|---|---|---|
| 489434 | 1 | 85048 | 12 | 6.95 |
| 489434 | 2 | 79323P | 12 | 6.75 |
| 489434 | 5 | 21232 | 24 | 1.25 |
| C527339 | 1 | M | -1 | 830.12 |

### 4.5 Attributes added for business value

| Attribute | Why |
|---|---|
| `product.unit_price` | current list price for new sales (the Phase 3 price-adjustment campaign updates it). Historical line prices are untouched. |
| `product.stock_qty` | inventory level. The Phase 4 trigger keeps it up to date on every sale or return. |
| `product.is_stock_item` | separates real merchandise from service/fee codes (postage, bank charges), so those never touch inventory. |
| `invoice.invoice_type` | makes the meaning of the `C`/`A` prefixes and the write-off rows explicit (`Sale`, `Return`, `WriteOff`, `Adjustment`). |
| `invoice.status` | `Completed` / `Cancelled`. An order can be cancelled without deleting its audit history (Phase 3, Query 2). |

Each new attribute depends only on its table's key, so 3NF is preserved.

---

## Chapter 5: ERD of the Refined Database and Conclusions

### 5.1 Entity-Relationship Diagram

Generated in MySQL Workbench from `Phase_1_Design/erd/kodes_model.sql` (Crow's Foot notation; 🔑 = primary key, red key = primary key that is also a foreign key, red diamond = foreign key, hollow diamond = nullable column):

![KoDes Retail ERD](../Phase_1_Design/erd/kodes_erd.png)

### 5.2 Relationships

| Parent | Child | Cardinality | FK | Meaning |
|---|---|---|---|---|
| COUNTRY | CUSTOMER | 1 : 0..N | `customer.country_id` | a customer has one home country |
| COUNTRY | INVOICE | 1 : 0..N | `invoice.country_id` | every invoice is shipped to one country |
| CUSTOMER | INVOICE | 0..1 : 0..N | `invoice.customer_id` (nullable) | a customer places many invoices; a guest invoice has none |
| INVOICE | INVOICE_LINE | 1 : 1..N | `invoice_line.invoice_no` (part of PK, identifying) | an invoice consists of its lines |
| PRODUCT | INVOICE_LINE | 1 : 0..N | `invoice_line.stock_code` | a product appears on many lines |

Workbench drew the child end of every relationship as "one or many". The table above is the intended rule: a country, customer or product may have no child rows yet. The database does not force an invoice to have at least one line.

INVOICE and PRODUCT have a many-to-many relationship, resolved by the associative entity INVOICE_LINE.

### 5.3 Conclusions

1. **Normalized to 3NF.** The repeating group was removed (1NF). Invoice-level facts were split from line-level facts (2NF). Product, customer and country facts moved to their own tables (3NF). Every non-key attribute now depends on the key, the whole key, and nothing but the key.
2. **Anomalies removed.** A product name, invoice date or country is stored once, so an update is one row. Products and customers exist independently of sales (no insertion or deletion anomaly).
3. **No data is discarded.** Guest sales, returns, write-offs and accounting adjustments are all represented through `invoice_type` and nullable keys. All 1,048,575 lines can be loaded in Phase 2.
4. **Integrity is enforceable.** Every table has a primary key, and five foreign keys link them. Phase 2 adds `NOT NULL`, `UNIQUE`, `CHECK` and `DEFAULT` rules and referential actions.
5. **Ready for the later phases.** `unit_price` supports the price campaign, `status` the cancellation flow, `country_id` the regional report, and `stock_qty` the inventory trigger.

---

## Chapter 6: Physical Implementation (DDL) and Data Import

### 6.1 Files and how to run them

| File | Purpose |
|---|---|
| `Phase_2_Schema/preprocess.py` | Reads the raw CSV, applies the cleaning rules in 6.5, and writes one clean CSV per table into MySQL's `secure-file-priv` folder (`C:/ProgramData/MySQL/MySQL Server 8.0/Uploads/kodes/`) |
| `Phase_2_Schema/schema.sql` | Drops and recreates `kodes_retail`, creates all tables and constraints, loads all rows with `LOAD DATA INFILE`, and prints the row counts |
| `Phase_2_Schema/tests/test_schema.py` | 46 automated checks on counts, values, constraints and referential actions (all writes are rolled back) |
| `setup/*.example` | Templates for the one-time root script and login file of `kodes_dev`, used by the scripts (see `README.md`) |
| `backup/kodes_retail_backup.sql` | Full database export (Phase 2 state), tested by restoring it |

```
python -I Phase_2_Schema/preprocess.py                                            # ~10 s
Get-Content -Raw Phase_2_Schema/schema.sql | & "C:/Program Files/MySQL/MySQL Server 8.0/bin/mysql.exe" --defaults-extra-file=setup/kodes_dev.cnf -t   # ~85 s (PowerShell)
python -I Phase_2_Schema/tests/test_schema.py                                     # 46/46 passed
```

### 6.2 Data types

| Column | Type | Reason |
|---|---|---|
| `country_id` | `INT AUTO_INCREMENT` | surrogate key for a lookup table |
| `country_name` | `VARCHAR(50)` | longest name is 20 characters |
| `customer_id` | `INT` | source IDs are 5-digit integers (12346–18287) |
| `stock_code` | `VARCHAR(20)` | alphanumeric codes, longest is 12 (`BANK CHARGES`) |
| `description` | `VARCHAR(100)` | longest cleaned name is 35 characters |
| `unit_price` (product and line) | `DECIMAL(10,3)` | exact money arithmetic. 18 source prices have 3 decimals (e.g. 0.001), and the largest is 53,594.36 |
| `quantity` | `INT` | signed (returns and write-offs are negative); the largest magnitude is 74,215 |
| `stock_qty` | `INT` | inventory count |
| `is_stock_item` | `TINYINT(1)` | Boolean flag |
| `invoice_no` | `VARCHAR(10)` | 6 digits with an optional `C`/`A` prefix |
| `invoice_date` | `DATETIME` | the source has date + time to the minute |
| `invoice_type`, `status` | `ENUM` | closed value lists; strict SQL mode rejects anything else |
| `line_no` | `SMALLINT` | position within an invoice (the largest invoice has fewer than 1,400 lines) |

All tables use InnoDB (transactions and foreign keys) and `utf8mb4` (the `£` sign in voucher names).

### 6.3 Constraints

| Table | Constraint | Rule |
|---|---|---|
| all | `PRIMARY KEY` | `country_id`, `customer_id`, `stock_code`, `invoice_no`, `(invoice_no, line_no)` |
| country | `UNIQUE uq_country_name` | a country is stored once |
| country | `CHECK chk_country_name` | name not blank |
| customer | `CHECK chk_customer_id` | ID > 0 |
| product | `CHECK chk_stock_code` | not blank, no leading/trailing spaces |
| product | `CHECK chk_product_price` | list price ≥ 0 |
| product | `CHECK chk_stock_qty` | stock ≥ 0 (no overselling) |
| product | `CHECK chk_is_stock_item` | flag is 0/1, and a service code (flag 0) holds no stock |
| invoice | `CHECK chk_invoice_no` | matches `^[CA]?[0-9]{6}$` |
| invoice | `CHECK chk_invoice_prefix` | `C…` ⇔ `Return`, `A…` ⇔ `Adjustment` |
| invoice_line | `CHECK chk_line_no` | line number ≥ 1 |
| invoice_line | `CHECK chk_quantity` | quantity ≠ 0 |
| invoice_line | `CHECK chk_line_price` | price ≥ 0, except for bad-debt code `B` |
| several | `NOT NULL` | every column except `product.description` and `invoice.customer_id` (guest sales) |
| several | `DEFAULT` | `invoice_type = 'Sale'`, `status = 'Completed'`, `invoice_date = CURRENT_TIMESTAMP`, `unit_price = 0`, `stock_qty = 0`, `is_stock_item = 1` |

An index on `invoice.invoice_date` supports date-range reports. Every foreign-key column is indexed automatically by InnoDB.

### 6.4 Foreign keys and referential actions

| FK | ON UPDATE | ON DELETE | Effect |
|---|---|---|---|
| `customer.country_id → country` | CASCADE | RESTRICT | renumbering a country updates its customers; a country in use cannot be deleted |
| `invoice.customer_id → customer` | CASCADE | RESTRICT | a customer with invoices cannot be deleted (the sales history is kept) |
| `invoice.country_id → country` | CASCADE | RESTRICT | as above |
| `invoice_line.invoice_no → invoice` | CASCADE | RESTRICT | an invoice with lines cannot be deleted; cancellation is done through `status` |
| `invoice_line.stock_code → product` | **RESTRICT** | RESTRICT | a product that has been sold can be neither deleted nor re-coded |

`fk_line_product` uses `ON UPDATE RESTRICT` because MySQL 8 does not allow a CHECK constraint (`chk_line_price`) on a column that a foreign key cascades into (error 3823). A stock code that has sales history is an identifier, so freezing it is the business rule anyway.

### 6.5 Preprocessing rules (`preprocess.py`)

| Rule | Result |
|---|---|
| Stock codes trimmed and upper-cased | 5,304 spellings → 5,130 products |
| Product description = most frequent non-blank name on real sales (else any name, else NULL); spaces collapsed; `Â£` → `£` | one canonical name per product |
| Product list price = latest positive price on a sale line, else 0 | e.g. 85048 → 7.95 |
| 26 service codes (POST, DOT, M, D, S, B, C2, C3, CRUK, AMAZONFEE, BANK CHARGES, ADJUST, ADJUST2, TEST001, TEST002, GIFT, GIFT_0001_*, 22016) | `is_stock_item = 0`, `stock_qty = 0` |
| Opening stock for merchandise | 100 units each |
| Country IDs = alphabetical order of the 43 names | United Kingdom = 41 |
| Invoice date = earliest timestamp of its lines | resolves the 83 split timestamps |
| Invoice type: `C` → Return, `A` → Adjustment, all lines negative → WriteOff, else Sale | 41,378 / 8,204 / 3,373 / 6 |
| Customer home country = country with most invoices (tie → latest) | e.g. 12417 → Belgium |
| `line_no` = order of the line inside its invoice in the CSV | keeps exact duplicates as separate lines |

### 6.6 Import verification

| Check | Result |
|---|---|
| Row counts | country 43 · customer 5,924 · product 5,130 · invoice 52,961 · invoice_line **1,048,575** (every source row) |
| Σ quantity (DB vs CSV) | 10,441,212 = 10,441,212 |
| Σ quantity × price | 18,972,492.188 = 18,972,492.188 |
| Σ price | 4,852,119.478 = 4,852,119.478 |
| Constraint tests | 46 / 46 passed: 17 value checks, 25 rejected bad writes (CHECK 3819, FK 1452/1451, duplicate 1062, NOT NULL 1048, ENUM 1265), 4 accepted writes (defaults, cascades, bad-debt exception). Not tested separately: `NOT NULL` beyond one column, the `A` prefix rule, and a customer with an unknown country |

The totals match to the last decimal, so no row was lost and no value was rounded during cleaning or loading.
