"""
db.py — SQLite connection management, input validation, and shared query helpers.

All SQL queries use parameterized placeholders (?) to prevent SQL injection.
All dates follow YYYY-MM-DD and all quantities are in kg (money in USD).
"""

import os
import sqlite3
from datetime import date, datetime, timedelta

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "data", "foodwaste.db")

# Default UI date boundaries and simulation as-of date
DEFAULT_START_DATE = "2026-09-01"
DEFAULT_END_DATE = "2026-11-30"
AS_OF_DATE = "2026-11-30"
AS_OF_DATE_OBJ = date(2026, 11, 30)

VALID_METRICS = {"quantity", "cost"}
VALID_WINDOWS = {1, 3, 7, 14}
VALID_GRANULARITIES = {"day", "week"}


class ValidationError(ValueError):
    """Raised when a query parameter fails validation (mapped to HTTP 400)."""


def get_connection() -> sqlite3.Connection:
    """Open a SQLite connection with row dictionary access and FK enforcement."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def _parse_iso_date(value: str, field_name: str) -> date:
    """Parse a strict YYYY-MM-DD string or raise ValidationError."""
    if not value or len(value) != 10:
        raise ValidationError(f"Invalid {field_name}: '{value}'. Expected YYYY-MM-DD.")
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValidationError(f"Invalid {field_name}: '{value}'. Expected YYYY-MM-DD.") from exc


def parse_common_filters(args, conn: sqlite3.Connection) -> dict:
    """
    Validate and normalize shared query parameters from Flask request.args.

    Returns a dictionary with start_date, end_date, branch_id, category_id,
    metric, window, and granularity.
    """
    raw_start = args.get("start_date", DEFAULT_START_DATE).strip() or DEFAULT_START_DATE
    raw_end = args.get("end_date", DEFAULT_END_DATE).strip() or DEFAULT_END_DATE

    start_dt = _parse_iso_date(raw_start, "start_date")
    end_dt = _parse_iso_date(raw_end, "end_date")
    if start_dt > end_dt:
        raise ValidationError("start_date must be on or before end_date.")
    if (end_dt - start_dt).days > 366:
        raise ValidationError("Date range cannot exceed 366 days.")

    # Optional branch_id filter
    raw_branch = args.get("branch_id", "").strip()
    branch_id = None
    if raw_branch and raw_branch.lower() != "all":
        try:
            branch_id = int(raw_branch)
        except ValueError as exc:
            raise ValidationError(f"Invalid branch_id: '{raw_branch}'. Must be an integer.") from exc
        if branch_id <= 0:
            raise ValidationError("branch_id must be a positive integer.")
        exists = conn.execute("SELECT 1 FROM branches WHERE branch_id = ?", (branch_id,)).fetchone()
        if not exists:
            raise ValidationError(f"branch_id {branch_id} does not exist.")

    # Optional category_id filter
    raw_cat = args.get("category_id", "").strip()
    category_id = None
    if raw_cat and raw_cat.lower() != "all":
        try:
            category_id = int(raw_cat)
        except ValueError as exc:
            raise ValidationError(f"Invalid category_id: '{raw_cat}'. Must be an integer.") from exc
        if category_id <= 0:
            raise ValidationError("category_id must be a positive integer.")
        exists = conn.execute("SELECT 1 FROM categories WHERE category_id = ?", (category_id,)).fetchone()
        if not exists:
            raise ValidationError(f"category_id {category_id} does not exist.")

    # Metric selector ('quantity' in kg or 'cost' in USD)
    metric = args.get("metric", "quantity").strip().lower() or "quantity"
    if metric not in VALID_METRICS:
        raise ValidationError(f"Invalid metric: '{metric}'. Allowed values: quantity, cost.")

    # Near-expiry window selector (1, 3, 7, or 14 days)
    raw_window = args.get("window", "7").strip() or "7"
    try:
        window = int(raw_window)
    except ValueError as exc:
        raise ValidationError(f"Invalid window: '{raw_window}'. Must be 1, 3, 7, or 14.") from exc
    if window not in VALID_WINDOWS:
        raise ValidationError(f"Invalid window: {window}. Allowed values: 1, 3, 7, 14.")

    # Trend chart granularity ('day' or 'week')
    granularity = args.get("granularity", "day").strip().lower() or "day"
    if granularity not in VALID_GRANULARITIES:
        raise ValidationError(f"Invalid granularity: '{granularity}'. Allowed values: day, week.")

    return {
        "start_date": raw_start,
        "end_date": raw_end,
        "start_dt": start_dt,
        "end_dt": end_dt,
        "branch_id": branch_id,
        "category_id": category_id,
        "metric": metric,
        "window": window,
        "granularity": granularity,
    }


def _scope_clause(branch_id, category_id, alias_batch="ib", alias_prod="p"):
    """Build reusable SQL WHERE predicates and parameter tuple for branch/category."""
    clauses = []
    params = []
    if branch_id is not None:
        clauses.append(f"{alias_batch}.branch_id = ?")
        params.append(branch_id)
    if category_id is not None:
        clauses.append(f"{alias_prod}.category_id = ?")
        params.append(category_id)
    sql = (" AND " + " AND ".join(clauses)) if clauses else ""
    return sql, params


def get_last_refresh(conn: sqlite3.Connection) -> str:
    """Return the most recent successful import timestamp."""
    row = conn.execute(
        "SELECT imported_at FROM data_import_log ORDER BY import_id DESC LIMIT 1"
    ).fetchone()
    return row["imported_at"] if row else "Unknown"


def get_filter_options(conn: sqlite3.Connection) -> dict:
    """Return dropdown options (branches, categories), date bounds, and last refresh."""
    branches = [
        dict(r)
        for r in conn.execute(
            "SELECT branch_id, branch_name, city, country, latitude, longitude FROM branches ORDER BY branch_id"
        ).fetchall()
    ]
    categories = [
        dict(r)
        for r in conn.execute(
            "SELECT category_id, category_name FROM categories ORDER BY category_id"
        ).fetchall()
    ]
    return {
        "branches": branches,
        "categories": categories,
        "date_bounds": {
            "min_date": DEFAULT_START_DATE,
            "max_date": DEFAULT_END_DATE,
            "as_of_date": AS_OF_DATE,
        },
        "last_refresh": get_last_refresh(conn),
    }


def get_summary(conn: sqlite3.Connection, f: dict) -> dict:
    """Compute the 5 dashboard KPI metrics for the active filters."""
    scope_sql, scope_params = _scope_clause(f["branch_id"], f["category_id"])
    start_d, end_d = f["start_date"], f["end_date"]

    waste_row = conn.execute(
        f"""
        SELECT
            COALESCE(SUM(w.quantity), 0) AS waste_kg,
            COALESCE(SUM(w.quantity * ib.unit_cost), 0) AS waste_cost
        FROM waste_records w
        JOIN inventory_batches ib ON ib.batch_id = w.batch_id
        JOIN products p ON p.product_id = ib.product_id
        WHERE w.waste_date BETWEEN ? AND ? {scope_sql}
        """,
        [start_d, end_d] + scope_params,
    ).fetchone()

    sold_row = conn.execute(
        f"""
        SELECT COALESCE(SUM(s.quantity), 0) AS sold_kg
        FROM sales s
        JOIN inventory_batches ib ON ib.batch_id = s.batch_id
        JOIN products p ON p.product_id = ib.product_id
        WHERE s.sale_date BETWEEN ? AND ? {scope_sql}
        """,
        [start_d, end_d] + scope_params,
    ).fetchone()

    donated_row = conn.execute(
        f"""
        SELECT COALESCE(SUM(d.quantity), 0) AS donated_kg
        FROM donations d
        JOIN inventory_batches ib ON ib.batch_id = d.batch_id
        JOIN products p ON p.product_id = ib.product_id
        WHERE d.status = 'completed'
          AND d.donation_date BETWEEN ? AND ? {scope_sql}
        """,
        [start_d, end_d] + scope_params,
    ).fetchone()

    # Near-expiry ignores start_date/end_date; evaluated at AS_OF_DATE (2026-11-30)
    near_row = conn.execute(
        f"""
        SELECT COALESCE(SUM(ib.quantity_on_hand), 0) AS near_expiry_kg
        FROM inventory_batches ib
        JOIN products p ON p.product_id = ib.product_id
        WHERE ib.quantity_on_hand > 0
          AND CAST(julianday(ib.expiry_date) - julianday(?) AS INTEGER) <= ?
          {scope_sql}
        """,
        [AS_OF_DATE, f["window"]] + scope_params,
    ).fetchone()

    waste_kg = round(waste_row["waste_kg"], 2)
    waste_cost = round(waste_row["waste_cost"], 2)
    sold_kg = round(sold_row["sold_kg"], 2)
    donated_kg = round(donated_row["donated_kg"], 2)
    near_expiry_kg = round(near_row["near_expiry_kg"], 2)

    denom = sold_kg + donated_kg + waste_kg
    waste_rate = round((waste_kg / denom) * 100.0, 2) if denom > 0 else None

    return {
        "waste_kg": waste_kg,
        "waste_cost": waste_cost,
        "sold_kg": sold_kg,
        "donated_kg": donated_kg,
        "waste_rate": waste_rate,
        "near_expiry_kg": near_expiry_kg,
        "as_of_date": AS_OF_DATE,
        "window": f["window"],
    }


def get_waste_trend(conn: sqlite3.Connection, f: dict) -> dict:
    """Return daily or weekly waste series (kg or USD), filling zero days/weeks."""
    scope_sql, scope_params = _scope_clause(f["branch_id"], f["category_id"])
    val_expr = "w.quantity" if f["metric"] == "quantity" else "w.quantity * ib.unit_cost"

    rows = conn.execute(
        f"""
        SELECT w.waste_date AS dt, COALESCE(SUM({val_expr}), 0) AS val
        FROM waste_records w
        JOIN inventory_batches ib ON ib.batch_id = w.batch_id
        JOIN products p ON p.product_id = ib.product_id
        WHERE w.waste_date BETWEEN ? AND ? {scope_sql}
        GROUP BY w.waste_date
        ORDER BY w.waste_date
        """,
        [f["start_date"], f["end_date"]] + scope_params,
    ).fetchall()

    daily_map = {r["dt"]: float(r["val"]) for r in rows}

    if f["granularity"] == "day":
        series = []
        cur = f["start_dt"]
        while cur <= f["end_dt"]:
            ds = cur.isoformat()
            series.append({"date": ds, "value": round(daily_map.get(ds, 0.0), 2)})
            cur += timedelta(days=1)
    else:
        # Group into Monday-aligned weeks covering [start_dt, end_dt]
        week_totals = {}
        cur = f["start_dt"]
        while cur <= f["end_dt"]:
            week_start = (cur - timedelta(days=cur.weekday())).isoformat()
            week_totals[week_start] = week_totals.get(week_start, 0.0) + daily_map.get(cur.isoformat(), 0.0)
            cur += timedelta(days=1)
        series = [{"date": wk, "value": round(val, 2)} for wk, val in sorted(week_totals.items())]

    return {
        "granularity": f["granularity"],
        "metric": f["metric"],
        "data": series,
    }


def get_treemap(conn: sqlite3.Connection, f: dict) -> dict:
    """Return nested Category -> Product waste breakdown in kg or USD."""
    scope_sql, scope_params = _scope_clause(f["branch_id"], f["category_id"])
    val_expr = "w.quantity" if f["metric"] == "quantity" else "w.quantity * ib.unit_cost"

    rows = conn.execute(
        f"""
        SELECT
            c.category_id,
            c.category_name,
            p.product_id,
            p.product_name,
            COALESCE(SUM({val_expr}), 0) AS val
        FROM waste_records w
        JOIN inventory_batches ib ON ib.batch_id = w.batch_id
        JOIN products p ON p.product_id = ib.product_id
        JOIN categories c ON c.category_id = p.category_id
        WHERE w.waste_date BETWEEN ? AND ? {scope_sql}
        GROUP BY c.category_id, c.category_name, p.product_id, p.product_name
        HAVING val > 0
        ORDER BY c.category_name, val DESC
        """,
        [f["start_date"], f["end_date"]] + scope_params,
    ).fetchall()

    categories_map = {}
    total = 0.0
    for r in rows:
        val = round(float(r["val"]), 2)
        if val <= 0:
            continue
        total += val
        cid = r["category_id"]
        if cid not in categories_map:
            categories_map[cid] = {
                "name": r["category_name"],
                "category_id": cid,
                "children": [],
            }
        categories_map[cid]["children"].append(
            {"name": r["product_name"], "product_id": r["product_id"], "value": val}
        )

    return {
        "metric": f["metric"],
        "total": round(total, 2),
        "children": list(categories_map.values()),
    }


def get_food_flow(conn: sqlite3.Connection, f: dict) -> dict:
    """
    Compute mass-balanced Sankey flows (always in kg):
      Opening stock + Received -> Available -> Sold, Donated, Wasted, Still in stock.
    """
    scope_sql, scope_params = _scope_clause(f["branch_id"], f["category_id"])
    start_d, end_d = f["start_date"], f["end_date"]

    # Totals strictly before start_date determine Opening Stock
    rec_before = conn.execute(
        f"""
        SELECT COALESCE(SUM(ib.quantity_received), 0)
        FROM inventory_batches ib
        JOIN products p ON p.product_id = ib.product_id
        WHERE ib.received_date < ? {scope_sql}
        """,
        [start_d] + scope_params,
    ).fetchone()[0]

    sold_before = conn.execute(
        f"""
        SELECT COALESCE(SUM(s.quantity), 0)
        FROM sales s
        JOIN inventory_batches ib ON ib.batch_id = s.batch_id
        JOIN products p ON p.product_id = ib.product_id
        WHERE s.sale_date < ? {scope_sql}
        """,
        [start_d] + scope_params,
    ).fetchone()[0]

    don_before = conn.execute(
        f"""
        SELECT COALESCE(SUM(d.quantity), 0)
        FROM donations d
        JOIN inventory_batches ib ON ib.batch_id = d.batch_id
        JOIN products p ON p.product_id = ib.product_id
        WHERE d.status = 'completed' AND d.donation_date < ? {scope_sql}
        """,
        [start_d] + scope_params,
    ).fetchone()[0]

    waste_before = conn.execute(
        f"""
        SELECT COALESCE(SUM(w.quantity), 0)
        FROM waste_records w
        JOIN inventory_batches ib ON ib.batch_id = w.batch_id
        JOIN products p ON p.product_id = ib.product_id
        WHERE w.waste_date < ? {scope_sql}
        """,
        [start_d] + scope_params,
    ).fetchone()[0]

    # In-range receipts and outflows
    rec_in = conn.execute(
        f"""
        SELECT COALESCE(SUM(ib.quantity_received), 0)
        FROM inventory_batches ib
        JOIN products p ON p.product_id = ib.product_id
        WHERE ib.received_date BETWEEN ? AND ? {scope_sql}
        """,
        [start_d, end_d] + scope_params,
    ).fetchone()[0]

    sold_in = conn.execute(
        f"""
        SELECT COALESCE(SUM(s.quantity), 0)
        FROM sales s
        JOIN inventory_batches ib ON ib.batch_id = s.batch_id
        JOIN products p ON p.product_id = ib.product_id
        WHERE s.sale_date BETWEEN ? AND ? {scope_sql}
        """,
        [start_d, end_d] + scope_params,
    ).fetchone()[0]

    don_in = conn.execute(
        f"""
        SELECT COALESCE(SUM(d.quantity), 0)
        FROM donations d
        JOIN inventory_batches ib ON ib.batch_id = d.batch_id
        JOIN products p ON p.product_id = ib.product_id
        WHERE d.status = 'completed' AND d.donation_date BETWEEN ? AND ? {scope_sql}
        """,
        [start_d, end_d] + scope_params,
    ).fetchone()[0]

    waste_in = conn.execute(
        f"""
        SELECT COALESCE(SUM(w.quantity), 0)
        FROM waste_records w
        JOIN inventory_batches ib ON ib.batch_id = w.batch_id
        JOIN products p ON p.product_id = ib.product_id
        WHERE w.waste_date BETWEEN ? AND ? {scope_sql}
        """,
        [start_d, end_d] + scope_params,
    ).fetchone()[0]

    opening = round(max(0.0, rec_before - sold_before - don_before - waste_before), 2)
    received = round(float(rec_in), 2)
    available = round(opening + received, 2)
    sold = round(float(sold_in), 2)
    donated = round(float(don_in), 2)
    wasted = round(float(waste_in), 2)
    still_in_stock = round(max(0.0, available - sold - donated - wasted), 2)

    raw_links = [
        {"from": "Opening stock", "to": "Available", "value": opening},
        {"from": "Received", "to": "Available", "value": received},
        {"from": "Available", "to": "Sold", "value": sold},
        {"from": "Available", "to": "Donated", "value": donated},
        {"from": "Available", "to": "Wasted", "value": wasted},
        {"from": "Available", "to": "Still in stock", "value": still_in_stock},
    ]
    # Omit zero-value links as required by spec
    links = [lnk for lnk in raw_links if lnk["value"] > 0]

    return {
        "links": links,
        "totals": {
            "opening": opening,
            "received": received,
            "available": available,
            "sold": sold,
            "donated": donated,
            "wasted": wasted,
            "still_in_stock": still_in_stock,
        },
    }


def get_branch_map(conn: sqlite3.Connection, f: dict) -> list:
    """
    Return waste metrics for ALL 8 branches (ignoring branch_id filter so the map
    always displays every branch and lets the user click to toggle selection).
    Respects start_date, end_date, category_id, and window.
    """
    cat_clause = "AND p.category_id = ?" if f["category_id"] is not None else ""
    cat_param = [f["category_id"]] if f["category_id"] is not None else []
    start_d, end_d = f["start_date"], f["end_date"]

    rows = conn.execute(
        f"""
        SELECT
            b.branch_id,
            b.branch_name,
            b.city,
            b.country,
            b.latitude,
            b.longitude,
            COALESCE((
                SELECT SUM(w.quantity)
                FROM waste_records w
                JOIN inventory_batches ib ON ib.batch_id = w.batch_id
                JOIN products p ON p.product_id = ib.product_id
                WHERE ib.branch_id = b.branch_id
                  AND w.waste_date BETWEEN ? AND ? {cat_clause}
            ), 0) AS waste_kg,
            COALESCE((
                SELECT SUM(w.quantity * ib.unit_cost)
                FROM waste_records w
                JOIN inventory_batches ib ON ib.batch_id = w.batch_id
                JOIN products p ON p.product_id = ib.product_id
                WHERE ib.branch_id = b.branch_id
                  AND w.waste_date BETWEEN ? AND ? {cat_clause}
            ), 0) AS waste_cost,
            COALESCE((
                SELECT SUM(s.quantity)
                FROM sales s
                JOIN inventory_batches ib ON ib.batch_id = s.batch_id
                JOIN products p ON p.product_id = ib.product_id
                WHERE ib.branch_id = b.branch_id
                  AND s.sale_date BETWEEN ? AND ? {cat_clause}
            ), 0) AS sold_kg,
            COALESCE((
                SELECT SUM(d.quantity)
                FROM donations d
                JOIN inventory_batches ib ON ib.batch_id = d.batch_id
                JOIN products p ON p.product_id = ib.product_id
                WHERE ib.branch_id = b.branch_id
                  AND d.status = 'completed'
                  AND d.donation_date BETWEEN ? AND ? {cat_clause}
            ), 0) AS donated_kg,
            COALESCE((
                SELECT SUM(ib.quantity_on_hand)
                FROM inventory_batches ib
                JOIN products p ON p.product_id = ib.product_id
                WHERE ib.branch_id = b.branch_id
                  AND ib.quantity_on_hand > 0
                  AND CAST(julianday(ib.expiry_date) - julianday(?) AS INTEGER) <= ? {cat_clause}
            ), 0) AS near_expiry_kg
        FROM branches b
        ORDER BY b.branch_id
        """,
        [start_d, end_d] + cat_param
        + [start_d, end_d] + cat_param
        + [start_d, end_d] + cat_param
        + [start_d, end_d] + cat_param
        + [AS_OF_DATE, f["window"]] + cat_param,
    ).fetchall()

    results = []
    for r in rows:
        w_kg = round(float(r["waste_kg"]), 2)
        w_cost = round(float(r["waste_cost"]), 2)
        s_kg = round(float(r["sold_kg"]), 2)
        d_kg = round(float(r["donated_kg"]), 2)
        near_kg = round(float(r["near_expiry_kg"]), 2)
        denom = s_kg + d_kg + w_kg
        rate = round((w_kg / denom) * 100.0, 2) if denom > 0 else None

        results.append(
            {
                "branch_id": r["branch_id"],
                "branch_name": r["branch_name"],
                "city": r["city"],
                "country": r["country"],
                "latitude": r["latitude"],
                "longitude": r["longitude"],
                "waste_kg": w_kg,
                "waste_cost": w_cost,
                "sold_kg": s_kg,
                "donated_kg": d_kg,
                "waste_rate": rate,
                "near_expiry_kg": near_kg,
                "selected": f["branch_id"] == r["branch_id"],
            }
        )
    return results


def get_calendar(conn: sqlite3.Connection, f: dict) -> list:
    """Return one row per day in [start_date, end_date] (including zeros) for the heatmap."""
    scope_sql, scope_params = _scope_clause(f["branch_id"], f["category_id"])
    val_expr = "w.quantity" if f["metric"] == "quantity" else "w.quantity * ib.unit_cost"

    rows = conn.execute(
        f"""
        SELECT w.waste_date AS dt, COALESCE(SUM({val_expr}), 0) AS val
        FROM waste_records w
        JOIN inventory_batches ib ON ib.batch_id = w.batch_id
        JOIN products p ON p.product_id = ib.product_id
        WHERE w.waste_date BETWEEN ? AND ? {scope_sql}
        GROUP BY w.waste_date
        """,
        [f["start_date"], f["end_date"]] + scope_params,
    ).fetchall()
    daily_map = {r["dt"]: round(float(r["val"]), 2) for r in rows}

    # Weekday order Sun..Sat or Mon..Sun; using Mon..Sun for clear Thursday-Saturday highlight
    weekday_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    result = []
    cur = f["start_dt"]
    while cur <= f["end_dt"]:
        ds = cur.isoformat()
        week_monday = cur - timedelta(days=cur.weekday())
        result.append(
            {
                "date": ds,
                "weekday": weekday_names[cur.weekday()],
                "weekday_index": cur.weekday(),
                "week": week_monday.isoformat(),
                "week_label": week_monday.strftime("%b %d"),
                "value": daily_map.get(ds, 0.0),
            }
        )
        cur += timedelta(days=1)
    return result


def get_expiry_risk_rows(conn: sqlite3.Connection, f: dict) -> list:
    """
    Evaluate expiry risk for every active batch (quantity_on_hand > 0) at AS_OF_DATE.
    Respects branch_id and category_id only (ignores date range).
    """
    scope_sql, scope_params = _scope_clause(f["branch_id"], f["category_id"])

    # 14-day sales window ending on AS_OF_DATE (2026-11-17 through 2026-11-30 inclusive)
    sales_start = (AS_OF_DATE_OBJ - timedelta(days=13)).isoformat()

    rows = conn.execute(
        f"""
        WITH recent_sales AS (
            SELECT
                ib.branch_id,
                ib.product_id,
                COALESCE(SUM(s.quantity), 0) / 14.0 AS avg_daily_sales
            FROM sales s
            JOIN inventory_batches ib ON ib.batch_id = s.batch_id
            WHERE s.sale_date BETWEEN ? AND ?
            GROUP BY ib.branch_id, ib.product_id
        )
        SELECT
            ib.batch_id,
            ib.branch_id,
            b.branch_name,
            p.category_id,
            c.category_name,
            ib.product_id,
            p.product_name,
            ib.expiry_date,
            ib.quantity_on_hand AS on_hand,
            ib.unit_cost,
            CAST(julianday(ib.expiry_date) - julianday(?) AS INTEGER) AS days_to_expiry,
            COALESCE(rs.avg_daily_sales, 0.0) AS avg_daily_sales,
            (
                SELECT COALESCE(SUM(ib2.quantity_on_hand), 0)
                FROM inventory_batches ib2
                WHERE ib2.branch_id = ib.branch_id
                  AND ib2.product_id = ib.product_id
                  AND ib2.quantity_on_hand > 0
                  AND ib2.expiry_date <= ib.expiry_date
            ) AS cumulative_stock
        FROM inventory_batches ib
        JOIN branches b ON b.branch_id = ib.branch_id
        JOIN products p ON p.product_id = ib.product_id
        JOIN categories c ON c.category_id = p.category_id
        LEFT JOIN recent_sales rs
               ON rs.branch_id = ib.branch_id AND rs.product_id = ib.product_id
        WHERE ib.quantity_on_hand > 0 {scope_sql}
        ORDER BY days_to_expiry ASC, on_hand DESC
        """,
        [sales_start, AS_OF_DATE, AS_OF_DATE] + scope_params,
    ).fetchall()

    results = []
    for r in rows:
        on_hand = round(float(r["on_hand"]), 2)
        avg_sales = round(float(r["avg_daily_sales"]), 2)
        cum_stock = round(float(r["cumulative_stock"]), 2)
        days_left = int(r["days_to_expiry"])
        value_usd = round(on_hand * float(r["unit_cost"]), 2)

        will_not_sell = cum_stock > (float(r["avg_daily_sales"]) * (days_left + 1))
        within_7 = days_left <= 7

        if within_7 and will_not_sell:
            risk = "High"
            action = "Check donation eligibility" if days_left <= 2 else "Consider markdown under policy"
        elif within_7 or will_not_sell:
            risk = "Medium"
            action = "Monitor closely"
        else:
            risk = "Low"
            action = "Monitor"

        results.append(
            {
                "batch_id": r["batch_id"],
                "branch_id": r["branch_id"],
                "branch_name": r["branch_name"],
                "category_id": r["category_id"],
                "category_name": r["category_name"],
                "product_id": r["product_id"],
                "product_name": r["product_name"],
                "expiry_date": r["expiry_date"],
                "on_hand": on_hand,
                "avg_daily_sales": avg_sales,
                "cumulative_stock": cum_stock,
                "days_to_expiry": days_left,
                "will_not_sell": will_not_sell,
                "value": value_usd,
                "risk": risk,
                "action": action,
            }
        )

    return results


def get_near_expiry_rows(conn: sqlite3.Connection, f: dict) -> list:
    """Filter active batches within window days and sort: High first, then days, then quantity desc."""
    risk_rank = {"High": 0, "Medium": 1, "Low": 2}
    all_rows = get_expiry_risk_rows(conn, f)
    filtered = [row for row in all_rows if row["days_to_expiry"] <= f["window"]]
    filtered.sort(key=lambda row: (risk_rank[row["risk"]], row["days_to_expiry"], -row["on_hand"]))
    return filtered
