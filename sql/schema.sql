-- Ulduz (star) sxemi: 1 fakt cədvəli + 3 ölçü cədvəli + 1 karantin cədvəli.
-- Fakt cədvəlinin qranulyarlığı: 1 sətir = 1 sifariş (hər sifarişdə bir kitab var).

CREATE TABLE IF NOT EXISTS dim_customer (
    customer_id  TEXT PRIMARY KEY,
    full_name    TEXT NOT NULL,
    city         TEXT NOT NULL,
    signup_date  TEXT,           -- ISO: YYYY-MM-DD
    email        TEXT            -- boşdursa NULL
);

CREATE TABLE IF NOT EXISTS dim_product (
    product_id TEXT PRIMARY KEY,
    title      TEXT NOT NULL,
    category   TEXT NOT NULL,
    price      REAL              -- kataloq qiyməti (referans məqsədli)
);

CREATE TABLE IF NOT EXISTS dim_date (
    date_id    INTEGER PRIMARY KEY,   -- 20261025 kimi
    full_date  TEXT NOT NULL UNIQUE,
    year       INTEGER NOT NULL,
    month      INTEGER NOT NULL,
    year_month TEXT NOT NULL          -- '2026-10'
);

CREATE TABLE IF NOT EXISTS fact_orders (
    order_id     TEXT PRIMARY KEY,
    order_ts     TEXT NOT NULL,
    date_id      INTEGER NOT NULL REFERENCES dim_date(date_id),
    customer_id  TEXT NOT NULL REFERENCES dim_customer(customer_id),
    product_id   TEXT NOT NULL REFERENCES dim_product(product_id),
    quantity     INTEGER NOT NULL CHECK (quantity > 0),
    unit_price   REAL NOT NULL CHECK (unit_price > 0),   -- satış anındakı qiymət
    line_amount  REAL NOT NULL,                          -- quantity * unit_price
    status       TEXT NOT NULL CHECK (status IN ('completed','cancelled','refunded')),
    source_file  TEXT NOT NULL
);

-- Fakta düşməyən (karantinə alınan) sətirlər: heç nə səssizcə itmir.
CREATE TABLE IF NOT EXISTS rejected_orders (
    source_file TEXT NOT NULL,
    order_id    TEXT NOT NULL,
    reason      TEXT NOT NULL,
    order_ts    TEXT, customer_id TEXT, product_id TEXT,
    quantity    TEXT, unit_price  TEXT, status     TEXT,
    PRIMARY KEY (source_file, order_id)
);

CREATE INDEX IF NOT EXISTS ix_fact_customer ON fact_orders(customer_id);
CREATE INDEX IF NOT EXISTS ix_fact_product  ON fact_orders(product_id);
CREATE INDEX IF NOT EXISTS ix_fact_date     ON fact_orders(date_id);
