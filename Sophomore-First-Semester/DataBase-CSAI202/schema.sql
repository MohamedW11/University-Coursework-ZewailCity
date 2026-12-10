-- SQLite checks foreign keys only when this is on
PRAGMA foreign_keys = ON;


-- users
CREATE TABLE APP_USER (
  user_id INTEGER,
  username VARCHAR(50) NOT NULL UNIQUE,
  email VARCHAR(100) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  is_active BOOLEAN NOT NULL DEFAULT 1,
  PRIMARY KEY (user_id)
);

-- admins
CREATE TABLE ADMIN (
  user_id INTEGER,
  created_by INTEGER,
  PRIMARY KEY (user_id),
  FOREIGN KEY (user_id) REFERENCES APP_USER(user_id),
  FOREIGN KEY (created_by) REFERENCES ADMIN(user_id)
);

-- providers
CREATE TABLE PROVIDER (
  user_id INTEGER,
  org_name VARCHAR(100) NOT NULL,
  approval_status VARCHAR(20) NOT NULL DEFAULT 'pending',
  decided_at TIMESTAMP,
  rejection_reason VARCHAR(255),
  reviewed_by INTEGER,
  PRIMARY KEY (user_id),
  FOREIGN KEY (user_id) REFERENCES APP_USER(user_id),
  FOREIGN KEY (reviewed_by) REFERENCES ADMIN(user_id),
  CHECK (approval_status IN ('pending', 'approved', 'rejected'))
);


-- High school tracks
CREATE TABLE TRACK (
  track_id INTEGER,
  name VARCHAR(50) NOT NULL UNIQUE,
  PRIMARY KEY (track_id)
);

-- University majors
CREATE TABLE MAJOR (
  major_id INTEGER,
  name VARCHAR(100) NOT NULL UNIQUE,
  PRIMARY KEY (major_id)
);

-- Types of opportunities
CREATE TABLE CATEGORY (
  category_id INTEGER,
  name VARCHAR(50) NOT NULL UNIQUE,
  PRIMARY KEY (category_id)
);

-- Topics that students like
CREATE TABLE INTEREST (
  interest_id INTEGER,
  name VARCHAR(50) NOT NULL UNIQUE,
  PRIMARY KEY (interest_id)
);



-- students
CREATE TABLE STUDENT (
  user_id INTEGER,
  gender VARCHAR(20),
  nationality VARCHAR(50),
  country VARCHAR(50),
  city VARCHAR(50),
  education_level VARCHAR(30) NOT NULL,
  PRIMARY KEY (user_id),
  FOREIGN KEY (user_id) REFERENCES APP_USER(user_id),
  CHECK (education_level IN ('high_school', 'undergraduate'))
);

-- high school students
CREATE TABLE HS_STUDENT (
  user_id INTEGER,
  grade_level INTEGER NOT NULL,
  school VARCHAR(100),
  score_percent DECIMAL(5,2) NOT NULL,
  graduation_year INTEGER,
  track_id INTEGER NOT NULL,
  PRIMARY KEY (user_id),
  FOREIGN KEY (user_id) REFERENCES STUDENT(user_id),
  FOREIGN KEY (track_id) REFERENCES TRACK(track_id)
);

-- undergraduate students
CREATE TABLE UG_STUDENT (
  user_id INTEGER,
  university VARCHAR(100),
  gpa DECIMAL(3,2) NOT NULL,
  year_of_study INTEGER,
  major_id INTEGER NOT NULL,
  PRIMARY KEY (user_id),
  FOREIGN KEY (user_id) REFERENCES STUDENT(user_id),
  FOREIGN KEY (major_id) REFERENCES MAJOR(major_id)
);


-- opportunities
CREATE TABLE OPPORTUNITY (
  opportunity_id INTEGER,
  title VARCHAR(150) NOT NULL,
  description TEXT NOT NULL,
  deadline DATE NOT NULL,
  application_url VARCHAR(500) NOT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'active',
  gender_requirement VARCHAR(20),
  nationality_requirement VARCHAR(50),
  posted_by INTEGER NOT NULL,
  category_id INTEGER NOT NULL,
  PRIMARY KEY (opportunity_id),
  FOREIGN KEY (posted_by) REFERENCES APP_USER(user_id),
  FOREIGN KEY (category_id) REFERENCES CATEGORY(category_id)
);

-- for high school 
CREATE TABLE HS_OPPORTUNITY (
  opportunity_id INTEGER,
  min_grade_level INTEGER,
  max_grade_level INTEGER,
  min_score_percent DECIMAL(5,2),
  PRIMARY KEY (opportunity_id),
  FOREIGN KEY (opportunity_id) REFERENCES OPPORTUNITY(opportunity_id)
);

-- for undergraduate students
CREATE TABLE UG_OPPORTUNITY (
  opportunity_id INTEGER,
  min_year INTEGER,
  max_year INTEGER,
  min_gpa DECIMAL(3,2),
  PRIMARY KEY (opportunity_id),
  FOREIGN KEY (opportunity_id) REFERENCES OPPORTUNITY(opportunity_id)
);



-- Tracks
CREATE TABLE HS_OPPORTUNITY_TRACK (
  opportunity_id INTEGER NOT NULL,
  track_id INTEGER NOT NULL,
  PRIMARY KEY (opportunity_id, track_id),
  FOREIGN KEY (opportunity_id) REFERENCES HS_OPPORTUNITY(opportunity_id),
  FOREIGN KEY (track_id) REFERENCES TRACK(track_id)
);

-- Majors
CREATE TABLE UG_OPPORTUNITY_MAJOR (
  opportunity_id INTEGER NOT NULL,
  major_id INTEGER NOT NULL,
  PRIMARY KEY (opportunity_id, major_id),
  FOREIGN KEY (opportunity_id) REFERENCES UG_OPPORTUNITY(opportunity_id),
  FOREIGN KEY (major_id) REFERENCES MAJOR(major_id)
);

-- Interests chosen by a student
CREATE TABLE STUDENT_INTEREST (
  student_id INTEGER NOT NULL,
  interest_id INTEGER NOT NULL,
  PRIMARY KEY (student_id, interest_id),
  FOREIGN KEY (student_id) REFERENCES STUDENT(user_id),
  FOREIGN KEY (interest_id) REFERENCES INTEREST(interest_id)
);

-- Interests related to an opportunity
CREATE TABLE OPPORTUNITY_INTEREST (
  opportunity_id INTEGER NOT NULL,
  interest_id INTEGER NOT NULL,
  PRIMARY KEY (opportunity_id, interest_id),
  FOREIGN KEY (opportunity_id) REFERENCES OPPORTUNITY(opportunity_id),
  FOREIGN KEY (interest_id) REFERENCES INTEREST(interest_id)
);

-- Opportunities saved by a student
CREATE TABLE SAVED_OPPORTUNITY (
  student_id INTEGER NOT NULL,
  opportunity_id INTEGER NOT NULL,
  PRIMARY KEY (student_id, opportunity_id),
  FOREIGN KEY (student_id) REFERENCES STUDENT(user_id),
  FOREIGN KEY (opportunity_id) REFERENCES OPPORTUNITY(opportunity_id)
);



-- opened an opportunity
CREATE TABLE OPPORTUNITY_VIEW (
  view_id INTEGER,
  viewed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  student_id INTEGER NOT NULL,
  opportunity_id INTEGER NOT NULL,
  PRIMARY KEY (view_id),
  FOREIGN KEY (student_id) REFERENCES STUDENT(user_id),
  FOREIGN KEY (opportunity_id) REFERENCES OPPORTUNITY(opportunity_id)
);

-- A student clicked Apply
CREATE TABLE LINK_VISIT (
  visit_id INTEGER,
  visited_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  student_id INTEGER NOT NULL,
  opportunity_id INTEGER NOT NULL,
  PRIMARY KEY (visit_id),
  FOREIGN KEY (student_id) REFERENCES STUDENT(user_id),
  FOREIGN KEY (opportunity_id) REFERENCES OPPORTUNITY(opportunity_id)
);

-- Part of the submitted schema, not used by the app yet
CREATE TABLE MODERATION_ACTION (
  action_id INTEGER,
  action_type VARCHAR(30) NOT NULL,
  reason VARCHAR(255) NOT NULL,
  performed_at TIMESTAMP NOT NULL,
  admin_id INTEGER NOT NULL,
  opportunity_id INTEGER NOT NULL,
  PRIMARY KEY (action_id),
  FOREIGN KEY (admin_id) REFERENCES ADMIN(user_id),
  FOREIGN KEY (opportunity_id) REFERENCES OPPORTUNITY(opportunity_id)
);

-- Part of the submitted schema, not used by the app yet
CREATE TABLE NOTIFICATION (
  notification_id INTEGER,
  type VARCHAR(30) NOT NULL,
  message VARCHAR(500) NOT NULL,
  is_read BOOLEAN NOT NULL DEFAULT 0,
  created_at TIMESTAMP NOT NULL,
  user_id INTEGER NOT NULL,
  opportunity_id INTEGER,
  PRIMARY KEY (notification_id),
  FOREIGN KEY (user_id) REFERENCES APP_USER(user_id),
  FOREIGN KEY (opportunity_id) REFERENCES OPPORTUNITY(opportunity_id)
);

