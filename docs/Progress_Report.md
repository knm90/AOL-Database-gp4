# KoDes Retail: Progress Report (Phases 1–3)

**As of:** 29 November 2026 · **DBMS:** MySQL 8.0.46

| Phase | Deliverable | Status |
|---|---|---|
| 1. Analysis & design | ERD | **Done** (28 Nov 2026) |
| 2. Implementation (DDL) | `schema.sql` + full import | **Done** (28 Nov 2026; tests re-run 29 Nov: 46/46 passed) |
| 3. Transactions & queries (DML) | `queries.sql` | **Not started** |

This file tracks progress. The full design explanation is in [KoDes_Retail_Report.md](KoDes_Retail_Report.md).

---

## Phase 1: Database Analysis & Design (done)

### What was done

1. Profiled all 1,048,575 rows of the CSV for anomalies and functional dependencies.
2. Normalized the data from UNF to 3NF.
3. Drew the ERD in MySQL Workbench (Crow's Foot notation).
4. Wrote report chapters 1–5.

### Main findings

| Finding | Amount | Design response |
|---|---|---|
| Lines without a customer | 236,682 | `invoice.customer_id` may be NULL |
| Products with several non-blank descriptions | 1,176 of 5,130 | one description per product |
| Codes differing only by spaces or letter case | 5,304 → 5,130 | trimmed and upper-cased |
| Customers with more than one country | 13 | country stored on the invoice; the customer keeps a home country |
| Codes with several prices | 4,702 | charged price stored on the line; list price on the product |
| Same product repeated in one invoice | 42,240 pairs | line key is `(invoice_no, line_no)` |
| Invoices with two timestamps | 83 | earliest one kept |

### Final tables (3NF)

```
country      (country_id PK, country_name)
customer     (customer_id PK, country_id FK)
product      (stock_code PK, description, unit_price, stock_qty, is_stock_item)
invoice      (invoice_no PK, invoice_date, customer_id FK, country_id FK, invoice_type, status)
invoice_line (invoice_no PK FK, line_no PK, stock_code FK, quantity, unit_price)
```

![KoDes Retail ERD](../Phase_1_Design/erd/kodes_erd.png)

### Requirements

- [x] Normalized to 3NF
- [x] ERD shows all tables and attributes
- [x] Every table has a primary key
- [x] Relationships in Crow's Foot notation with foreign keys marked

**Files:** `Phase_1_Design/analysis/profile_data.py`, `Phase_1_Design/erd/kodes_model.sql`, `Phase_1_Design/erd/kodes_erd.mwb`, `Phase_1_Design/erd/kodes_erd.png`

---

## Phase 2: Database Implementation (done)

### What was done

1. `preprocess.py` cleans the CSV into one file per table.
2. `schema.sql` creates the database and loads the data with `LOAD DATA INFILE` (about 85 seconds).
3. `Phase_2_Schema/tests/test_schema.py` checks the result.
4. Wrote report chapter 6.

### Import result

| Table | Rows |
|---|---|
| country | 43 |
| customer | 5,924 |
| product | 5,130 |
| invoice | 52,961 |
| invoice_line | 1,048,575 (every CSV row) |

| Total | Raw CSV | Database |
|---|---|---|
| Quantity | 10,441,212 | 10,441,212 |
| Quantity × price | 18,972,492.188 | 18,972,492.188 |
| Price | 4,852,119.478 | 4,852,119.478 |

### Problem solved

MySQL error 3823: a CHECK cannot use a column that a foreign key cascades into. `fk_line_product` was changed to `ON UPDATE RESTRICT`, so the rule "only code `B` may have a negative price" stays a CHECK. The other four foreign keys use `ON UPDATE CASCADE`. All five use `ON DELETE RESTRICT`.

### Requirements

- [x] All `CREATE TABLE` statements in `schema.sql`
- [x] Data type chosen for every column
- [x] Primary keys and 5 foreign keys
- [x] `ON DELETE` / `ON UPDATE` defined on every foreign key
- [x] `NOT NULL`, `UNIQUE`, `DEFAULT` and 11 `CHECK` constraints
- [x] Full data imported, not a sample

### Not tested

- `schema.sql` has only been run from the command line, not from Workbench.
- `NOT NULL` was tested on one column, and the prefix rule only for `C` invoices.
- Inserting a customer with an unknown country was not tested.

**Files:** `Phase_2_Schema/preprocess.py`, `Phase_2_Schema/schema.sql`, `Phase_2_Schema/tests/test_schema.py`, `setup/`

---

## Phase 3: Data Transactions & Queries (not started)

`queries.sql` does not exist yet. The database still holds the Phase 2 import: every invoice is `Completed` and no price has been changed. The figures below were read from the database on 29 November to prepare the decisions.

| Query | What the schema already provides | Decision still needed |
|---|---|---|
| 1. Raise prices under 5.00 by 8% | `product.unit_price`; 4,151 products qualify | Include the 9 service codes? 387 products priced 0 stay at 0. Round to 2 or 3 decimals? The brief says `$`, while the voucher names use `£`. |
| 2. Cancel an order | `invoice.status` (`Completed` / `Cancelled`) | Which invoice to cancel |
| 3. Sales per country | `invoice.country_id`, `invoice_type`, `status` | Sales only (20,443,049.17) or minus returns (19,120,106.27)? Do returns count as completed invoices? |
| 4. Customers above average spend | `invoice.customer_id` | Same revenue choice. The 8,683 invoices without a customer cannot be assigned to anyone. |
| 5. Never bought from Germany, bought from 2+ other countries | `invoice.country_id`, `customer.country_id` | Ship-to or home country? They differ on 36 invoices. Merchandise only? Do lines without a customer count? |

### Requirements

- [ ] Query 1: price adjustment (UPDATE)
- [ ] Query 2: order cancellation (UPDATE)
- [ ] Query 3: regional sales (JOIN and GROUP BY)
- [ ] Query 4: high spenders (subquery)
- [ ] Query 5: product performance (subquery)

**Caution:** Query 1 raises prices again each time it runs. Re-running `schema.sql` resets the database.

---

## Corrections made on 29 November

[KoDes_Retail_Report.md](KoDes_Retail_Report.md) was read in full and corrected:

| Topic | Before | Now |
|---|---|---|
| `profile_data.py` | said to reproduce every number, but did not | script extended with the missing counts |
| File cut off at Excel's limit | stated as fact | stated as probable |
| "Retail and wholesale customers in 43 countries" | not in the brief | removed; 2 of the 43 values are not countries |
| Currency | GBP | not stated in the file |
| Products with several descriptions | 2,834 (counted blanks) | 1,176 |
| Split timestamps | all one minute apart | 80 of 83; others 2, 4 and 9 minutes |
| `A` adjustments | all negative | 5 negative, 1 positive |
| `C` returns | all lines negative | all except one line |
| Product `21232` on invoice 489434 | line 4 | line 5 |
| Price-0 lines | free items, write-offs | 2,658 typed as sales may be stock corrections |

**Still open:** the ERD draws the child ends as "one or many" where the report says "zero or many". The image was not regenerated; a note in section 5.2 explains it.

## Before submission

- `setup/kodes_dev.cnf` and `setup/create_dev_user.sql` contain the local database password. `.gitignore` excludes them; `.example` templates replace them. Leave them out of a zip file too.
- Database export: `backup/kodes_retail_backup.sql` (Phase 2 state). On 29 November it was restored into a separate MySQL instance and matched the live database (row counts, totals, table checksums, constraints). It must be recreated after Phases 3 and 4.
- Still to do: the ERD image, group and member names, the presentation, Phase 3 and Phase 4 (`advanced.sql`).
