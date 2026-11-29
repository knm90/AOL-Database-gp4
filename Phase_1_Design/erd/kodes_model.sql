-- KoDes Retail: Phase 1 logical model (3NF), MySQL 8 syntax.
-- Source for the MySQL Workbench EER diagram (kodes_erd.mwb / .png in this folder).
-- Phase 2 (Phase_2_Schema/schema.sql) adds the full constraint set and the data import.

CREATE TABLE country (
    country_id   INT          NOT NULL AUTO_INCREMENT,
    country_name VARCHAR(50)  NOT NULL,
    PRIMARY KEY (country_id),
    UNIQUE KEY uq_country_name (country_name)
);

CREATE TABLE customer (
    customer_id INT NOT NULL,              -- the CSV "Customer ID"
    country_id  INT NOT NULL,              -- home country (country of most invoices)
    PRIMARY KEY (customer_id),
    CONSTRAINT fk_customer_country FOREIGN KEY (country_id) REFERENCES country (country_id)
);

CREATE TABLE product (
    stock_code    VARCHAR(20)   NOT NULL,  -- trimmed + upper-cased
    description   VARCHAR(100)  NULL,      -- canonical (most frequent) name
    unit_price    DECIMAL(10,3) NOT NULL DEFAULT 0,  -- current list price
    stock_qty     INT           NOT NULL DEFAULT 0,  -- inventory level
    is_stock_item TINYINT(1)    NOT NULL DEFAULT 1,  -- 0 = service code (POST, BANK CHARGES ...)
    PRIMARY KEY (stock_code)
);

CREATE TABLE invoice (
    invoice_no   VARCHAR(10) NOT NULL,
    invoice_date DATETIME    NOT NULL,
    customer_id  INT         NULL,         -- NULL = guest / unknown customer
    country_id   INT         NOT NULL,     -- ship-to country of this order
    invoice_type ENUM('Sale','Return','WriteOff','Adjustment') NOT NULL DEFAULT 'Sale',
    status       ENUM('Completed','Cancelled') NOT NULL DEFAULT 'Completed',
    PRIMARY KEY (invoice_no),
    CONSTRAINT fk_invoice_customer FOREIGN KEY (customer_id) REFERENCES customer (customer_id),
    CONSTRAINT fk_invoice_country  FOREIGN KEY (country_id)  REFERENCES country (country_id)
);

CREATE TABLE invoice_line (
    invoice_no VARCHAR(10)   NOT NULL,
    line_no    SMALLINT      NOT NULL,     -- position of the line inside the invoice
    stock_code VARCHAR(20)   NOT NULL,
    quantity   INT           NOT NULL,     -- negative on returns / write-offs
    unit_price DECIMAL(10,3) NOT NULL,     -- price actually charged on this line
    PRIMARY KEY (invoice_no, line_no),
    CONSTRAINT fk_line_invoice FOREIGN KEY (invoice_no) REFERENCES invoice (invoice_no),
    CONSTRAINT fk_line_product FOREIGN KEY (stock_code) REFERENCES product (stock_code)
);
