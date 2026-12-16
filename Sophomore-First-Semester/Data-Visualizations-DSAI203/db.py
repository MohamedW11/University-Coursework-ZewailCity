# Database helper functions and SQL queries for the Food Waste Dashboard

import os
import sqlite3
from datetime import date, datetime, timedelta

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "data", "foodwaste.db")

DEFAULT_START_DATE = "2026-09-01"
DEFAULT_END_DATE = "2026-11-30"
AS_OF_DATE = "2026-11-30"
AS_OF_DATE_OBJ = date(2026, 11, 30)

VALID_METRICS = ["quantity", "cost"]
VALID_WINDOWS = [1, 3, 7, 14]
VALID_GRANULARITIES = ["day", "week"]


class ValidationError(ValueError):
    pass

# Open a SQLite database connection
def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def parse_iso_date(value, field_name):
    # Check that a date string matches YYYY-MM-DD
    if not value or len(value) != 10:
        raise ValidationError("Invalid " + field_name + ": '" + str(value) + "'. Expected YYYY-MM-DD.")
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        raise ValidationError("Invalid " + field_name + ": '" + str(value) + "'. Expected YYYY-MM-DD.")


def parse_common_filters(args, conn):
    # Read and validate query parameters from the request
    raw_start = args.get("start_date", DEFAULT_START_DATE).strip()
    if not raw_start:
        raw_start = DEFAULT_START_DATE

    raw_end = args.get("end_date", DEFAULT_END_DATE).strip()
    if not raw_end:
        raw_end = DEFAULT_END_DATE

    start_dt = parse_iso_date(raw_start, "start_date")
    end_dt = parse_iso_date(raw_end, "end_date")

    if start_dt > end_dt:
        raise ValidationError("start_date must be on or before end_date.")
    if (end_dt - start_dt).days > 366:
        raise ValidationError("Date range cannot exceed 366 days.")

    # Optional branch filter
    raw_branch = args.get("branch_id", "").strip()
    branch_id = None
    if raw_branch and raw_branch.lower() != "all":
        try:
            branch_id = int(raw_branch)
        except ValueError:
            raise ValidationError("Invalid branch_id: '" + raw_branch + "'. Must be an integer.")
        if branch_id <= 0:
            raise ValidationError("branch_id must be a positive integer.")
        exists = conn.execute("SELECT 1 FROM branches WHERE branch_id = ?", (branch_id,)).fetchone()
        if not exists:
            raise ValidationError("branch_id " + str(branch_id) + " does not exist.")

    # Optional category filter
    raw_cat = args.get("category_id", "").strip()
    category_id = None
    if raw_cat and raw_cat.lower() != "all":
        try:
            category_id = int(raw_cat)
        except ValueError:
            raise ValidationError("Invalid category_id: '" + raw_cat + "'. Must be an integer.")
        if category_id <= 0:
            raise ValidationError("category_id must be a positive integer.")
        exists = conn.execute("SELECT 1 FROM categories WHERE category_id = ?", (category_id,)).fetchone()
        if not exists:
            raise ValidationError("category_id " + str(category_id) + " does not exist.")

    # Metric: quantity (kg) or cost (USD)
    metric = args.get("metric", "quantity").strip().lower()
    if not metric:
        metric = "quantity"
    if metric not in VALID_METRICS:
        raise ValidationError("Invalid metric: '" + metric + "'. Allowed values: quantity, cost.")

    # Near-expiry window in days
    raw_window = args.get("window", "7").strip()
    if not raw_window:
        raw_window = "7"
    try:
        window = int(raw_window)
    except ValueError:
        raise ValidationError("Invalid window: '" + raw_window + "'. Must be 1, 3, 7, or 14.")
    if window not in VALID_WINDOWS:
        raise ValidationError("Invalid window: " + str(window) + ". Allowed values: 1, 3, 7, 14.")

    # Trend chart grouping: day or week
    granularity = args.get("granularity", "day").strip().lower()
    if not granularity:
        granularity = "day"
    if granularity not in VALID_GRANULARITIES:
        raise ValidationError("Invalid granularity: '" + granularity + "'. Allowed values: day, week.")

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


def build_scope_filter(branch_id, category_id):
    # Build optional SQL WHERE part and parameter list for branch and category
    sql = ""
    params = []
    if branch_id is not None:
        sql += " AND ib.branch_id = ?"
        params.append(branch_id)
    if category_id is not None:
        sql += " AND p.category_id = ?"
        params.append(category_id)
    return sql, params


def get_last_refresh(conn):
    # Get the latest import timestamp from the log table
    row = conn.execute(
        "SELECT imported_at FROM data_import_log ORDER BY import_id DESC LIMIT 1"
    ).fetchone()
    if row:
        return row["imported_at"]
    return "Unknown"


def get_filter_options(conn):
    # Return branch and category lists for the filter dropdowns
    branch_rows = conn.execute(
        "SELECT branch_id, branch_name, city, country, latitude, longitude FROM branches ORDER BY branch_id"
    ).fetchall()
    branches = []
    for r in branch_rows:
        branches.append(dict(r))

    cat_rows = conn.execute(
        "SELECT category_id, category_name FROM categories ORDER BY category_id"
    ).fetchall()
    categories = []
    for r in cat_rows:
        categories.append(dict(r))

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


def get_summary(conn, f):
    # Calculate the 5 KPI card values
    scope_sql, scope_params = build_scope_filter(f["branch_id"], f["category_id"])
    start_d = f["start_date"]
    end_d = f["end_date"]

    waste_sql = (
        "SELECT COALESCE(SUM(w.quantity), 0) AS waste_kg, "
        "COALESCE(SUM(w.quantity * ib.unit_cost), 0) AS waste_cost "
        "FROM waste_records w "
        "JOIN inventory_batches ib ON ib.batch_id = w.batch_id "
        "JOIN products p ON p.product_id = ib.product_id "
        "WHERE w.waste_date BETWEEN ? AND ?" + scope_sql
    )
    waste_row = conn.execute(waste_sql, [start_d, end_d] + scope_params).fetchone()

    sold_sql = (
        "SELECT COALESCE(SUM(s.quantity), 0) AS sold_kg "
        "FROM sales s "
        "JOIN inventory_batches ib ON ib.batch_id = s.batch_id "
        "JOIN products p ON p.product_id = ib.product_id "
        "WHERE s.sale_date BETWEEN ? AND ?" + scope_sql
    )
    sold_row = conn.execute(sold_sql, [start_d, end_d] + scope_params).fetchone()

    donated_sql = (
        "SELECT COALESCE(SUM(d.quantity), 0) AS donated_kg "
        "FROM donations d "
        "JOIN inventory_batches ib ON ib.batch_id = d.batch_id "
        "JOIN products p ON p.product_id = ib.product_id "
        "WHERE d.status = 'completed' AND d.donation_date BETWEEN ? AND ?" + scope_sql
    )
    donated_row = conn.execute(donated_sql, [start_d, end_d] + scope_params).fetchone()

    near_sql = (
        "SELECT COALESCE(SUM(ib.quantity_on_hand), 0) AS near_expiry_kg "
        "FROM inventory_batches ib "
        "JOIN products p ON p.product_id = ib.product_id "
        "WHERE ib.quantity_on_hand > 0 "
        "AND CAST(julianday(ib.expiry_date) - julianday(?) AS INTEGER) <= ?" + scope_sql
    )
    near_row = conn.execute(near_sql, [AS_OF_DATE, f["window"]] + scope_params).fetchone()

    waste_kg = round(waste_row["waste_kg"], 2)
    waste_cost = round(waste_row["waste_cost"], 2)
    sold_kg = round(sold_row["sold_kg"], 2)
    donated_kg = round(donated_row["donated_kg"], 2)
    near_expiry_kg = round(near_row["near_expiry_kg"], 2)

    total_out = sold_kg + donated_kg + waste_kg
    if total_out > 0:
        waste_rate = round((waste_kg / total_out) * 100.0, 2)
    else:
        waste_rate = None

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


def get_waste_trend(conn, f):
    # Return daily or weekly waste totals across the selected date range
    scope_sql, scope_params = build_scope_filter(f["branch_id"], f["category_id"])
    if f["metric"] == "quantity":
        val_expr = "w.quantity"
    else:
        val_expr = "w.quantity * ib.unit_cost"

    sql = (
        "SELECT w.waste_date AS dt, COALESCE(SUM(" + val_expr + "), 0) AS val "
        "FROM waste_records w "
        "JOIN inventory_batches ib ON ib.batch_id = w.batch_id "
        "JOIN products p ON p.product_id = ib.product_id "
        "WHERE w.waste_date BETWEEN ? AND ?" + scope_sql + " "
        "GROUP BY w.waste_date ORDER BY w.waste_date"
    )
    rows = conn.execute(sql, [f["start_date"], f["end_date"]] + scope_params).fetchall()

    daily_map = {}
    for r in rows:
        daily_map[r["dt"]] = float(r["val"])

    series = []
    if f["granularity"] == "day":
        cur = f["start_dt"]
        while cur <= f["end_dt"]:
            ds = cur.isoformat()
            val = daily_map.get(ds, 0.0)
            series.append({"date": ds, "value": round(val, 2)})
            cur = cur + timedelta(days=1)
    else:
        week_totals = {}
        cur = f["start_dt"]
        while cur <= f["end_dt"]:
            week_start = (cur - timedelta(days=cur.weekday())).isoformat()
            day_val = daily_map.get(cur.isoformat(), 0.0)
            if week_start not in week_totals:
                week_totals[week_start] = 0.0
            week_totals[week_start] = week_totals[week_start] + day_val
            cur = cur + timedelta(days=1)

        for wk in sorted(week_totals.keys()):
            series.append({"date": wk, "value": round(week_totals[wk], 2)})

    return {
        "granularity": f["granularity"],
        "metric": f["metric"],
        "data": series,
    }


def get_treemap(conn, f):
    # Return nested category -> product waste totals for the treemap
    scope_sql, scope_params = build_scope_filter(f["branch_id"], f["category_id"])
    if f["metric"] == "quantity":
        val_expr = "w.quantity"
    else:
        val_expr = "w.quantity * ib.unit_cost"

    sql = (
        "SELECT c.category_id, c.category_name, p.product_id, p.product_name, "
        "COALESCE(SUM(" + val_expr + "), 0) AS val "
        "FROM waste_records w "
        "JOIN inventory_batches ib ON ib.batch_id = w.batch_id "
        "JOIN products p ON p.product_id = ib.product_id "
        "JOIN categories c ON c.category_id = p.category_id "
        "WHERE w.waste_date BETWEEN ? AND ?" + scope_sql + " "
        "GROUP BY c.category_id, c.category_name, p.product_id, p.product_name "
        "HAVING val > 0 "
        "ORDER BY c.category_name, val DESC"
    )
    rows = conn.execute(sql, [f["start_date"], f["end_date"]] + scope_params).fetchall()

    categories_map = {}
    total = 0.0
    for r in rows:
        val = round(float(r["val"]), 2)
        if val <= 0:
            continue
        total = total + val
        cid = r["category_id"]
        if cid not in categories_map:
            categories_map[cid] = {
                "name": r["category_name"],
                "category_id": cid,
                "children": [],
            }
        categories_map[cid]["children"].append({
            "name": r["product_name"],
            "product_id": r["product_id"],
            "value": val,
        })

    return {
        "metric": f["metric"],
        "total": round(total, 2),
        "children": list(categories_map.values()),
    }


def get_food_flow(conn, f):
    # Calculate mass-balanced food flow in kg for the Sankey chart
    scope_sql, scope_params = build_scope_filter(f["branch_id"], f["category_id"])
    start_d = f["start_date"]
    end_d = f["end_date"]

    # Totals before start_date give Opening stock
    rec_before = conn.execute(
        "SELECT COALESCE(SUM(ib.quantity_received), 0) FROM inventory_batches ib "
        "JOIN products p ON p.product_id = ib.product_id "
        "WHERE ib.received_date < ?" + scope_sql,
        [start_d] + scope_params,
    ).fetchone()[0]

    sold_before = conn.execute(
        "SELECT COALESCE(SUM(s.quantity), 0) FROM sales s "
        "JOIN inventory_batches ib ON ib.batch_id = s.batch_id "
        "JOIN products p ON p.product_id = ib.product_id "
        "WHERE s.sale_date < ?" + scope_sql,
        [start_d] + scope_params,
    ).fetchone()[0]

    don_before = conn.execute(
        "SELECT COALESCE(SUM(d.quantity), 0) FROM donations d "
        "JOIN inventory_batches ib ON ib.batch_id = d.batch_id "
        "JOIN products p ON p.product_id = ib.product_id "
        "WHERE d.status = 'completed' AND d.donation_date < ?" + scope_sql,
        [start_d] + scope_params,
    ).fetchone()[0]

    waste_before = conn.execute(
        "SELECT COALESCE(SUM(w.quantity), 0) FROM waste_records w "
        "JOIN inventory_batches ib ON ib.batch_id = w.batch_id "
        "JOIN products p ON p.product_id = ib.product_id "
        "WHERE w.waste_date < ?" + scope_sql,
        [start_d] + scope_params,
    ).fetchone()[0]

    # Totals inside the selected date range
    rec_in = conn.execute(
        "SELECT COALESCE(SUM(ib.quantity_received), 0) FROM inventory_batches ib "
        "JOIN products p ON p.product_id = ib.product_id "
        "WHERE ib.received_date BETWEEN ? AND ?" + scope_sql,
        [start_d, end_d] + scope_params,
    ).fetchone()[0]

    sold_in = conn.execute(
        "SELECT COALESCE(SUM(s.quantity), 0) FROM sales s "
        "JOIN inventory_batches ib ON ib.batch_id = s.batch_id "
        "JOIN products p ON p.product_id = ib.product_id "
        "WHERE s.sale_date BETWEEN ? AND ?" + scope_sql,
        [start_d, end_d] + scope_params,
    ).fetchone()[0]

    don_in = conn.execute(
        "SELECT COALESCE(SUM(d.quantity), 0) FROM donations d "
        "JOIN inventory_batches ib ON ib.batch_id = d.batch_id "
        "JOIN products p ON p.product_id = ib.product_id "
        "WHERE d.status = 'completed' AND d.donation_date BETWEEN ? AND ?" + scope_sql,
        [start_d, end_d] + scope_params,
    ).fetchone()[0]

    waste_in = conn.execute(
        "SELECT COALESCE(SUM(w.quantity), 0) FROM waste_records w "
        "JOIN inventory_batches ib ON ib.batch_id = w.batch_id "
        "JOIN products p ON p.product_id = ib.product_id "
        "WHERE w.waste_date BETWEEN ? AND ?" + scope_sql,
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

    links = []
    for lnk in raw_links:
        if lnk["value"] > 0:
            links.append(lnk)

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


def get_branch_map(conn, f):
    # Return waste metrics for all 8 branches for the map chart
    if f["category_id"] is not None:
        cat_clause = " AND p.category_id = ?"
        cat_param = [f["category_id"]]
    else:
        cat_clause = ""
        cat_param = []

    start_d = f["start_date"]
    end_d = f["end_date"]

    branches = conn.execute(
        "SELECT branch_id, branch_name, city, country, latitude, longitude FROM branches ORDER BY branch_id"
    ).fetchall()

    results = []
    for b in branches:
        bid = b["branch_id"]

        w_row = conn.execute(
            "SELECT COALESCE(SUM(w.quantity), 0) AS w_kg, "
            "COALESCE(SUM(w.quantity * ib.unit_cost), 0) AS w_cost "
            "FROM waste_records w "
            "JOIN inventory_batches ib ON ib.batch_id = w.batch_id "
            "JOIN products p ON p.product_id = ib.product_id "
            "WHERE ib.branch_id = ? AND w.waste_date BETWEEN ? AND ?" + cat_clause,
            [bid, start_d, end_d] + cat_param,
        ).fetchone()

        s_row = conn.execute(
            "SELECT COALESCE(SUM(s.quantity), 0) AS s_kg "
            "FROM sales s "
            "JOIN inventory_batches ib ON ib.batch_id = s.batch_id "
            "JOIN products p ON p.product_id = ib.product_id "
            "WHERE ib.branch_id = ? AND s.sale_date BETWEEN ? AND ?" + cat_clause,
            [bid, start_d, end_d] + cat_param,
        ).fetchone()

        d_row = conn.execute(
            "SELECT COALESCE(SUM(d.quantity), 0) AS d_kg "
            "FROM donations d "
            "JOIN inventory_batches ib ON ib.batch_id = d.batch_id "
            "JOIN products p ON p.product_id = ib.product_id "
            "WHERE ib.branch_id = ? AND d.status = 'completed' "
            "AND d.donation_date BETWEEN ? AND ?" + cat_clause,
            [bid, start_d, end_d] + cat_param,
        ).fetchone()

        near_row = conn.execute(
            "SELECT COALESCE(SUM(ib.quantity_on_hand), 0) AS near_kg "
            "FROM inventory_batches ib "
            "JOIN products p ON p.product_id = ib.product_id "
            "WHERE ib.branch_id = ? AND ib.quantity_on_hand > 0 "
            "AND CAST(julianday(ib.expiry_date) - julianday(?) AS INTEGER) <= ?" + cat_clause,
            [bid, AS_OF_DATE, f["window"]] + cat_param,
        ).fetchone()

        w_kg = round(float(w_row["w_kg"]), 2)
        w_cost = round(float(w_row["w_cost"]), 2)
        s_kg = round(float(s_row["s_kg"]), 2)
        d_kg = round(float(d_row["d_kg"]), 2)
        near_kg = round(float(near_row["near_kg"]), 2)

        denom = s_kg + d_kg + w_kg
        if denom > 0:
            rate = round((w_kg / denom) * 100.0, 2)
        else:
            rate = None

        results.append({
            "branch_id": bid,
            "branch_name": b["branch_name"],
            "city": b["city"],
            "country": b["country"],
            "latitude": b["latitude"],
            "longitude": b["longitude"],
            "waste_kg": w_kg,
            "waste_cost": w_cost,
            "sold_kg": s_kg,
            "donated_kg": d_kg,
            "waste_rate": rate,
            "near_expiry_kg": near_kg,
            "selected": f["branch_id"] == bid,
        })

    return results


def get_calendar(conn, f):
    # Return one entry per day for the calendar heatmap
    scope_sql, scope_params = build_scope_filter(f["branch_id"], f["category_id"])
    if f["metric"] == "quantity":
        val_expr = "w.quantity"
    else:
        val_expr = "w.quantity * ib.unit_cost"

    sql = (
        "SELECT w.waste_date AS dt, COALESCE(SUM(" + val_expr + "), 0) AS val "
        "FROM waste_records w "
        "JOIN inventory_batches ib ON ib.batch_id = w.batch_id "
        "JOIN products p ON p.product_id = ib.product_id "
        "WHERE w.waste_date BETWEEN ? AND ?" + scope_sql + " "
        "GROUP BY w.waste_date"
    )
    rows = conn.execute(sql, [f["start_date"], f["end_date"]] + scope_params).fetchall()

    daily_map = {}
    for r in rows:
        daily_map[r["dt"]] = round(float(r["val"]), 2)

    weekday_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    result = []
    cur = f["start_dt"]
    while cur <= f["end_dt"]:
        ds = cur.isoformat()
        week_monday = cur - timedelta(days=cur.weekday())
        result.append({
            "date": ds,
            "weekday": weekday_names[cur.weekday()],
            "weekday_index": cur.weekday(),
            "week": week_monday.isoformat(),
            "week_label": week_monday.strftime("%b %d"),
            "value": daily_map.get(ds, 0.0),
        })
        cur = cur + timedelta(days=1)

    return result


def get_expiry_risk_rows(conn, f):
    # Evaluate expiry risk for every active batch at AS_OF_DATE
    scope_sql, scope_params = build_scope_filter(f["branch_id"], f["category_id"])
    sales_start = (AS_OF_DATE_OBJ - timedelta(days=13)).isoformat()

    # Step 1: get average daily sales over the last 14 days per (branch, product)
    sales_rows = conn.execute(
        "SELECT ib.branch_id, ib.product_id, COALESCE(SUM(s.quantity), 0) AS total_sold "
        "FROM sales s "
        "JOIN inventory_batches ib ON ib.batch_id = s.batch_id "
        "WHERE s.sale_date BETWEEN ? AND ? "
        "GROUP BY ib.branch_id, ib.product_id",
        [sales_start, AS_OF_DATE],
    ).fetchall()

    avg_sales_map = {}
    for sr in sales_rows:
        key = (sr["branch_id"], sr["product_id"])
        avg_sales_map[key] = float(sr["total_sold"]) / 14.0

    # Step 2: load all active batches to compute cumulative FEFO stock
    all_active = conn.execute(
        "SELECT branch_id, product_id, expiry_date, quantity_on_hand "
        "FROM inventory_batches WHERE quantity_on_hand > 0"
    ).fetchall()

    batches_by_bp = {}
    for ab in all_active:
        key = (ab["branch_id"], ab["product_id"])
        if key not in batches_by_bp:
            batches_by_bp[key] = []
        batches_by_bp[key].append((ab["expiry_date"], float(ab["quantity_on_hand"])))

    # Step 3: load filtered active batches with branch, product, and category names
    rows = conn.execute(
        "SELECT ib.batch_id, ib.branch_id, b.branch_name, p.category_id, c.category_name, "
        "ib.product_id, p.product_name, ib.expiry_date, ib.quantity_on_hand AS on_hand, ib.unit_cost, "
        "CAST(julianday(ib.expiry_date) - julianday(?) AS INTEGER) AS days_to_expiry "
        "FROM inventory_batches ib "
        "JOIN branches b ON b.branch_id = ib.branch_id "
        "JOIN products p ON p.product_id = ib.product_id "
        "JOIN categories c ON c.category_id = p.category_id "
        "WHERE ib.quantity_on_hand > 0" + scope_sql + " "
        "ORDER BY days_to_expiry ASC, on_hand DESC",
        [AS_OF_DATE] + scope_params,
    ).fetchall()

    results = []
    for r in rows:
        key = (r["branch_id"], r["product_id"])
        raw_avg_sales = avg_sales_map.get(key, 0.0)

        # Sum stock of batches for the same branch and product expiring on or before this batch
        cum_raw = 0.0
        for exp_date, qty in batches_by_bp.get(key, []):
            if exp_date <= r["expiry_date"]:
                cum_raw = cum_raw + qty

        on_hand = round(float(r["on_hand"]), 2)
        avg_sales = round(raw_avg_sales, 2)
        cum_stock = round(cum_raw, 2)
        days_left = int(r["days_to_expiry"])
        value_usd = round(on_hand * float(r["unit_cost"]), 2)

        will_not_sell = cum_stock > (raw_avg_sales * (days_left + 1))
        within_7 = days_left <= 7

        if within_7 and will_not_sell:
            risk = "High"
            if days_left <= 2:
                action = "Check donation eligibility"
            else:
                action = "Consider markdown under policy"
        elif within_7 or will_not_sell:
            risk = "Medium"
            action = "Monitor closely"
        else:
            risk = "Low"
            action = "Monitor"

        results.append({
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
        })

    return results


def near_expiry_sort_key(row):
    # Sort order: High risk first, then fewer days left, then larger stock
    risk_rank = {"High": 0, "Medium": 1, "Low": 2}
    return (risk_rank[row["risk"]], row["days_to_expiry"], -row["on_hand"])


def get_near_expiry_rows(conn, f):
    # Filter batches expiring within window days and sort by risk priority
    all_rows = get_expiry_risk_rows(conn, f)
    filtered = []
    for row in all_rows:
        if row["days_to_expiry"] <= f["window"]:
            filtered.append(row)
    filtered.sort(key=near_expiry_sort_key)
    return filtered
