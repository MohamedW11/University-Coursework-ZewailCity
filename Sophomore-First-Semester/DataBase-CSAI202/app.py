import os
import sqlite3
from datetime import date
from functools import wraps
from urllib.parse import urlparse
from flask import (
    Flask,
    abort,
    flash,
    g,
    jsonify,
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

TEAM_MEMBERS = [
    {"name": "Mohamed Wael Khalaf", "id": "202500952"},
    {"name": "Abdelrahman Wael Ibrahim", "id": "202509555"},
    {"name": "Mohamed Adel Ashmawy", "id": "202500171"},
    {"name": "Saeed Mohamed", "id": "202400436"},
]

app = Flask(__name__, template_folder="pages")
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
    return render_template("home.html", team_members=TEAM_MEMBERS)


@app.route("/dashboard")
def dashboard():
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


def get_failed_requirements(conn, student_id, opportunity_id):
    """Return list of failed requirement strings for student & opportunity. Empty list = eligible."""
    student = conn.execute(
        """
        SELECT user_id, gender, nationality, education_level
        FROM STUDENT
        WHERE user_id = ?
        """,
        (student_id,),
    ).fetchone()
    if student is None:
        return ["Student profile is incomplete."]

    opp = conn.execute(
        """
        SELECT opportunity_id, gender_requirement, nationality_requirement
        FROM OPPORTUNITY
        WHERE opportunity_id = ?
        """,
        (opportunity_id,),
    ).fetchone()
    if opp is None:
        return ["Opportunity not found."]

    failed = []
    hs_opp = conn.execute(
        """
        SELECT min_grade_level, max_grade_level, min_score_percent
        FROM HS_OPPORTUNITY
        WHERE opportunity_id = ?
        """,
        (opportunity_id,),
    ).fetchone()
    ug_opp = conn.execute(
        """
        SELECT min_year, max_year, min_gpa
        FROM UG_OPPORTUNITY
        WHERE opportunity_id = ?
        """,
        (opportunity_id,),
    ).fetchone()

    level = student["education_level"]
    if level == "high_school" and hs_opp is None:
        failed.append("Not open to high school students.")
    elif level == "undergraduate" and ug_opp is None:
        failed.append("Not open to undergraduate students.")

    if opp["gender_requirement"] and student["gender"] != opp["gender_requirement"]:
        failed.append(f"Gender must be {opp['gender_requirement']}.")

    if opp["nationality_requirement"] and student["nationality"] != opp["nationality_requirement"]:
        failed.append(f"Nationality must be {opp['nationality_requirement']}.")

    if level == "high_school" and hs_opp is not None:
        hs_stud = conn.execute(
            """
            SELECT grade_level, score_percent, track_id
            FROM HS_STUDENT
            WHERE user_id = ?
            """,
            (student_id,),
        ).fetchone()
        if hs_stud is None:
            failed.append("High school profile details are missing.")
        else:
            if hs_opp["min_grade_level"] is not None and hs_stud["grade_level"] < hs_opp["min_grade_level"]:
                failed.append(f"Minimum grade level is {hs_opp['min_grade_level']}.")
            if hs_opp["max_grade_level"] is not None and hs_stud["grade_level"] > hs_opp["max_grade_level"]:
                failed.append(f"Maximum grade level is {hs_opp['max_grade_level']}.")
            if hs_opp["min_score_percent"] is not None and float(hs_stud["score_percent"]) < float(hs_opp["min_score_percent"]):
                failed.append(f"Minimum score is {float(hs_opp['min_score_percent']):g}%.")

            accepted_tracks = conn.execute(
                """
                SELECT t.track_id, t.name
                FROM HS_OPPORTUNITY_TRACK hot
                JOIN TRACK t ON t.track_id = hot.track_id
                WHERE hot.opportunity_id = ?
                ORDER BY t.name
                """,
                (opportunity_id,),
            ).fetchall()
            if accepted_tracks and hs_stud["track_id"] not in {r["track_id"] for r in accepted_tracks}:
                track_names = ", ".join(r["name"] for r in accepted_tracks)
                failed.append(f"Accepted tracks: {track_names}.")

    elif level == "undergraduate" and ug_opp is not None:
        ug_stud = conn.execute(
            """
            SELECT gpa, year_of_study, major_id
            FROM UG_STUDENT
            WHERE user_id = ?
            """,
            (student_id,),
        ).fetchone()
        if ug_stud is None:
            failed.append("Undergraduate profile details are missing.")
        else:
            if ug_opp["min_year"] is not None and (ug_stud["year_of_study"] is None or ug_stud["year_of_study"] < ug_opp["min_year"]):
                failed.append(f"Minimum year of study is {ug_opp['min_year']}.")
            if ug_opp["max_year"] is not None and (ug_stud["year_of_study"] is None or ug_stud["year_of_study"] > ug_opp["max_year"]):
                failed.append(f"Maximum year of study is {ug_opp['max_year']}.")
            if ug_opp["min_gpa"] is not None and float(ug_stud["gpa"]) < float(ug_opp["min_gpa"]):
                failed.append(f"Minimum GPA is {float(ug_opp['min_gpa']):.2f}.")

            accepted_majors = conn.execute(
                """
                SELECT m.major_id, m.name
                FROM UG_OPPORTUNITY_MAJOR uom
                JOIN MAJOR m ON m.major_id = uom.major_id
                WHERE uom.opportunity_id = ?
                ORDER BY m.name
                """,
                (opportunity_id,),
            ).fetchall()
            if accepted_majors and ug_stud["major_id"] not in {r["major_id"] for r in accepted_majors}:
                major_names = ", ".join(r["name"] for r in accepted_majors)
                failed.append(f"Accepted majors: {major_names}.")

    return failed


def _format_levels_label(hs_exists, ug_exists):
    if hs_exists and ug_exists:
        return "High school & Undergraduate"
    if hs_exists:
        return "High school"
    if ug_exists:
        return "Undergraduate"
    return ""


def get_recommended_opportunities(conn, student_id):
    """Return up to 6 eligible, active, non-expired opportunities sharing >= 1 interest."""
    today_str = db.local_today()
    candidates = conn.execute(
        """
        SELECT
            o.opportunity_id,
            o.title,
            o.description,
            o.deadline,
            c.name AS category_name,
            COALESCE(p.org_name, 'Admin (' || u.username || ')') AS poster_name,
            COUNT(DISTINCT si.interest_id) AS shared_interests
        FROM OPPORTUNITY o
        JOIN CATEGORY c ON c.category_id = o.category_id
        JOIN APP_USER u ON u.user_id = o.posted_by
        LEFT JOIN PROVIDER p ON p.user_id = o.posted_by
        JOIN OPPORTUNITY_INTEREST oi ON oi.opportunity_id = o.opportunity_id
        JOIN STUDENT_INTEREST si ON si.interest_id = oi.interest_id AND si.student_id = ?
        WHERE o.status = 'active'
          AND o.deadline >= ?
        GROUP BY o.opportunity_id, o.title, o.description, o.deadline, c.name, poster_name
        ORDER BY o.deadline ASC, shared_interests DESC, o.opportunity_id ASC
        """,
        (student_id, today_str),
    ).fetchall()

    recommended = []
    for row in candidates:
        if not get_failed_requirements(conn, student_id, row["opportunity_id"]):
            recommended.append(dict(row))
            if len(recommended) == 6:
                break
    return recommended


@app.route("/opportunities")
@role_required("student")
def student_main():
    conn = db.get_db()
    user_id = g.user["user_id"]
    if not is_student_onboarded(conn, user_id):
        return redirect(url_for("onboarding"))

    q = (request.args.get("q") or "").strip()
    today_str = db.local_today()
    saved_count = conn.execute(
        "SELECT COUNT(*) AS cnt FROM SAVED_OPPORTUNITY WHERE student_id = ?",
        (user_id,),
    ).fetchone()["cnt"]
    saved_ids = {
        r["opportunity_id"]
        for r in conn.execute(
            "SELECT opportunity_id FROM SAVED_OPPORTUNITY WHERE student_id = ?",
            (user_id,),
        ).fetchall()
    }

    recommended = get_recommended_opportunities(conn, user_id)
    for item in recommended:
        item["is_saved"] = item["opportunity_id"] in saved_ids

    sql = """
        SELECT
            o.opportunity_id,
            o.title,
            o.description,
            o.deadline,
            c.name AS category_name,
            COALESCE(p.org_name, 'Admin (' || u.username || ')') AS poster_name,
            EXISTS(SELECT 1 FROM HS_OPPORTUNITY hs WHERE hs.opportunity_id = o.opportunity_id) AS has_hs,
            EXISTS(SELECT 1 FROM UG_OPPORTUNITY ug WHERE ug.opportunity_id = o.opportunity_id) AS has_ug
        FROM OPPORTUNITY o
        JOIN CATEGORY c ON c.category_id = o.category_id
        JOIN APP_USER u ON u.user_id = o.posted_by
        LEFT JOIN PROVIDER p ON p.user_id = o.posted_by
        WHERE o.status = 'active'
          AND o.deadline >= ?
    """
    params = [today_str]
    if q:
        like_pat = f"%{q.lower()}%"
        sql += " AND (LOWER(o.title) LIKE ? OR LOWER(o.description) LIKE ?)"
        params.extend([like_pat, like_pat])

    sql += " ORDER BY o.deadline ASC, o.opportunity_id ASC"
    rows = conn.execute(sql, params).fetchall()

    all_opportunities = []
    for row in rows:
        item = dict(row)
        item["levels_label"] = _format_levels_label(row["has_hs"], row["has_ug"])
        item["is_saved"] = row["opportunity_id"] in saved_ids
        all_opportunities.append(item)

    return render_template(
        "student_main.html",
        q=q,
        saved_count=saved_count,
        recommended=recommended,
        all_opportunities=all_opportunities,
    )


def _build_requirements_summary(conn, opp, hs_opp, ug_opp):
    """Build a human-readable list of all configured requirements for the side panel."""
    reqs = []
    levels = _format_levels_label(hs_opp is not None, ug_opp is not None)
    if levels:
        reqs.append(f"Open to: {levels}")
    if opp["gender_requirement"]:
        reqs.append(f"Gender: {opp['gender_requirement']}")
    if opp["nationality_requirement"]:
        reqs.append(f"Nationality: {opp['nationality_requirement']}")

    if hs_opp is not None:
        hs_parts = []
        if hs_opp["min_grade_level"] is not None or hs_opp["max_grade_level"] is not None:
            lo = hs_opp["min_grade_level"] if hs_opp["min_grade_level"] is not None else 10
            hi = hs_opp["max_grade_level"] if hs_opp["max_grade_level"] is not None else 12
            hs_parts.append(f"grades {lo}-{hi}")
        if hs_opp["min_score_percent"] is not None:
            hs_parts.append(f"min score {float(hs_opp['min_score_percent']):g}%")
        tracks = conn.execute(
            """
            SELECT t.name
            FROM HS_OPPORTUNITY_TRACK hot
            JOIN TRACK t ON t.track_id = hot.track_id
            WHERE hot.opportunity_id = ?
            ORDER BY t.name
            """,
            (opp["opportunity_id"],),
        ).fetchall()
        if tracks:
            hs_parts.append("tracks: " + ", ".join(r["name"] for r in tracks))
        if hs_parts:
            reqs.append("High school: " + "; ".join(hs_parts))

    if ug_opp is not None:
        ug_parts = []
        if ug_opp["min_year"] is not None or ug_opp["max_year"] is not None:
            lo = ug_opp["min_year"] if ug_opp["min_year"] is not None else 1
            hi = ug_opp["max_year"] if ug_opp["max_year"] is not None else 5
            ug_parts.append(f"years {lo}-{hi}")
        if ug_opp["min_gpa"] is not None:
            ug_parts.append(f"min GPA {float(ug_opp['min_gpa']):.2f}")
        majors = conn.execute(
            """
            SELECT m.name
            FROM UG_OPPORTUNITY_MAJOR uom
            JOIN MAJOR m ON m.major_id = uom.major_id
            WHERE uom.opportunity_id = ?
            ORDER BY m.name
            """,
            (opp["opportunity_id"],),
        ).fetchall()
        if majors:
            ug_parts.append("majors: " + ", ".join(r["name"] for r in majors))
        if ug_parts:
            reqs.append("Undergraduate: " + "; ".join(ug_parts))

    return reqs


@app.route("/opportunities/<int:opportunity_id>/panel", methods=["POST"])
@role_required("student")
def opportunity_panel(opportunity_id):
    conn = db.get_db()
    user_id = g.user["user_id"]
    if not is_student_onboarded(conn, user_id):
        abort(403)

    opp = conn.execute(
        """
        SELECT
            o.opportunity_id,
            o.title,
            o.description,
            o.deadline,
            o.status,
            o.gender_requirement,
            o.nationality_requirement,
            c.name AS category_name,
            COALESCE(p.org_name, 'Admin (' || u.username || ')') AS poster_name
        FROM OPPORTUNITY o
        JOIN CATEGORY c ON c.category_id = o.category_id
        JOIN APP_USER u ON u.user_id = o.posted_by
        LEFT JOIN PROVIDER p ON p.user_id = o.posted_by
        WHERE o.opportunity_id = ?
        """,
        (opportunity_id,),
    ).fetchone()
    if opp is None:
        abort(404)

    conn.execute(
        """
        INSERT INTO OPPORTUNITY_VIEW (viewed_at, student_id, opportunity_id)
        VALUES (?, ?, ?)
        """,
        (db.local_now(), user_id, opportunity_id),
    )
    conn.commit()

    hs_opp = conn.execute(
        "SELECT min_grade_level, max_grade_level, min_score_percent FROM HS_OPPORTUNITY WHERE opportunity_id = ?",
        (opportunity_id,),
    ).fetchone()
    ug_opp = conn.execute(
        "SELECT min_year, max_year, min_gpa FROM UG_OPPORTUNITY WHERE opportunity_id = ?",
        (opportunity_id,),
    ).fetchone()
    interests = [
        r["name"]
        for r in conn.execute(
            """
            SELECT i.name
            FROM OPPORTUNITY_INTEREST oi
            JOIN INTEREST i ON i.interest_id = oi.interest_id
            WHERE oi.opportunity_id = ?
            ORDER BY i.name
            """,
            (opportunity_id,),
        ).fetchall()
    ]
    is_saved = (
        conn.execute(
            "SELECT 1 FROM SAVED_OPPORTUNITY WHERE student_id = ? AND opportunity_id = ?",
            (user_id, opportunity_id),
        ).fetchone()
        is not None
    )
    failed = get_failed_requirements(conn, user_id, opportunity_id)
    is_expired = opp["deadline"] < db.local_today()

    return jsonify(
        {
            "opportunity_id": opp["opportunity_id"],
            "title": opp["title"],
            "poster": opp["poster_name"],
            "category": opp["category_name"],
            "description": opp["description"],
            "deadline": opp["deadline"],
            "status": opp["status"],
            "is_expired": is_expired,
            "interests": interests,
            "requirements": _build_requirements_summary(conn, opp, hs_opp, ug_opp),
            "is_saved": is_saved,
            "eligible": len(failed) == 0,
            "failed_requirements": failed,
            "apply_path": url_for("apply_opportunity", opportunity_id=opportunity_id),
        }
    )


@app.route("/opportunities/<int:opportunity_id>/save", methods=["POST"])
@role_required("student")
def toggle_save_opportunity(opportunity_id):
    conn = db.get_db()
    user_id = g.user["user_id"]
    if not is_student_onboarded(conn, user_id):
        abort(403)

    exists = conn.execute(
        "SELECT 1 FROM OPPORTUNITY WHERE opportunity_id = ?",
        (opportunity_id,),
    ).fetchone()
    if exists is None:
        abort(404)

    existing_save = conn.execute(
        "SELECT 1 FROM SAVED_OPPORTUNITY WHERE student_id = ? AND opportunity_id = ?",
        (user_id, opportunity_id),
    ).fetchone()
    if existing_save:
        conn.execute(
            "DELETE FROM SAVED_OPPORTUNITY WHERE student_id = ? AND opportunity_id = ?",
            (user_id, opportunity_id),
        )
        saved = False
    else:
        conn.execute(
            "INSERT INTO SAVED_OPPORTUNITY (student_id, opportunity_id) VALUES (?, ?)",
            (user_id, opportunity_id),
        )
        saved = True
    conn.commit()
    return jsonify({"saved": saved})


@app.route("/opportunities/<int:opportunity_id>/apply")
@role_required("student")
def apply_opportunity(opportunity_id):
    conn = db.get_db()
    user_id = g.user["user_id"]
    if not is_student_onboarded(conn, user_id):
        return redirect(url_for("onboarding"))

    opp = conn.execute(
        """
        SELECT opportunity_id, application_url, deadline, status
        FROM OPPORTUNITY
        WHERE opportunity_id = ?
        """,
        (opportunity_id,),
    ).fetchone()
    if opp is None:
        abort(404)

    if opp["status"] != "active":
        return (
            render_template(
                "blocked.html",
                reason="This opportunity is not active.",
                failed_requirements=[],
            ),
            403,
        )

    if opp["deadline"] < db.local_today():
        return (
            render_template(
                "blocked.html",
                reason="This opportunity has expired.",
                failed_requirements=[],
            ),
            403,
        )

    failed = get_failed_requirements(conn, user_id, opportunity_id)
    if failed:
        return (
            render_template(
                "blocked.html",
                reason="You do not meet the eligibility requirements for this opportunity.",
                failed_requirements=failed,
            ),
            403,
        )

    conn.execute(
        """
        INSERT INTO LINK_VISIT (visited_at, student_id, opportunity_id)
        VALUES (?, ?, ?)
        """,
        (db.local_now(), user_id, opportunity_id),
    )
    conn.commit()
    return redirect(opp["application_url"])


@app.route("/saved")
@role_required("student")
def saved_opportunities():
    conn = db.get_db()
    user_id = g.user["user_id"]
    if not is_student_onboarded(conn, user_id):
        return redirect(url_for("onboarding"))

    today_str = db.local_today()
    rows = conn.execute(
        """
        SELECT
            o.opportunity_id,
            o.title,
            o.description,
            o.deadline,
            o.status,
            c.name AS category_name,
            COALESCE(p.org_name, 'Admin (' || u.username || ')') AS poster_name,
            EXISTS(SELECT 1 FROM HS_OPPORTUNITY hs WHERE hs.opportunity_id = o.opportunity_id) AS has_hs,
            EXISTS(SELECT 1 FROM UG_OPPORTUNITY ug WHERE ug.opportunity_id = o.opportunity_id) AS has_ug
        FROM SAVED_OPPORTUNITY s
        JOIN OPPORTUNITY o ON o.opportunity_id = s.opportunity_id
        JOIN CATEGORY c ON c.category_id = o.category_id
        JOIN APP_USER u ON u.user_id = o.posted_by
        LEFT JOIN PROVIDER p ON p.user_id = o.posted_by
        WHERE s.student_id = ?
        ORDER BY (o.deadline < ?) ASC, o.deadline ASC, o.opportunity_id ASC
        """,
        (user_id, today_str),
    ).fetchall()

    saved_list = []
    for row in rows:
        item = dict(row)
        item["is_expired"] = row["deadline"] < today_str
        item["levels_label"] = _format_levels_label(row["has_hs"], row["has_ug"])
        saved_list.append(item)

    return render_template(
        "saved.html",
        saved_opportunities=saved_list,
        saved_count=len(saved_list),
    )


def _opportunity_form_context(conn, opp_form=None):
    return {
        "categories": conn.execute("SELECT category_id, name FROM CATEGORY ORDER BY name").fetchall(),
        "interests": conn.execute("SELECT interest_id, name FROM INTEREST ORDER BY name").fetchall(),
        "tracks": conn.execute("SELECT track_id, name FROM TRACK ORDER BY name").fetchall(),
        "majors": conn.execute("SELECT major_id, name FROM MAJOR ORDER BY name").fetchall(),
        "genders": GENDERS,
        "opp_nationalities": OPPORTUNITY_NATIONALITIES,
        "today_str": db.local_today(),
        "opp_form": opp_form if opp_form is not None else {},
    }


def _extract_opp_form(form):
    return {
        "title": (form.get("title") or "").strip(),
        "description": (form.get("description") or "").strip(),
        "deadline": (form.get("deadline") or "").strip(),
        "application_url": (form.get("application_url") or "").strip(),
        "category_id": (form.get("category_id") or "").strip(),
        "gender_requirement": (form.get("gender_requirement") or "").strip(),
        "nationality_requirement": (form.get("nationality_requirement") or "").strip(),
        "interest_ids": form.getlist("interest_ids"),
        "target_levels": form.getlist("target_levels"),
        "min_grade_level": (form.get("min_grade_level") or "").strip(),
        "max_grade_level": (form.get("max_grade_level") or "").strip(),
        "min_score_percent": (form.get("min_score_percent") or "").strip(),
        "track_ids": form.getlist("track_ids"),
        "min_year": (form.get("min_year") or "").strip(),
        "max_year": (form.get("max_year") or "").strip(),
        "min_gpa": (form.get("min_gpa") or "").strip(),
        "major_ids": form.getlist("major_ids"),
    }


def _parse_optional_int(raw, label, lo, hi):
    if raw == "":
        return None, None
    try:
        val = int(raw)
    except ValueError:
        return None, f"{label} must be an integer."
    if not (lo <= val <= hi):
        return None, f"{label} must be between {lo} and {hi}."
    return val, None


def _parse_optional_float(raw, label, lo, hi):
    if raw == "":
        return None, None
    try:
        val = round(float(raw), 2)
    except ValueError:
        return None, f"{label} must be a number."
    if not (lo <= val <= hi):
        return None, f"{label} must be between {lo} and {hi}."
    return val, None


def _validate_id_list(conn, raw_ids, table, id_col, label):
    if not raw_ids:
        return [], None
    try:
        ids = list(dict.fromkeys(int(x) for x in raw_ids))
    except ValueError:
        return None, f"Invalid {label} selection."
    placeholders = ",".join("?" for _ in ids)
    rows = conn.execute(
        f"SELECT {id_col} FROM {table} WHERE {id_col} IN ({placeholders})",
        ids,
    ).fetchall()
    if len(rows) != len(ids):
        return None, f"One or more selected {label} are invalid."
    return ids, None


def create_opportunity_from_form(conn, posted_by, form):
    """Validate and insert an opportunity with level/interest/track/major rows."""
    data = _extract_opp_form(form)

    if not data["title"] or len(data["title"]) > 150:
        return False, "Title is required (max 150 characters).", data
    if not data["description"]:
        return False, "Description is required.", data

    try:
        deadline_date = date.fromisoformat(data["deadline"])
    except ValueError:
        return False, "Please enter a valid deadline date.", data
    if deadline_date.isoformat() < db.local_today():
        return False, "Deadline must be today or later.", data

    parsed_url = urlparse(data["application_url"])
    if (
        len(data["application_url"]) > 500
        or parsed_url.scheme not in ("http", "https")
        or not parsed_url.netloc
    ):
        return False, "Application link must be a valid http:// or https:// URL.", data

    try:
        category_id = int(data["category_id"])
    except ValueError:
        return False, "Please select a valid category.", data
    if conn.execute("SELECT 1 FROM CATEGORY WHERE category_id = ?", (category_id,)).fetchone() is None:
        return False, "Selected category is invalid.", data

    gender_req = data["gender_requirement"] or None
    if gender_req is not None and gender_req not in GENDERS:
        return False, "Selected gender requirement is invalid.", data

    nat_req = data["nationality_requirement"] or None
    if nat_req is not None and nat_req not in OPPORTUNITY_NATIONALITIES:
        return False, "Selected nationality requirement is invalid.", data

    interest_ids, err = _validate_id_list(conn, data["interest_ids"], "INTEREST", "interest_id", "interests")
    if err:
        return False, err, data
    if not interest_ids:
        return False, "Select at least one interest.", data

    levels = [lvl for lvl in data["target_levels"] if lvl in ("high_school", "undergraduate")]
    if not levels or len(levels) != len(data["target_levels"]):
        return False, "Select High school, Undergraduate, or both.", data

    hs_vals = None
    track_ids = []
    if "high_school" in levels:
        min_g, err = _parse_optional_int(data["min_grade_level"], "Min grade", 10, 12)
        if err:
            return False, err, data
        max_g, err = _parse_optional_int(data["max_grade_level"], "Max grade", 10, 12)
        if err:
            return False, err, data
        if min_g is not None and max_g is not None and min_g > max_g:
            return False, "High school min grade cannot exceed max grade.", data
        min_s, err = _parse_optional_float(data["min_score_percent"], "Min score %", 0, 100)
        if err:
            return False, err, data
        track_ids, err = _validate_id_list(conn, data["track_ids"], "TRACK", "track_id", "tracks")
        if err:
            return False, err, data
        hs_vals = (min_g, max_g, min_s)

    ug_vals = None
    major_ids = []
    if "undergraduate" in levels:
        min_y, err = _parse_optional_int(data["min_year"], "Min year", 1, 5)
        if err:
            return False, err, data
        max_y, err = _parse_optional_int(data["max_year"], "Max year", 1, 5)
        if err:
            return False, err, data
        if min_y is not None and max_y is not None and min_y > max_y:
            return False, "Undergraduate min year cannot exceed max year.", data
        min_gpa, err = _parse_optional_float(data["min_gpa"], "Min GPA", 0, 4)
        if err:
            return False, err, data
        major_ids, err = _validate_id_list(conn, data["major_ids"], "MAJOR", "major_id", "majors")
        if err:
            return False, err, data
        ug_vals = (min_y, max_y, min_gpa)

    try:
        cur = conn.execute(
            """
            INSERT INTO OPPORTUNITY (
                title, description, deadline, application_url, status,
                gender_requirement, nationality_requirement, posted_by, category_id
            )
            VALUES (?, ?, ?, ?, 'active', ?, ?, ?, ?)
            """,
            (
                data["title"],
                data["description"],
                deadline_date.isoformat(),
                data["application_url"],
                gender_req,
                nat_req,
                posted_by,
                category_id,
            ),
        )
        opp_id = cur.lastrowid

        for iid in interest_ids:
            conn.execute(
                "INSERT INTO OPPORTUNITY_INTEREST (opportunity_id, interest_id) VALUES (?, ?)",
                (opp_id, iid),
            )

        if hs_vals is not None:
            conn.execute(
                """
                INSERT INTO HS_OPPORTUNITY (opportunity_id, min_grade_level, max_grade_level, min_score_percent)
                VALUES (?, ?, ?, ?)
                """,
                (opp_id, hs_vals[0], hs_vals[1], hs_vals[2]),
            )
            for tid in track_ids:
                conn.execute(
                    "INSERT INTO HS_OPPORTUNITY_TRACK (opportunity_id, track_id) VALUES (?, ?)",
                    (opp_id, tid),
                )

        if ug_vals is not None:
            conn.execute(
                """
                INSERT INTO UG_OPPORTUNITY (opportunity_id, min_year, max_year, min_gpa)
                VALUES (?, ?, ?, ?)
                """,
                (opp_id, ug_vals[0], ug_vals[1], ug_vals[2]),
            )
            for mid in major_ids:
                conn.execute(
                    "INSERT INTO UG_OPPORTUNITY_MAJOR (opportunity_id, major_id) VALUES (?, ?)",
                    (opp_id, mid),
                )

        conn.commit()
    except sqlite3.IntegrityError:
        conn.rollback()
        return False, "Could not publish opportunity due to a database constraint.", data

    return True, None, {}


@app.route("/provider", methods=["GET", "POST"])
@role_required("provider")
def provider_dashboard():
    conn = db.get_db()
    user_id = g.user["user_id"]
    provider = conn.execute(
        """
        SELECT user_id, org_name, approval_status, rejection_reason
        FROM PROVIDER
        WHERE user_id = ?
        """,
        (user_id,),
    ).fetchone()
    if provider is None:
        abort(403)

    if provider["approval_status"] != "approved":
        if request.method == "POST":
            abort(403)
        return render_template("provider_status.html", provider=provider)

    opp_form = {}
    if request.method == "POST":
        ok, error, opp_form = create_opportunity_from_form(conn, user_id, request.form)
        if ok:
            flash("Opportunity published.", "success")
            return redirect(url_for("provider_dashboard"))
        flash(error, "error")

    today_str = db.local_today()
    rows = conn.execute(
        """
        SELECT
            o.opportunity_id,
            o.title,
            o.deadline,
            o.status,
            c.name AS category_name,
            EXISTS(SELECT 1 FROM HS_OPPORTUNITY hs WHERE hs.opportunity_id = o.opportunity_id) AS has_hs,
            EXISTS(SELECT 1 FROM UG_OPPORTUNITY ug WHERE ug.opportunity_id = o.opportunity_id) AS has_ug
        FROM OPPORTUNITY o
        JOIN CATEGORY c ON c.category_id = o.category_id
        WHERE o.posted_by = ?
        ORDER BY o.opportunity_id DESC
        """,
        (user_id,),
    ).fetchall()

    opportunities = []
    for r in rows:
        item = dict(r)
        item["levels_label"] = _format_levels_label(r["has_hs"], r["has_ug"])
        item["is_expired"] = r["deadline"] < today_str
        opportunities.append(item)

    ctx = _opportunity_form_context(conn, opp_form)
    return render_template(
        "provider.html",
        provider=provider,
        opportunities=opportunities,
        **ctx,
    )


@app.route("/admin", methods=["GET", "POST"])
@role_required("admin")
def admin_dashboard():
    conn = db.get_db()
    admin_id = g.user["user_id"]
    admin_row = conn.execute(
        "SELECT user_id, created_by FROM ADMIN WHERE user_id = ?",
        (admin_id,),
    ).fetchone()
    if admin_row is None:
        abort(403)

    is_super_admin = admin_row["created_by"] is None
    opp_form = {}
    admin_form = {}

    if request.method == "POST":
        form_type = (request.form.get("form_type") or "").strip()

        if form_type == "approve_provider":
            try:
                provider_id = int(request.form.get("provider_id", ""))
            except ValueError:
                flash("Invalid provider selection.", "error")
                return redirect(url_for("admin_dashboard"))

            cur = conn.execute(
                """
                UPDATE PROVIDER
                SET approval_status = 'approved',
                    decided_at = ?,
                    rejection_reason = NULL,
                    reviewed_by = ?
                WHERE user_id = ? AND approval_status = 'pending'
                """,
                (db.local_now(), admin_id, provider_id),
            )
            conn.commit()
            if cur.rowcount == 0:
                flash("Pending provider not found.", "error")
            else:
                flash("Provider approved.", "success")
            return redirect(url_for("admin_dashboard"))

        if form_type == "reject_provider":
            try:
                provider_id = int(request.form.get("provider_id", ""))
            except ValueError:
                flash("Invalid provider selection.", "error")
                return redirect(url_for("admin_dashboard"))

            reason = (request.form.get("rejection_reason") or "").strip()
            if not reason or len(reason) > 255:
                flash("Rejection reason is required (max 255 characters).", "error")
                return redirect(url_for("admin_dashboard"))

            cur = conn.execute(
                """
                UPDATE PROVIDER
                SET approval_status = 'rejected',
                    decided_at = ?,
                    rejection_reason = ?,
                    reviewed_by = ?
                WHERE user_id = ? AND approval_status = 'pending'
                """,
                (db.local_now(), reason, admin_id, provider_id),
            )
            conn.commit()
            if cur.rowcount == 0:
                flash("Pending provider not found.", "error")
            else:
                flash("Provider rejected.", "info")
            return redirect(url_for("admin_dashboard"))

        if form_type == "add_opportunity":
            ok, error, opp_form = create_opportunity_from_form(conn, admin_id, request.form)
            if ok:
                flash("Opportunity published.", "success")
                return redirect(url_for("admin_dashboard"))
            flash(error, "error")

        elif form_type == "add_admin":
            if not is_super_admin:
                abort(403)

            username = (request.form.get("username") or "").strip()
            email = (request.form.get("email") or "").strip()
            password = request.form.get("password") or ""
            admin_form = {"username": username, "email": email}

            error = None
            if not username or not email or not password:
                error = "Username, email, and password are required."
            elif len(username) > 50 or len(email) > 100:
                error = "Username or email is too long."
            elif conn.execute(
                "SELECT 1 FROM APP_USER WHERE username = ? OR email = ?",
                (username, email),
            ).fetchone():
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
                    new_admin_id = cur.lastrowid
                    conn.execute(
                        "INSERT INTO ADMIN (user_id, created_by) VALUES (?, ?)",
                        (new_admin_id, admin_id),
                    )
                    conn.commit()
                except sqlite3.IntegrityError:
                    conn.rollback()
                    error = "Could not create admin account."
                else:
                    flash(f"Admin '{username}' created.", "success")
                    return redirect(url_for("admin_dashboard"))

            flash(error, "error")
        else:
            flash("Unknown action.", "error")

    pending_providers = conn.execute(
        """
        SELECT p.user_id, p.org_name, u.username, u.email
        FROM PROVIDER p
        JOIN APP_USER u ON u.user_id = p.user_id
        WHERE p.approval_status = 'pending'
        ORDER BY p.user_id ASC
        """
    ).fetchall()

    ctx = _opportunity_form_context(conn, opp_form)
    return render_template(
        "admin.html",
        is_super_admin=is_super_admin,
        pending_providers=pending_providers,
        admin_form=admin_form,
        **ctx,
    )


if __name__ == "__main__":
    app.run(debug=True)
