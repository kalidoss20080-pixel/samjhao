from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.database import Base


def utcnow():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(64), unique=True, nullable=False, index=True)
    email = Column(String(128), unique=True, nullable=False)
    full_name = Column(String(128), nullable=False)
    role = Column(String(24), nullable=False, default="citizen")  # citizen, helper, admin
    password_hash = Column(String(256), nullable=False)
    preferred_language = Column(String(8), nullable=False, default="en")
    phone_masked = Column(String(32), nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class NoticeCase(Base):
    __tablename__ = "notice_cases"

    id = Column(Integer, primary_key=True, index=True)
    case_id = Column(String(32), unique=True, nullable=False, index=True)
    citizen_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    citizen_phone_masked = Column(String(32), nullable=True)
    preferred_language = Column(String(8), nullable=False, default="en")
    source_type = Column(String(24), nullable=False, default="upload")  # upload, camera, pdf, sms, manual

    original_filename = Column(String(256), nullable=True)
    stored_file_path = Column(String(512), nullable=True)
    file_mime_type = Column(String(64), nullable=True)
    file_expires_at = Column(DateTime(timezone=True), nullable=True)
    file_deleted = Column(Boolean, default=False)

    consent_given = Column(Boolean, nullable=False, default=False)
    consent_timestamp = Column(DateTime(timezone=True), nullable=True)
    consent_version = Column(String(32), default="v1.0-privacy-2026")
    allow_external_llm = Column(Boolean, default=False)

    status = Column(String(48), nullable=False, default="Uploaded", index=True)
    priority = Column(String(16), nullable=False, default="MEDIUM", index=True)

    raw_ocr_text_masked = Column(Text, nullable=True)
    ocr_engine_used = Column(String(64), nullable=True)
    detected_language = Column(String(24), nullable=True)

    scheme_name = Column(String(256), nullable=True)
    notice_category = Column(String(128), nullable=True)
    beneficiary_name = Column(String(128), nullable=True)
    application_number = Column(String(128), nullable=True)
    issuing_department = Column(String(256), nullable=True)
    hold_or_rejection_reason = Column(Text, nullable=True)

    important_dates_json = Column(Text, default="[]")
    deadline_date = Column(DateTime(timezone=True), nullable=True)
    deadline_text = Column(String(128), nullable=True)
    deadline_status = Column(String(32), default="not_specified")  # not_specified, upcoming, urgent, overdue, conflict

    required_documents_json = Column(Text, default="[]")
    recommended_action = Column(Text, nullable=True)

    confidence_json = Column(Text, default="{}")
    escalation_triggered = Column(Boolean, default=False)
    escalation_reasons_json = Column(Text, default="[]")

    rag_sources_json = Column(Text, default="[]")
    rule_verification_status = Column(String(48), default="unverified")  # verified, outdated_source, unavailable
    explanation_json = Column(Text, default="{}")
    processing_time_ms = Column(Float, default=0.0)

    human_reviewed = Column(Boolean, default=False)
    reviewer_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    helper_comments = Column(Text, nullable=True)
    review_decision = Column(String(32), nullable=True)  # approved, corrected, rejected, escalated

    created_at = Column(DateTime(timezone=True), default=utcnow, index=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    actions = relationship(
        "ActionStep",
        back_populates="notice_case",
        cascade="all, delete-orphan",
        order_by="ActionStep.step_order",
    )
    replies = relationship(
        "NoticeReply",
        back_populates="notice_case",
        cascade="all, delete-orphan",
        order_by="NoticeReply.created_at.desc()",
    )
    timeline = relationship(
        "CaseTimelineEvent",
        back_populates="notice_case",
        cascade="all, delete-orphan",
        order_by="CaseTimelineEvent.created_at",
    )


class ActionStep(Base):
    __tablename__ = "action_steps"

    id = Column(Integer, primary_key=True, index=True)
    case_db_id = Column(Integer, ForeignKey("notice_cases.id"), nullable=False, index=True)
    step_order = Column(Integer, nullable=False)
    title = Column(String(256), nullable=False)
    description = Column(Text, nullable=False)
    required_documents_json = Column(Text, default="[]")
    source_reference = Column(String(512), nullable=True)
    priority = Column(String(16), default="MEDIUM")
    deadline_text = Column(String(128), nullable=True)
    completed = Column(Boolean, default=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    notice_case = relationship("NoticeCase", back_populates="actions")


class NoticeReply(Base):
    __tablename__ = "notice_replies"

    id = Column(Integer, primary_key=True, index=True)
    case_db_id = Column(Integer, ForeignKey("notice_cases.id"), nullable=False, index=True)
    subject = Column(String(256), nullable=False)
    draft_text = Column(Text, nullable=False)
    explanation_local = Column(Text, nullable=True)
    language = Column(String(8), default="en")
    user_approved = Column(Boolean, default=False)
    submitted_demo_mode = Column(Boolean, default=False)
    demo_submission_ref = Column(String(64), nullable=True)
    submitted_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    notice_case = relationship("NoticeCase", back_populates="replies")


class CaseTimelineEvent(Base):
    __tablename__ = "case_timeline_events"

    id = Column(Integer, primary_key=True, index=True)
    case_db_id = Column(Integer, ForeignKey("notice_cases.id"), nullable=False, index=True)
    status = Column(String(48), nullable=False)
    title = Column(String(256), nullable=False)
    description = Column(Text, nullable=True)
    actor_role = Column(String(32), default="system")
    actor_name = Column(String(128), default="SAMJHAO Engine")
    created_at = Column(DateTime(timezone=True), default=utcnow)

    notice_case = relationship("NoticeCase", back_populates="timeline")


class SmsNotification(Base):
    __tablename__ = "sms_notifications"

    id = Column(Integer, primary_key=True, index=True)
    case_db_id = Column(Integer, ForeignKey("notice_cases.id"), nullable=True)
    case_id = Column(String(32), nullable=False, index=True)
    recipient_masked = Column(String(32), nullable=False)
    message = Column(Text, nullable=False)
    language = Column(String(8), default="en")
    provider_mode = Column(String(32), default="SIMULATED")
    delivery_status = Column(String(32), default="SIMULATED_DELIVERED")
    created_at = Column(DateTime(timezone=True), default=utcnow)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    actor_username = Column(String(64), nullable=False, default="anonymous")
    actor_role = Column(String(24), nullable=False, default="citizen")
    action = Column(String(64), nullable=False, index=True)
    resource_type = Column(String(32), nullable=False)
    resource_id = Column(String(64), nullable=True)
    details_masked = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, index=True)


class SystemSetting(Base):
    __tablename__ = "system_settings"

    key = Column(String(64), primary_key=True)
    value = Column(String(256), nullable=False)
    description = Column(String(512), nullable=True)
    updated_by = Column(String(64), default="system")
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class OfflineSyncRecord(Base):
    __tablename__ = "offline_sync_records"

    id = Column(Integer, primary_key=True, index=True)
    idempotency_key = Column(String(128), unique=True, nullable=False, index=True)
    case_id = Column(String(32), nullable=False)
    helper_username = Column(String(64), nullable=False)
    payload_json = Column(Text, nullable=False)
    synced_at = Column(DateTime(timezone=True), default=utcnow)
