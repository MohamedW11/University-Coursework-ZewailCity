# Opportunity Access Platform: Build Spec

CSAI 202 database project. A web app where high school and undergraduate students find opportunities, and providers and admins publish them. Applications happen on the provider's own website.

**Goal:** a small working app. Build only what is written here.

## 1. Stack

- Python + Flask, server-rendered Jinja templates
- SQLite, with **raw SQL only (no ORM)**
- Plain CSS and a little vanilla JavaScript (for the side panel and save button)
- Flask sessions for login, `werkzeug.security` for password hashing, Flask-WTF `CSRFProtect`

Files: `app.py`, `db.py`, `schema.sql`, `seed.py`, `requirements.txt`, `templates/`, `static/`, `README.md` (how to run).

## 2. Roles and screens

### Everyone
- **Sign up** as Student or Provider: username, email, password. Providers also enter the organization name.
- **Log in / log out.** After login, send each role to its own page. Block users with `is_active = 0`.

### Student
1. **Onboarding** (required before the main page, 3 steps):
   - Level (High school / Undergraduate), gender (required), nationality (required). Leave `country` and `city` NULL.
   - High school: grade (10-12), track, score % (leave `school` and `graduation_year` NULL). Undergraduate: major, year (1-5, required), GPA (0-4) (leave `university` NULL).
   - Interests (at least one)
2. **Main page**, top to bottom:
   - Header with search (title and description), link to Saved, log out
   - Row: **Recommended**
   - Grid: **All opportunities** (active and not expired, nearest deadline first)
3. **Side panel:** clicking a card opens a panel on the right half of the screen (full width on phones), without leaving the page. It shows title, poster, category, description, deadline, interests, requirements, a Save button, and either:
   - **Apply** button, if eligible
   - the list of requirements the student fails, if not
4. **Saved page:** saved opportunities, same cards and side panel. Mark expired ones.

### Provider
- `pending`: "Waiting for admin approval" screen only
- `rejected`: screen showing the rejection reason
- `approved`: one page with their own opportunities (showing title, category, deadline, levels, and status) and the **Add opportunity** form

### Admin (one page)
- Pending providers: Approve, or Reject with a reason
- Add opportunity (same form as the provider)
- Add admin (visible and allowed **only** for the seeded admin, whose `created_by` is NULL): `username`, `email`, `password`; set `created_by` to the current admin

### Add opportunity form
- Required: title, description, deadline (today or later), application link (`http://` or `https://`), category, at least one interest
- Who can apply: High school, Undergraduate, or both
- Optional: gender, nationality (`"Other"` cannot be chosen as an opportunity's nationality requirement)
- Optional for high school: min grade, max grade, min score, accepted tracks
- Optional for undergraduate: min year, max year, min GPA, accepted majors

**An empty requirement means no restriction.**

## 3. Rules

**Eligibility.** A student is eligible only if all of these pass:
- The opportunity has a row for their level (`HS_OPPORTUNITY` or `UG_OPPORTUNITY`)
- Gender and nationality match, if required
- High school: grade within range, score >= minimum, track accepted
- Undergraduate: year within range, GPA >= minimum, major accepted

Write one function that returns the list of failed requirements. An empty list means eligible.

**Recommended.** Eligible, shares at least one interest with the student, `status = 'active'`, deadline today or later. Order by deadline, then number of shared interests. Show up to 6. If none, show a short message.

**Application link.** Never put the URL in the page. The Apply button goes to `/opportunities/<id>/apply`, which re-checks eligibility, blocks expired or non-active (`status != 'active'`) opportunities, inserts a `LINK_VISIT`, then redirects.

**Dates.** Use the local date for "today" everywhere (SQLite's `date('now')` is UTC).

**Views.** Opening the side panel inserts an `OPPORTUNITY_VIEW`.

**Security.** Parameterized queries only. Check role and approval status on every protected route, on the server.

## 4. Database (`schema.sql`)

Based on the team's Phase 3 schema, with two changes: `OPPORTUNITY.provider_id` became `posted_by` (so admins can post), and `description` was added.

```sql
PRAGMA foreign_keys = ON;  -- also run this on every connection

CREATE TABLE APP_USER (
  user_id INTEGER PRIMARY KEY,
  username VARCHAR(50) UNIQUE NOT NULL,
  email VARCHAR(100) UNIQUE NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  is_active BOOLEAN NOT NULL DEFAULT 1
);
CREATE TABLE ADMIN (
  user_id INTEGER PRIMARY KEY REFERENCES APP_USER(user_id),
  created_by INTEGER REFERENCES ADMIN(user_id)
);
CREATE TABLE PROVIDER (
  user_id INTEGER PRIMARY KEY REFERENCES APP_USER(user_id),
  org_name VARCHAR(100) NOT NULL,
  approval_status VARCHAR(20) NOT NULL DEFAULT 'pending'
    CHECK (approval_status IN ('pending','approved','rejected')),
  decided_at TIMESTAMP,
  rejection_reason VARCHAR(255),
  reviewed_by INTEGER REFERENCES ADMIN(user_id)
);
CREATE TABLE TRACK (track_id INTEGER PRIMARY KEY, name VARCHAR(50) UNIQUE NOT NULL);
CREATE TABLE MAJOR (major_id INTEGER PRIMARY KEY, name VARCHAR(100) UNIQUE NOT NULL);
CREATE TABLE CATEGORY (category_id INTEGER PRIMARY KEY, name VARCHAR(50) UNIQUE NOT NULL);
CREATE TABLE INTEREST (interest_id INTEGER PRIMARY KEY, name VARCHAR(50) UNIQUE NOT NULL);

CREATE TABLE STUDENT (
  user_id INTEGER PRIMARY KEY REFERENCES APP_USER(user_id),
  gender VARCHAR(20),
  nationality VARCHAR(50),
  country VARCHAR(50),
  city VARCHAR(50),
  education_level VARCHAR(30) NOT NULL CHECK (education_level IN ('high_school','undergraduate'))
);
CREATE TABLE HS_STUDENT (
  user_id INTEGER PRIMARY KEY REFERENCES STUDENT(user_id),
  grade_level INTEGER NOT NULL,
  school VARCHAR(100),
  score_percent DECIMAL(5,2) NOT NULL,
  graduation_year INTEGER,
  track_id INTEGER NOT NULL REFERENCES TRACK(track_id)
);
CREATE TABLE UG_STUDENT (
  user_id INTEGER PRIMARY KEY REFERENCES STUDENT(user_id),
  university VARCHAR(100),
  gpa DECIMAL(3,2) NOT NULL,
  year_of_study INTEGER,
  major_id INTEGER NOT NULL REFERENCES MAJOR(major_id)
);

CREATE TABLE OPPORTUNITY (
  opportunity_id INTEGER PRIMARY KEY,
  title VARCHAR(150) NOT NULL,
  description TEXT NOT NULL,
  deadline DATE NOT NULL,
  application_url VARCHAR(500) NOT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'active',
  gender_requirement VARCHAR(20),
  nationality_requirement VARCHAR(50),
  posted_by INTEGER NOT NULL REFERENCES APP_USER(user_id),
  category_id INTEGER NOT NULL REFERENCES CATEGORY(category_id)
);
CREATE TABLE HS_OPPORTUNITY (
  opportunity_id INTEGER PRIMARY KEY REFERENCES OPPORTUNITY(opportunity_id),
  min_grade_level INTEGER,
  max_grade_level INTEGER,
  min_score_percent DECIMAL(5,2)
);
CREATE TABLE UG_OPPORTUNITY (
  opportunity_id INTEGER PRIMARY KEY REFERENCES OPPORTUNITY(opportunity_id),
  min_year INTEGER,
  max_year INTEGER,
  min_gpa DECIMAL(3,2)
);
CREATE TABLE HS_OPPORTUNITY_TRACK (
  opportunity_id INTEGER REFERENCES HS_OPPORTUNITY(opportunity_id),
  track_id INTEGER REFERENCES TRACK(track_id),
  PRIMARY KEY (opportunity_id, track_id)
);
CREATE TABLE UG_OPPORTUNITY_MAJOR (
  opportunity_id INTEGER REFERENCES UG_OPPORTUNITY(opportunity_id),
  major_id INTEGER REFERENCES MAJOR(major_id),
  PRIMARY KEY (opportunity_id, major_id)
);
CREATE TABLE STUDENT_INTEREST (
  student_id INTEGER REFERENCES STUDENT(user_id),
  interest_id INTEGER REFERENCES INTEREST(interest_id),
  PRIMARY KEY (student_id, interest_id)
);
CREATE TABLE OPPORTUNITY_INTEREST (
  opportunity_id INTEGER REFERENCES OPPORTUNITY(opportunity_id),
  interest_id INTEGER REFERENCES INTEREST(interest_id),
  PRIMARY KEY (opportunity_id, interest_id)
);
CREATE TABLE SAVED_OPPORTUNITY (
  student_id INTEGER REFERENCES STUDENT(user_id),
  opportunity_id INTEGER REFERENCES OPPORTUNITY(opportunity_id),
  PRIMARY KEY (student_id, opportunity_id)
);
CREATE TABLE OPPORTUNITY_VIEW (
  view_id INTEGER PRIMARY KEY,
  viewed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  student_id INTEGER NOT NULL REFERENCES STUDENT(user_id),
  opportunity_id INTEGER NOT NULL REFERENCES OPPORTUNITY(opportunity_id)
);
CREATE TABLE LINK_VISIT (
  visit_id INTEGER PRIMARY KEY,
  visited_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  student_id INTEGER NOT NULL REFERENCES STUDENT(user_id),
  opportunity_id INTEGER NOT NULL REFERENCES OPPORTUNITY(opportunity_id)
);
-- Part of the submitted schema, not used by the app yet
CREATE TABLE MODERATION_ACTION (
  action_id INTEGER PRIMARY KEY,
  action_type VARCHAR(30) NOT NULL,
  reason VARCHAR(255) NOT NULL,
  performed_at TIMESTAMP NOT NULL,
  admin_id INTEGER NOT NULL REFERENCES ADMIN(user_id),
  opportunity_id INTEGER NOT NULL REFERENCES OPPORTUNITY(opportunity_id)
);
CREATE TABLE NOTIFICATION (
  notification_id INTEGER PRIMARY KEY,
  type VARCHAR(30) NOT NULL,
  message VARCHAR(500) NOT NULL,
  is_read BOOLEAN NOT NULL DEFAULT 0,
  created_at TIMESTAMP NOT NULL,
  user_id INTEGER NOT NULL REFERENCES APP_USER(user_id),
  opportunity_id INTEGER REFERENCES OPPORTUNITY(opportunity_id)
);
```

## 5. Seed data (`seed.py`, all fake)

- **Interests:** Computer Science, Engineering, Mathematics, Physics, Chemistry, Biology, Business, Economics, Debate, Politics, Arts, Media, Writing, Environmental, Aerospace
- **Categories:** Scholarship, Internship, Competition, Program, Fellowship, Grant
- **Tracks:** Science, Math, Literature, STEM, American Diploma, IGCSE
- **Majors:** Computer Science, Data Science and AI, Engineering, Science, Business, Economics, Medicine, Pharmacy, Arts, Mass Communication, Political Science, Other
- **Gender and nationality** are fixed dropdowns (not free text), so matching works:
  - Gender: `Male`, `Female`
  - Nationality: `Egyptian`, `Saudi`, `Emirati`, `Jordanian`, `Palestinian`, `Sudanese`, `Syrian`, `Other`
- **Accounts:** 1 super admin, 2 approved providers, 1 pending provider, 1 high school student, 1 undergraduate. Print their demo logins in the README.
- **Opportunities:** about 20, with future deadlines relative to today, a mix of levels and requirements, and `https://example.com/...` links, plus 2 expired opportunities saved for both demo students.

## 6. Not in scope

Notifications, moderation history, password reset or change, profile editing, editing or deleting opportunities, reports, charts, email, file uploads, deployment.

## 7. Build order (one prompt at a time)

Test each step before sending the next.

1. "Read PROJECT.md. Create the project structure, `schema.sql`, `db.py` and `seed.py` (sections 1, 4, 5). Run the seed and show the row count of each table."
2. "Following PROJECT.md, build sign up, log in, log out and role-based redirects."
3. "Build student onboarding."
4. "Build the student main page with search, Recommended and All opportunities, using the rules in section 3."
5. "Build the side panel, eligibility check, apply route, view tracking and the Saved page."
6. "Build the provider screens and the Add opportunity form."
7. "Build the admin page."
8. "Test every flow in section 2 with the demo accounts, including an ineligible student opening the apply URL directly. Fix what fails and finish the README. Add nothing outside this spec."
