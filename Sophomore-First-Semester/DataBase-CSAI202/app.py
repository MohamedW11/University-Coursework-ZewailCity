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
    conn = db.get_db()
    user_id = g.user["user_id"]
    if is_student_onboarded(conn, user_id):
        return redirect(url_for("student_main"))

    onb_data = dict(session.get("onboarding") or {})

    if request.method == "POST":
        try:
            step = int(request.form.get("step", "1"))
        except ValueError:
            step = 1

        if step == 1:
            education_level = (request.form.get("education_level") or "").strip()
            gender = (request.form.get("gender") or "").strip()
            nationality = (request.form.get("nationality") or "").strip()

            if (
                education_level not in ("high_school", "undergraduate")
                or gender not in GENDERS
                or nationality not in NATIONALITIES
            ):
                flash("Please choose a valid education level, gender, and nationality.", "error")
                onb_data.update({
                    "education_level": education_level,
                    "gender": gender,
                    "nationality": nationality,
                })
                return render_onboarding_step(conn, 1, onb_data)

            if onb_data.get("education_level") != education_level:
                # Clear previous level-specific answers when switching levels
                for k in ("grade_level", "track_id", "score_percent", "major_id", "year_of_study", "gpa"):
                    onb_data.pop(k, None)

            onb_data["education_level"] = education_level
            onb_data["gender"] = gender
            onb_data["nationality"] = nationality
            session["onboarding"] = onb_data
            return redirect(url_for("onboarding", step=2))

        if step == 2:
            if onb_data.get("education_level") not in ("high_school", "undergraduate"):
                return redirect(url_for("onboarding", step=1))

            level = onb_data["education_level"]
            if level == "high_school":
                grade_raw = (request.form.get("grade_level") or "").strip()
                track_raw = (request.form.get("track_id") or "").strip()
                score_raw = (request.form.get("score_percent") or "").strip()
                error = None
                try:
                    grade_level = int(grade_raw)
                    track_id = int(track_raw)
                    score_percent = round(float(score_raw), 2)
                except ValueError:
                    error = "Please enter valid high school numbers."
                else:
                    track_exists = conn.execute(
                        "SELECT 1 FROM TRACK WHERE track_id = ?", (track_id,)
                    ).fetchone()
                    if grade_level not in (10, 11, 12):
                        error = "Grade must be between 10 and 12."
                    elif not track_exists:
                        error = "Selected track is invalid."
                    elif not (0.0 <= score_percent <= 100.0):
                        error = "Score % must be between 0 and 100."

                onb_data.update({
                    "grade_level": grade_raw,
                    "track_id": track_raw,
                    "score_percent": score_raw,
                })
                if error:
                    flash(error, "error")
                    return render_onboarding_step(conn, 2, onb_data)

                onb_data["grade_level"] = grade_level
                onb_data["track_id"] = track_id
                onb_data["score_percent"] = score_percent
            else:
                major_raw = (request.form.get("major_id") or "").strip()
                year_raw = (request.form.get("year_of_study") or "").strip()
                gpa_raw = (request.form.get("gpa") or "").strip()
                error = None
                try:
                    major_id = int(major_raw)
                    year_of_study = int(year_raw)
                    gpa = round(float(gpa_raw), 2)
                except ValueError:
                    error = "Please enter valid undergraduate numbers."
                else:
                    major_exists = conn.execute(
                        "SELECT 1 FROM MAJOR WHERE major_id = ?", (major_id,)
                    ).fetchone()
                    if not major_exists:
                        error = "Selected major is invalid."
                    elif year_of_study not in (1, 2, 3, 4, 5):
                        error = "Year of study must be between 1 and 5."
                    elif not (0.0 <= gpa <= 4.0):
                        error = "GPA must be between 0 and 4."

                onb_data.update({
                    "major_id": major_raw,
                    "year_of_study": year_raw,
                    "gpa": gpa_raw,
                })
                if error:
                    flash(error, "error")
                    return render_onboarding_step(conn, 2, onb_data)

                onb_data["major_id"] = major_id
                onb_data["year_of_study"] = year_of_study
                onb_data["gpa"] = gpa

            session["onboarding"] = onb_data
            return redirect(url_for("onboarding", step=3))

        if step == 3:
            if not _step1_valid(onb_data) or not _step2_valid(conn, onb_data):
                return redirect(url_for("onboarding", step=1))

            raw_ids = request.form.getlist("interest_ids")
            try:
                interest_ids = list(dict.fromkeys(int(i) for i in raw_ids))
            except ValueError:
                interest_ids = []

            if not interest_ids:
                flash("Please select at least one interest.", "error")
                onb_data["interest_ids"] = raw_ids
                return render_onboarding_step(conn, 3, onb_data)

            placeholders = ",".join("?" for _ in interest_ids)
            valid_rows = conn.execute(
                f"SELECT interest_id FROM INTEREST WHERE interest_id IN ({placeholders})",
                interest_ids,
            ).fetchall()
            if len(valid_rows) != len(interest_ids):
                flash("One or more selected interests are invalid.", "error")
                onb_data["interest_ids"] = raw_ids
                return render_onboarding_step(conn, 3, onb_data)

            try:
                conn.execute(
                    """
                    INSERT INTO STUDENT (user_id, gender, nationality, country, city, education_level)
                    VALUES (?, ?, ?, NULL, NULL, ?)
                    """,
                    (
                        user_id,
                        onb_data["gender"],
                        onb_data["nationality"],
                        onb_data["education_level"],
                    ),
                )
                if onb_data["education_level"] == "high_school":
                    conn.execute(
                        """
                        INSERT INTO HS_STUDENT (user_id, grade_level, school, score_percent, graduation_year, track_id)
                        VALUES (?, ?, NULL, ?, NULL, ?)
                        """,
                        (
                            user_id,
                            onb_data["grade_level"],
                            onb_data["score_percent"],
                            onb_data["track_id"],
                        ),
                    )
                else:
                    conn.execute(
                        """
                        INSERT INTO UG_STUDENT (user_id, university, gpa, year_of_study, major_id)
                        VALUES (?, NULL, ?, ?, ?)
                        """,
                        (
                            user_id,
                            onb_data["gpa"],
                            onb_data["year_of_study"],
                            onb_data["major_id"],
                        ),
                    )
                for iid in interest_ids:
                    conn.execute(
                        "INSERT INTO STUDENT_INTEREST (student_id, interest_id) VALUES (?, ?)",
                        (user_id, iid),
                    )
                conn.commit()
            except sqlite3.IntegrityError:
                conn.rollback()
                flash("Could not save onboarding profile. Please try again.", "error")
                return render_onboarding_step(conn, 3, onb_data)

            session.pop("onboarding", None)
            flash("Profile setup complete!", "success")
            return redirect(url_for("student_main"))

        return redirect(url_for("onboarding", step=1))

    # GET request
    try:
        step = int(request.args.get("step", "1"))
    except ValueError:
        step = 1
    if step not in (1, 2, 3):
        step = 1
    if step >= 2 and not _step1_valid(onb_data):
        return redirect(url_for("onboarding", step=1))
    if step == 3 and not _step2_valid(conn, onb_data):
        return redirect(url_for("onboarding", step=2))
    return render_onboarding_step(conn, step, onb_data)


def _step1_valid(data):
    return (
        data.get("education_level") in ("high_school", "undergraduate")
        and data.get("gender") in GENDERS
        and data.get("nationality") in NATIONALITIES
    )


def _step2_valid(conn, data):
    level = data.get("education_level")
    if level == "high_school":
        try:
            grade = int(data.get("grade_level"))
            track_id = int(data.get("track_id"))
            score = float(data.get("score_percent"))
        except (TypeError, ValueError):
            return False
        return (
            grade in (10, 11, 12)
            and 0.0 <= score <= 100.0
            and conn.execute("SELECT 1 FROM TRACK WHERE track_id = ?", (track_id,)).fetchone() is not None
        )
    if level == "undergraduate":
        try:
            major_id = int(data.get("major_id"))
            year = int(data.get("year_of_study"))
            gpa = float(data.get("gpa"))
        except (TypeError, ValueError):
            return False
        return (
            year in (1, 2, 3, 4, 5)
            and 0.0 <= gpa <= 4.0
            and conn.execute("SELECT 1 FROM MAJOR WHERE major_id = ?", (major_id,)).fetchone() is not None
        )
    return False


def render_onboarding_step(conn, step, data):
    tracks = conn.execute("SELECT track_id, name FROM TRACK ORDER BY name").fetchall()
    majors = conn.execute("SELECT major_id, name FROM MAJOR ORDER BY name").fetchall()
    interests = conn.execute("SELECT interest_id, name FROM INTEREST ORDER BY name").fetchall()
    return render_template(
        "onboarding.html",
        step=step,
        data=data,
        genders=GENDERS,
        nationalities=NATIONALITIES,
        tracks=tracks,
        majors=majors,
        interests=interests,
    )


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
