"""
app.py — Flask application serving the Food Waste Intelligence dashboard and JSON/CSV API.

Run locally with:
    python app.py
"""

import csv
import io
from flask import Flask, Response, jsonify, render_template, request

import db

app = Flask(__name__)


def _handle_api(handler_fn):
    """Shared wrapper that opens a DB connection, validates filters, and handles errors."""
    conn = db.get_connection()
    try:
        filters = db.parse_common_filters(request.args, conn)
        payload = handler_fn(conn, filters)
        return jsonify(payload), 200
    except db.ValidationError as exc:
        return jsonify({"error": str(exc)}), 400
    finally:
        conn.close()


@app.route("/")
def index():
    """Serve the main single-page dashboard HTML."""
    return render_template("index.html")


@app.route("/favicon.ico")
def favicon():
    """Return empty 204 so browser favicon requests do not log 404 errors."""
    return "", 204


@app.route("/api/health")
def api_health():
    """Health check endpoint verifying database connectivity and last refresh time."""
    conn = db.get_connection()
    try:
        conn.execute("SELECT 1").fetchone()
        last_refresh = db.get_last_refresh(conn)
        return jsonify({"status": "ok", "last_refresh": last_refresh}), 200
    finally:
        conn.close()


@app.route("/api/filters")
def api_filters():
    """Return available branches, categories, date bounds, and last data refresh timestamp."""
    conn = db.get_connection()
    try:
        return jsonify(db.get_filter_options(conn)), 200
    finally:
        conn.close()


@app.route("/api/summary")
def api_summary():
    """Return the 5 summary KPI metrics for the active filter set."""
    return _handle_api(db.get_summary)


@app.route("/api/waste-trend")
def api_waste_trend():
    """Return daily or weekly waste time series in kg or USD."""
    return _handle_api(db.get_waste_trend)


@app.route("/api/treemap")
def api_treemap():
    """Return nested category -> product waste breakdown for the treemap."""
    return _handle_api(db.get_treemap)


@app.route("/api/food-flow")
def api_food_flow():
    """Return mass-balanced Sankey flow links (always in kg)."""
    return _handle_api(db.get_food_flow)


@app.route("/api/branch-map")
def api_branch_map():
    """Return waste metrics and coordinates for all branches."""
    return _handle_api(db.get_branch_map)


@app.route("/api/calendar")
def api_calendar():
    """Return daily waste values (including zeros) for the calendar heatmap."""
    return _handle_api(db.get_calendar)


@app.route("/api/expiry-risk")
def api_expiry_risk():
    """Return expiry-risk evaluation for every active batch with stock on hand."""
    return _handle_api(db.get_expiry_risk_rows)


@app.route("/api/near-expiry")
def api_near_expiry():
    """Return batches expiring within the selected window, sorted by risk priority."""
    return _handle_api(db.get_near_expiry_rows)


@app.route("/api/near-expiry.csv")
def api_near_expiry_csv():
    """Export the filtered near-expiry review table as a downloadable CSV file."""
    conn = db.get_connection()
    try:
        filters = db.parse_common_filters(request.args, conn)
        rows = db.get_near_expiry_rows(conn, filters)
    except db.ValidationError as exc:
        return jsonify({"error": str(exc)}), 400
    finally:
        conn.close()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "Risk",
            "Branch",
            "Category",
            "Product",
            "Batch ID",
            "On Hand (kg)",
            "Expiry Date",
            "Days Left",
            "Avg Daily Sales (kg)",
            "Value (USD)",
            "Suggested Action",
        ]
    )
    for row in rows:
        writer.writerow(
            [
                row["risk"],
                row["branch_name"],
                row["category_name"],
                row["product_name"],
                row["batch_id"],
                f"{row['on_hand']:.2f}",
                row["expiry_date"],
                row["days_to_expiry"],
                f"{row['avg_daily_sales']:.2f}",
                f"{row['value']:.2f}",
                row["action"],
            ]
        )

    csv_data = output.getvalue()
    return Response(
        csv_data,
        mimetype="text/csv",
        headers={
            "Content-Disposition": f"attachment; filename=near_expiry_window_{filters['window']}d.csv"
        },
    )


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
