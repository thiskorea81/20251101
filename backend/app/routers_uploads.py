# -*- coding: utf-8 -*-
"""
업로드 라우터 (정리본)
- 관리자: 사용자 CSV 업로드
- 담임: 나이스 엑셀(학생 상세 매핑/갱신), 연락처 엑셀 업로드
- 목록/상세: 관리자 전용 조회 API
"""
from fastapi import APIRouter, UploadFile, File, Header, HTTPException
import os, sqlite3, time, hmac, base64, hashlib, re, pathlib, io, csv
from typing import Tuple, List, Dict, Optional
from openpyxl import load_workbook
from .security import hash_secret, validate_password_strength

router = APIRouter()
BASE = pathlib.Path(__file__).resolve().parent
CORE_DB = str(BASE / "core.db")
APP_SECRET = os.getenv("APP_SECRET", "devsecret")

# ----- 상수/토큰 -----
RE_STUDENT = re.compile(r"^s\d{6,}$")
RE_TEACHER_FORBID = re.compile(r"^s(2020|202[1-9]|20[3-9]\d|2[1-9]\d{2}|[3-9]\d{3})")
MISSING_TOKENS_BASE = {"", "-", "—", "--", "없음", "미상", "모름", "x", "n/a", "na"}
MISSING_TOKENS = {t for t in (MISSING_TOKENS_BASE | {t.upper() for t in MISSING_TOKENS_BASE})}

# ----- 공통 DB/토큰 -----
def q(qry, args=(), fetch="one"):
    with sqlite3.connect(CORE_DB) as c:
        c.execute("PRAGMA foreign_keys=ON")
        cur = c.cursor()
        cur.execute(qry, args)
        if fetch == "all": return cur.fetchall()
        if fetch == "one": return cur.fetchone()
        return None

def q_exec(qry, args=()):
    with sqlite3.connect(CORE_DB) as c:
        c.execute("PRAGMA foreign_keys=ON")
        cur = c.cursor()
        cur.execute(qry, args)
        return cur.fetchone()

def read_token(auth: Optional[str], roles: Tuple[str, ...]):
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
        """)  # UNIQUE(student_id,who,phone) 추가 가능

# ----- 파일/정규화 유틸 -----
def read_csv_rows(file_bytes: bytes) -> List[Dict]:
    # UTF-8-SIG → CP949 순서로 시도
    for enc in ("utf-8-sig", "cp949"):
        try:
            content = file_bytes.decode(enc)
            rdr = csv.DictReader(io.StringIO(content))
            return [dict(r) for r in rdr]
        except Exception:
            continue
    raise HTTPException(400, "CSV 인코딩을 확인하세요(UTF-8 또는 CP949 권장).")

def read_xlsx_rows(file_bytes: bytes, sheet_hint="생기부다운로드") -> List[Dict]:
    bio = io.BytesIO(file_bytes)
    wb = load_workbook(bio, data_only=True)
    ws = wb[sheet_hint] if sheet_hint in wb.sheetnames else wb.active
    rows = list(ws.iter_rows(values_only=True))
    headers = [str(h).strip() for h in rows[0]]
    out = []
    for r in rows[1:]:
        if not r: continue
        out.append({headers[i]: (r[i] if i < len(r) else None) for i in range(len(headers))})
    return out

def normalize_student_no(v: object) -> Optional[str]:
    """학생개인번호: float/숫자 안전 처리 + '.0' 제거 + 숫자만 추출"""
    if v is None: return None
    if isinstance(v, (int, float)):
        try: return str(int(float(v)))
        except: return None
    s = str(v).strip().replace(",", "")
    if re.fullmatch(r"\d+\.0", s): s = s[:-2]
    s = re.sub(r"\D", "", s)
    return s or None

def normalize_phone(s: object) -> Optional[str]:
    """연락처: 미기재 토큰은 None, 숫자 포맷팅, 모르면 숫자만"""
    if s is None: return None
    txt = str(s).strip()
    if txt in MISSING_TOKENS or txt.lower() in MISSING_TOKENS: return None
    digits = re.sub(r"\D", "", txt)
    if not digits: return None
    if len(digits) == 11 and digits.startswith("010"):
        return f"{digits[:3]}-{digits[3:7]}-{digits[7:]}"
    if len(digits) == 10 and digits.startswith("02"):
        return f"{digits[:2]}-{digits[2:6]}-{digits[6:]}"
    if len(digits) == 10:
        return f"{digits[:3]}-{digits[3:6]}-{digits[6:]}"
    return digits

def _to_int(v) -> Optional[int]:
    if v is None: return None
    if isinstance(v, (int, float)):
        try: return int(round(float(v)))
        except: return None
    s = re.sub(r"[^\d]", "", str(v).strip())
    return int(s) if s.isdigit() else None

def _gender(v) -> Optional[str]:
    m = str(v or "").strip()
    if m in ("남성","남","남자","M","m"): return "남성"
    if m in ("여성","여","여자","F","f"): return "여성"
    return None

def _birth(v) -> Optional[str]:
    s = str(v or "").strip()
    digits = re.sub(r"\D", "", s)
    if len(digits) != 8: return None
    y, m, d = digits[:4], digits[4:6], digits[6:8]
    try:
        import datetime; datetime.date(int(y), int(m), int(d))
    except: return None
    return f"{y}.{m}.{d}."

# =========================
#  관리자: 사용자 CSV 업로드
# =========================
@router.post("/admin/users-csv")
def admin_users_csv(file: UploadFile = File(...), authorization: Optional[str] = Header(None)):
    read_token(authorization, ("ADMIN",))
    if not file.filename.lower().endswith(".csv"):
        raise HTTPException(400, "CSV만 허용")
    rows = read_csv_rows(file.file.read())
    need = {"username", "password", "full_name", "role"}
    if not rows or not need.issubset(rows[0].keys()):
        raise HTTPException(400, "필수 컬럼 누락")
    inserted, errors = 0, []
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
            if msg: errors.append(f"{i}행: {msg}"); continue
            try:
                cur.execute(
                    "INSERT INTO users(username,pw_hash,role,name,email,email_verified) VALUES(?,?,?,?,?,0)",
                    (u, hash_secret(pw), role.upper(), name, email),
                )
                inserted += 1
            except sqlite3.IntegrityError:
                errors.append(f"{i}행: username/email 중복({u})")
    if errors: raise HTTPException(400, {"errors": errors, "inserted": inserted})
    return {"ok": True, "inserted": inserted}

# =========================
#  담임: 나이스 엑셀(학생 상세) 업로드
# =========================
@router.post("/homeroom/naes-xlsx")
def homeroom_naes_xlsx(file: UploadFile = File(...), authorization: Optional[str] = Header(None)):
    read_token(authorization, ("TEACHER", "ADMIN"))
    if not file.filename.lower().endswith((".xlsx", ".xlsm", ".xltx", ".xltm")):
        raise HTTPException(400, "엑셀(.xlsx)만 허용")
    rows = read_xlsx_rows(file.file.read(), "생기부다운로드")
    need = {"학년", "반", "번호", "성명", "학생개인번호", "성별", "생년월일", "주소"}
    if not rows or not need.issubset(rows[0].keys()):
        missing = [c for c in need if c not in (rows[0].keys() if rows else [])]
        raise HTTPException(400, {"error":"필수 컬럼 누락", "missing": missing})

    errors, cleaned = [], []
    for i, r in enumerate(rows, start=2):
        g = _to_int(r.get("학년")); cno = _to_int(r.get("반")); num = _to_int(r.get("번호"))
        name = str(r.get("성명") or "").strip()
        pno = normalize_student_no(r.get("학생개인번호"))
        gender = _gender(r.get("성별")); birth = _birth(r.get("생년월일"))
        addr = str(r.get("주소") or ""); note = str(r.get("비고") or "")
        if g is None or not (1 <= g <= 6): errors.append(f"{i}행: 학년 값 '{r.get('학년')}' → 1~6")
        if cno is None or not (1 <= cno <= 15): errors.append(f"{i}행: 반 값 '{r.get('반')}' → 1~15")
        if num is None or num <= 0: errors.append(f"{i}행: 번호 값 '{r.get('번호')}' → 1 이상")
        if not name: errors.append(f"{i}행: 성명 누락")
        if pno is None: errors.append(f"{i}행: 학생개인번호 값 '{r.get('학생개인번호')}' → 숫자만")
        if gender is None: errors.append(f"{i}행: 성별 값 '{r.get('성별')}' → 남성/여성")
        if birth is None: errors.append(f"{i}행: 생년월일 값 '{r.get('생년월일')}' → YYYY.MM.DD.")
        cleaned.append({"grade":g,"class":cno,"number":num,"name":name,"pno":pno,
                        "gender":gender,"birth":birth,"address":addr,"note":note})
    if errors: raise HTTPException(400, {"error":"유효성 오류", "details": errors[:50], "count": len(errors)})

    inserted = updated = 0; missing = []
    with sqlite3.connect(CORE_DB) as c:
        cur = c.cursor()
        for it in cleaned:
            uname = "s" + it["pno"]
            u = cur.execute("SELECT id FROM users WHERE username=? AND role='STUDENT'", (uname,)).fetchone()
            if not u: missing.append(uname); continue
            uid = u[0]
            exists = cur.execute("SELECT 1 FROM students WHERE user_id=?", (uid,)).fetchone()
            vals = (uid, it["grade"], it["class"], it["number"], it["name"], it["pno"],
                    it["gender"], it["birth"], it["address"], it["note"])
            if exists:
                cur.execute("""UPDATE students SET grade=?,class=?,number=?,name=?,student_no=?,gender=?,birth=?,address=?,note=?
                               WHERE user_id=?""",
                            (vals[1],vals[2],vals[3],vals[4],vals[5],vals[6],vals[7],vals[8],vals[9],vals[0]))
                updated += 1
            else:
                cur.execute("""INSERT INTO students(user_id,grade,class,number,name,student_no,gender,birth,address,note)
                               VALUES(?,?,?,?,?,?,?,?,?,?)""", vals)
                inserted += 1
    if missing:
        raise HTTPException(400, {"error":"미등록 학생 사용자 발견",
                                  "message":"관리자 CSV로 먼저 학생 사용자를 생성하세요.",
                                  "usernames": missing[:20], "more": max(0,len(missing)-20)})
    return {"ok": True, "inserted": inserted, "updated": updated}

# =========================
#  담임: 연락처 엑셀 업로드
# =========================
@router.post("/homeroom/contacts-xlsx")
def homeroom_contacts_xlsx(file: UploadFile = File(...), authorization: Optional[str] = Header(None)):
    read_token(authorization, ("TEACHER", "ADMIN"))
    if not file.filename.lower().endswith((".xlsx", ".xlsm", ".xltx", ".xltm")):
        raise HTTPException(400, "엑셀(.xlsx)만 허용")
    rows = read_xlsx_rows(file.file.read(), "생기부다운로드")
    need = {"학생개인번호", "연락처", "보호자1연락처", "보호자2연락처"}
    if not rows or not need.issubset(rows[0].keys()):
        missing = [c for c in need if c not in (rows[0].keys() if rows else [])]
        raise HTTPException(400, {"error":"필수 컬럼 누락", "missing": missing})

    errors = []; batch: List[Tuple[int,str,str]] = []
    with sqlite3.connect(CORE_DB) as c:
        c.execute("PRAGMA foreign_keys=ON")
        cur = c.cursor()
        for i, r in enumerate(rows, start=2):
            pno = normalize_student_no(r.get("학생개인번호"))
            if not pno: errors.append(f"{i}행: 학생개인번호 값 '{r.get('학생개인번호')}' → 숫자만"); continue
            uname = "s" + pno
            st = cur.execute("""SELECT s.user_id FROM students s
                                JOIN users u ON s.user_id=u.id
                                WHERE u.username=? AND u.role='STUDENT'""", (uname,)).fetchone()
            if not st:
                errors.append(f"{i}행: 미등록 학생 사용자 '{uname}' (관리자 CSV 선등록 필요)")
                continue
            sid = st[0]
            for who, col in (("학생","연락처"),("학부모1","보호자1연락처"),("학부모2","보호자2연락처")):
                raw = r.get(col); phone = normalize_phone(raw)
                raw_txt = str(raw or "").strip()
                is_missing = (raw_txt == "" or raw_txt in MISSING_TOKENS or raw_txt.lower() in MISSING_TOKENS)
                if (not is_missing) and (raw is not None) and (phone is None):
                    errors.append(f"{i}행: {who} 연락처 형식 오류('{raw}')")
                if phone:
                    batch.append((sid, who, phone))
        if errors: raise HTTPException(400, {"error":"유효성 오류", "details": errors[:50], "count": len(errors)})
        for sid, who, phone in batch:
            cur.execute("INSERT INTO student_contacts(student_id,who,phone) VALUES(?,?,?)", (sid, who, phone))
    return {"ok": True, "inserted_contacts": len(batch)}

# =========================
#  관리자: 사용자 목록/상세 조회
# =========================
@router.get("/admin/users")
def admin_list_users(authorization: Optional[str] = Header(None),
                     q: str = "", role: str = "", page: int = 1, size: int = 20):
    read_token(authorization, ("ADMIN",))
    page = max(1, page); size = max(1, min(size, 100)); offset = (page-1)*size
    base = "FROM users WHERE 1=1"; params: List = []
    if q:
        base += " AND (username LIKE ? OR name LIKE ? OR email LIKE ?)"
        like = f"%{q}%"; params += [like, like, like]
    if role:
        r = role.upper()
        if r not in ("ADMIN","TEACHER","STUDENT"): raise HTTPException(400, "role은 ADMIN/TEACHER/STUDENT")
        base += " AND role=?"; params.append(r)
    total = q_exec("SELECT COUNT(*) " + base, params)[0]
    with sqlite3.connect(CORE_DB) as c:
        c.execute("PRAGMA foreign_keys=ON")
        cur = c.cursor()
        cur.execute(f"SELECT username,role,name,email,email_verified,pin_enabled {base} "
                    "ORDER BY id DESC LIMIT ? OFFSET ?", (*params, size, offset))
        rows = [{"username":r[0], "role":r[1], "name":r[2], "email":r[3],
                 "email_verified":bool(r[4]), "pin_enabled":bool(r[5])} for r in cur.fetchall()]
    return {"items": rows, "total": total, "page": page, "size": size}

@router.get("/admin/user/{username}")
def admin_user_detail(username: str, authorization: Optional[str] = Header(None)):
    read_token(authorization, ("ADMIN",))
    with sqlite3.connect(CORE_DB) as c:
        c.execute("PRAGMA foreign_keys=ON")
        cur = c.cursor()
        u = cur.execute("""SELECT id,username,role,name,email,email_verified,pin_enabled
                           FROM users WHERE username=?""", (username,)).fetchone()
        if not u: raise HTTPException(404, "사용자를 찾을 수 없습니다.")
        user = {"id":u[0], "username":u[1], "role":u[2], "name":u[3],
                "email":u[4], "email_verified":bool(u[5]), "pin_enabled":bool(u[6])}
        s = cur.execute("""SELECT grade,class,number,name,student_no,gender,birth,address,note
                           FROM students WHERE user_id=?""", (user["id"],)).fetchone()
        student = None
        if s:
            student = {"grade":s[0],"class":s[1],"number":s[2],"name":s[3],"student_no":s[4],
                       "gender":s[5],"birth":s[6],"address":s[7],"note":s[8]}
            contacts = cur.execute("""SELECT who, phone FROM student_contacts
                                      WHERE student_id=? ORDER BY id""", (user["id"],)).fetchall()
            student["contacts"] = [{"who": r[0], "phone": r[1]} for r in contacts]
    return {"user": user, "student": student}
