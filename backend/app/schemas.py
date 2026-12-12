from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    username: str
    password: str


class RegisterRequest(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    email: str
    full_name: str
    password: str = Field(min_length=6)
    preferred_language: str = "en"
    phone: Optional[str] = None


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
    decision: str  # approved, corrected, rejected, escalated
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
