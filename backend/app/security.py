# -*- coding: utf-8 -*-
"""
보안 모듈(동적 폴백)
- 기본: pbkdf2_sha256 (순수 파이썬, 환경 의존도 낮음)
- 가능하면 bcrypt도 함께 지원(설치 되어 있을 때만)
- 레거시 sha256(hex) → 로그인/재설정 시 자동 재해시
- 비밀번호 정책 / PIN(6자리) 정책 포함
"""
from passlib.context import CryptContext
import hashlib, re
from typing import Tuple, Optional

# bcrypt 사용 가능 여부에 따라 스킴 구성
try:
    import bcrypt  # noqa
    _HAS_BCRYPT = True
except Exception:
    _HAS_BCRYPT = False

_SCHEMES = ["pbkdf2_sha256"]
if _HAS_BCRYPT:
    # 가능하면 bcrypt도 함께 허용(이전 해시 검증/유지)
    _SCHEMES.insert(0, "bcrypt")

pwd_context = CryptContext(
    schemes=_SCHEMES,
    deprecated="auto",
    # pbkdf2 기본 라운드는 passlib 기본값(기기 성능/정책 따라 조정 가능)
    # bcrypt 라운드는 passlib 기본(12)로 충분
)

# ---- 정책 ----
def validate_password_strength(pw: str) -> Optional[str]:
    if len(pw) < 8:
        return "비밀번호는 최소 8자 이상이어야 합니다."
    if not re.search(r"\d", pw):
        return "비밀번호에 숫자를 포함하세요."
    if not re.search(r"[^A-Za-z0-9]", pw):
        return "비밀번호에 특수문자를 포함하세요."
    # bcrypt가 활성화된 환경에서는 72바이트 제한이 있어요(UTF-8 기준).
    # 다만 우리는 pbkdf2로도 검증/재해시 가능하므로 별도 제한은 두지 않습니다.
    return None

def validate_pin(p: str) -> Optional[str]:
    return None if re.fullmatch(r"\d{6}", str(p or "")) else "간편비밀번호는 6자리 숫자여야 합니다."

# ---- 해시/검증 ----
def hash_secret(plain: str) -> str:
    """현재 정책(컨텍스트)으로 해시 생성"""
    return pwd_context.hash(plain)

def _is_legacy_sha256(hex_hash: str) -> bool:
    return bool(re.fullmatch(r"[0-9a-f]{64}", hex_hash or ""))

def verify_and_update(plain: str, stored: str) -> Tuple[bool, Optional[str]]:
    """
    (검증성공여부, 재해시된_새해시_or_None)
    - 레거시 sha256(hex) → 성공 시 현재 스킴으로 재해시
    - bcrypt or pbkdf2 → verify_and_update로 필요시 재해시
    """
    if not stored:
        return False, None
    if _is_legacy_sha256(stored):
        sha = hashlib.sha256(plain.encode()).hexdigest()
        if sha == stored:
            return True, hash_secret(plain)
        return False, None
    try:
        ok, new_hash = pwd_context.verify_and_update(plain, stored)
        return ok, new_hash
    except Exception:
        return False, None

def verify_only(plain: str, stored: str) -> bool:
    """업데이트 없이 검증만(PIN 검증 등)"""
    if not stored:
        return False
    if _is_legacy_sha256(stored):
        return hashlib.sha256(plain.encode()).hexdigest() == stored
    try:
        return pwd_context.verify(plain, stored)
    except Exception:
        return False
