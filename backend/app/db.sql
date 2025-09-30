PRAGMA foreign_keys=ON;

-- 사용자(교사/관리자/학생) 기본
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY,
  username TEXT UNIQUE NOT NULL,
  pw_hash TEXT NOT NULL,
  role TEXT CHECK(role IN('ADMIN','TEACHER','STUDENT')) NOT NULL,
  name TEXT NOT NULL
);

-- 교사 프로필(담임/업무/동아리/교과는 별도 교차)
CREATE TABLE IF NOT EXISTS teacher_profile (
  user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  homeroom_grade INTEGER,   -- 1..6
  homeroom_class INTEGER    -- 1..15
);

-- 학생 기본(관리자 일괄등록)
CREATE TABLE IF NOT EXISTS students (
  user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  grade INTEGER NOT NULL,
  class INTEGER NOT NULL,
  number INTEGER NOT NULL,
  name TEXT NOT NULL,
  student_no TEXT UNIQUE NOT NULL,         -- 학생개인번호
  gender TEXT CHECK(gender IN('남성','여성')) NOT NULL,
  birth TEXT NOT NULL,                      -- '2008.12.20.' 형식
  address TEXT,
  note TEXT
);

-- 학생 연락처(학생/학부모1/학부모2)
CREATE TABLE IF NOT EXISTS student_contacts (
  id INTEGER PRIMARY KEY,
  student_id INTEGER REFERENCES students(user_id) ON DELETE CASCADE,
  who TEXT CHECK(who IN('학생','학부모1','학부모2')) NOT NULL,
  phone TEXT NOT NULL
);

-- 교과/동아리 마스터
CREATE TABLE IF NOT EXISTS subjects (id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL);
CREATE TABLE IF NOT EXISTS clubs    (id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL);

-- 교사-교과/동아리 (다대다)
CREATE TABLE IF NOT EXISTS teacher_subjects (
  teacher_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
  subject_id INTEGER REFERENCES subjects(id) ON DELETE CASCADE,
  PRIMARY KEY (teacher_id, subject_id)
);
CREATE TABLE IF NOT EXISTS teacher_clubs (
  teacher_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
  club_id INTEGER REFERENCES clubs(id) ON DELETE CASCADE,
  PRIMARY KEY (teacher_id, club_id)
);

-- 학생-교과/동아리 (다대다)
CREATE TABLE IF NOT EXISTS student_subjects (
  student_id INTEGER REFERENCES students(user_id) ON DELETE CASCADE,
  subject_id INTEGER REFERENCES subjects(id) ON DELETE CASCADE,
  PRIMARY KEY (student_id, subject_id)
);
CREATE TABLE IF NOT EXISTS student_clubs (
  student_id INTEGER REFERENCES students(user_id) ON DELETE CASCADE,
  club_id INTEGER REFERENCES clubs(id) ON DELETE CASCADE,
  PRIMARY KEY (student_id, club_id)
);

-- 출결(월경 결석 규칙은 서비스 로직에서 검증)
CREATE TABLE IF NOT EXISTS attendance (
  id INTEGER PRIMARY KEY,
  student_id INTEGER REFERENCES students(user_id) ON DELETE CASCADE,
  date TEXT NOT NULL,
  type TEXT CHECK(type IN('출석','결석','지각','조퇴','교외체험(국내)','교외체험(국외)','월경')) NOT NULL
);

-- 상담/성적/업무/예산/AI요약 등은 이후 단계에서 테이블 추가
