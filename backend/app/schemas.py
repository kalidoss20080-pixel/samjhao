from datetime import datetime
import re
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field, field_validator


class LoginRequest(BaseModel):
    username: str
    password: str


class RegisterRequest(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    email: str
    full_name: str = Field(min_length=2, max_length=128)
    password: str = Field(min_length=6, max_length=128)
    preferred_language: str = "en"
    phone: Optional[str] = None

    @field_validator("username")
    @classmethod
    def validate_username(cls, v: str) -> str:
        clean = v.strip()
        if not re.fullmatch(r"[A-Za-z0-9_.-]{3,64}", clean):
            raise ValueError(
                "Username must be 3-64 characters using letters, numbers, '.', '_' or '-'."
            )
        return clean

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        clean = v.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", clean):
            raise ValueError("Please enter a valid email address.")
        return clean


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict[str, Any]


class TextNoticeSubmitRequest(BaseModel):
    notice_text: str = Field(min_length=10)
    preferred_language: str = "ta"
    source_type: str = "sms"
    consent_given: bool = True
    allow_external_llm: bool = False
    citizen_phone: Optional[str] = None
    request_human_help: bool = False


class ActionToggleRequest(BaseModel):
    completed: bool


class ReplyUpdateRequest(BaseModel):
    subject: Optional[str] = None
    draft_text: str
    user_approved: bool = False


class ReplySubmitDemoRequest(BaseModel):
    user_approved: bool


class HelperReviewRequest(BaseModel):
    decision: Literal["approved", "corrected", "rejected", "escalated"]
    helper_comments: str = ""
    corrected_scheme_name: Optional[str] = None
    corrected_notice_category: Optional[str] = None
    corrected_reason: Optional[str] = None
    corrected_recommended_action: Optional[str] = None
    corrected_deadline_text: Optional[str] = None
    corrected_required_documents: Optional[list[str]] = None
    new_status: Optional[str] = None
    notify_citizen: bool = True
    idempotency_key: Optional[str] = None


class VoiceQueryRequest(BaseModel):
    case_id: Optional[str] = None
    question: str = Field(min_length=2)
    language: str = "en"


class SettingUpdateRequest(BaseModel):
    value: str
    description: Optional[str] = None


class EscalateRequest(BaseModel):
    reason: str = "Citizen requested human helper verification."
