from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.schemas import LoginRequest, RegisterRequest, TokenResponse
from app.security import (
    create_access_token,
    get_current_user,
    hash_password,
    mask_phone,
    record_audit_log,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def _user_dict(user: User) -> dict:
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "preferred_language": user.preferred_language,
        "phone_masked": user.phone_masked,
    }


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    uname = payload.username.strip()
    user = db.query(User).filter(func.lower(User.username) == uname.lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive.",
        )
    token = create_access_token(user)
    record_audit_log(
        db,
        actor_username=user.username,
        actor_role=user.role,
        action="USER_LOGIN",
        resource_type="user",
        resource_id=str(user.id),
        details=f"Logged in as {user.role}.",
    )
    return TokenResponse(access_token=token, user=_user_dict(user))


@router.post("/register", response_model=TokenResponse)
def register_citizen(payload: RegisterRequest, db: Session = Depends(get_db)):
    uname = payload.username.strip()
    email = payload.email.strip().lower()
    if db.query(User).filter(func.lower(User.username) == uname.lower()).first():
        raise HTTPException(status_code=400, detail="Username already exists.")
    if db.query(User).filter(func.lower(User.email) == email).first():
        raise HTTPException(status_code=400, detail="Email already registered.")

    user = User(
        username=uname,
        email=email,
        full_name=payload.full_name.strip(),
        role="citizen",  # Self-registration is always restricted to citizen role
        password_hash=hash_password(payload.password),
        preferred_language=payload.preferred_language if payload.preferred_language in {"en", "ta", "hi", "or"} else "en",
        phone_masked=mask_phone(payload.phone),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(user)
    record_audit_log(
        db,
        actor_username=user.username,
        actor_role="citizen",
        action="CITIZEN_REGISTER",
        resource_type="user",
        resource_id=str(user.id),
        details="New citizen account created.",
    )
    return TokenResponse(access_token=token, user=_user_dict(user))


@router.get("/me")
def get_me(current_user: User = Depends(get_current_user)):
    return _user_dict(current_user)
