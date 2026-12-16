# Data integrity test script for data/foodwaste.db

import os
import sqlite3
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "data", "foodwaste.db")
AS_OF_DATE = "2026-11-30"


def run_checks():
    if not os.path.exists(DB_PATH):
        print("ERROR: Database not found at " + DB_PATH + ". Run seed.py first.")
        sys.exit(1)

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")

    # 1. Check mass balance for every batch (received = sold + donated + wasted + on_hand)
    balance_violations = conn.execute(
        """
        WITH sold AS (
            SELECT batch_id, COALESCE(SUM(quantity), 0) AS qty FROM sales GROUP BY batch_id
        ),
        donated AS (
            SELECT batch_id, COALESCE(SUM(quantity), 0) AS qty
            FROM donations WHERE status = 'completed' GROUP BY batch_id
        ),
        wasted AS (
            SELECT batch_id, COALESCE(SUM(quantity), 0) AS qty FROM waste_records GROUP BY batch_id
        )
        SELECT
            ib.batch_id,
            ABS(
                ib.quantity_received
                - COALESCE(s.qty, 0)
                - COALESCE(d.qty, 0)
                - COALESCE(w.qty, 0)
                - ib.quantity_on_hand
            ) AS diff
        FROM inventory_batches ib
        LEFT JOIN sold s ON s.batch_id = ib.batch_id
        LEFT JOIN donated d ON d.batch_id = ib.batch_id
        LEFT JOIN wasted w ON w.batch_id = ib.batch_id
        WHERE diff > 0.01
        """
    ).fetchall()
    assert len(balance_violations) == 0, "Mass-balance violations found!"

    # 2. Check no negative quantities
    neg_stock = conn.execute(
        "SELECT COUNT(*) FROM inventory_batches WHERE quantity_on_hand < 0 OR quantity_received < 0"
    ).fetchone()[0]
    assert neg_stock == 0, "Found negative stock rows"

    # 3. Check expiry_date is not before received_date
    bad_dates = conn.execute(
        "SELECT COUNT(*) FROM inventory_batches WHERE expiry_date < received_date"
    ).fetchone()[0]
    assert bad_dates == 0, "Found batches with expiry_date before received_date"

    # 4. Check no sales occurred after batch expiry
    late_sales = conn.execute(
        """
        SELECT COUNT(*)
        FROM sales s
        JOIN inventory_batches ib ON ib.batch_id = s.batch_id
        WHERE s.sale_date > ib.expiry_date
        """
    ).fetchone()[0]
    assert late_sales == 0, "Found sales recorded after batch expiry_date"

    # 5. Check no already-expired batch still has stock on hand
    unexpired_violations = conn.execute(
        "SELECT COUNT(*) FROM inventory_batches WHERE quantity_on_hand > 0 AND expiry_date < ?",
        (AS_OF_DATE,),
    ).fetchone()[0]
    assert unexpired_violations == 0, "Found expired batches still holding stock"

    # 6. Print overall, per-branch, and per-category waste rates
    batch_count = conn.execute("SELECT COUNT(*) FROM inventory_batches").fetchone()[0]
    overall = conn.execute(
        """
        SELECT
            (SELECT COALESCE(SUM(quantity), 0) FROM sales WHERE sale_date BETWEEN '2026-09-01' AND '2026-11-30') AS sold,
            (SELECT COALESCE(SUM(quantity), 0) FROM donations WHERE status = 'completed' AND donation_date BETWEEN '2026-09-01' AND '2026-11-30') AS donated,
            (SELECT COALESCE(SUM(quantity), 0) FROM waste_records WHERE waste_date BETWEEN '2026-09-01' AND '2026-11-30') AS wasted
        """
    ).fetchone()

    denom = overall["sold"] + overall["donated"] + overall["wasted"]
    if denom > 0:
        overall_rate = (overall["wasted"] / denom) * 100.0
    else:
        overall_rate = 0.0

    print("[PASS] All 5 SQL integrity assertions passed across " + str(batch_count) + " batches.")
    print(
        "UI Window (2026-09-01..2026-11-30) Overall Waste Rate: "
        + format(overall_rate, ".2f")
        + "% (sold="
        + format(overall["sold"], ".1f")
        + " kg, donated="
        + format(overall["donated"], ".1f")
        + " kg, wasted="
        + format(overall["wasted"], ".1f")
        + " kg)"
    )

    assert 4.0 <= overall_rate <= 10.0, "Overall waste rate is outside 4-10% range!"

    branch_rows = conn.execute(
        """
        SELECT
            b.branch_name,
            COALESCE((SELECT SUM(s.quantity) FROM sales s JOIN inventory_batches ib ON ib.batch_id = s.batch_id
                      WHERE ib.branch_id = b.branch_id AND s.sale_date BETWEEN '2026-09-01' AND '2026-11-30'), 0) AS sold,
            COALESCE((SELECT SUM(d.quantity) FROM donations d JOIN inventory_batches ib ON ib.batch_id = d.batch_id
                      WHERE ib.branch_id = b.branch_id AND d.status = 'completed' AND d.donation_date BETWEEN '2026-09-01' AND '2026-11-30'), 0) AS donated,
            COALESCE((SELECT SUM(w.quantity) FROM waste_records w JOIN inventory_batches ib ON ib.batch_id = w.batch_id
                      WHERE ib.branch_id = b.branch_id AND w.waste_date BETWEEN '2026-09-01' AND '2026-11-30'), 0) AS wasted
        FROM branches b
        ORDER BY b.branch_id
        """
    ).fetchall()

    print("\nBranch Waste Rates:")
    for row in branch_rows:
        b_denom = row["sold"] + row["donated"] + row["wasted"]
        if b_denom > 0:
            b_rate = (row["wasted"] / b_denom) * 100.0
        else:
            b_rate = 0.0
        print("  - " + row["branch_name"].ljust(24) + ": " + format(b_rate, "5.2f") + "% (wasted=" + format(row["wasted"], "7.1f") + " kg)")
        assert 2.0 <= b_rate <= 16.0, "Branch rate out of expected range"

    cat_rows = conn.execute(
        """
        SELECT
            c.category_name,
            COALESCE((SELECT SUM(s.quantity) FROM sales s
                      JOIN inventory_batches ib ON ib.batch_id = s.batch_id
                      JOIN products p ON p.product_id = ib.product_id
                      WHERE p.category_id = c.category_id AND s.sale_date BETWEEN '2026-09-01' AND '2026-11-30'), 0) AS sold,
            COALESCE((SELECT SUM(d.quantity) FROM donations d
                      JOIN inventory_batches ib ON ib.batch_id = d.batch_id
                      JOIN products p ON p.product_id = ib.product_id
                      WHERE p.category_id = c.category_id AND d.status = 'completed' AND d.donation_date BETWEEN '2026-09-01' AND '2026-11-30'), 0) AS donated,
            COALESCE((SELECT SUM(w.quantity) FROM waste_records w
                      JOIN inventory_batches ib ON ib.batch_id = w.batch_id
                      JOIN products p ON p.product_id = ib.product_id
                      WHERE p.category_id = c.category_id AND w.waste_date BETWEEN '2026-09-01' AND '2026-11-30'), 0) AS wasted
        FROM categories c
        ORDER BY c.category_id
        """
    ).fetchall()

    print("\nCategory Waste Rates:")
    for row in cat_rows:
        c_denom = row["sold"] + row["donated"] + row["wasted"]
        if c_denom > 0:
            c_rate = (row["wasted"] / c_denom) * 100.0
        else:
            c_rate = 0.0
        print("  - " + row["category_name"].ljust(24) + ": " + format(c_rate, "5.2f") + "% (wasted=" + format(row["wasted"], "7.1f") + " kg)")

    conn.close()


if __name__ == "__main__":
    run_checks()
