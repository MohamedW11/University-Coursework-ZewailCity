import os
import sqlite3
from functools import wraps
from flask import (
    Flask,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import check_password_hash, generate_password_hash

import db

GENDERS = ["Male", "Female"]
NATIONALITIES = [
    "Egyptian",
    "Saudi",
    "Emirati",
    "Jordanian",
    "Palestinian",
    "Sudanese",
    "Syrian",
    "Other",
]
OPPORTUNITY_NATIONALITIES = [n for n in NATIONALITIES if n != "Other"]

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret-key-change-in-production")

csrf = CSRFProtect(app)
db.init_app(app)


def get_user_role(conn, user_id):
    """Return 'admin', 'provider', or 'student' for an APP_USER."""
    if conn.execute("SELECT 1 FROM ADMIN WHERE user_id = ?", (user_id,)).fetchone():
        return "admin"
    if conn.execute("SELECT 1 FROM PROVIDER WHERE user_id = ?", (user_id,)).fetchone():
        return "provider"
    return "student"


def is_student_onboarded(conn, user_id):
    """Return True if student completed all 3 onboarding steps."""
    student = conn.execute(
        "SELECT education_level FROM STUDENT WHERE user_id = ?",
        (user_id,),
    ).fetchone()
    if not student:
        return False

    if student["education_level"] == "high_school":
        level_row = conn.execute(
            "SELECT 1 FROM HS_STUDENT WHERE user_id = ?",
            (user_id,),
        ).fetchone()
    else:
        level_row = conn.execute(
            "SELECT 1 FROM UG_STUDENT WHERE user_id = ?",
            (user_id,),
        ).fetchone()
    if not level_row:
        return False

    interest_row = conn.execute(
        "SELECT 1 FROM STUDENT_INTEREST WHERE student_id = ? LIMIT 1",
        (user_id,),
    ).fetchone()
    return interest_row is not None


def redirect_for_user(conn, user_id):
    """Return redirect response to the appropriate home route for the user's role."""
    role = get_user_role(conn, user_id)
    if role == "admin":
        return redirect(url_for("admin_dashboard"))
    if role == "provider":
        return redirect(url_for("provider_dashboard"))
    if not is_student_onboarded(conn, user_id):
        return redirect(url_for("onboarding"))
    return redirect(url_for("student_main"))


@app.before_request
def load_logged_in_user():
    g.user = None
    g.role = None
    user_id = session.get("user_id")
    if user_id is None:
        return

    conn = db.get_db()
    user = conn.execute(
        "SELECT user_id, username, email, is_active FROM APP_USER WHERE user_id = ?",
        (user_id,),
    ).fetchone()
    if user is None or not user["is_active"]:
        session.clear()
        flash("Your account is inactive or unavailable.", "error")
        return redirect(url_for("login"))

    g.user = user
    g.role = get_user_role(conn, user["user_id"])


def role_required(*roles):
    """Require an authenticated user with one of the specified roles."""
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if g.user is None:
                return redirect(url_for("login"))
            if g.role not in roles:
                abort(403)
            return view(*args, **kwargs)

        return wrapped

    return decorator


@app.route("/")
def index():
    if g.user is None:
        return redirect(url_for("login"))
    return redirect_for_user(db.get_db(), g.user["user_id"])


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if g.user is not None:
        return redirect_for_user(db.get_db(), g.user["user_id"])

    if request.method == "POST":
        role = (request.form.get("role") or "").strip()
        username = (request.form.get("username") or "").strip()
        email = (request.form.get("email") or "").strip()
        password = request.form.get("password") or ""
        org_name = (request.form.get("org_name") or "").strip()

        error = None
        if role not in ("student", "provider"):
            error = "Please select Student or Provider."
        elif not username or not email or not password:
            error = "Username, email, and password are required."
        elif len(username) > 50 or len(email) > 100:
            error = "Username or email is too long."
        elif role == "provider" and not org_name:
            error = "Organization name is required for providers."
        elif role == "provider" and len(org_name) > 100:
            error = "Organization name must be 100 characters or fewer."

        conn = db.get_db()
        if error is None:
            existing = conn.execute(
                "SELECT 1 FROM APP_USER WHERE username = ? OR email = ?",
                (username, email),
            ).fetchone()
            if existing:
                error = "Username or email is already registered."

        if error is None:
            try:
                cur = conn.execute(
                    """
                    INSERT INTO APP_USER (username, email, password_hash, is_active)
                    VALUES (?, ?, ?, 1)
                    """,
                    (username, email, generate_password_hash(password)),
                )
                user_id = cur.lastrowid
                if role == "provider":
                    conn.execute(
                        """
                        INSERT INTO PROVIDER (user_id, org_name, approval_status)
                        VALUES (?, ?, 'pending')
                        """,
                        (user_id, org_name),
                    )
                conn.commit()
            except sqlite3.IntegrityError:
                conn.rollback()
                error = "Username or email is already registered."
            else:
                session.clear()
                session["user_id"] = user_id
                return redirect_for_user(conn, user_id)

        flash(error, "error")
        return render_template(
            "signup.html",
            role=role,
            username=username,
            email=email,
            org_name=org_name,
        )

    return render_template("signup.html", role="student")


@app.route("/login", methods=["GET", "POST"])
def login():
    if g.user is not None:
        return redirect_for_user(db.get_db(), g.user["user_id"])

    if request.method == "POST":
        identifier = (request.form.get("identifier") or "").strip()
        password = request.form.get("password") or ""

        conn = db.get_db()
        user = conn.execute(
            """
            SELECT user_id, username, email, password_hash, is_active
            FROM APP_USER
            WHERE username = ? OR email = ?
            """,
            (identifier, identifier),
        ).fetchone()

        if user is None or not check_password_hash(user["password_hash"], password):
            flash("Invalid username/email or password.", "error")
            return render_template("login.html", identifier=identifier)

        if not user["is_active"]:
            flash("Your account has been deactivated. Contact an administrator.", "error")
            return render_template("login.html", identifier=identifier)

        session.clear()
        session["user_id"] = user["user_id"]
        return redirect_for_user(conn, user["user_id"])

    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))


@app.route("/onboarding", methods=["GET", "POST"])
@role_required("student")
def onboarding():
    return render_template("placeholder.html", heading="Student Onboarding", message="Step 3 will implement onboarding.")


@app.route("/opportunities")
@role_required("student")
def student_main():
    if not is_student_onboarded(db.get_db(), g.user["user_id"]):
        return redirect(url_for("onboarding"))
    return render_template("placeholder.html", heading="Student Opportunities", message="Step 4 will implement the student main page.")


@app.route("/provider")
@role_required("provider")
def provider_dashboard():
    return render_template("placeholder.html", heading="Provider Dashboard", message="Step 6 will implement provider screens.")


@app.route("/admin")
@role_required("admin")
def admin_dashboard():
    return render_template("placeholder.html", heading="Admin Dashboard", message="Step 7 will implement the admin page.")


if __name__ == "__main__":
    app.run(debug=True)
