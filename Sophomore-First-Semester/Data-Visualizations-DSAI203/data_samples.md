# Data Samples (`data/foodwaste.db`)

First 10 rows of every table in `data/foodwaste.db` (seeded with `seed.py`, random seed 42).

## `branches` (total rows: 8)

| branch_id | branch_name | city | country | latitude | longitude |
|---|---|---|---|---|---|
| 1 | Cairo - Nasr City | Cairo | Egypt | 30.0444 | 31.2357 |
| 2 | Giza - Dokki | Giza | Egypt | 30.0131 | 31.2089 |
| 3 | Alexandria - Smouha | Alexandria | Egypt | 31.2001 | 29.9187 |
| 4 | Riyadh - Al Olaya | Riyadh | Saudi Arabia | 24.7136 | 46.6753 |
| 5 | Jeddah - Al Rawdah | Jeddah | Saudi Arabia | 21.4858 | 39.1925 |
| 6 | Dammam - Corniche | Dammam | Saudi Arabia | 26.4207 | 50.0888 |
| 7 | Dubai - Marina | Dubai | UAE | 25.2048 | 55.2708 |
| 8 | Abu Dhabi - Khalidiyah | Abu Dhabi | UAE | 24.4539 | 54.3773 |

## `categories` (total rows: 6)

| category_id | category_name |
|---|---|
| 1 | Fruits and Vegetables |
| 2 | Dairy |
| 3 | Bakery |
| 4 | Meat and Seafood |
| 5 | Packaged and Frozen |
| 6 | Beverages |

## `products` (total rows: 30)

| product_id | product_name | category_id | shelf_life_days |
|---|---|---|---|
| 1 | Roma Tomatoes | 1 | 6 |
| 2 | Cavendish Bananas | 1 | 5 |
| 3 | Baby Spinach | 1 | 4 |
| 4 | Red Gala Apples | 1 | 10 |
| 5 | Green Cucumbers | 1 | 7 |
| 6 | Fresh Whole Milk | 2 | 10 |
| 7 | Greek Yogurt | 2 | 14 |
| 8 | Mature Cheddar Cheese | 2 | 20 |
| 9 | Fresh Labneh | 2 | 15 |
| 10 | Unsalted Butter | 2 | 18 |

## `inventory_batches` (total rows: 4350)

| batch_id | branch_id | product_id | received_date | expiry_date | quantity_received | quantity_on_hand | unit_cost |
|---|---|---|---|---|---|---|---|
| 1 | 1 | 1 | 2026-08-15 | 2026-08-21 | 128.26 | 0.0 | 1.8 |
| 2 | 1 | 2 | 2026-08-15 | 2026-08-20 | 157.68 | 0.0 | 1.6 |
| 3 | 1 | 3 | 2026-08-15 | 2026-08-19 | 61.95 | 0.0 | 3.4 |
| 4 | 1 | 4 | 2026-08-15 | 2026-08-25 | 99.51 | 0.0 | 2.4 |
| 5 | 1 | 5 | 2026-08-15 | 2026-08-22 | 93.22 | 0.0 | 1.5 |
| 6 | 1 | 6 | 2026-08-15 | 2026-08-25 | 231.28 | 0.0 | 1.9 |
| 7 | 1 | 7 | 2026-08-15 | 2026-08-29 | 142.73 | 0.0 | 3.6 |
| 8 | 1 | 8 | 2026-08-15 | 2026-09-04 | 81.51 | 0.0 | 8.5 |
| 9 | 1 | 9 | 2026-08-15 | 2026-08-30 | 121.49 | 0.0 | 4.2 |
| 10 | 1 | 10 | 2026-08-15 | 2026-09-02 | 75.93 | 0.0 | 6.4 |

## `sales` (total rows: 28330)

| sale_id | batch_id | sale_date | quantity | sales_value |
|---|---|---|---|---|
| 1 | 1 | 2026-08-15 | 30.55 | 76.38 |
| 2 | 2 | 2026-08-15 | 26.5 | 58.3 |
| 3 | 3 | 2026-08-15 | 10.43 | 50.06 |
| 4 | 4 | 2026-08-15 | 23.28 | 76.82 |
| 5 | 5 | 2026-08-15 | 24.54 | 51.53 |
| 6 | 6 | 2026-08-15 | 40.04 | 104.1 |
| 7 | 7 | 2026-08-15 | 26.11 | 127.94 |
| 8 | 8 | 2026-08-15 | 9.7 | 114.46 |
| 9 | 9 | 2026-08-15 | 19.26 | 111.71 |
| 10 | 10 | 2026-08-15 | 13.14 | 114.32 |

## `donations` (total rows: 1602)

| donation_id | batch_id | donation_date | quantity | partner_name | status |
|---|---|---|---|---|---|
| 1 | 42 | 2026-08-15 | 22.37 | Egyptian Food Bank | pending |
| 2 | 104 | 2026-08-15 | 20.86 | Tarahum Charity | completed |
| 3 | 13 | 2026-08-16 | 24.0 | Resala Charity | completed |
| 4 | 71 | 2026-08-16 | 12.05 | Misr El Kheir | completed |
| 5 | 241 | 2026-08-16 | 15.47 | Saudi Food Bank | completed |
| 6 | 109 | 2026-08-16 | 11.28 | Tarahum Charity | completed |
| 7 | 199 | 2026-08-16 | 10.56 | Beit Al Khair | rejected |
| 8 | 222 | 2026-08-16 | 10.86 | Beit Al Khair | pending |
| 9 | 11 | 2026-08-17 | 4.85 | Misr El Kheir | pending |
| 10 | 17 | 2026-08-17 | 8.92 | Resala Charity | completed |

## `waste_records` (total rows: 3865)

| waste_id | batch_id | waste_date | quantity | reason |
|---|---|---|---|---|
| 1 | 1 | 2026-08-15 | 4.68 | spoiled |
| 2 | 3 | 2026-08-15 | 2.05 | spoiled |
| 3 | 14 | 2026-08-15 | 1.29 | spoiled |
| 4 | 40 | 2026-08-15 | 6.02 | damaged |
| 5 | 41 | 2026-08-15 | 3.96 | damaged |
| 6 | 47 | 2026-08-15 | 0.82 | spoiled |
| 7 | 49 | 2026-08-15 | 1.38 | spoiled |
| 8 | 71 | 2026-08-15 | 1.06 | damaged |
| 9 | 75 | 2026-08-15 | 2.16 | spoiled |
| 10 | 76 | 2026-08-15 | 4.17 | spoiled |

## `data_import_log` (total rows: 1)

| import_id | imported_at | status | rows_imported |
|---|---|---|---|
| 1 | 2026-11-30 23:59:00 | success | 38191 |
