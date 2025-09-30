# -*- coding: utf-8 -*-
"""
업로드 라우터
- 관리자: 사용자 CSV 업로드
- 담임: 나이스 엑셀(학생 상세 매핑/갱신), 연락처 엑셀 업로드
- 비밀번호 해시는 security.hash_secret 사용, 정책은 security.validate_password_strength 준수
"""
from fastapi import APIRouter, UploadFile, File, Header, HTTPException
import os, sqlite3, time, hmac, base64, hashlib, re, pathlib, io, csv
from typing import Tuple, List, Dict
from openpyxl import load_workbook
from .security import hash_secret, validate_password_strength

router = APIRouter()
BASE = pathlib.Path(__file__).resolve().parent
CORE_DB = str(BASE / "core.db")
APP_SECRET = os.getenv("APP_SECRET", "devsecret")

# ---- 공통 ----
def q(qry, args=(), fetch="one"):
    with sqlite3.connect(CORE_DB) as c:
        c.execute("PRAGMA foreign_keys=ON")
        cur = c.cursor()
        cur.execute(qry, args)
        if fetch == "all": return cur.fetchall()
        if fetch == "one": return cur.fetchone()
        return None

def read_token(auth: str|None, roles: Tuple[str, ...]):
    if not auth or not auth.startswith("Bearer "): raise HTTPException(401, "토큰 필요")
    try:
        raw = base64.urlsafe_b64decode(auth.split()[1].encode())
        msg, sig = raw.rsplit(b"|", 1)
        if not hmac.compare_digest(sig, hmac.new(APP_SECRET.encode(), msg, hashlib.sha256).digest()):
            raise Exception()
        uid, role, exp = msg.decode().split("|")
        if int(exp) < int(time.time()): raise Exception()
        if role not in roles: raise HTTPException(403, "권한 없음")
        return int(uid), role
    except:
        raise HTTPException(401, "토큰 오류/만료")

def init_db(db_path: str):
    with sqlite3.connect(db_path) as c:
        cur = c.cursor()
        cur.executescript("""
        CREATE TABLE IF NOT EXISTS teacher_profile (
          user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
          homeroom_grade INTEGER, homeroom_class INTEGER
        );
        CREATE TABLE IF NOT EXISTS subjects (id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL);
        CREATE TABLE IF NOT EXISTS clubs    (id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL);
        CREATE TABLE IF NOT EXISTS students (
          user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
          grade INTEGER NOT NULL, class INTEGER NOT NULL, number INTEGER NOT NULL,
          name TEXT NOT NULL, student_no TEXT UNIQUE NOT NULL, gender TEXT NOT NULL,
          birth TEXT NOT NULL, address TEXT, note TEXT
        );
        CREATE TABLE IF NOT EXISTS student_contacts (
          id INTEGER PRIMARY KEY,
          student_id INTEGER REFERENCES students(user_id) ON DELETE CASCADE,
          who TEXT CHECK(who IN('학생','학부모1','학부모2')) NOT NULL,
          phone TEXT NOT NULL
        );
        """)

# ---- 유틸/검증 ----
RE_STUDENT = re.compile(r"^s\d{6,}$")
RE_TEACHER_FORBID = re.compile(r"^s(2020|202[1-9]|20[3-9]\d|2[1-9]\d{2}|[3-9]\d{3})")

def check_birth(s: str) -> bool:
    return bool(re.match(r"^(19|20)\d{2}\.(0[1-9]|1[0-2])\.(0[1-9]|[12]\d|3[01])\.$", str(s or "").strip()))

def read_csv_rows(file_bytes: bytes) -> List[Dict]:
    content = file_bytes.decode("utf-8-sig")
    rdr = csv.DictReader(io.StringIO(content))
    return [dict(r) for r in rdr]

def read_xlsx_rows(file_bytes: bytes, sheet_hint="생기부다운로드") -> List[Dict]:
    bio = io.BytesIO(file_bytes)
    wb = load_workbook(bio, data_only=True)
    ws = wb[sheet_hint] if sheet_hint in wb.sheetnames else wb.active
    rows = list(ws.iter_rows(values_only=True))
    headers = [str(h).strip() for h in rows[0]]
    out = []
    for r in rows[1:]:
        if r is None: continue
        d = {headers[i]: (r[i] if i < len(r) else None) for i in range(len(headers))}
        out.append(d)
    return out

def normalize_phone(s):
    if s is None: return None
    digits = re.sub(r"\D", "", str(s))
    if len(digits) == 11 and digits.startswith("010"):
        return f"{digits[:3]}-{digits[3:7]}-{digits[7:]}"
    if len(digits) == 10 and digits.startswith("02"):
        return f"{digits[:2]}-{digits[2:6]}-{digits[6:]}"
    return s

# =========================
#  관리자: 사용자 CSV 업로드
#  (username,password,full_name,role[,email])
#  - 학생 username: s + 학생개인번호(숫자 6+)
#  - 교사 username: s2020~s9999 시작 금지
#  - 비밀번호는 passlib(PBKDF2)로 해시
# =========================
@router.post("/admin/users-csv")
def admin_users_csv(file: UploadFile = File(...), authorization: str|None = Header(None)):
    read_token(authorization, ("ADMIN",))
    if not file.filename.lower().endswith(".csv"):
        raise HTTPException(400, "CSV만 허용")
    rows = read_csv_rows(file.file.read())
    need = {"username", "password", "full_name", "role"}
    if not rows or not need.issubset(rows[0].keys()):
        raise HTTPException(400, "필수 컬럼 누락")
    inserted = 0
    errors: List[str] = []
    with sqlite3.connect(CORE_DB) as c:
        cur = c.cursor()
        for i, r in enumerate(rows, start=2):
            u = (r.get("username") or "").strip()
            pw = (r.get("password") or "").strip()
            role = (r.get("role") or "").strip().lower()
            name = (r.get("full_name") or "").strip()
            email = (r.get("email") or None)
            if not u or not pw or role not in {"student", "teacher", "admin"}:
                errors.append(f"{i}행: 필수값/role 오류"); continue
            if role == "student" and not RE_STUDENT.match(u):
                errors.append(f"{i}행: 학생 username 규칙 위반({u})"); continue
            if role == "teacher" and RE_TEACHER_FORBID.match(u):
                errors.append(f"{i}행: 교사 username 금지패턴({u})"); continue
            msg = validate_password_strength(pw)
            if msg:
                errors.append(f"{i}행: {msg}"); continue
            try:
                cur.execute(
                    """INSERT INTO users(username,pw_hash,role,name,email,email_verified)
                       VALUES(?,?,?,?,?,0)""",
                    (u, hash_secret(pw), role.upper(), name, email),
                )
                inserted += 1
            except sqlite3.IntegrityError:
                errors.append(f"{i}행: username/email 중복({u})")
    if errors:
        raise HTTPException(400, {"errors": errors, "inserted": inserted})
    return {"ok": True, "inserted": inserted}

# =========================
#  담임: 나이스 엑셀 업로드 (학생 상세 매핑/갱신)
#  시트: 생기부다운로드
#  컬럼: 학년,반,번호,성명,학생개인번호,성별,생년월일,주소,비고
#  매핑: username = s + 학생개인번호 (학생은 관리자 CSV로 선등록)
# =========================
@router.post("/homeroom/naes-xlsx")
def homeroom_naes_xlsx(file: UploadFile = File(...), authorization: str|None = Header(None)):
    read_token(authorization, ("TEACHER", "ADMIN"))
    if not file.filename.lower().endswith((".xlsx", ".xlsm", ".xltx", ".xltm")):
        raise HTTPException(400, "엑셀(.xlsx)만 허용")
    rows = read_xlsx_rows(file.file.read(), "생기부다운로드")
    need = {"학년", "반", "번호", "성명", "학생개인번호", "성별", "생년월일", "주소"}
    if not rows or not need.issubset(rows[0].keys()):
        raise HTTPException(400, "필수 컬럼 누락")
    inserted = updated = 0
    missing: List[str] = []
    with sqlite3.connect(CORE_DB) as c:
        cur = c.cursor()
        for i, r in enumerate(rows, start=2):
            g = str(r["학년"]).strip()
            cno = str(r["반"]).strip()
            num = str(r["번호"]).strip()
            gender = (r["성별"] or "").strip()
            birth = (r["생년월일"] or "").strip()
            pno = str(r["학생개인번호"]).strip()
            name = str(r["성명"]).strip()
            if not (g.isdigit() and 1 <= int(g) <= 6):
                raise HTTPException(400, f"{i}행: 학년(1-6)")
            if not (cno.isdigit() and 1 <= int(cno) <= 15):
                raise HTTPException(400, f"{i}행: 반(1-15)")
            if gender not in {"남성", "여성"}:
                raise HTTPException(400, f"{i}행: 성별")
            if not check_birth(birth):
                raise HTTPException(400, f"{i}행: 생년월일 형식")
            uname = "s" + pno
            u = cur.execute("SELECT id FROM users WHERE username=? AND role='STUDENT'", (uname,)).fetchone()
            if not u:
                missing.append(uname); continue
            uid = u[0]
            exists = cur.execute("SELECT 1 FROM students WHERE user_id=?", (uid,)).fetchone()
            vals = (uid, int(g), int(cno), int(num), name, pno, gender, birth, str(r.get("주소") or ""), str(r.get("비고") or ""))
            if exists:
                cur.execute(
                    """UPDATE students SET grade=?,class=?,number=?,name=?,student_no=?,gender=?,birth=?,address=?,note=?
                       WHERE user_id=?""",
                    (vals[1], vals[2], vals[3], vals[4], vals[5], vals[6], vals[7], vals[8], vals[9], vals[0])
                )
                updated += 1
            else:
                cur.execute(
                    """INSERT INTO students(user_id,grade,class,number,name,student_no,gender,birth,address,note)
                       VALUES(?,?,?,?,?,?,?,?,?,?)""",
                    vals
                )
                inserted += 1
    if missing:
        raise HTTPException(400, {"errors": [f"관리자 CSV에 없는 학생: {missing[:10]} (외 {max(0, len(missing)-10)}명)"],
                                  "inserted": inserted, "updated": updated})
    return {"ok": True, "inserted": inserted, "updated": updated}

# =========================
#  담임: 연락처 엑셀 업로드
#  컬럼: 학생개인번호, 연락처, 보호자1연락처, 보호자2연락처
# =========================
@router.post("/homeroom/contacts-xlsx")
def homeroom_contacts_xlsx(file: UploadFile = File(...), authorization: str|None = Header(None)):
    read_token(authorization, ("TEACHER", "ADMIN"))
    if not file.filename.lower().endswith((".xlsx", ".xlsm", ".xltx", ".xltm")):
        raise HTTPException(400, "엑셀(.xlsx)만 허용")
    rows = read_xlsx_rows(file.file.read(), "생기부다운로드")
    need = {"학생개인번호", "연락처", "보호자1연락처", "보호자2연락처"}
    if not rows or not need.issubset(rows[0].keys()):
        raise HTTPException(400, "필수 컬럼 누락")
    cnt = 0
    with sqlite3.connect(CORE_DB) as c:
        cur = c.cursor()
        for i, r in enumerate(rows, start=2):
            pno = str(r["학생개인번호"]).strip()
            uname = "s" + pno
            st = cur.execute(
                """SELECT s.user_id FROM students s
                   JOIN users u ON s.user_id=u.id WHERE u.username=?""",
                (uname,)
            ).fetchone()
            if not st:
                continue
            sid = st[0]
            for who, col in (("학생", "연락처"), ("학부모1", "보호자1연락처"), ("학부모2", "보호자2연락처")):
                ph = str(r.get(col) or "").strip()
                ph = normalize_phone(ph)
                if not ph: continue
                cur.execute("INSERT INTO student_contacts(student_id,who,phone) VALUES(?,?,?)", (sid, who, ph)); cnt += 1
    return {"ok": True, "inserted_contacts": cnt}
