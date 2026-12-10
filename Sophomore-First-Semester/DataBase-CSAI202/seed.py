import os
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


def _create_user(conn, username, email, password, is_active=1):
    cur = conn.execute(
        """
        INSERT INTO APP_USER (username, email, password_hash, is_active)
        VALUES (?, ?, ?, ?)
        """,
        (username, email, generate_password_hash(password), is_active),
    )
    return cur.lastrowid


def seed_database(db_path=None):
    path = db_path or db.get_db_path()
    if os.path.exists(path):
        os.remove(path)

    db.init_db(path)
    conn = db.connect_db(path)

    try:
        for name in INTERESTS:
            conn.execute("INSERT INTO INTEREST (name) VALUES (?)", (name,))
        for name in CATEGORIES:
            conn.execute("INSERT INTO CATEGORY (name) VALUES (?)", (name,))
        for name in TRACKS:
            conn.execute("INSERT INTO TRACK (name) VALUES (?)", (name,))
        for name in MAJORS:
            conn.execute("INSERT INTO MAJOR (name) VALUES (?)", (name,))

        interest_ids = {
            r["name"]: r["interest_id"]
            for r in conn.execute("SELECT interest_id, name FROM INTEREST").fetchall()
        }
        category_ids = {
            r["name"]: r["category_id"]
            for r in conn.execute("SELECT category_id, name FROM CATEGORY").fetchall()
        }
        track_ids = {
            r["name"]: r["track_id"]
            for r in conn.execute("SELECT track_id, name FROM TRACK").fetchall()
        }
        major_ids = {
            r["name"]: r["major_id"]
            for r in conn.execute("SELECT major_id, name FROM MAJOR").fetchall()
        }

        now_str = db.local_now()
        today = date.today()

        # 1 super admin
        admin_id = _create_user(conn, "admin", "admin@example.com", "Admin123!")
        conn.execute(
            "INSERT INTO ADMIN (user_id, created_by) VALUES (?, NULL)",
            (admin_id,),
        )

        # 2 approved providers
        prov1_id = _create_user(conn, "provider1", "provider1@example.com", "Provider123!")
        conn.execute(
            """
            INSERT INTO PROVIDER (user_id, org_name, approval_status, decided_at, reviewed_by)
            VALUES (?, ?, 'approved', ?, ?)
            """,
            (prov1_id, "TechFuture Foundation", now_str, admin_id),
        )

        prov2_id = _create_user(conn, "provider2", "provider2@example.com", "Provider123!")
        conn.execute(
            """
            INSERT INTO PROVIDER (user_id, org_name, approval_status, decided_at, reviewed_by)
            VALUES (?, ?, 'approved', ?, ?)
            """,
            (prov2_id, "Global Scholars Initiative", now_str, admin_id),
        )

        # 1 pending provider
        pend_id = _create_user(conn, "pending_provider", "pending@example.com", "Provider123!")
        conn.execute(
            """
            INSERT INTO PROVIDER (user_id, org_name, approval_status)
            VALUES (?, ?, 'pending')
            """,
            (pend_id, "Horizon Youth Org"),
        )

        # 1 high school student
        hs_id = _create_user(conn, "hs_student", "hs@example.com", "Student123!")
        conn.execute(
            """
            INSERT INTO STUDENT (user_id, gender, nationality, country, city, education_level)
            VALUES (?, 'Male', 'Egyptian', NULL, NULL, 'high_school')
            """,
            (hs_id,),
        )
        conn.execute(
            """
            INSERT INTO HS_STUDENT (user_id, grade_level, school, score_percent, graduation_year, track_id)
            VALUES (?, 11, NULL, 94.50, NULL, ?)
            """,
            (hs_id, track_ids["STEM"]),
        )
        for iname in ("Computer Science", "Engineering", "Mathematics", "Physics"):
            conn.execute(
                "INSERT INTO STUDENT_INTEREST (student_id, interest_id) VALUES (?, ?)",
                (hs_id, interest_ids[iname]),
            )

        # 1 undergraduate student
        ug_id = _create_user(conn, "ug_student", "ug@example.com", "Student123!")
        conn.execute(
            """
            INSERT INTO STUDENT (user_id, gender, nationality, country, city, education_level)
            VALUES (?, 'Female', 'Egyptian', NULL, NULL, 'undergraduate')
            """,
            (ug_id,),
        )
        conn.execute(
            """
            INSERT INTO UG_STUDENT (user_id, university, gpa, year_of_study, major_id)
            VALUES (?, NULL, 3.65, 2, ?)
            """,
            (ug_id, major_ids["Computer Science"]),
        )
        for iname in ("Computer Science", "Business", "Economics", "Environmental"):
            conn.execute(
                "INSERT INTO STUDENT_INTEREST (student_id, interest_id) VALUES (?, ?)",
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

        for opp in opportunities:
            deadline_str = (today + timedelta(days=opp["days"])).isoformat()
            cur = conn.execute(
                """
                INSERT INTO OPPORTUNITY (
                    title, description, deadline, application_url, status,
                    gender_requirement, nationality_requirement, posted_by, category_id
                )
                VALUES (?, ?, ?, ?, 'active', ?, ?, ?, ?)
                """,
                (
                    opp["title"],
                    opp["description"],
                    deadline_str,
                    opp["url"],
                    opp["gender"],
                    opp["nationality"],
                    opp["posted_by"],
                    category_ids[opp["category"]],
                ),
            )
            opp_id = cur.lastrowid

            for iname in opp["interests"]:
                conn.execute(
                    "INSERT INTO OPPORTUNITY_INTEREST (opportunity_id, interest_id) VALUES (?, ?)",
                    (opp_id, interest_ids[iname]),
                )

            if opp["hs"] is not None:
                hs_cfg = opp["hs"]
                conn.execute(
                    """
                    INSERT INTO HS_OPPORTUNITY (opportunity_id, min_grade_level, max_grade_level, min_score_percent)
                    VALUES (?, ?, ?, ?)
                    """,
                    (opp_id, hs_cfg["min_g"], hs_cfg["max_g"], hs_cfg["min_s"]),
                )
                for tname in hs_cfg["tracks"]:
                    conn.execute(
                        "INSERT INTO HS_OPPORTUNITY_TRACK (opportunity_id, track_id) VALUES (?, ?)",
                        (opp_id, track_ids[tname]),
                    )

            if opp["ug"] is not None:
                ug_cfg = opp["ug"]
                conn.execute(
                    """
                    INSERT INTO UG_OPPORTUNITY (opportunity_id, min_year, max_year, min_gpa)
                    VALUES (?, ?, ?, ?)
                    """,
                    (opp_id, ug_cfg["min_y"], ug_cfg["max_y"], ug_cfg["min_gpa"]),
                )
                for mname in ug_cfg["majors"]:
                    conn.execute(
                        "INSERT INTO UG_OPPORTUNITY_MAJOR (opportunity_id, major_id) VALUES (?, ?)",
                        (opp_id, major_ids[mname]),
                    )

            if opp.get("save_for_demo"):
                conn.execute(
                    "INSERT INTO SAVED_OPPORTUNITY (student_id, opportunity_id) VALUES (?, ?)",
                    (hs_id, opp_id),
                )
                conn.execute(
                    "INSERT INTO SAVED_OPPORTUNITY (student_id, opportunity_id) VALUES (?, ?)",
                    (ug_id, opp_id),
                )

        conn.commit()

        print("Database seeded successfully. Table row counts:")
        for table in TABLES:
            count = conn.execute(f"SELECT COUNT(*) AS cnt FROM {table}").fetchone()["cnt"]
            print(f"  {table}: {count}")
    finally:
        conn.close()


if __name__ == "__main__":
    seed_database()
