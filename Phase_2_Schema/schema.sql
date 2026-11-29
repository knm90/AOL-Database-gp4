-- =====================================================================
-- KoDes Retail: Phase 2 physical schema (DDL) + full data import
-- Target: MySQL 8.0
--
-- Before running:  python -I Phase_2_Schema/preprocess.py
--   (writes country/customer/product/invoice/invoice_line .csv into the
--    server's secure-file-priv folder, C:/ProgramData/MySQL/MySQL Server 8.0/Uploads/kodes/)
-- Run:  MySQL Workbench > File > Run SQL Script, or
--       (PowerShell, from Kodes_Retail) Get-Content -Raw Phase_2_Schema/schema.sql | mysql --defaults-extra-file=setup/kodes_dev.cnf
-- Re-runnable: it drops and rebuilds the whole database.
-- =====================================================================

DROP DATABASE IF EXISTS kodes_retail;
CREATE DATABASE kodes_retail CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE kodes_retail;

-- ---------------------------------------------------------------------
-- Lookup: countries (IDs follow the alphabetical order of the names)
-- ---------------------------------------------------------------------
CREATE TABLE country (
    country_id   INT         NOT NULL AUTO_INCREMENT,
    country_name VARCHAR(50) NOT NULL,
    CONSTRAINT pk_country PRIMARY KEY (country_id),
    CONSTRAINT uq_country_name UNIQUE (country_name),
    CONSTRAINT chk_country_name CHECK (TRIM(country_name) <> '')
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- Customers (home country = country of most of their invoices)
-- ---------------------------------------------------------------------
CREATE TABLE customer (
    customer_id INT NOT NULL,
    country_id  INT NOT NULL,
    CONSTRAINT pk_customer PRIMARY KEY (customer_id),
    CONSTRAINT fk_customer_country FOREIGN KEY (country_id)
        REFERENCES country (country_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_customer_id CHECK (customer_id > 0)
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- Products: one row per stock code, with current list price and stock
-- ---------------------------------------------------------------------
CREATE TABLE product (
    stock_code    VARCHAR(20)   NOT NULL,
    description   VARCHAR(100)  NULL,
    unit_price    DECIMAL(10,3) NOT NULL DEFAULT 0.000,
    stock_qty     INT           NOT NULL DEFAULT 0,
    is_stock_item TINYINT(1)    NOT NULL DEFAULT 1,
    CONSTRAINT pk_product PRIMARY KEY (stock_code),
    CONSTRAINT chk_stock_code CHECK (stock_code <> '' AND stock_code = TRIM(stock_code)),
    CONSTRAINT chk_product_price CHECK (unit_price >= 0),
    CONSTRAINT chk_stock_qty CHECK (stock_qty >= 0),
    -- service codes (postage, fees, vouchers) carry no inventory
    CONSTRAINT chk_is_stock_item CHECK (is_stock_item IN (0, 1) AND (is_stock_item = 1 OR stock_qty = 0))
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- Invoices (header). customer_id NULL = guest / unknown buyer.
-- ---------------------------------------------------------------------
CREATE TABLE invoice (
    invoice_no   VARCHAR(10) NOT NULL,
    invoice_date DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    customer_id  INT         NULL,
    country_id   INT         NOT NULL,
    invoice_type ENUM('Sale', 'Return', 'WriteOff', 'Adjustment') NOT NULL DEFAULT 'Sale',
    status       ENUM('Completed', 'Cancelled')                   NOT NULL DEFAULT 'Completed',
    CONSTRAINT pk_invoice PRIMARY KEY (invoice_no),
    CONSTRAINT fk_invoice_customer FOREIGN KEY (customer_id)
        REFERENCES customer (customer_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_invoice_country FOREIGN KEY (country_id)
        REFERENCES country (country_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    -- 6 digits; prefix C = return, A = adjustment, and the prefix must match the type
    CONSTRAINT chk_invoice_no CHECK (REGEXP_LIKE(invoice_no, '^[CA]?[0-9]{6}$', 'c')),
    CONSTRAINT chk_invoice_prefix CHECK (
        (invoice_no LIKE 'C%') = (invoice_type = 'Return') AND
        (invoice_no LIKE 'A%') = (invoice_type = 'Adjustment'))
) ENGINE = InnoDB;

CREATE INDEX idx_invoice_date ON invoice (invoice_date);

-- ---------------------------------------------------------------------
-- Invoice lines (associative entity between invoice and product)
-- ---------------------------------------------------------------------
CREATE TABLE invoice_line (
    invoice_no VARCHAR(10)   NOT NULL,
    line_no    SMALLINT      NOT NULL,
    stock_code VARCHAR(20)   NOT NULL,
    quantity   INT           NOT NULL,
    unit_price DECIMAL(10,3) NOT NULL DEFAULT 0.000,
    CONSTRAINT pk_invoice_line PRIMARY KEY (invoice_no, line_no),
    CONSTRAINT fk_line_invoice FOREIGN KEY (invoice_no)
        REFERENCES invoice (invoice_no) ON UPDATE CASCADE ON DELETE RESTRICT,
    -- ON UPDATE RESTRICT: MySQL forbids a CHECK (chk_line_price) on a column that an FK cascades into;
    -- a stock code with sales history is an identifier and is not renamed.
    CONSTRAINT fk_line_product FOREIGN KEY (stock_code)
        REFERENCES product (stock_code) ON UPDATE RESTRICT ON DELETE RESTRICT,
    CONSTRAINT chk_line_no CHECK (line_no >= 1),
    CONSTRAINT chk_quantity CHECK (quantity <> 0),
    -- only the bad-debt adjustment code 'B' may carry a negative amount
    CONSTRAINT chk_line_price CHECK (unit_price >= 0 OR stock_code = 'B')
) ENGINE = InnoDB;

-- =====================================================================
-- Data import: all 1,048,575 source rows (parents first, so every FK is checked)
-- Empty fields become NULL; ESCAPED BY '' keeps backslashes in names literal.
-- =====================================================================
LOAD DATA INFILE 'C:/ProgramData/MySQL/MySQL Server 8.0/Uploads/kodes/country.csv'
    INTO TABLE country CHARACTER SET utf8mb4
    FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' ESCAPED BY '' LINES TERMINATED BY '\n'
    (country_id, country_name);

LOAD DATA INFILE 'C:/ProgramData/MySQL/MySQL Server 8.0/Uploads/kodes/customer.csv'
    INTO TABLE customer CHARACTER SET utf8mb4
    FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' ESCAPED BY '' LINES TERMINATED BY '\n'
    (customer_id, country_id);

LOAD DATA INFILE 'C:/ProgramData/MySQL/MySQL Server 8.0/Uploads/kodes/product.csv'
    INTO TABLE product CHARACTER SET utf8mb4
    FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' ESCAPED BY '' LINES TERMINATED BY '\n'
    (stock_code, @description, unit_price, stock_qty, is_stock_item)
    SET description = NULLIF(@description, '');

LOAD DATA INFILE 'C:/ProgramData/MySQL/MySQL Server 8.0/Uploads/kodes/invoice.csv'
    INTO TABLE invoice CHARACTER SET utf8mb4
    FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' ESCAPED BY '' LINES TERMINATED BY '\n'
    (invoice_no, invoice_date, @customer_id, country_id, invoice_type)
    SET customer_id = NULLIF(@customer_id, ''), status = 'Completed';

LOAD DATA INFILE 'C:/ProgramData/MySQL/MySQL Server 8.0/Uploads/kodes/invoice_line.csv'
    INTO TABLE invoice_line CHARACTER SET utf8mb4
    FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' ESCAPED BY '' LINES TERMINATED BY '\n'
    (invoice_no, line_no, stock_code, quantity, unit_price);

-- ---------------------------------------------------------------------
-- Import check: expected 43 / 5,924 / 5,130 / 52,961 / 1,048,575
-- ---------------------------------------------------------------------
SELECT 'country' AS table_name, COUNT(*) AS row_count FROM country
UNION ALL SELECT 'customer',     COUNT(*) FROM customer
UNION ALL SELECT 'product',      COUNT(*) FROM product
UNION ALL SELECT 'invoice',      COUNT(*) FROM invoice
UNION ALL SELECT 'invoice_line', COUNT(*) FROM invoice_line;
