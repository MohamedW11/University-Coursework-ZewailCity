# Deterministic data generator that creates and fills data/foodwaste.db

import os
import random
import sqlite3
from datetime import date, datetime, timedelta

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SCHEMA_PATH = os.path.join(BASE_DIR, "schema.sql")
DATA_DIR = os.path.join(BASE_DIR, "data")
DB_PATH = os.path.join(DATA_DIR, "foodwaste.db")

SIM_START = date(2026, 8, 15)
AS_OF_DATE = date(2026, 11, 30)

# 8 retail branches across Egypt, Saudi Arabia, and UAE
BRANCHES = [
    {
        "name": "Cairo - Nasr City",
        "city": "Cairo",
        "country": "Egypt",
        "lat": 30.0444,
        "lon": 31.2357,
        "demand_scale": 1.15,
        "over_order": 1.08,
        "spoilage_mult": 0.95,
    },
    {
        "name": "Giza - Dokki",
        "city": "Giza",
        "country": "Egypt",
        "lat": 30.0131,
        "lon": 31.2089,
        "demand_scale": 0.95,
        "over_order": 1.46,
        "spoilage_mult": 1.45,
    },
    {
        "name": "Alexandria - Smouha",
        "city": "Alexandria",
        "country": "Egypt",
        "lat": 31.2001,
        "lon": 29.9187,
        "demand_scale": 0.90,
        "over_order": 1.14,
        "spoilage_mult": 1.00,
    },
    {
        "name": "Riyadh - Al Olaya",
        "city": "Riyadh",
        "country": "Saudi Arabia",
        "lat": 24.7136,
        "lon": 46.6753,
        "demand_scale": 1.25,
        "over_order": 1.18,
        "spoilage_mult": 1.05,
    },
    {
        "name": "Jeddah - Al Rawdah",
        "city": "Jeddah",
        "country": "Saudi Arabia",
        "lat": 21.4858,
        "lon": 39.1925,
        "demand_scale": 1.05,
        "over_order": 1.52,
        "spoilage_mult": 1.50,
    },
    {
        "name": "Dammam - Corniche",
        "city": "Dammam",
        "country": "Saudi Arabia",
        "lat": 26.4207,
        "lon": 50.0888,
        "demand_scale": 0.85,
        "over_order": 1.34,
        "spoilage_mult": 1.25,
    },
    {
        "name": "Dubai - Marina",
        "city": "Dubai",
        "country": "UAE",
        "lat": 25.2048,
        "lon": 55.2708,
        "demand_scale": 1.30,
        "over_order": 0.94,
        "spoilage_mult": 0.65,
    },
    {
        "name": "Abu Dhabi - Khalidiyah",
        "city": "Abu Dhabi",
        "country": "UAE",
        "lat": 24.4539,
        "lon": 54.3773,
        "demand_scale": 1.10,
        "over_order": 0.96,
        "spoilage_mult": 0.65,
    },
]

PARTNERS_BY_COUNTRY = {
    "Egypt": ["Egyptian Food Bank", "Resala Charity", "Misr El Kheir"],
    "Saudi Arabia": ["Etaam Food Bank", "Saudi Food Bank", "Tarahum Charity"],
    "UAE": ["UAE Food Bank", "Emirates Red Crescent", "Beit Al Khair"],
}

# (product_name, shelf_life_days, base_daily_demand_kg, unit_cost_usd, selling_price_usd)
CATALOG = {
    "Fruits and Vegetables": [
        ("Roma Tomatoes", 6, 18.0, 1.80, 2.50),
        ("Cavendish Bananas", 5, 22.0, 1.60, 2.20),
        ("Baby Spinach", 4, 9.0, 3.40, 4.80),
        ("Red Gala Apples", 10, 15.0, 2.40, 3.30),
        ("Green Cucumbers", 7, 14.0, 1.50, 2.10),
    ],
    "Dairy": [
        ("Fresh Whole Milk", 10, 24.0, 1.90, 2.60),
        ("Greek Yogurt", 14, 14.0, 3.60, 4.90),
        ("Mature Cheddar Cheese", 20, 8.0, 8.50, 11.80),
        ("Fresh Labneh", 15, 11.0, 4.20, 5.80),
        ("Unsalted Butter", 18, 7.0, 6.40, 8.70),
    ],
    "Bakery": [
        ("Artisan Sourdough Loaf", 3, 12.0, 3.20, 4.60),
        ("Butter Croissants", 2, 10.0, 4.80, 6.90),
        ("Arabic Pita Bread", 3, 20.0, 1.40, 2.00),
        ("Whole Wheat Baguette", 2, 9.0, 2.90, 4.10),
        ("Brioche Burger Buns", 4, 11.0, 3.50, 4.90),
    ],
    "Meat and Seafood": [
        ("Fresh Chicken Breast", 5, 16.0, 6.80, 9.40),
        ("Atlantic Salmon Fillet", 3, 7.0, 16.50, 22.50),
        ("Lean Ground Beef", 4, 13.0, 9.20, 12.60),
        ("Fresh Gulf Shrimp", 3, 6.5, 14.80, 20.20),
        ("Chilled Lamb Chops", 7, 8.0, 13.40, 18.50),
    ],
    "Packaged and Frozen": [
        ("Frozen Green Peas", 180, 10.0, 2.60, 3.60),
        ("Durum Penne Pasta", 240, 14.0, 2.10, 2.95),
        ("Aged Basmati Rice", 240, 18.0, 2.80, 3.90),
        ("Frozen Chicken Tenders", 150, 11.0, 5.90, 8.10),
        ("Canned Chickpeas", 210, 12.0, 1.95, 2.75),
    ],
    "Beverages": [
        ("100% Orange Juice", 150, 16.0, 2.50, 3.50),
        ("Still Mineral Water", 300, 30.0, 0.70, 1.10),
        ("Sparkling Apple Cider", 240, 9.0, 3.10, 4.30),
        ("Cold Brew Coffee", 180, 7.5, 5.40, 7.60),
        ("UHT Almond Milk", 210, 8.5, 3.30, 4.60),
    ],
}

CATEGORY_PROFILE = {
    "Fruits and Vegetables": {"cycle_days": 4.6, "reorder_days": 2.2, "over_bias": 1.22, "daily_spoil_prob": 0.12},
    "Dairy": {"cycle_days": 7.8, "reorder_days": 3.6, "over_bias": 1.08, "daily_spoil_prob": 0.045},
    "Bakery": {"cycle_days": 2.6, "reorder_days": 1.25, "over_bias": 1.30, "daily_spoil_prob": 0.11},
    "Meat and Seafood": {"cycle_days": 3.7, "reorder_days": 1.7, "over_bias": 1.12, "daily_spoil_prob": 0.07},
    "Packaged and Frozen": {"cycle_days": 24.0, "reorder_days": 7.0, "over_bias": 0.96, "daily_spoil_prob": 0.018},
    "Beverages": {"cycle_days": 28.0, "reorder_days": 8.0, "over_bias": 0.96, "daily_spoil_prob": 0.014},
}


def batch_sort_key(batch):
    # Sort batches by earliest expiry date first (FEFO)
    return (batch["expiry_date"], batch["batch_id"])


def simulate_and_seed():
    # Run the daily simulation with fixed seed 42 and save to SQLite
    rng = random.Random(42)

    os.makedirs(DATA_DIR, exist_ok=True)
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        schema_sql = f.read()

    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.executescript(schema_sql)

    branch_rows = []
    category_rows = []
    product_rows = []
    batch_rows = []
    sales_rows = []
    donation_rows = []
    waste_rows = []

    branch_meta = {}
    b_id = 1
    for b in BRANCHES:
        branch_rows.append((b_id, b["name"], b["city"], b["country"], b["lat"], b["lon"]))
        branch_meta[b_id] = b
        b_id = b_id + 1

    product_meta = {}
    cat_id_counter = 1
    prod_id_counter = 1
    for cat_name, items in CATALOG.items():
        cat_id = cat_id_counter
        category_rows.append((cat_id, cat_name))
        cat_id_counter = cat_id_counter + 1

        for item in items:
            prod_name = item[0]
            shelf_life = item[1]
            base_demand = item[2]
            unit_cost = item[3]
            sell_price = item[4]

            product_rows.append((prod_id_counter, prod_name, cat_id, shelf_life))
            product_meta[prod_id_counter] = {
                "name": prod_name,
                "category": cat_name,
                "shelf_life": shelf_life,
                "base_demand": base_demand,
                "unit_cost": unit_cost,
                "sell_price": sell_price,
            }
            prod_id_counter = prod_id_counter + 1

    # Store active batches per (branch_id, product_id)
    active_batches = {}
    for b_id in branch_meta:
        for p_id in product_meta:
            active_batches[(b_id, p_id)] = []

    batch_id_counter = 1
    current_date = SIM_START

    while current_date <= AS_OF_DATE:
        date_str = current_date.isoformat()

        # Higher shopping demand on Thursday (3), Friday (4), Saturday (5)
        if current_date.weekday() in (3, 4, 5):
            is_weekend = True
            weekend_mult = 1.32
        else:
            is_weekend = False
            weekend_mult = 0.88

        for b_id, b in branch_meta.items():
            partners = PARTNERS_BY_COUNTRY[b["country"]]
            for p_id, p in product_meta.items():
                cat_prof = CATEGORY_PROFILE[p["category"]]
                batches = active_batches[(b_id, p_id)]

                # 1. Record expired batches and clear their remaining stock
                for batch in batches:
                    if batch["on_hand"] > 0 and current_date > batch["expiry_date"]:
                        qty_expired = round(batch["on_hand"], 2)
                        if qty_expired > 0:
                            waste_rows.append((batch["batch_id"], date_str, qty_expired, "expired"))
                        batch["on_hand"] = 0.0

                # Keep only batches with remaining stock
                still_active = []
                for bt in batches:
                    if bt["on_hand"] > 0.0:
                        still_active.append(bt)
                active_batches[(b_id, p_id)] = still_active
                batches = still_active

                # 2. Reorder if total stock is below the reorder threshold
                total_on_hand = 0.0
                for bt in batches:
                    total_on_hand = total_on_hand + bt["on_hand"]
                total_on_hand = round(total_on_hand, 2)

                avg_daily = p["base_demand"] * b["demand_scale"]
                reorder_point = avg_daily * cat_prof["reorder_days"]

                if total_on_hand < reorder_point:
                    noise = rng.uniform(0.92, 1.08)
                    order_qty = round(
                        avg_daily * cat_prof["cycle_days"] * b["over_order"] * cat_prof["over_bias"] * noise,
                        2,
                    )
                    if order_qty >= 1.0:
                        exp_date = current_date + timedelta(days=p["shelf_life"])
                        new_batch = {
                            "batch_id": batch_id_counter,
                            "branch_id": b_id,
                            "product_id": p_id,
                            "received_date": date_str,
                            "expiry_date": exp_date,
                            "expiry_str": exp_date.isoformat(),
                            "qty_received": order_qty,
                            "on_hand": order_qty,
                            "unit_cost": p["unit_cost"],
                        }
                        batch_rows.append((
                            batch_id_counter,
                            b_id,
                            p_id,
                            date_str,
                            exp_date.isoformat(),
                            order_qty,
                            0.0,
                            p["unit_cost"],
                        ))
                        batches.append(new_batch)
                        batch_id_counter = batch_id_counter + 1

                batches.sort(key=batch_sort_key)

                # 3. Donate part of batches that are within 2 days of expiry
                for batch in batches:
                    days_left = (batch["expiry_date"] - current_date).days
                    if 0 <= days_left <= 2 and batch["on_hand"] >= 1.0:
                        if days_left == 0:
                            donate_prob = 0.28
                        elif days_left == 1:
                            donate_prob = 0.18
                        else:
                            donate_prob = 0.10

                        if rng.random() < donate_prob:
                            frac = rng.uniform(0.25, 0.55)
                            don_qty = round(batch["on_hand"] * frac, 2)
                            if don_qty >= 0.2:
                                status_roll = rng.random()
                                if status_roll < 0.72:
                                    status = "completed"
                                    batch["on_hand"] = round(batch["on_hand"] - don_qty, 2)
                                elif status_roll < 0.87:
                                    status = "pending"
                                else:
                                    status = "rejected"
                                donation_rows.append((
                                    batch["batch_id"],
                                    date_str,
                                    don_qty,
                                    rng.choice(partners),
                                    status,
                                ))

                # 4. Random daily damaged or spoiled waste
                for batch in batches:
                    if batch["on_hand"] >= 0.5:
                        spoil_prob = cat_prof["daily_spoil_prob"] * b["spoilage_mult"]
                        if is_weekend:
                            spoil_prob = spoil_prob * 1.25

                        if rng.random() < spoil_prob:
                            if p["category"] in ("Packaged and Frozen", "Beverages"):
                                frac = rng.uniform(0.005, 0.02)
                                if rng.random() < 0.80:
                                    reason = "damaged"
                                else:
                                    reason = "spoiled"
                            else:
                                frac = rng.uniform(0.02, 0.08)
                                if rng.random() < 0.68:
                                    reason = "spoiled"
                                else:
                                    reason = "damaged"

                            waste_qty = round(min(batch["on_hand"], max(0.10, batch["on_hand"] * frac)), 2)
                            if waste_qty > 0 and waste_qty <= batch["on_hand"]:
                                batch["on_hand"] = round(batch["on_hand"] - waste_qty, 2)
                                waste_rows.append((batch["batch_id"], date_str, waste_qty, reason))

                # 5. Daily customer sales using FEFO order
                daily_noise = rng.uniform(0.75, 1.25)
                demand = round(avg_daily * weekend_mult * daily_noise, 2)
                remaining_demand = demand

                for batch in batches:
                    if remaining_demand <= 0.0:
                        break
                    if batch["on_hand"] <= 0.0:
                        continue
                    if current_date > batch["expiry_date"]:
                        continue

                    sold_qty = round(min(remaining_demand, batch["on_hand"]), 2)
                    if sold_qty > 0:
                        batch["on_hand"] = round(batch["on_hand"] - sold_qty, 2)
                        remaining_demand = round(remaining_demand - sold_qty, 2)
                        sales_val = round(sold_qty * p["sell_price"], 2)
                        sales_rows.append((batch["batch_id"], date_str, sold_qty, sales_val))

        current_date = current_date + timedelta(days=1)

    # Save final remaining stock for each batch
    remaining_by_id = {}
    for batches in active_batches.values():
        for bt in batches:
            remaining_by_id[bt["batch_id"]] = round(bt["on_hand"], 2)

    final_batch_rows = []
    for row in batch_rows:
        b_id = row[0]
        on_hand = remaining_by_id.get(b_id, 0.0)
        final_batch_rows.append((row[0], row[1], row[2], row[3], row[4], row[5], on_hand, row[7]))

    total_rows = (
        len(branch_rows)
        + len(category_rows)
        + len(product_rows)
        + len(final_batch_rows)
        + len(sales_rows)
        + len(donation_rows)
        + len(waste_rows)
    )
    imported_at = datetime(2026, 11, 30, 23, 59, 0).isoformat(sep=" ")

    with conn:
        conn.executemany(
            "INSERT INTO branches (branch_id, branch_name, city, country, latitude, longitude) VALUES (?, ?, ?, ?, ?, ?)",
            branch_rows,
        )
        conn.executemany(
            "INSERT INTO categories (category_id, category_name) VALUES (?, ?)",
            category_rows,
        )
        conn.executemany(
            "INSERT INTO products (product_id, product_name, category_id, shelf_life_days) VALUES (?, ?, ?, ?)",
            product_rows,
        )
        conn.executemany(
            "INSERT INTO inventory_batches "
            "(batch_id, branch_id, product_id, received_date, expiry_date, quantity_received, quantity_on_hand, unit_cost) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            final_batch_rows,
        )
        conn.executemany(
            "INSERT INTO sales (batch_id, sale_date, quantity, sales_value) VALUES (?, ?, ?, ?)",
            sales_rows,
        )
        conn.executemany(
            "INSERT INTO donations (batch_id, donation_date, quantity, partner_name, status) VALUES (?, ?, ?, ?, ?)",
            donation_rows,
        )
        conn.executemany(
            "INSERT INTO waste_records (batch_id, waste_date, quantity, reason) VALUES (?, ?, ?, ?)",
            waste_rows,
        )
        conn.execute(
            "INSERT INTO data_import_log (imported_at, status, rows_imported) VALUES (?, ?, ?)",
            (imported_at, "success", total_rows),
        )

    conn.close()
    print("Seeded " + DB_PATH + " successfully (" + str(total_rows) + " total rows).")


if __name__ == "__main__":
    simulate_and_seed()
