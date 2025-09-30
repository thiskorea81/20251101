# -*- coding: utf-8 -*-
"""
Auth & Account router (PBKDF2 fallback; bcrypt 의존 제거)
- 회원가입/로그인(레거시 sha256 자동 마이그레이션)
- 초기 admin/admin 시드(must_change_pw=1)
- 비밀번호 변경, 이메일 등록/수정
- 이메일 기반 비번 초기화(요청/검증/재설정)
- 간편비밀번호(PIN: 6자리) 등록/해제/로그인(실패 잠금)
"""
from fastapi import APIRouter, Form, HTTPException, Header
import os, sqlite3, time, hmac, base64, hashlib, secrets, smtplib, re, pathlib
from email.message import EmailMessage
from typing import Tuple
from .security import (
    hash_secret, verify_and_update, verify_only,
    validate_password_strength, validate_pin
)

router = APIRouter()
BASE = pathlib.Path(__file__).resolve().parent
CORE_DB = str(BASE / "core.db")

# ---- 환경변수 ----
APP_SECRET = os.getenv("APP_SECRET", "devsecret")
FRONTEND_RESET_URL = os.getenv("FRONTEND_RESET_URL", "http://localhost:5173/reset")
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASS = os.getenv("SMTP_PASS", "")
FROM_EMAIL = os.getenv("FROM_EMAIL", SMTP_USER or "no-reply@example.com")

# PIN 보호 정책
PIN_MAX_FAILS = int(os.getenv("PIN_MAX_FAILS", "5"))
PIN_LOCK_SEC  = int(os.getenv("PIN_LOCK_SEC", "600"))  # 10분

# ---- DB helpers ----
def q(qry, args=(), fetch="one"):
    with sqlite3.connect(CORE_DB) as c:
        c.execute("PRAGMA foreign_keys=ON")
        cur = c.cursor()
        cur.execute(qry, args)
        if fetch == "all": return cur.fetchall()
        if fetch == "one": return cur.fetchone()
        return None

def init_db(db_path: str):
    """users/password_resets 테이블 생성 + 초기 관리자 시드(admin/admin, must_change_pw=1)"""
    with sqlite3.connect(db_path) as c:
        cur = c.cursor()
        cur.executescript("""
        CREATE TABLE IF NOT EXISTS users (
          id INTEGER PRIMARY KEY,
          username TEXT UNIQUE NOT NULL,
          pw_hash  TEXT NOT NULL,
          role     TEXT NOT NULL,             -- ADMIN/TEACHER/STUDENT
          name     TEXT NOT NULL,
          email    TEXT UNIQUE,
          email_verified INTEGER DEFAULT 0 CHECK(email_verified IN (0,1)),
          -- 간편비밀번호
          pin_hash TEXT,
          pin_enabled INTEGER DEFAULT 0 CHECK(pin_enabled IN (0,1)),
          pin_fail_count INTEGER DEFAULT 0,
          pin_lock_until INTEGER DEFAULT 0,
          -- 초기 관리자 강제 변경 플래그
          must_change_pw INTEGER DEFAULT 0 CHECK(must_change_pw IN (0,1))
        );
        CREATE TABLE IF NOT EXISTS password_resets (
          id INTEGER PRIMARY KEY,
          user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
          token TEXT UNIQUE NOT NULL,
          expires_at INTEGER NOT NULL,
          used INTEGER DEFAULT 0 CHECK(used IN (0,1))
        );
        CREATE INDEX IF NOT EXISTS idx_reset_token ON password_resets(token);
        """)
        # 초기 관리자(admin/admin) 시드
        row = cur.execute("SELECT id FROM users WHERE username='admin'").fetchone()
        if not row:
            cur.execute(
                "INSERT INTO users(username,pw_hash,role,name,must_change_pw) VALUES(?,?,?,?,1)",
                ("admin", hash_secret("admin"), "ADMIN", "관리자")
            )

# ---- 토큰 ----
def make_token(uid: int, role: str, ttl=86400) -> str:
    exp = int(time.time()) + ttl
    msg = f"{uid}|{role}|{exp}".encode()
    sig = hmac.new(APP_SECRET.encode(), msg, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(msg + b"|" + sig).decode()

def read_token(auth: str|None, roles: Tuple[str, ...]):
    if not auth or not auth.startswith("Bearer "):
        raise HTTPException(401, "토큰 필요")
    try:
        raw = base64.urlsafe_b64decode(auth.split()[1].encode())
        msg, sig = raw.rsplit(b"|", 1)
        if not hmac.compare_digest(sig, hmac.new(APP_SECRET.encode(), msg, hashlib.sha256).digest()):
            raise Exception()
        uid, role, exp = msg.decode().split("|")
        if int(exp) < int(time.time()):
            raise Exception()
        if role not in roles:
            raise HTTPException(403, "권한 없음")
        return int(uid), role
    except:
        raise HTTPException(401, "토큰 오류/만료")

# ---- 메일 ----
def send_mail(to_email: str, subject: str, html: str, text: str|None=None):
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = FROM_EMAIL
    msg["To"] = to_email
    if text:
        msg.set_content(text)
        msg.add_alternative(html, subtype="html")
    else:
        msg.set_content(html, subtype="html")
    with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as s:
        s.starttls()
        if SMTP_USER and SMTP_PASS:
            s.login(SMTP_USER, SMTP_PASS)
        s.send_message(msg)

# ======================
# 회원가입 / 로그인(비밀번호)
# ======================
@router.post("/signup")
def signup(
    username: str = Form(...),
    password: str = Form(...),
    name: str = Form(...),
    role: str = Form(...),
    email: str|None = Form(None),
):
    role = role.upper()
    if role not in ("ADMIN", "TEACHER"):  # 학생 직접가입 금지
        raise HTTPException(400, "학생은 CSV로만 등록됩니다.")
    # 교사 username 금지패턴(s2020~s9999 시작) 방지
    if role == "TEACHER" and re.match(r"^s(2020|202[1-9]|20[3-9]\d|2[1-9]\d{2}|[3-9]\d{3})", username):
        raise HTTPException(400, "교사 username은 s2020~s9999로 시작할 수 없습니다.")
    msg = validate_password_strength(password)
    if msg:
        raise HTTPException(400, msg)
    try:
        with sqlite3.connect(CORE_DB) as c:
            c.execute(
                "INSERT INTO users(username,pw_hash,role,name,email,email_verified) VALUES(?,?,?,?,?,0)",
                (username, hash_secret(password), role, name, email),
            )
    except sqlite3.IntegrityError:
        raise HTTPException(409, "이미 존재하는 아이디/이메일")
    return {"ok": True}

@router.post("/login")
def login(username: str = Form(...), password: str = Form(...)):
    row = q("SELECT id,pw_hash,role,must_change_pw FROM users WHERE username=?", (username,))
    if not row:
        raise HTTPException(401, "잘못된 인증")
    uid, stored, role, must_change_pw = row
    ok, new_hash = verify_and_update(password, stored)
    if not ok:
        raise HTTPException(401, "잘못된 인증")
    if new_hash:
        with sqlite3.connect(CORE_DB) as c:
            c.execute("UPDATE users SET pw_hash=? WHERE id=?", (new_hash, uid))
    return {"token": make_token(uid, role), "role": role, "must_change_pw": bool(must_change_pw)}

# ======================
# 비밀번호 변경 / 이메일 등록
# ======================
@router.post("/change-password")
def change_password(
    current_password: str = Form(...),
    new_password: str = Form(...),
    authorization: str|None = Header(None),
):
    uid, role = read_token(authorization, ("ADMIN", "TEACHER", "STUDENT"))
    row = q("SELECT pw_hash FROM users WHERE id=?", (uid,))
    ok, _ = verify_and_update(current_password, row[0] if row else "")
    if not ok:
        raise HTTPException(401, "현재 비밀번호가 일치하지 않습니다.")
    msg = validate_password_strength(new_password)
    if msg:
        raise HTTPException(400, msg)
    with sqlite3.connect(CORE_DB) as c:
        c.execute("UPDATE users SET pw_hash=?, must_change_pw=0 WHERE id=?", (hash_secret(new_password), uid))
    return {"ok": True}

@router.post("/update-email")
def update_email(email: str = Form(...), authorization: str|None = Header(None)):
    uid, role = read_token(authorization, ("ADMIN", "TEACHER", "STUDENT"))
    try:
        with sqlite3.connect(CORE_DB) as c:
            c.execute("UPDATE users SET email=?, email_verified=0 WHERE id=?", (email, uid))
    except sqlite3.IntegrityError:
        raise HTTPException(409, "이미 사용 중인 이메일입니다.")
    return {"ok": True}

# ======================
# 비밀번호 초기화(이메일 링크)
# ======================
@router.post("/request-reset")
def request_reset(email: str = Form(...)):
    user = q("SELECT id FROM users WHERE email=?", (email,))
    if user:
        uid = user[0]
        token = secrets.token_urlsafe(32)
        exp = int(time.time()) + 3600  # 1시간
        with sqlite3.connect(CORE_DB) as c:
            c.execute(
                "INSERT INTO password_resets(user_id,token,expires_at,used) VALUES(?,?,?,0)",
                (uid, token, exp),
            )
        link = f"{FRONTEND_RESET_URL}?token={token}"
        html = f"<p>아래 링크로 새 비밀번호를 설정하세요(1시간 유효).</p><p><a href='{link}'>{link}</a></p>"
        send_mail(email, "[교사 다이어리] 비밀번호 재설정", html, text=f"링크: {link}")
    # 존재/부존재 상관없이 동일 응답
    return {"ok": True, "message": "재설정 안내 메일을 보냈습니다.(등록된 이메일인 경우)"}

@router.get("/reset-verify")
def reset_verify(token: str):
    row = q(
        """SELECT pr.user_id,pr.expires_at,pr.used,u.username
           FROM password_resets pr JOIN users u ON pr.user_id=u.id
           WHERE pr.token=?""",
        (token,),
    )
    if not row:
        raise HTTPException(400, "유효하지 않은 토큰")
    uid, exp, used, username = row
    if used == 1 or exp < int(time.time()):
        raise HTTPException(400, "토큰 만료/사용됨")
    return {"ok": True, "username": username}

@router.post("/reset")
def do_reset(token: str = Form(...), new_password: str = Form(...)):
    msg = validate_password_strength(new_password)
    if msg:
        raise HTTPException(400, msg)
    row = q("SELECT user_id,expires_at,used FROM password_resets WHERE token=?", (token,))
    if not row:
        raise HTTPException(400, "유효하지 않은 토큰")
    uid, exp, used = row
    if used == 1 or exp < int(time.time()):
        raise HTTPException(400, "토큰 만료/사용됨")
    with sqlite3.connect(CORE_DB) as c:
        cur = c.cursor()
        cur.execute("UPDATE users SET pw_hash=?, must_change_pw=0 WHERE id=?", (hash_secret(new_password), uid))
        cur.execute("UPDATE password_resets SET used=1 WHERE token=?", (token,))
    return {"ok": True}

# ======================
# 간편비밀번호(PIN)
# ======================
@router.post("/pin/enable")
def pin_enable(pin: str = Form(...), authorization: str|None = Header(None)):
    uid, role = read_token(authorization, ("ADMIN", "TEACHER", "STUDENT"))
    msg = validate_pin(pin)
    if msg:
        raise HTTPException(400, msg)
    with sqlite3.connect(CORE_DB) as c:
        c.execute(
            """UPDATE users
               SET pin_hash=?, pin_enabled=1, pin_fail_count=0, pin_lock_until=0
               WHERE id=?""",
            (hash_secret(pin), uid),
        )
    return {"ok": True, "pin_enabled": True}

@router.post("/pin/disable")
def pin_disable(authorization: str|None = Header(None)):
    uid, role = read_token(authorization, ("ADMIN", "TEACHER", "STUDENT"))
    with sqlite3.connect(CORE_DB) as c:
        c.execute(
            """UPDATE users
               SET pin_hash=NULL, pin_enabled=0, pin_fail_count=0, pin_lock_until=0
               WHERE id=?""",
            (uid,),
        )
    return {"ok": True, "pin_enabled": False}

@router.post("/pin/login")
def pin_login(username: str = Form(...), pin: str = Form(...)):
    if validate_pin(pin):
        raise HTTPException(400, "간편비밀번호는 6자리 숫자여야 합니다.")
    row = q(
        """SELECT id, role, pin_hash, pin_enabled, pin_fail_count, pin_lock_until
           FROM users WHERE username=?""",
        (username,),
    )
    if not row:
        raise HTTPException(401, "잘못된 인증")
    uid, role, pin_hash, enabled, fails, lock_until = row
    now = int(time.time())

    if not enabled or not pin_hash:
        raise HTTPException(400, "간편비밀번호가 설정되지 않았습니다.")
    if lock_until and now < int(lock_until):
        remain = int(lock_until) - now
        raise HTTPException(423, f"잠금 상태입니다. {remain}초 후 다시 시도하세요.")

    ok = verify_only(pin, pin_hash)
    if not ok:
        fails = (fails or 0) + 1
        new_lock = 0
        if fails >= PIN_MAX_FAILS:
            new_lock = now + PIN_LOCK_SEC
            fails = 0  # 잠금과 함께 카운터 리셋
        with sqlite3.connect(CORE_DB) as c:
            c.execute(
                "UPDATE users SET pin_fail_count=?, pin_lock_until=? WHERE id=?",
                (fails, new_lock, uid),
            )
        if new_lock:
            raise HTTPException(423, "간편비밀번호 실패 누적으로 잠금되었습니다. 잠시 후 다시 시도하세요.")
        raise HTTPException(401, "간편비밀번호가 일치하지 않습니다.")
    else:
        with sqlite3.connect(CORE_DB) as c:
            c.execute("UPDATE users SET pin_fail_count=0, pin_lock_until=0 WHERE id=?", (uid,))
        return {"token": make_token(uid, role), "role": role, "pin_login": True}
