from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import logging
import os
import re
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
import jwt
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import AuditLog, User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


def hash_password(password: str) -> str:
    salt = os.urandom(16).hex()
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return f"pbkdf2_sha256${salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        scheme, salt, hex_digest = stored_hash.split("$", 2)
        if scheme != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000
        )
        return hmac.compare_digest(dk.hex(), hex_digest)
    except Exception:
        return False


def create_access_token(user: User, expires_delta: Optional[timedelta] = None) -> str:
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.access_token_expire_minutes)
    )
    payload = {
        "sub": user.username,
        "uid": user.id,
        "role": user.role,
        "exp": expire,
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)


def decode_access_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
        ) from exc


def get_optional_user(
    token: Optional[str] = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> Optional[User]:
    if not token:
        return None
    payload = decode_access_token(token)
    username = payload.get("sub")
    if not username:
        return None
    return db.query(User).filter(User.username == username, User.is_active == True).first()


def get_current_user(
    user: Optional[User] = Depends(get_optional_user),
) -> User:
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )
    return user


def require_roles(*allowed_roles: str):
    def _guard(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access restricted to roles: {', '.join(allowed_roles)}.",
            )
        return user

    return _guard


# --- Privacy & PII Masking ---

AADHAAR_REGEX = re.compile(r"\b(\d{4})[\s-]?(\d{4})[\s-]?(\d{4})\b")
BANK_ACC_CONTEXT_REGEX = re.compile(
    r"(?i)(a/c|acct|account|bank\s*no|acc\.?\s*no\.?)[:\s#-]*(\d[\d\s-]{5,20}\d)"
)
LONG_DIGIT_REGEX = re.compile(r"\b\d{9,18}\b")
PAN_REGEX = re.compile(r"\b([A-Z]{5})(\d{4})([A-Z])\b")
PHONE_REGEX = re.compile(r"(?<!\d)(\+91[\s-]?)?([6-9]\d{9})(?!\d)")


def sanitize_header_filename(name: Optional[str], fallback: str = "document") -> str:
    """Sanitizes filenames for Content-Disposition headers to prevent header injection."""
    if not name:
        return fallback
    base = os.path.basename(name).replace('"', "").replace("\r", "").replace("\n", "")
    clean = re.sub(r"[^A-Za-z0-9._ -]", "_", base).strip()
    return clean[:100] or fallback


def mask_phone(phone: Optional[str]) -> Optional[str]:
    if not phone:
        return None
    digits = re.sub(r"\D", "", phone)
    if len(digits) < 4:
        return "XXXX"
    return f"XXXXXX{digits[-4:]}"


def mask_sensitive_text(text: str) -> tuple[str, dict]:
    """Masks Aadhaar numbers, bank account numbers, PAN, and mobile numbers."""
    if not text:
        return "", {"aadhaar_masked": 0, "bank_masked": 0, "pan_masked": 0, "phone_masked": 0}

    counts = {"aadhaar_masked": 0, "bank_masked": 0, "pan_masked": 0, "phone_masked": 0}

    def _mask_aadhaar(match: re.Match) -> str:
        counts["aadhaar_masked"] += 1
        return f"XXXX-XXXX-{match.group(3)}"

    def _mask_bank_context(match: re.Match) -> str:
        counts["bank_masked"] += 1
        digits = re.sub(r"\D", "", match.group(2))
        tail = digits[-4:] if len(digits) >= 4 else digits
        return f"{match.group(1)}: XXXXXX{tail}"

    def _mask_pan(match: re.Match) -> str:
        counts["pan_masked"] += 1
        return f"XXXXX{match.group(2)[-2:]}{match.group(3)}"

    def _mask_phone(match: re.Match) -> str:
        counts["phone_masked"] += 1
        num = match.group(2)
        return f"XXXXXX{num[-4:]}"

    def _mask_long_digits(match: re.Match) -> str:
        val = match.group(0)
        # Keep short reference-like years or already masked; mask 10+ digit bank-like numbers
        if len(val) >= 11:
            counts["bank_masked"] += 1
            return f"XXXXXX{val[-4:]}"
        return val

    masked = BANK_ACC_CONTEXT_REGEX.sub(_mask_bank_context, text)
    masked = AADHAAR_REGEX.sub(_mask_aadhaar, masked)
    masked = PAN_REGEX.sub(_mask_pan, masked)
    masked = PHONE_REGEX.sub(_mask_phone, masked)
    masked = LONG_DIGIT_REGEX.sub(_mask_long_digits, masked)
    return masked, counts


def create_case_access_token(case_id: str) -> str:
    """Creates an HMAC-signed access token scoped to a single guest-submitted case."""
    sig = hmac.new(
        settings.secret_key.encode("utf-8"),
        f"case:{case_id}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return sig


def verify_case_access_token(case_id: str, token: Optional[str]) -> bool:
    if not token:
        return False
    expected = create_case_access_token(case_id)
    return hmac.compare_digest(expected, token.strip())


def log_safe_error(logger: logging.Logger, context: str, exc: Exception) -> None:
    """Logs server errors with PII patterns masked."""
    masked, _ = mask_sensitive_text(str(exc))
    logger.error("%s: %s", context, masked)


def record_audit_log(
    db: Session,
    actor_username: str,
    actor_role: str,
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    details: Optional[str] = None,
) -> None:
    safe_details, _ = mask_sensitive_text(details or "")
    entry = AuditLog(
        actor_username=actor_username,
        actor_role=actor_role,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details_masked=safe_details,
    )
    db.add(entry)
    db.commit()
