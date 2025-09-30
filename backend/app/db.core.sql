PRAGMA foreign_keys=ON;

-- 사용자(관리자/교사/학생)
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY,
  username TEXT UNIQUE NOT NULL,
  pw_hash TEXT NOT NULL,
  role TEXT NOT NULL,         -- 값 검증은 refDB 코드로 처리
  name TEXT NOT NULL,
  email TEXT UNIQUE,            -- ★ 개인 이메일(선택) - 비번 초기화용
  email_verified INTEGER DEFAULT 0 CHECK(email_verified IN (0,1))
);

-- 교사 프로필(담임)
CREATE TABLE IF NOT EXISTS teacher_profile (
  user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  homeroom_grade INTEGER,     -- refDB의 code_grade 범위 사용
  homeroom_class INTEGER
);

-- 학생 기본
CREATE TABLE IF NOT EXISTS students (
  user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  grade INTEGER NOT NULL,
  class INTEGER NOT NULL,
  number INTEGER NOT NULL,
  name TEXT NOT NULL,
  student_no TEXT UNIQUE NOT NULL,           -- 학생개인번호
  gender TEXT NOT NULL,                      -- refDB code_gender
  birth TEXT NOT NULL,                       -- '2008.12.20.' 형식
  address TEXT,
  note TEXT
);

-- 학생 연락처
CREATE TABLE IF NOT EXISTS student_contacts (
  id INTEGER PRIMARY KEY,
  student_id INTEGER REFERENCES students(user_id) ON DELETE CASCADE,
  who TEXT CHECK(who IN('학생','학부모1','학부모2')) NOT NULL,
  phone TEXT NOT NULL
);

-- 교과/동아리(학교별로 상이→운영 DB에 둠)
CREATE TABLE IF NOT EXISTS subjects (id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL);
CREATE TABLE IF NOT EXISTS clubs    (id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL);

-- 교사-교과/동아리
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

-- 학생-교과/동아리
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

-- 출결(유형 값은 refDB code_attendance_type 사용)
CREATE TABLE IF NOT EXISTS attendance (
  id INTEGER PRIMARY KEY,
  student_id INTEGER REFERENCES students(user_id) ON DELETE CASCADE,
  date TEXT NOT NULL,
  type TEXT NOT NULL
);

-- ★ 비밀번호 초기화 토큰
CREATE TABLE IF NOT EXISTS password_resets (
  id INTEGER PRIMARY KEY,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  token TEXT UNIQUE NOT NULL,        -- urlsafe 랜덤 문자열
  expires_at INTEGER NOT NULL,       -- Unix epoch(sec) 유효기간
  used INTEGER DEFAULT 0 CHECK(used IN (0,1))
);

CREATE INDEX IF NOT EXISTS idx_password_resets_token ON password_resets(token);