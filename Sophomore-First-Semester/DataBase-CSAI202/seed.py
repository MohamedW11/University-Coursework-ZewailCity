from datetime import date, timedelta
from werkzeug.security import generate_password_hash
import db


INTERESTS = [
    "Computer Science",
    "Engineering",
    "Mathematics",
    "Physics",
    "Chemistry",
    "Biology",
    "Business",
    "Economics",
    "Debate",
    "Politics",
    "Arts",
    "Media",
    "Writing",
    "Environmental",
    "Aerospace",
]

CATEGORIES = [
    "Scholarship",
    "Internship",
    "Competition",
    "Program",
    "Fellowship",
    "Grant",
]

TRACKS = [
    "Science",
    "Math",
    "Literature",
    "STEM",
    "American Diploma",
    "IGCSE",
]

MAJORS = [
    "Computer Science",
    "Data Science and AI",
    "Engineering",
    "Science",
    "Business",
    "Economics",
    "Medicine",
    "Pharmacy",
    "Arts",
    "Mass Communication",
    "Political Science",
    "Other",
]

TABLES = [
    "APP_USER",
    "ADMIN",
    "PROVIDER",
    "TRACK",
    "MAJOR",
    "CATEGORY",
    "INTEREST",
    "STUDENT",
    "HS_STUDENT",
    "UG_STUDENT",
    "OPPORTUNITY",
    "HS_OPPORTUNITY",
    "UG_OPPORTUNITY",
    "HS_OPPORTUNITY_TRACK",
    "UG_OPPORTUNITY_MAJOR",
    "STUDENT_INTEREST",
    "OPPORTUNITY_INTEREST",
    "SAVED_OPPORTUNITY",
    "OPPORTUNITY_VIEW",
    "LINK_VISIT",
    "MODERATION_ACTION",
    "NOTIFICATION",
]


def _seed_lookup(conn, table, id_col, names):
    """Insert lookup rows and return a {name: id} dictionary."""
    ids = {}
    for name in names:
        row = db.execute_returning(
            conn,
            f"INSERT INTO {table} (name) VALUES (%s) RETURNING {id_col}",
            (name,),
        )
        ids[name] = row[id_col]
    return ids


def _create_user(conn, username, email, password, is_active=True):
    row = db.execute_returning(
        conn,
        """
        INSERT INTO APP_USER (username, email, password_hash, is_active)
        VALUES (%s, %s, %s, %s)
        RETURNING user_id
        """,
        (username, email, generate_password_hash(password), is_active),
    )
    return row["user_id"]


def seed_database(dsn=None):
    db.init_db(dsn)
    conn = db.connect_db(dsn)

    try:
        interest_ids = _seed_lookup(conn, "INTEREST", "interest_id", INTERESTS)
        category_ids = _seed_lookup(conn, "CATEGORY", "category_id", CATEGORIES)
        track_ids = _seed_lookup(conn, "TRACK", "track_id", TRACKS)
        major_ids = _seed_lookup(conn, "MAJOR", "major_id", MAJORS)

        now_dt = db.local_now()
        today = date.today()

        # 1 super admin
        admin_id = _create_user(conn, "admin", "admin@example.com", "Admin123!")
        db.execute(conn, "INSERT INTO ADMIN (user_id, created_by) VALUES (%s, NULL)", (admin_id,))

        # 2 approved providers
        prov1_id = _create_user(conn, "provider1", "provider1@example.com", "Provider123!")
        db.execute(
            conn,
            "INSERT INTO PROVIDER (user_id, org_name, approval_status, decided_at, reviewed_by) VALUES (%s, %s, 'approved', %s, %s)",
            (prov1_id, "TechFuture Foundation", now_dt, admin_id),
        )

        prov2_id = _create_user(conn, "provider2", "provider2@example.com", "Provider123!")
        db.execute(
            conn,
            "INSERT INTO PROVIDER (user_id, org_name, approval_status, decided_at, reviewed_by) VALUES (%s, %s, 'approved', %s, %s)",
            (prov2_id, "Global Scholars Initiative", now_dt, admin_id),
        )

        # 1 pending provider
        pend_id = _create_user(conn, "pending_provider", "pending@example.com", "Provider123!")
        db.execute(
            conn,
            "INSERT INTO PROVIDER (user_id, org_name, approval_status) VALUES (%s, %s, 'pending')",
            (pend_id, "Horizon Youth Org"),
        )

        # 1 high school student
        hs_id = _create_user(conn, "hs_student", "hs@example.com", "Student123!")
        db.execute(
            conn,
            "INSERT INTO STUDENT (user_id, gender, nationality, country, city, education_level) VALUES (%s, 'Male', 'Egyptian', NULL, NULL, 'high_school')",
            (hs_id,),
        )
        db.execute(
            conn,
            "INSERT INTO HS_STUDENT (user_id, grade_level, school, score_percent, graduation_year, track_id) VALUES (%s, 11, NULL, 94.50, NULL, %s)",
            (hs_id, track_ids["STEM"]),
        )
        for iname in ("Computer Science", "Engineering", "Mathematics", "Physics"):
            db.execute(
                conn,
                "INSERT INTO STUDENT_INTEREST (student_id, interest_id) VALUES (%s, %s)",
                (hs_id, interest_ids[iname]),
            )

        # 1 undergraduate student
        ug_id = _create_user(conn, "ug_student", "ug@example.com", "Student123!")
        db.execute(
            conn,
            "INSERT INTO STUDENT (user_id, gender, nationality, country, city, education_level) VALUES (%s, 'Female', 'Egyptian', NULL, NULL, 'undergraduate')",
            (ug_id,),
        )
        db.execute(
            conn,
            "INSERT INTO UG_STUDENT (user_id, university, gpa, year_of_study, major_id) VALUES (%s, NULL, 3.65, 2, %s)",
            (ug_id, major_ids["Computer Science"]),
        )
        for iname in ("Computer Science", "Business", "Economics", "Environmental"):
            db.execute(
                conn,
                "INSERT INTO STUDENT_INTEREST (student_id, interest_id) VALUES (%s, %s)",
                (ug_id, interest_ids[iname]),
            )

        # 20 future opportunities + 2 expired opportunities
        opportunities = [
            {
                "title": "Nile STEM Youth Coding Bootcamp",
                "description": "Intensive 4-week algorithms and Python bootcamp for Egyptian high school students.",
                "days": 5,
                "url": "https://example.com/nile-stem-bootcamp",
                "gender": None,
                "nationality": "Egyptian",
                "posted_by": prov1_id,
                "category": "Program",
                "interests": ["Computer Science", "Mathematics", "Engineering"],
                "hs": {"min_g": 10, "max_g": 12, "min_s": 85.0, "tracks": ["STEM", "Math", "Science"]},
                "ug": None,
            },
            {
                "title": "Women in Tech Undergraduate Fellowship",
                "description": "Mentorship and project funding for female undergraduates in computing and AI.",
                "days": 7,
                "url": "https://example.com/women-tech-fellowship",
                "gender": "Female",
                "nationality": None,
                "posted_by": prov1_id,
                "category": "Fellowship",
                "interests": ["Computer Science", "Engineering"],
                "hs": None,
                "ug": {"min_y": 1, "max_y": 4, "min_gpa": 3.2, "majors": ["Computer Science", "Data Science and AI", "Engineering"]},
            },
            {
                "title": "Cairo FinTech & Economics Case Challenge",
                "description": "Team-based financial modeling and policy competition hosted in Cairo.",
                "days": 10,
                "url": "https://example.com/cairo-fintech-challenge",
                "gender": None,
                "nationality": "Egyptian",
                "posted_by": prov2_id,
                "category": "Competition",
                "interests": ["Business", "Economics", "Computer Science"],
                "hs": None,
                "ug": {"min_y": 1, "max_y": 4, "min_gpa": 3.0, "majors": ["Computer Science", "Business", "Economics"]},
            },
            {
                "title": "Arab Youth Physics Olympiad Prep",
                "description": "Online problem-solving seminar preparing high school students for international physics contests.",
                "days": 12,
                "url": "https://example.com/arab-physics-prep",
                "gender": None,
                "nationality": None,
                "posted_by": admin_id,
                "category": "Program",
                "interests": ["Physics", "Mathematics"],
                "hs": {"min_g": 10, "max_g": 12, "min_s": 90.0, "tracks": []},
                "ug": None,
            },
            {
                "title": "Red Sea Green Energy Research Grant",
                "description": "Micro-grants up to $2,000 for student-led renewable energy and sustainability prototypes.",
                "days": 14,
                "url": "https://example.com/red-sea-green-grant",
                "gender": None,
                "nationality": None,
                "posted_by": prov2_id,
                "category": "Grant",
                "interests": ["Environmental", "Engineering", "Physics"],
                "hs": {"min_g": 11, "max_g": 12, "min_s": 80.0, "tracks": []},
                "ug": {"min_y": 1, "max_y": 5, "min_gpa": 2.8, "majors": []},
            },
            {
                "title": "NextGen Aerospace Engineering Camp",
                "description": "Hands-on rocketry, CAD design, and propulsion workshop for high schoolers.",
                "days": 18,
                "url": "https://example.com/nextgen-aerospace",
                "gender": None,
                "nationality": None,
                "posted_by": prov1_id,
                "category": "Program",
                "interests": ["Aerospace", "Engineering", "Physics"],
                "hs": {"min_g": 10, "max_g": 12, "min_s": 88.0, "tracks": ["STEM", "Science", "IGCSE"]},
                "ug": None,
            },
            {
                "title": "Software Engineering Summer Internship",
                "description": "Paid 10-week backend and systems engineering internship for university students.",
                "days": 20,
                "url": "https://example.com/swe-summer-internship",
                "gender": None,
                "nationality": None,
                "posted_by": prov1_id,
                "category": "Internship",
                "interests": ["Computer Science", "Engineering"],
                "hs": None,
                "ug": {"min_y": 2, "max_y": 4, "min_gpa": 3.0, "majors": ["Computer Science", "Data Science and AI", "Engineering"]},
            },
            {
                "title": "Middle East Debate & Public Policy Forum",
                "description": "Annual parliamentary debate tournament and diplomacy workshop for youth.",
                "days": 22,
                "url": "https://example.com/me-debate-forum",
                "gender": None,
                "nationality": None,
                "posted_by": prov2_id,
                "category": "Competition",
                "interests": ["Debate", "Politics", "Writing"],
                "hs": {"min_g": 10, "max_g": 12, "min_s": None, "tracks": []},
                "ug": {"min_y": 1, "max_y": 4, "min_gpa": None, "majors": []},
            },
            {
                "title": "Saudi Vision AI Undergraduate Scholarship",
                "description": "Tuition scholarship for Saudi undergraduates specializing in AI and machine learning.",
                "days": 25,
                "url": "https://example.com/saudi-vision-ai",
                "gender": None,
                "nationality": "Saudi",
                "posted_by": prov2_id,
                "category": "Scholarship",
                "interests": ["Computer Science", "Mathematics"],
                "hs": None,
                "ug": {"min_y": 1, "max_y": 4, "min_gpa": 3.5, "majors": ["Computer Science", "Data Science and AI"]},
            },
            {
                "title": "Junior Biomedical Sciences Symposium",
                "description": "Research presentation track and lab shadowing for aspiring medicine and biology students.",
                "days": 27,
                "url": "https://example.com/biomed-symposium",
                "gender": None,
                "nationality": None,
                "posted_by": prov2_id,
                "category": "Program",
                "interests": ["Biology", "Chemistry"],
                "hs": {"min_g": 11, "max_g": 12, "min_s": 92.0, "tracks": ["Science", "STEM"]},
                "ug": {"min_y": 1, "max_y": 3, "min_gpa": 3.3, "majors": ["Medicine", "Pharmacy", "Science"]},
            },
            {
                "title": "Senior Graduation Honors Fellowship",
                "description": "Capstone research stipend exclusively for final-year undergraduate students.",
                "days": 30,
                "url": "https://example.com/senior-honors-fellowship",
                "gender": None,
                "nationality": None,
                "posted_by": admin_id,
                "category": "Fellowship",
                "interests": ["Computer Science", "Mathematics", "Physics"],
                "hs": None,
                "ug": {"min_y": 4, "max_y": 5, "min_gpa": 3.7, "majors": []},
            },
            {
                "title": "Digital Journalism & Media Storytelling Lab",
                "description": "Multimedia reporting, podcasting, and editorial writing mentorship.",
                "days": 32,
                "url": "https://example.com/media-storytelling-lab",
                "gender": None,
                "nationality": None,
                "posted_by": prov2_id,
                "category": "Internship",
                "interests": ["Media", "Writing", "Arts"],
                "hs": None,
                "ug": {"min_y": 1, "max_y": 4, "min_gpa": 2.5, "majors": ["Mass Communication", "Arts", "Political Science"]},
            },
            {
                "title": "IGCSE & American Diploma Math Challenge",
                "description": "Regional high school mathematics competition for international curriculum students.",
                "days": 35,
                "url": "https://example.com/intl-math-challenge",
                "gender": None,
                "nationality": None,
                "posted_by": prov1_id,
                "category": "Competition",
                "interests": ["Mathematics", "Computer Science"],
                "hs": {"min_g": 10, "max_g": 12, "min_s": 85.0, "tracks": ["IGCSE", "American Diploma"]},
                "ug": None,
            },
            {
                "title": "Clean Water Chemistry Innovation Grant",
                "description": "Seed funding for chemical engineering and water purification student teams.",
                "days": 38,
                "url": "https://example.com/clean-water-grant",
                "gender": None,
                "nationality": None,
                "posted_by": prov1_id,
                "category": "Grant",
                "interests": ["Chemistry", "Environmental", "Engineering"],
                "hs": {"min_g": 10, "max_g": 12, "min_s": None, "tracks": []},
                "ug": {"min_y": 1, "max_y": 5, "min_gpa": None, "majors": []},
            },
            {
                "title": "Young Men Leadership & Civic Tech Academy",
                "description": "Summer civic innovation and leadership accelerator for male students.",
                "days": 40,
                "url": "https://example.com/civic-tech-academy",
                "gender": "Male",
                "nationality": "Egyptian",
                "posted_by": admin_id,
                "category": "Program",
                "interests": ["Computer Science", "Politics", "Business"],
                "hs": {"min_g": 11, "max_g": 12, "min_s": 80.0, "tracks": []},
                "ug": {"min_y": 1, "max_y": 3, "min_gpa": 3.0, "majors": []},
            },
            {
                "title": "Creative Arts & Design Portfolio Scholarship",
                "description": "Merit scholarship supporting visual arts, design, and creative writing talent.",
                "days": 45,
                "url": "https://example.com/creative-arts-scholarship",
                "gender": None,
                "nationality": None,
                "posted_by": prov2_id,
                "category": "Scholarship",
                "interests": ["Arts", "Writing", "Media"],
                "hs": {"min_g": 10, "max_g": 12, "min_s": None, "tracks": []},
                "ug": {"min_y": 1, "max_y": 4, "min_gpa": None, "majors": []},
            },
            {
                "title": "High School Robotics & Embedded Systems Grant",
                "description": "Hardware kits and competition sponsorship for high school robotics clubs.",
                "days": 48,
                "url": "https://example.com/hs-robotics-grant",
                "gender": None,
                "nationality": None,
                "posted_by": prov1_id,
                "category": "Grant",
                "interests": ["Engineering", "Computer Science", "Physics"],
                "hs": {"min_g": 10, "max_g": 12, "min_s": 85.0, "tracks": ["STEM", "Math"]},
                "ug": None,
            },
            {
                "title": "Climate Economics Policy Internship",
                "description": "Part-time research internship analyzing green transition policies in MENA.",
                "days": 52,
                "url": "https://example.com/climate-economics-intern",
                "gender": None,
                "nationality": None,
                "posted_by": prov2_id,
                "category": "Internship",
                "interests": ["Environmental", "Economics", "Politics"],
                "hs": None,
                "ug": {"min_y": 2, "max_y": 4, "min_gpa": 3.2, "majors": ["Economics", "Political Science", "Business", "Computer Science"]},
            },
            {
                "title": "Emirati Space Systems Scholars Program",
                "description": "Satellite engineering training program for Emirati undergraduate students.",
                "days": 55,
                "url": "https://example.com/emirati-space-scholars",
                "gender": None,
                "nationality": "Emirati",
                "posted_by": admin_id,
                "category": "Scholarship",
                "interests": ["Aerospace", "Engineering", "Physics"],
                "hs": None,
                "ug": {"min_y": 1, "max_y": 4, "min_gpa": 3.0, "majors": ["Engineering", "Science", "Computer Science"]},
            },
            {
                "title": "Grade 12 University Bridge Scholarship",
                "description": "Full first-year tuition award for graduating high school seniors with top grades.",
                "days": 60,
                "url": "https://example.com/grade12-bridge",
                "gender": None,
                "nationality": "Egyptian",
                "posted_by": prov2_id,
                "category": "Scholarship",
                "interests": ["Computer Science", "Engineering", "Business"],
                "hs": {"min_g": 12, "max_g": 12, "min_s": 95.0, "tracks": []},
                "ug": None,
            },
            # 2 expired opportunities (saved for both demo students)
            {
                "title": "Spring Competitive Programming Marathon (Expired)",
                "description": "Algorithmic programming contest whose registration closed recently.",
                "days": -7,
                "url": "https://example.com/spring-cp-marathon",
                "gender": None,
                "nationality": None,
                "posted_by": prov1_id,
                "category": "Competition",
                "interests": ["Computer Science", "Mathematics"],
                "hs": {"min_g": 10, "max_g": 12, "min_s": None, "tracks": []},
                "ug": {"min_y": 1, "max_y": 5, "min_gpa": None, "majors": []},
                "save_for_demo": True,
            },
            {
                "title": "Winter Science & Innovation Expo (Expired)",
                "description": "Annual science fair for youth projects (application window has ended).",
                "days": -14,
                "url": "https://example.com/winter-science-expo",
                "gender": None,
                "nationality": None,
                "posted_by": prov2_id,
                "category": "Program",
                "interests": ["Physics", "Engineering", "Environmental"],
                "hs": {"min_g": 10, "max_g": 12, "min_s": None, "tracks": []},
                "ug": {"min_y": 1, "max_y": 5, "min_gpa": None, "majors": []},
                "save_for_demo": True,
            },
        ]

        # Generate 78 more varied opportunities (13 themes x 6 categories) -> 100 total
        themes = [
            ("Artificial Intelligence", ["Computer Science", "Mathematics"], ["STEM", "Math", "American Diploma"], ["Computer Science", "Data Science and AI"]),
            ("Quantum & Photonics", ["Physics", "Mathematics"], ["STEM", "Science"], ["Science", "Engineering"]),
            ("Clean Energy", ["Environmental", "Engineering"], ["STEM", "Science", "IGCSE"], ["Engineering", "Science"]),
            ("Aerospace Systems", ["Aerospace", "Engineering", "Physics"], ["STEM", "Science"], ["Engineering", "Computer Science"]),
            ("Biomedical Research", ["Biology", "Chemistry"], ["Science", "STEM"], ["Medicine", "Pharmacy", "Science"]),
            ("FinTech & Markets", ["Business", "Economics", "Computer Science"], ["Math", "American Diploma", "IGCSE"], ["Business", "Economics", "Computer Science"]),
            ("Embedded Robotics", ["Engineering", "Computer Science"], ["STEM", "Math"], ["Engineering", "Computer Science"]),
            ("Cybersecurity", ["Computer Science", "Engineering"], ["STEM", "IGCSE", "American Diploma"], ["Computer Science", "Data Science and AI"]),
            ("Public Policy & Diplomacy", ["Politics", "Debate", "Writing"], ["Literature", "American Diploma"], ["Political Science", "Mass Communication"]),
            ("Digital Journalism", ["Media", "Writing", "Arts"], ["Literature", "IGCSE"], ["Mass Communication", "Arts"]),
            ("Applied Cryptography", ["Mathematics", "Computer Science"], ["Math", "STEM"], ["Computer Science", "Data Science and AI", "Science"]),
            ("Water & Materials Chemistry", ["Chemistry", "Environmental", "Engineering"], ["Science", "STEM"], ["Science", "Engineering"]),
            ("Creative Design & Storytelling", ["Arts", "Media", "Writing"], ["Literature", "American Diploma", "IGCSE"], ["Arts", "Other"]),
        ]
        category_templates = [
            ("Scholarship", "Merit tuition scholarship for students focusing on {theme}."),
            ("Internship", "Hands-on industry placement and mentorship in {theme}."),
            ("Competition", "Regional challenge inviting student teams to solve {theme} problems."),
            ("Program", "Intensive multi-week workshop and seminar series on {theme}."),
            ("Fellowship", "Research and leadership cohort supporting projects in {theme}."),
            ("Grant", "Project micro-grant funding student prototypes in {theme}."),
        ]
        posters = [prov1_id, prov2_id, admin_id]
        nationalities_pool = [None, None, None, "Egyptian", "Saudi", "Emirati", "Jordanian", "Palestinian", "Sudanese", "Syrian"]
        genders_pool = [None, None, None, None, "Male", "Female"]

        idx = 0
        for theme_name, theme_interests, theme_tracks, theme_majors in themes:
            for cat_name, desc_pattern in category_templates:
                idx += 1
                slug = f"{theme_name}-{cat_name}-{idx}".lower().replace(" & ", "-").replace(" ", "-")
                level_mode = idx % 3  # 0: both, 1: hs only, 2: ug only
                hs_cfg = None
                ug_cfg = None

                if level_mode in (0, 1):
                    min_g = 10 + (idx % 2)
                    max_g = 12
                    min_s = 80.0 + (idx % 4) * 4.0 if idx % 2 == 0 else None
                    picked_tracks = theme_tracks if idx % 3 != 0 else []
                    hs_cfg = {"min_g": min_g, "max_g": max_g, "min_s": min_s, "tracks": picked_tracks}

                if level_mode in (0, 2):
                    min_y = 1 + (idx % 2)
                    max_y = 4 if idx % 2 == 0 else 5
                    min_gpa = round(2.6 + (idx % 4) * 0.25, 2) if idx % 2 == 1 else None
                    picked_majors = theme_majors if idx % 3 != 1 else []
                    ug_cfg = {"min_y": min_y, "max_y": max_y, "min_gpa": min_gpa, "majors": picked_majors}

                opportunities.append({
                    "title": f"{theme_name} {cat_name} #{idx}",
                    "description": desc_pattern.format(theme=theme_name),
                    "days": 4 + idx * 2,
                    "url": f"https://example.com/{slug}",
                    "gender": genders_pool[idx % len(genders_pool)],
                    "nationality": nationalities_pool[idx % len(nationalities_pool)],
                    "posted_by": posters[idx % len(posters)],
                    "category": cat_name,
                    "interests": theme_interests,
                    "hs": hs_cfg,
                    "ug": ug_cfg,
                })

        for opp in opportunities:
            deadline_val = today + timedelta(days=opp["days"])
            row = db.execute_returning(
                conn,
                """
                INSERT INTO OPPORTUNITY (
                    title, description, deadline, application_url, status,
                    gender_requirement, nationality_requirement, posted_by, category_id
                )
                VALUES (%s, %s, %s, %s, 'active', %s, %s, %s, %s)
                RETURNING opportunity_id
                """,
                (
                    opp["title"],
                    opp["description"],
                    deadline_val,
                    opp["url"],
                    opp["gender"],
                    opp["nationality"],
                    opp["posted_by"],
                    category_ids[opp["category"]],
                ),
            )
            opp_id = row["opportunity_id"]

            for iname in opp["interests"]:
                db.execute(
                    conn,
                    "INSERT INTO OPPORTUNITY_INTEREST (opportunity_id, interest_id) VALUES (%s, %s)",
                    (opp_id, interest_ids[iname]),
                )

            if opp["hs"] is not None:
                hs_cfg = opp["hs"]
                db.execute(
                    conn,
                    "INSERT INTO HS_OPPORTUNITY (opportunity_id, min_grade_level, max_grade_level, min_score_percent) VALUES (%s, %s, %s, %s)",
                    (opp_id, hs_cfg["min_g"], hs_cfg["max_g"], hs_cfg["min_s"]),
                )
                for tname in hs_cfg["tracks"]:
                    db.execute(
                        conn,
                        "INSERT INTO HS_OPPORTUNITY_TRACK (opportunity_id, track_id) VALUES (%s, %s)",
                        (opp_id, track_ids[tname]),
                    )

            if opp["ug"] is not None:
                ug_cfg = opp["ug"]
                db.execute(
                    conn,
                    "INSERT INTO UG_OPPORTUNITY (opportunity_id, min_year, max_year, min_gpa) VALUES (%s, %s, %s, %s)",
                    (opp_id, ug_cfg["min_y"], ug_cfg["max_y"], ug_cfg["min_gpa"]),
                )
                for mname in ug_cfg["majors"]:
                    db.execute(
                        conn,
                        "INSERT INTO UG_OPPORTUNITY_MAJOR (opportunity_id, major_id) VALUES (%s, %s)",
                        (opp_id, major_ids[mname]),
                    )

            if opp.get("save_for_demo"):
                db.execute(conn, "INSERT INTO SAVED_OPPORTUNITY (student_id, opportunity_id) VALUES (%s, %s)", (hs_id, opp_id))
                db.execute(conn, "INSERT INTO SAVED_OPPORTUNITY (student_id, opportunity_id) VALUES (%s, %s)", (ug_id, opp_id))

        conn.commit()

        print("PostgreSQL database seeded successfully. Table row counts:")
        for table in TABLES:
            count = db.fetch_one(conn, f"SELECT COUNT(*) AS cnt FROM {table}")["cnt"]
            print(f"  {table}: {count}")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    seed_database()
