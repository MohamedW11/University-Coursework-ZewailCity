-- Food Waste Intelligence (FreshRoute Retail Group)
-- SQLite Database Schema
-- All quantities are in kg (kg-equivalent for packaged/beverages).
-- All monetary values are in USD.
-- All dates are ISO-8601 strings formatted as YYYY-MM-DD.

PRAGMA foreign_keys = ON;

-- Stores / retail branches across Egypt, Saudi Arabia, and UAE
CREATE TABLE IF NOT EXISTS branches (
    branch_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    branch_name TEXT NOT NULL UNIQUE,
    city        TEXT NOT NULL,
    country     TEXT NOT NULL,
    latitude    REAL NOT NULL,
    longitude   REAL NOT NULL
);

-- Top-level product categories (6 categories)
CREATE TABLE IF NOT EXISTS categories (
    category_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    category_name TEXT NOT NULL UNIQUE
);

-- Individual SKUs belonging to a category
CREATE TABLE IF NOT EXISTS products (
    product_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    product_name    TEXT NOT NULL UNIQUE,
    category_id     INTEGER NOT NULL,
    shelf_life_days INTEGER NOT NULL CHECK (shelf_life_days > 0),
    FOREIGN KEY (category_id) REFERENCES categories (category_id) ON DELETE RESTRICT
);

-- Received stock lots tracked by receipt and expiry date (FEFO inventory model)
CREATE TABLE IF NOT EXISTS inventory_batches (
    batch_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    branch_id         INTEGER NOT NULL,
    product_id        INTEGER NOT NULL,
    received_date     TEXT NOT NULL,
    expiry_date       TEXT NOT NULL CHECK (expiry_date >= received_date),
    quantity_received REAL NOT NULL CHECK (quantity_received >= 0),
    quantity_on_hand  REAL NOT NULL CHECK (quantity_on_hand >= 0),
    unit_cost         REAL NOT NULL CHECK (unit_cost >= 0),
    FOREIGN KEY (branch_id)  REFERENCES branches (branch_id)  ON DELETE RESTRICT,
    FOREIGN KEY (product_id) REFERENCES products (product_id) ON DELETE RESTRICT
);

-- Daily customer sales drawn from batches (earliest expiry first)
CREATE TABLE IF NOT EXISTS sales (
    sale_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id    INTEGER NOT NULL,
    sale_date   TEXT NOT NULL,
    quantity    REAL NOT NULL CHECK (quantity >= 0),
    sales_value REAL NOT NULL CHECK (sales_value >= 0),
    FOREIGN KEY (batch_id) REFERENCES inventory_batches (batch_id) ON DELETE RESTRICT
);

-- Food bank / charity donation records; only 'completed' donations reduce stock
CREATE TABLE IF NOT EXISTS donations (
    donation_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id      INTEGER NOT NULL,
    donation_date TEXT NOT NULL,
    quantity      REAL NOT NULL CHECK (quantity >= 0),
    partner_name  TEXT NOT NULL,
    status        TEXT NOT NULL CHECK (status IN ('completed', 'pending', 'rejected')),
    FOREIGN KEY (batch_id) REFERENCES inventory_batches (batch_id) ON DELETE RESTRICT
);

-- Recorded food waste events by batch and reason
CREATE TABLE IF NOT EXISTS waste_records (
    waste_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id   INTEGER NOT NULL,
    waste_date TEXT NOT NULL,
    quantity   REAL NOT NULL CHECK (quantity >= 0),
    reason     TEXT NOT NULL CHECK (reason IN ('expired', 'damaged', 'spoiled')),
    FOREIGN KEY (batch_id) REFERENCES inventory_batches (batch_id) ON DELETE RESTRICT
);

-- Audit log for ETL / seed imports
CREATE TABLE IF NOT EXISTS data_import_log (
    import_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    imported_at   TEXT NOT NULL,
    status        TEXT NOT NULL,
    rows_imported INTEGER NOT NULL CHECK (rows_imported >= 0)
);

-- Indexes on foreign keys and date columns for fast filter queries
CREATE INDEX IF NOT EXISTS idx_products_category        ON products (category_id);

CREATE INDEX IF NOT EXISTS idx_batches_branch           ON inventory_batches (branch_id);
CREATE INDEX IF NOT EXISTS idx_batches_product          ON inventory_batches (product_id);
CREATE INDEX IF NOT EXISTS idx_batches_received_date    ON inventory_batches (received_date);
CREATE INDEX IF NOT EXISTS idx_batches_expiry_date      ON inventory_batches (expiry_date);

CREATE INDEX IF NOT EXISTS idx_sales_batch              ON sales (batch_id);
CREATE INDEX IF NOT EXISTS idx_sales_date               ON sales (sale_date);

CREATE INDEX IF NOT EXISTS idx_donations_batch          ON donations (batch_id);
CREATE INDEX IF NOT EXISTS idx_donations_date           ON donations (donation_date);

CREATE INDEX IF NOT EXISTS idx_waste_batch              ON waste_records (batch_id);
CREATE INDEX IF NOT EXISTS idx_waste_date               ON waste_records (waste_date);
