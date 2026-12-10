# Opportunity Access Platform

CSAI 202 database project built with Python, Flask, Jinja templates, and SQLite using raw parameterized SQL (no ORM).

## Setup & Run

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Create and seed the SQLite database (`app.db`):
   ```bash
   python seed.py
   ```
3. Start the Flask development server:
   ```bash
   python app.py
   ```
4. Open [http://127.0.0.1:5000](http://127.0.0.1:5000) in your browser.

## Demo Accounts

| Role | Username | Email | Password | Notes |
| --- | --- | --- | --- | --- |
| Super Admin | `admin` | `admin@example.com` | `Admin123!` | `created_by` is NULL; can approve/reject providers, add opportunities, and add admins |
| Approved Provider 1 | `provider1` | `provider1@example.com` | `Provider123!` | TechFuture Foundation |
| Approved Provider 2 | `provider2` | `provider2@example.com` | `Provider123!` | Global Scholars Initiative |
| Pending Provider | `pending_provider` | `pending@example.com` | `Provider123!` | Horizon Youth Org (sees pending approval screen) |
| High School Student | `hs_student` | `hs@example.com` | `Student123!` | Male, Egyptian, Grade 11, STEM track, 94.50% |
| Undergraduate Student | `ug_student` | `ug@example.com` | `Student123!` | Female, Egyptian, Year 2, Computer Science, 3.65 GPA |
