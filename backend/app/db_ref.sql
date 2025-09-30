PRAGMA foreign_keys=ON;

-- 역할 코드
CREATE TABLE IF NOT EXISTS code_role(
  code TEXT PRIMARY KEY, label TEXT NOT NULL
);
INSERT OR IGNORE INTO code_role(code,label) VALUES
('ADMIN','관리자'),('TEACHER','교사'),('STUDENT','학생');

-- 성별 코드
CREATE TABLE IF NOT EXISTS code_gender(
  code TEXT PRIMARY KEY, label TEXT NOT NULL
);
INSERT OR IGNORE INTO code_gender(code,label) VALUES
('남성','남성'),('여성','여성');

-- 출결 유형 코드
CREATE TABLE IF NOT EXISTS code_attendance_type(
  code TEXT PRIMARY KEY, label TEXT NOT NULL
);
INSERT OR IGNORE INTO code_attendance_type(code,label) VALUES
('출석','출석'),('결석','결석'),('지각','지각'),('조퇴','조퇴'),
('교외체험(국내)','교외체험(국내)'),('교외체험(국외)','교외체험(국외)'),
('월경','월경');

-- AI 모델 코드(표기/제공사 포함)
CREATE TABLE IF NOT EXISTS code_ai_model(
  code TEXT PRIMARY KEY, provider TEXT NOT NULL, label TEXT NOT NULL
);
INSERT OR IGNORE INTO code_ai_model(code,provider,label) VALUES
('gemini-2.5-flash-lite','Google','Gemini 2.5 Flash Lite'),
('gpt-5-nano','OpenAI','GPT-5 Nano');

-- 담임 학년/반 범위(요구사항: 학년 1..6, 반 1..15)
CREATE TABLE IF NOT EXISTS code_grade(val INTEGER PRIMARY KEY);
INSERT OR IGNORE INTO code_grade(val) VALUES (1),(2),(3),(4),(5),(6);

CREATE TABLE IF NOT EXISTS code_class(val INTEGER PRIMARY KEY);
INSERT OR IGNORE INTO code_class(val) VALUES
(1),(2),(3),(4),(5),(6),(7),(8),(9),(10),(11),(12),(13),(14),(15);
