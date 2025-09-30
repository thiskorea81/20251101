# -*- coding: utf-8 -*-
import re
from typing import List, Dict, Tuple
from openpyxl import load_workbook
import csv, io

# ---------- 공통 규칙 ----------
ROLE_ALLOWED = {"student", "teacher", "admin"}
GENDER_ALLOWED = {"남성", "여성"}
RE_STUDENT_USERNAME = re.compile(r"^s\d{6,}$")  # s + 최소 6자리 숫자
# 금지: s2020 ~ s9999 로 "시작"하면 안 됨 (교사용)
RE_TEACHER_FORBIDDEN = re.compile(r"^s(2020|202[1-9]|20[3-9]\d|2[1-9]\d{2}|[3-9]\d{3})")

def is_student_username(u: str) -> bool:
    return bool(RE_STUDENT_USERNAME.match(str(u).strip()))

def is_teacher_forbidden(u: str) -> bool:
    return bool(RE_TEACHER_FORBIDDEN.match(str(u).strip()))

def check_birth_format(s: str) -> bool:
    if not s: return False
    return bool(re.match(r"^(19|20)\d{2}\.(0[1-9]|1[0-2])\.(0[1-9]|[12]\d|3[01])\.$", str(s).strip()))

def normalize_phone(val):
    if val is None: return None
    digits = re.sub(r"\D", "", str(val))
    if len(digits)==11 and digits.startswith("010"):
        return f"{digits[:3]}-{digits[3:7]}-{digits[7:]}"
    if len(digits)==10 and digits.startswith("02"):
        return f"{digits[:2]}-{digits[2:6]}-{digits[6:]}"
    return val  # 그대로 둠

# ---------- 파일 파서 ----------
def read_csv_to_rows(file_bytes: bytes, encoding="utf-8-sig") -> List[Dict]:
    content = file_bytes.decode(encoding)
    rdr = csv.DictReader(io.StringIO(content))
    return [dict(r) for r in rdr]

def read_xlsx_to_rows(file_bytes: bytes, sheet_name_hint: str="생기부다운로드") -> List[Dict]:
    bio = io.BytesIO(file_bytes)
    wb = load_workbook(bio, data_only=True)
    ws = wb[sheet_name_hint] if sheet_name_hint in wb.sheetnames else wb.active
    rows = list(ws.iter_rows(values_only=True))
    headers = [str(h).strip() for h in rows[0]]
    out = []
    for r in rows[1:]:
        if r is None: continue
        d = {}
        for i, h in enumerate(headers):
            d[h] = r[i] if i < len(r) else None
        out.append(d)
    return out

# ---------- 검증기 ----------
def validate_admin_users(rows: List[Dict]) -> Tuple[list, list]:
    """
    관리자 업로드 CSV: username,password,full_name,role
    학생: username = s + 학생개인번호(숫자)
    교사: username 금지패턴 위반 불가
    """
    errors, warnings = [], []
    need = {"username","password","full_name","role"}
    if not rows:
        errors.append("데이터가 비어 있습니다.")
        return errors, warnings
    missing = need - set(rows[0].keys())
    if missing:
        errors.append(f"필수 컬럼 누락: {sorted(missing)}")
        return errors, warnings

    seen = set()
    for i, r in enumerate(rows, start=2):
        u = (r.get("username") or "").strip()
        p = (r.get("password") or "").strip()
        role = (r.get("role") or "").strip().lower()
        if not u or not p or not role:
            errors.append(f"{i}행: 필수값 누락(username/password/role)")
            continue
        if role not in ROLE_ALLOWED:
            errors.append(f"{i}행: 허용되지 않는 role={role}")
        if u in seen:
            errors.append(f"{i}행: username 중복 {u}")
        seen.add(u)
        if role == "student" and not is_student_username(u):
            errors.append(f"{i}행: 학생 username 규칙 위반 ({u}) → s+학생개인번호")
        if role == "teacher" and is_teacher_forbidden(u):
            errors.append(f"{i}행: 교사 username 금지패턴 위반 (s2020~s9999 시작 금지)")

        # 비밀번호 권고(8자+ 숫자/특수문자 포함)
        if not re.match(r"^(?=.*\d)(?=.*[^A-Za-z0-9]).{8,}$", p):
            warnings.append(f"{i}행: 약한 비밀번호로 보임")

    return errors, warnings

def validate_homeroom_naes(rows: List[Dict]) -> Tuple[list, list]:
    """
    담임(나이스) 업로드: 학년,반,번호,성명,학생개인번호,성별,생년월일,주소,비고
    """
    errors, warnings = [], []
    need = {"학년","반","번호","성명","학생개인번호","성별","생년월일","주소"}
    if not rows:
        errors.append("데이터가 비어 있습니다.")
        return errors, warnings
    missing = need - set(rows[0].keys())
    if missing:
        errors.append(f"필수 컬럼 누락: {sorted(missing)}")
        return errors, warnings

    pnos = set()
    seen_gcn = set()  # (학년,반,번호)

    for i, r in enumerate(rows, start=2):
        try:
            g = int(str(r.get("학년","")).strip())
            c = int(str(r.get("반","")).strip())
            n = int(str(r.get("번호","")).strip())
        except:
            errors.append(f"{i}행: 학년/반/번호는 숫자여야 함")
            continue
        if not (1 <= g <= 6): errors.append(f"{i}행: 학년 범위(1-6) 위반")
        if not (1 <= c <= 15): errors.append(f"{i}행: 반 범위(1-15) 위반")

        gender = (r.get("성별") or "").strip()
        if gender not in GENDER_ALLOWED: errors.append(f"{i}행: 성별 값 위반({gender})")

        birth = (r.get("생년월일") or "").strip()
        if not check_birth_format(birth): errors.append(f"{i}행: 생년월일 형식 위반({birth})")

        pno = (r.get("학생개인번호") or "").strip()
        if not pno.isdigit(): errors.append(f"{i}행: 학생개인번호는 숫자여야 함")
        if pno in pnos: errors.append(f"{i}행: 학생개인번호 중복({pno})")
        pnos.add(pno)

        key = (g, c, n)
        if key in seen_gcn: errors.append(f"{i}행: 학년-반-번호 중복 {key}")
        seen_gcn.add(key)

    return errors, warnings

def validate_contacts(rows: List[Dict]) -> Tuple[list, list, List[Dict]]:
    """
    담임 연락처 업로드: 학생개인번호, 연락처, 보호자1연락처, 보호자2연락처
    - 번호는 가능한 경우 010-XXXX-YYYY 형태로 정규화
    """
    errors, warnings = [], []
    need = {"학생개인번호","연락처","보호자1연락처","보호자2연락처"}
    if not rows:
        errors.append("데이터가 비어 있습니다.")
        return errors, warnings, rows
    missing = need - set(rows[0].keys())
    if missing:
        errors.append(f"필수 컬럼 누락: {sorted(missing)}")
        return errors, warnings, rows

    pnos = set()
    for i, r in enumerate(rows, start=2):
        pno = (r.get("학생개인번호") or "").strip()
        if not pno.isdigit(): errors.append(f"{i}행: 학생개인번호는 숫자여야 함")
        if pno in pnos: errors.append(f"{i}행: 학생개인번호 중복({pno})")
        pnos.add(pno)
        for col in ["연락처","보호자1연락처","보호자2연락처"]:
            r[col] = normalize_phone(r.get(col))

    return errors, warnings, rows
