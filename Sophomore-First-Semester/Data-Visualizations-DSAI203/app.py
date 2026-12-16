# Flask web server for the Food Waste Dashboard

import csv
import io
from flask import Flask, Response, jsonify, render_template, request

import db

app = Flask(__name__)


def parse_filters_or_error(conn):
    # Read URL query parameters and return (filters, None) or (None, error_response)
    try:
        filters = db.parse_common_filters(request.args, conn)
        return filters, None
    except db.ValidationError as error:
        return None, (jsonify({"error": str(error)}), 400)


@app.route("/")
def index():
    # Serve the main dashboard HTML page
    return render_template("index.html")


@app.route("/favicon.ico")
def favicon():
    # Return empty response so browser does not log 404 for favicon
    return "", 204


@app.route("/api/health")
def api_health():
    # Check database connection and return last data refresh time
    conn = db.get_connection()
    try:
        conn.execute("SELECT 1").fetchone()
        last_refresh = db.get_last_refresh(conn)
        return jsonify({"status": "ok", "last_refresh": last_refresh}), 200
    finally:
        conn.close()


@app.route("/api/filters")
def api_filters():
    # Return branch list, category list, and date range for dropdowns
    conn = db.get_connection()
    try:
        data = db.get_filter_options(conn)
        return jsonify(data), 200
    finally:
        conn.close()


@app.route("/api/summary")
def api_summary():
    # Return the 5 summary KPI numbers
    conn = db.get_connection()
    try:
        filters, error_response = parse_filters_or_error(conn)
        if error_response is not None:
            return error_response
        data = db.get_summary(conn, filters)
        return jsonify(data), 200
    finally:
        conn.close()


@app.route("/api/waste-trend")
def api_waste_trend():
    # Return daily or weekly waste values over time
    conn = db.get_connection()
    try:
        filters, error_response = parse_filters_or_error(conn)
        if error_response is not None:
            return error_response
        data = db.get_waste_trend(conn, filters)
        return jsonify(data), 200
    finally:
        conn.close()


@app.route("/api/treemap")
def api_treemap():
    # Return category and product waste breakdown for the treemap chart
    conn = db.get_connection()
    try:
        filters, error_response = parse_filters_or_error(conn)
        if error_response is not None:
            return error_response
        data = db.get_treemap(conn, filters)
        return jsonify(data), 200
    finally:
        conn.close()


@app.route("/api/food-flow")
def api_food_flow():
    # Return food flow links (always in kg) for the Sankey chart
    conn = db.get_connection()
    try:
        filters, error_response = parse_filters_or_error(conn)
        if error_response is not None:
            return error_response
        data = db.get_food_flow(conn, filters)
        return jsonify(data), 200
    finally:
        conn.close()


@app.route("/api/branch-map")
def api_branch_map():
    # Return waste stats and map coordinates for all branches
    conn = db.get_connection()
    try:
        filters, error_response = parse_filters_or_error(conn)
        if error_response is not None:
            return error_response
        data = db.get_branch_map(conn, filters)
        return jsonify(data), 200
    finally:
        conn.close()


@app.route("/api/calendar")
def api_calendar():
    # Return daily waste values for the calendar heatmap
    conn = db.get_connection()
    try:
        filters, error_response = parse_filters_or_error(conn)
        if error_response is not None:
            return error_response
        data = db.get_calendar(conn, filters)
        return jsonify(data), 200
    finally:
        conn.close()


@app.route("/api/expiry-risk")
def api_expiry_risk():
    # Return expiry risk data for the bubble chart
    conn = db.get_connection()
    try:
        filters, error_response = parse_filters_or_error(conn)
        if error_response is not None:
            return error_response
        data = db.get_expiry_risk_rows(conn, filters)
        return jsonify(data), 200
    finally:
        conn.close()


@app.route("/api/near-expiry")
def api_near_expiry():
    # Return batches expiring within the selected window for the table
    conn = db.get_connection()
    try:
        filters, error_response = parse_filters_or_error(conn)
        if error_response is not None:
            return error_response
        data = db.get_near_expiry_rows(conn, filters)
        return jsonify(data), 200
    finally:
        conn.close()


@app.route("/api/near-expiry.csv")
def api_near_expiry_csv():
    # Download the near-expiry table as a CSV file
    conn = db.get_connection()
    try:
        filters, error_response = parse_filters_or_error(conn)
        if error_response is not None:
            return error_response
        rows = db.get_near_expiry_rows(conn, filters)
    finally:
        conn.close()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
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
    ])

    for row in rows:
        writer.writerow([
            row["risk"],
            row["branch_name"],
            row["category_name"],
            row["product_name"],
            row["batch_id"],
            round(row["on_hand"], 2),
            row["expiry_date"],
            row["days_to_expiry"],
            round(row["avg_daily_sales"], 2),
            round(row["value"], 2),
            row["action"],
        ])

    csv_data = output.getvalue()
    filename = "near_expiry_window_" + str(filters["window"]) + "d.csv"
    return Response(
        csv_data,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=" + filename},
    )


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
