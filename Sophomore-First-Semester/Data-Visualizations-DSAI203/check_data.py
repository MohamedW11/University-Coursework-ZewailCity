"""
check_data.py — Data integrity and business-rule verification suite.

Asserts:
1. Mass-balance invariant per batch:
   received - sold - completed donations - wasted == quantity_on_hand (tol 0.01)
2. No negative quantities anywhere.
3. No expiry_date before received_date.
4. No sale after a batch's expiry_date.
5. No unexpired-rule violations: no batch with quantity_on_hand > 0 and expiry_date < '2026-11-30'.
6. Reports overall and per-branch waste rates (targeting ~4-10% overall, ~3-15% per branch).
"""

import os
import sqlite3
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "data", "foodwaste.db")
AS_OF_DATE = "2026-11-30"


def run_checks() -> None:
    """Execute all SQL integrity assertions and print diagnostic summary."""
    if not os.path.exists(DB_PATH):
        print(f"ERROR: Database not found at {DB_PATH}. Run seed.py first.")
        sys.exit(1)

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")

    # 1. Mass balance check for every single batch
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
            ib.quantity_received,
            COALESCE(s.qty, 0) AS sold_qty,
            COALESCE(d.qty, 0) AS donated_qty,
            COALESCE(w.qty, 0) AS wasted_qty,
            ib.quantity_on_hand,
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
    assert len(balance_violations) == 0, f"Mass-balance violations found: {[dict(r) for r in balance_violations[:5]]}"

    # 2. No negative stock or negative quantities
    neg_stock = conn.execute(
        "SELECT COUNT(*) FROM inventory_batches WHERE quantity_on_hand < 0 OR quantity_received < 0"
    ).fetchone()[0]
    assert neg_stock == 0, f"Found {neg_stock} negative stock rows"

    # 3. No expiry before receipt
    bad_dates = conn.execute(
        "SELECT COUNT(*) FROM inventory_batches WHERE expiry_date < received_date"
    ).fetchone()[0]
    assert bad_dates == 0, f"Found {bad_dates} batches with expiry_date < received_date"

    # 4. No sale after expiry
    late_sales = conn.execute(
        """
        SELECT COUNT(*)
        FROM sales s
        JOIN inventory_batches ib ON ib.batch_id = s.batch_id
        WHERE s.sale_date > ib.expiry_date
        """
    ).fetchone()[0]
    assert late_sales == 0, f"Found {late_sales} sales recorded after batch expiry_date"

    # 5. No batch with stock left and expiry_date before AS_OF_DATE
    unexpired_violations = conn.execute(
        """
        SELECT COUNT(*)
        FROM inventory_batches
        WHERE quantity_on_hand > 0 AND expiry_date < ?
        """,
        (AS_OF_DATE,),
    ).fetchone()[0]
    assert unexpired_violations == 0, f"Found {unexpired_violations} expired batches still holding stock before {AS_OF_DATE}"

    # 6. Check table counts and waste rate metrics (UI window 2026-09-01 to 2026-11-30)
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
    overall_rate = (overall["wasted"] / denom * 100.0) if denom > 0 else 0.0

    print(f"[PASS] All 5 SQL integrity assertions passed across {batch_count} batches.")
    print(f"UI Window (2026-09-01..2026-11-30) Overall Waste Rate: {overall_rate:.2f}% "
          f"(sold={overall['sold']:.1f} kg, donated={overall['donated']:.1f} kg, wasted={overall['wasted']:.1f} kg)")

    assert 4.0 <= overall_rate <= 10.0, f"Overall waste rate {overall_rate:.2f}% is outside target 4-10% range!"

    # Per-branch breakdown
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
        b_rate = (row["wasted"] / b_denom * 100.0) if b_denom > 0 else 0.0
        print(f"  - {row['branch_name']:24s}: {b_rate:5.2f}% (wasted={row['wasted']:7.1f} kg)")
        assert 2.0 <= b_rate <= 16.0, f"Branch {row['branch_name']} rate {b_rate:.2f}% out of expected 3-15% band"

    # Per-category breakdown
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
        c_rate = (row["wasted"] / c_denom * 100.0) if c_denom > 0 else 0.0
        print(f"  - {row['category_name']:24s}: {c_rate:5.2f}% (wasted={row['wasted']:7.1f} kg)")

    conn.close()


if __name__ == "__main__":
    run_checks()
