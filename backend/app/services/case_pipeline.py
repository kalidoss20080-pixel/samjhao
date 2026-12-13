from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import tempfile
import time
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.config import settings
from app.models import (
    ActionStep,
    CaseTimelineEvent,
    NoticeCase,
    NoticeReply,
    SystemSetting,
    User,
)
from app.security import create_case_access_token, mask_phone, record_audit_log
from app.services.explanation_service import (
    generate_action_plan_steps,
    generate_full_explanations,
    generate_reply_draft,
)
from app.services.notice_analyzer import analyze_notice
from app.services.ocr_service import extract_text_from_image, extract_text_from_pdf
from app.services.sms_service import send_case_sms_notification
from app.services.storage_service import delete_notice_file, save_notice_file


def get_retention_days(db: Session) -> int:
    setting = db.query(SystemSetting).filter(SystemSetting.key == "file_retention_days").first()
    if setting:
        try:
            return max(1, int(setting.value))
        except ValueError:
            pass
    return settings.file_retention_days


def generate_next_case_id(db: Session) -> str:
    year = datetime.now(timezone.utc).year
    prefix = f"SAM-{year}-"
    existing = (
        db.query(NoticeCase.case_id)
        .filter(NoticeCase.case_id.like(f"{prefix}%"))
        .order_by(NoticeCase.id.desc())
        .all()
    )
    max_num = 0
    for (cid,) in existing:
        try:
            num = int(cid.split("-")[-1])
            if num > max_num:
                max_num = num
        except Exception:
            continue
    return f"{prefix}{max_num + 1:04d}"


def add_timeline_event(
    db: Session,
    case_db_id: int,
    status: str,
    title: str,
    description: str,
    actor_role: str = "system",
    actor_name: str = "SAMJHAO AI Engine",
) -> None:
    ev = CaseTimelineEvent(
        case_db_id=case_db_id,
        status=status,
        title=title,
        description=description,
        actor_role=actor_role,
        actor_name=actor_name,
    )
    db.add(ev)


def sanitize_filename(name: str) -> str:
    base = Path(name).name
    return re.sub(r"[^A-Za-z0-9._-]", "_", base)[:100] or "notice_file"


def process_notice_case(
    db: Session,
    *,
    preferred_language: str,
    source_type: str,
    consent_given: bool,
    allow_external_llm: bool = False,
    citizen_user: Optional[User] = None,
    citizen_phone: Optional[str] = None,
    raw_text_input: Optional[str] = None,
    file_bytes: Optional[bytes] = None,
    original_filename: Optional[str] = None,
    file_mime_type: Optional[str] = None,
    request_human_help: bool = False,
) -> NoticeCase:
    if not consent_given:
        raise ValueError("Explicit citizen consent is required before processing notice data.")

    t0 = time.perf_counter()

    # Step 1: Extract text first so corrupt/encrypted files fail fast without orphan records
    if file_bytes and original_filename:
        ext = Path(original_filename).suffix.lower() or ".png"
        with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp_f:
            tmp_f.write(file_bytes)
            tmp_path = Path(tmp_f.name)
        try:
            if ext == ".pdf" or (file_mime_type and "pdf" in file_mime_type.lower()):
                ocr_res = extract_text_from_pdf(tmp_path, preferred_language=preferred_language)
            else:
                ocr_res = extract_text_from_image(tmp_path, preferred_language=preferred_language)
        finally:
            if tmp_path.exists():
                tmp_path.unlink()
        extracted_text = ocr_res["text"]
        ocr_conf = ocr_res["ocr_confidence"]
        ocr_engine = ocr_res["engine"]
    else:
        extracted_text = (raw_text_input or "").strip()
        ocr_conf = 0.96 if len(extracted_text) >= 35 else 0.55
        ocr_engine = f"direct_text_{source_type}"

    case_id = generate_next_case_id(db)
    retention_days = get_retention_days(db)
    now = datetime.now(timezone.utc)

    stored_path_str: Optional[str] = None
    expires_at = now + timedelta(days=retention_days)

    if file_bytes and original_filename:
        safe_name = sanitize_filename(original_filename)
        object_name = f"{case_id}_{safe_name}"
        stored_path_str = save_notice_file(object_name, file_bytes, file_mime_type)

    case_obj = NoticeCase(
        case_id=case_id,
        citizen_id=citizen_user.id if citizen_user else None,
        citizen_phone_masked=mask_phone(citizen_phone or (citizen_user.phone_masked if citizen_user else None)),
        preferred_language=preferred_language if preferred_language in {"en", "ta", "hi", "or"} else "en",
        source_type=source_type,
        original_filename=original_filename,
        stored_file_path=stored_path_str,
        file_mime_type=file_mime_type,
        file_expires_at=expires_at if stored_path_str else None,
        file_deleted=False,
        consent_given=True,
        consent_timestamp=now,
        allow_external_llm=allow_external_llm,
        status="Uploaded",
    )
    db.add(case_obj)
    db.commit()
    db.refresh(case_obj)

    add_timeline_event(
        db,
        case_obj.id,
        "Uploaded",
        "Notice Received with Citizen Consent",
        f"Source: {source_type.upper()}. Privacy consent recorded. Retention policy: {retention_days} days.",
        actor_role="citizen",
        actor_name=citizen_user.full_name if citizen_user else "Citizen Portal User",
    )
    case_obj.status = "Processing"
    add_timeline_event(
        db,
        case_obj.id,
        "Processing",
        "Preprocessing, OCR & Official Rule Retrieval Started",
        "Running image enhancement, OCR text extraction, entity detection, and FAISS official rule verification.",
    )
    db.commit()

    # Step: Analyze & RAG
    analysis = analyze_notice(
        raw_text=extracted_text,
        ocr_confidence=ocr_conf,
        ocr_engine=ocr_engine,
        request_human_help=request_human_help,
    )
    explanations = generate_full_explanations(
        analysis,
        preferred_language=case_obj.preferred_language,
        allow_external_llm=allow_external_llm,
    )
    action_steps = generate_action_plan_steps(analysis)
    reply_draft = generate_reply_draft(case_id, analysis, case_obj.preferred_language)

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    # Update case fields
    case_obj.raw_ocr_text_masked = analysis["masked_text"]
    case_obj.ocr_engine_used = analysis["ocr_engine_used"]
    case_obj.detected_language = analysis["detected_language"]
    case_obj.scheme_name = analysis["scheme_name"]
    case_obj.notice_category = analysis["notice_category"]
    case_obj.beneficiary_name = analysis["beneficiary_name"]
    case_obj.application_number = analysis["application_number"]
    case_obj.issuing_department = analysis["issuing_department"]
    case_obj.hold_or_rejection_reason = analysis["hold_or_rejection_reason"]
    case_obj.important_dates_json = json.dumps(analysis["important_dates"])
    case_obj.deadline_date = analysis["deadline_date"]
    case_obj.deadline_text = analysis["deadline_text"]
    case_obj.deadline_status = analysis["deadline_status"]
    case_obj.required_documents_json = json.dumps(analysis["required_documents"])
    case_obj.recommended_action = analysis["recommended_action"]
    case_obj.confidence_json = json.dumps(analysis["confidence_breakdown"])
    case_obj.escalation_triggered = analysis["escalation_triggered"]
    case_obj.escalation_reasons_json = json.dumps(analysis["escalation_reasons"])
    case_obj.rag_sources_json = json.dumps(analysis["rag_sources"])
    case_obj.rule_verification_status = analysis["rag_verification_status"]
    case_obj.explanation_json = json.dumps(explanations)
    case_obj.priority = analysis["priority"]
    case_obj.processing_time_ms = elapsed_ms

    add_timeline_event(
        db,
        case_obj.id,
        "AI Analysis Completed",
        "AI Notice Analysis & Official Rule Matching Complete",
        f"Category: {analysis['notice_category']} | Scheme: {analysis['scheme_name']} | Rule Status: {analysis['rag_verification_status']}.",
    )

    if analysis["escalation_triggered"]:
        case_obj.status = "Awaiting Human Verification"
        add_timeline_event(
            db,
            case_obj.id,
            "Awaiting Human Verification",
            "Escalated for Human-in-the-Loop Verification",
            "Triggers: " + "; ".join(analysis["escalation_reasons"]),
            actor_role="system",
            actor_name="SAMJHAO Safety Escalation",
        )
    else:
        case_obj.status = "Action Required"
        add_timeline_event(
            db,
            case_obj.id,
            "Action Required",
            "Personalized Action Plan Ready",
            f"Generated {len(action_steps)} verified steps for the citizen.",
        )

    for step in action_steps:
        db.add(
            ActionStep(
                case_db_id=case_obj.id,
                step_order=step["step_order"],
                title=step["title"],
                description=step["description"],
                required_documents_json=json.dumps(step["required_documents"]),
                source_reference=step["source_reference"],
                priority=step["priority"],
                deadline_text=step["deadline_text"],
            )
        )

    db.add(
        NoticeReply(
            case_db_id=case_obj.id,
            subject=reply_draft["subject"],
            draft_text=reply_draft["draft_text"],
            explanation_local=reply_draft["explanation_local"],
            language=case_obj.preferred_language,
        )
    )

    db.commit()
    db.refresh(case_obj)

    # Simulated / Configured SMS Alert
    sms_msg = (
        f"Your notice ({case_obj.notice_category}) has been analyzed. "
        f"Status: {case_obj.status}. Track ID: {case_obj.case_id}."
    )
    send_case_sms_notification(
        db,
        case_obj.id,
        case_obj.case_id,
        citizen_phone,
        sms_msg,
        language=case_obj.preferred_language,
    )

    record_audit_log(
        db,
        actor_username=citizen_user.username if citizen_user else "citizen_portal",
        actor_role=citizen_user.role if citizen_user else "citizen",
        action="PROCESS_NOTICE",
        resource_type="case",
        resource_id=case_obj.case_id,
        details=f"Processed {source_type} notice; escalation={case_obj.escalation_triggered}; pii_masked={analysis['pii_masking_summary']}",
    )

    return case_obj


def serialize_case(case_obj: NoticeCase, include_full_details: bool = True) -> dict[str, Any]:
    base = {
        "id": case_obj.id,
        "case_id": case_obj.case_id,
        "preferred_language": case_obj.preferred_language,
        "source_type": case_obj.source_type,
        "original_filename": case_obj.original_filename,
        "has_uploaded_file": bool(case_obj.stored_file_path and not case_obj.file_deleted),
        "file_deleted": case_obj.file_deleted,
        "file_expires_at": case_obj.file_expires_at.isoformat() if case_obj.file_expires_at else None,
        "consent_given": case_obj.consent_given,
        "consent_timestamp": case_obj.consent_timestamp.isoformat() if case_obj.consent_timestamp else None,
        "status": case_obj.status,
        "priority": case_obj.priority,
        "detected_language": case_obj.detected_language,
        "scheme_name": case_obj.scheme_name,
        "notice_category": case_obj.notice_category,
        "beneficiary_name": case_obj.beneficiary_name,
        "application_number": case_obj.application_number,
        "issuing_department": case_obj.issuing_department,
        "hold_or_rejection_reason": case_obj.hold_or_rejection_reason,
        "deadline_text": case_obj.deadline_text,
        "deadline_status": case_obj.deadline_status,
        "confidence": json.loads(case_obj.confidence_json or "{}"),
        "escalation_triggered": case_obj.escalation_triggered,
        "escalation_reasons": json.loads(case_obj.escalation_reasons_json or "[]"),
        "rule_verification_status": case_obj.rule_verification_status,
        "processing_time_ms": case_obj.processing_time_ms,
        "human_reviewed": case_obj.human_reviewed,
        "helper_comments": case_obj.helper_comments,
        "review_decision": case_obj.review_decision,
        "created_at": case_obj.created_at.isoformat() if case_obj.created_at else None,
        "updated_at": case_obj.updated_at.isoformat() if case_obj.updated_at else None,
    }
    if not include_full_details:
        return base

    base.update(
        {
            "raw_ocr_text_masked": case_obj.raw_ocr_text_masked,
            "ocr_engine_used": case_obj.ocr_engine_used,
            "important_dates": json.loads(case_obj.important_dates_json or "[]"),
            "required_documents": json.loads(case_obj.required_documents_json or "[]"),
            "recommended_action": case_obj.recommended_action,
            "rag_sources": json.loads(case_obj.rag_sources_json or "[]"),
            "explanations": json.loads(case_obj.explanation_json or "{}"),
            "action_plan": [
                {
                    "id": step.id,
                    "step_order": step.step_order,
                    "title": step.title,
                    "description": step.description,
                    "required_documents": json.loads(step.required_documents_json or "[]"),
                    "source_reference": step.source_reference,
                    "priority": step.priority,
                    "deadline_text": step.deadline_text,
                    "completed": step.completed,
                    "completed_at": step.completed_at.isoformat() if step.completed_at else None,
                }
                for step in case_obj.actions
            ],
            "replies": [
                {
                    "id": rep.id,
                    "subject": rep.subject,
                    "draft_text": rep.draft_text,
                    "explanation_local": rep.explanation_local,
                    "language": rep.language,
                    "user_approved": rep.user_approved,
                    "submitted_demo_mode": rep.submitted_demo_mode,
                    "demo_submission_ref": rep.demo_submission_ref,
                    "submitted_at": rep.submitted_at.isoformat() if rep.submitted_at else None,
                    "created_at": rep.created_at.isoformat() if rep.created_at else None,
                }
                for rep in case_obj.replies
            ],
            "timeline": [
                {
                    "id": ev.id,
                    "status": ev.status,
                    "title": ev.title,
                    "description": ev.description,
                    "actor_role": ev.actor_role,
                    "actor_name": ev.actor_name,
                    "created_at": ev.created_at.isoformat() if ev.created_at else None,
                }
                for ev in case_obj.timeline
            ],
        }
    )
    return base


def purge_expired_files(db: Session, actor_username: str = "retention_scheduler") -> int:
    now = datetime.now(timezone.utc)
    cases = (
        db.query(NoticeCase)
        .filter(
            NoticeCase.file_deleted == False,
            NoticeCase.file_expires_at != None,
            NoticeCase.file_expires_at <= now,
        )
        .all()
    )
    deleted_count = 0
    for c in cases:
        if c.stored_file_path:
            delete_notice_file(c.stored_file_path)
        c.file_deleted = True
        c.stored_file_path = None
        deleted_count += 1
        add_timeline_event(
            db,
            c.id,
            c.status,
            "Uploaded File Auto-Purged (Retention Policy)",
            "Original image/PDF permanently removed per privacy retention schedule.",
            actor_role="system",
            actor_name="Privacy Retention Policy",
        )
    db.commit()
    if deleted_count > 0:
        record_audit_log(
            db,
            actor_username=actor_username,
            actor_role="admin",
            action="RETENTION_PURGE",
            resource_type="file",
            details=f"Purged {deleted_count} expired uploaded notice files.",
        )
    return deleted_count
