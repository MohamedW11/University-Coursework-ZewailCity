import os
from datetime import date, datetime
import psycopg2
from psycopg2.extras import RealDictCursor
from flask import g

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_PATH = os.path.join(BASE_DIR, ".env")
SCHEMA_PATH = os.path.join(BASE_DIR, "schema.sql")

ALL_TABLES = [
    "NOTIFICATION",
    "MODERATION_ACTION",
    "LINK_VISIT",
    "OPPORTUNITY_VIEW",
    "SAVED_OPPORTUNITY",
    "OPPORTUNITY_INTEREST",
    "STUDENT_INTEREST",
    "UG_OPPORTUNITY_MAJOR",
    "HS_OPPORTUNITY_TRACK",
    "UG_OPPORTUNITY",
    "HS_OPPORTUNITY",
    "OPPORTUNITY",
    "UG_STUDENT",
    "HS_STUDENT",
    "STUDENT",
    "INTEREST",
    "CATEGORY",
    "MAJOR",
    "TRACK",
    "PROVIDER",
    "ADMIN",
    "APP_USER",
]


def load_env():
    """Load key=value settings from .env if present."""
    if not os.path.exists(ENV_PATH):
        return
    with open(ENV_PATH, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val


load_env()


def connect_db(dsn=None):
    """Open a raw PostgreSQL connection returning dict-like rows."""
    if dsn:
        return psycopg2.connect(dsn, cursor_factory=RealDictCursor)
    url = os.environ.get("DATABASE_URL")
    if url:
        return psycopg2.connect(url, cursor_factory=RealDictCursor)
    return psycopg2.connect(
        host=os.environ.get("PGHOST", "localhost"),
        port=int(os.environ.get("PGPORT", "5432")),
        dbname=os.environ.get("PGDATABASE", "opportunity_access"),
        user=os.environ.get("PGUSER", "postgres"),
        password=os.environ.get("PGPASSWORD", ""),
        cursor_factory=RealDictCursor,
    )


def get_db():
    """Return the per-request PostgreSQL connection, creating it if needed."""
    if "db" not in g:
        g.db = connect_db()
    return g.db


def close_db(e=None):
    """Close the per-request PostgreSQL connection on teardown."""
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def fetch_one(conn, sql, params=None):
    """Run a SELECT query and return one row or None."""
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchone()


def fetch_all(conn, sql, params=None):
    """Run a SELECT query and return a list of rows."""
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def execute(conn, sql, params=None):
    """Run an INSERT/UPDATE/DELETE statement and return affected rowcount."""
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return cur.rowcount


def execute_returning(conn, sql, params=None):
    """Run an INSERT ... RETURNING statement and return the inserted row."""
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchone()


def init_db(dsn=None):
    """Drop existing app tables and recreate them from schema.sql."""
    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        schema_sql = f.read()
    conn = connect_db(dsn)
    try:
        with conn.cursor() as cur:
            cur.execute("DROP TABLE IF EXISTS " + ", ".join(ALL_TABLES) + " CASCADE;")
            cur.execute(schema_sql)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_app(app):
    """Register database teardown on the Flask app."""
    app.teardown_appcontext(close_db)


def local_today():
    """Return today's local date."""
    return date.today()


def local_now():
    """Return current local timestamp."""
    return datetime.now()
