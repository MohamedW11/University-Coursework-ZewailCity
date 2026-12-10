PRAGMA foreign_keys = ON;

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
