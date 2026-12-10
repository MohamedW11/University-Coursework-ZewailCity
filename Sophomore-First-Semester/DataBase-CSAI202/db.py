import os
import sqlite3
from datetime import date, datetime
from flask import g

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB_PATH = os.path.join(BASE_DIR, "app.db")
SCHEMA_PATH = os.path.join(BASE_DIR, "schema.sql")


def get_db_path():
    """Return the active SQLite database file path."""
    return os.environ.get("DATABASE_PATH", DEFAULT_DB_PATH)


def connect_db(db_path=None):
    """Open a raw SQLite connection with Row factory and foreign keys enabled."""
    path = db_path or get_db_path()
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def get_db():
    """Return the per-request SQLite connection, creating it if needed."""
    if "db" not in g:
        g.db = connect_db()
    return g.db


def close_db(e=None):
    """Close the per-request SQLite connection on teardown."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(db_path=None):
    """Initialize a fresh database from schema.sql."""
    path = db_path or get_db_path()
    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        schema_sql = f.read()
    conn = connect_db(path)
    try:
        conn.executescript(schema_sql)
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.commit()
    finally:
        conn.close()


def init_app(app):
    """Register database teardown on the Flask app."""
    app.teardown_appcontext(close_db)


def local_today():
    """Return today's local date as YYYY-MM-DD."""
    return date.today().isoformat()


def local_now():
    """Return current local timestamp as YYYY-MM-DD HH:MM:SS."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
