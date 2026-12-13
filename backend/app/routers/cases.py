from datetime import datetime, timezone
import json
import logging
from pathlib import Path
from typing import Optional
import uuid

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Query, Response, UploadFile
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import ActionStep, NoticeCase, NoticeReply, SmsNotification, User
from app.schemas import (
    ActionToggleRequest,
    EscalateRequest,
    ReplySubmitDemoRequest,
    ReplyUpdateRequest,
    TextNoticeSubmitRequest,
)
from app.security import (
    create_case_access_token,
    get_optional_user,
    log_safe_error,
    record_audit_log,
    sanitize_header_filename,
    verify_case_access_token,
)
from app.services.case_pipeline import (
    add_timeline_event,
    process_notice_case,
    serialize_case,
)
from app.services.pdf_service import generate_reply_pdf
from app.services.sms_service import send_case_sms_notification
from app.services.storage_service import delete_notice_file, read_notice_file_bytes

logger = logging.getLogger("samjhao.cases")
router = APIRouter(prefix="/api/cases", tags=["Citizen Cases"])

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".pdf", ".webp"}
MAX_FILE_BYTES = 10 * 1024 * 1024  # 10 MB


def _get_case_or_404(db: Session, case_id: str) -> NoticeCase:
    clean_id = (case_id or "").strip().upper()
    case_obj = db.query(NoticeCase).filter(NoticeCase.case_id == clean_id).first()
    if not case_obj:
        raise HTTPException(status_code=404, detail=f"Case '{clean_id}' not found.")
    return case_obj


def _assert_case_access(
    case_obj: NoticeCase,
    user: Optional[User],
    case_token: Optional[str] = None,
) -> None:
    if user and user.role in {"helper", "admin"}:
        return
    if case_obj.citizen_id is not None:
        if not user or (user.id != case_obj.citizen_id):
            raise HTTPException(
                status_code=403,
                detail="Access denied. Please sign in with the citizen account that owns this case.",
            )
        return
    # Guest-submitted case (citizen_id is None): in production require valid signed X-Case-Token
    if settings.app_env == "production" and not verify_case_access_token(
        case_obj.case_id, case_token
    ):
        raise HTTPException(
            status_code=403,
            detail="Access denied. Missing or invalid case access token.",
        )


@router.post("/upload")
async def upload_notice_file(
    file: UploadFile = File(...),
    preferred_language: str = Form("ta"),
    source_type: str = Form("upload"),
    consent_given: bool = Form(...),
    allow_external_llm: bool = Form(False),
    citizen_phone: Optional[str] = Form(None),
    request_human_help: bool = Form(False),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    if not consent_given:
        raise HTTPException(
            status_code=400,
            detail="Explicit privacy consent is required before SAMJHAO can process your notice.",
        )

    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format '{ext}'. Allowed: JPG, PNG, WEBP, PDF.",
        )

    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(file_bytes) > MAX_FILE_BYTES:
        raise HTTPException(status_code=400, detail="File size exceeds 10 MB limit.")

    try:
        case_obj = process_notice_case(
            db,
            preferred_language=preferred_language,
            source_type=source_type,
            consent_given=consent_given,
            allow_external_llm=allow_external_llm,
            citizen_user=current_user,
            citizen_phone=citizen_phone,
            file_bytes=file_bytes,
            original_filename=file.filename or "notice.png",
            file_mime_type=file.content_type,
            request_human_help=request_human_help,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        log_safe_error(logger, "upload_notice_file failed", exc)
        raise HTTPException(
            status_code=500,
            detail="Notice processing failed. Please verify the file format and try again.",
        ) from exc

    payload = serialize_case(case_obj, include_full_details=True)
    if case_obj.citizen_id is None:
        payload["case_access_token"] = create_case_access_token(case_obj.case_id)
    return payload


@router.post("/text")
def submit_notice_text(
    payload: TextNoticeSubmitRequest,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    if not payload.consent_given:
        raise HTTPException(
            status_code=400,
            detail="Explicit privacy consent is required before SAMJHAO can process your notice.",
        )
    try:
        case_obj = process_notice_case(
            db,
            preferred_language=payload.preferred_language,
            source_type=payload.source_type,
            consent_given=payload.consent_given,
            allow_external_llm=payload.allow_external_llm,
            citizen_user=current_user,
            citizen_phone=payload.citizen_phone,
            raw_text_input=payload.notice_text,
            request_human_help=payload.request_human_help,
        )
    except Exception as exc:
        log_safe_error(logger, "submit_notice_text failed", exc)
        raise HTTPException(
            status_code=500,
            detail="Notice analysis failed. Please try again.",
        ) from exc
    res = serialize_case(case_obj, include_full_details=True)
    if case_obj.citizen_id is None:
        res["case_access_token"] = create_case_access_token(case_obj.case_id)
    return res


@router.get("")
def list_citizen_cases(
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    query = db.query(NoticeCase)
    if current_user is None:
        if settings.app_env == "production":
            return []
        query = query.filter(NoticeCase.citizen_id == None)
    elif current_user.role == "citizen":
        if settings.app_env == "production":
            query = query.filter(NoticeCase.citizen_id == current_user.id)
        else:
            query = query.filter(
                (NoticeCase.citizen_id == current_user.id) | (NoticeCase.citizen_id == None)
            )
    cases = query.order_by(NoticeCase.created_at.desc()).limit(50).all()
    return [serialize_case(c, include_full_details=False) for c in cases]


@router.get("/track/{case_id}")
def track_case_public(case_id: str, db: Session = Depends(get_db)):
    """Public/citizen tracking by unique Case ID (returns status, timeline & SMS logs without exposing files)."""
    case_obj = _get_case_or_404(db, case_id.strip().upper())
    sms_logs = (
        db.query(SmsNotification)
        .filter(SmsNotification.case_id == case_obj.case_id)
        .order_by(SmsNotification.created_at.desc())
        .all()
    )
    return {
        "case_id": case_obj.case_id,
        "status": case_obj.status,
        "priority": case_obj.priority,
        "scheme_name": case_obj.scheme_name,
        "notice_category": case_obj.notice_category,
        "deadline_text": case_obj.deadline_text,
        "deadline_status": case_obj.deadline_status,
        "escalation_triggered": case_obj.escalation_triggered,
        "human_reviewed": case_obj.human_reviewed,
        "helper_comments": case_obj.helper_comments,
        "created_at": case_obj.created_at.isoformat() if case_obj.created_at else None,
        "updated_at": case_obj.updated_at.isoformat() if case_obj.updated_at else None,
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
        "sms_notifications": [
            {
                "id": s.id,
                "recipient_masked": s.recipient_masked,
                "message": s.message,
                "provider_mode": s.provider_mode,
                "delivery_status": s.delivery_status,
                "created_at": s.created_at.isoformat() if s.created_at else None,
            }
            for s in sms_logs
        ],
    }


@router.get("/{case_id}")
def get_case_detail(
    case_id: str,
    x_case_token: Optional[str] = Header(None, alias="X-Case-Token"),
    case_token: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    case_obj = _get_case_or_404(db, case_id)
    _assert_case_access(case_obj, current_user, x_case_token or case_token)
    return serialize_case(case_obj, include_full_details=True)


@router.get("/{case_id}/document")
def get_case_document(
    case_id: str,
    x_case_token: Optional[str] = Header(None, alias="X-Case-Token"),
    case_token: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    case_obj = _get_case_or_404(db, case_id)
    _assert_case_access(case_obj, current_user, x_case_token or case_token)
    if case_obj.file_deleted or not case_obj.stored_file_path:
        raise HTTPException(status_code=404, detail="Uploaded file is deleted or unavailable.")
    data = read_notice_file_bytes(case_obj.stored_file_path)
    if data is None:
        raise HTTPException(status_code=404, detail="File no longer exists on storage.")
    filename = sanitize_header_filename(case_obj.original_filename, "notice_document")
    media_type = case_obj.file_mime_type or "application/octet-stream"
    return Response(
        content=data,
        media_type=media_type,
        headers={"Content-Disposition": f'inline; filename="{filename}"'},
    )


@router.delete("/{case_id}/document")
def delete_uploaded_document(
    case_id: str,
    x_case_token: Optional[str] = Header(None, alias="X-Case-Token"),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    """User-requested immediate deletion of uploaded notice image/PDF."""
    case_obj = _get_case_or_404(db, case_id)
    _assert_case_access(case_obj, current_user, x_case_token)
    if case_obj.stored_file_path:
        delete_notice_file(case_obj.stored_file_path)
    case_obj.file_deleted = True
    case_obj.stored_file_path = None
    add_timeline_event(
        db,
        case_obj.id,
        case_obj.status,
        "Uploaded Document Deleted by User Request",
        "Original uploaded image/PDF permanently erased while retaining anonymized case analysis.",
        actor_role=current_user.role if current_user else "citizen",
        actor_name=current_user.full_name if current_user else "Citizen",
    )
    db.commit()
    record_audit_log(
        db,
        actor_username=current_user.username if current_user else "citizen_portal",
        actor_role=current_user.role if current_user else "citizen",
        action="DELETE_UPLOADED_FILE",
        resource_type="case",
        resource_id=case_obj.case_id,
        details="User requested immediate deletion of uploaded notice file.",
    )
    return {"message": "Uploaded document permanently deleted.", "case_id": case_obj.case_id}


@router.delete("/{case_id}")
def delete_entire_case(
    case_id: str,
    x_case_token: Optional[str] = Header(None, alias="X-Case-Token"),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    case_obj = _get_case_or_404(db, case_id)
    _assert_case_access(case_obj, current_user, x_case_token)
    if case_obj.stored_file_path:
        delete_notice_file(case_obj.stored_file_path)
    db.query(SmsNotification).filter(SmsNotification.case_db_id == case_obj.id).delete()
    db.delete(case_obj)
    db.commit()
    record_audit_log(
        db,
        actor_username=current_user.username if current_user else "citizen_portal",
        actor_role=current_user.role if current_user else "citizen",
        action="DELETE_CASE",
        resource_type="case",
        resource_id=case_id,
        details="User deleted case and all associated artifacts.",
    )
    return {"message": f"Case {case_id} permanently deleted."}


@router.post("/{case_id}/escalate")
def request_human_assistance(
    case_id: str,
    payload: EscalateRequest,
    x_case_token: Optional[str] = Header(None, alias="X-Case-Token"),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    case_obj = _get_case_or_404(db, case_id)
    _assert_case_access(case_obj, current_user, x_case_token)

    reasons = json.loads(case_obj.escalation_reasons_json or "[]")
    if payload.reason not in reasons:
        reasons.append(payload.reason)
    case_obj.escalation_triggered = True
    case_obj.escalation_reasons_json = json.dumps(reasons)
    case_obj.status = "Awaiting Human Verification"
    if case_obj.priority == "LOW":
        case_obj.priority = "HIGH"

    add_timeline_event(
        db,
        case_obj.id,
        "Awaiting Human Verification",
        "Citizen Requested Human Helper Review",
        payload.reason,
        actor_role="citizen",
        actor_name=current_user.full_name if current_user else "Citizen",
    )
    db.commit()
    record_audit_log(
        db,
        actor_username=current_user.username if current_user else "citizen_portal",
        actor_role=current_user.role if current_user else "citizen",
        action="ESCALATE_CASE",
        resource_type="case",
        resource_id=case_obj.case_id,
        details=payload.reason,
    )
    return serialize_case(case_obj, include_full_details=True)


@router.patch("/{case_id}/actions/{step_id}")
def toggle_action_step(
    case_id: str,
    step_id: int,
    payload: ActionToggleRequest,
    x_case_token: Optional[str] = Header(None, alias="X-Case-Token"),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    case_obj = _get_case_or_404(db, case_id)
    _assert_case_access(case_obj, current_user, x_case_token)
    step = (
        db.query(ActionStep)
        .filter(ActionStep.id == step_id, ActionStep.case_db_id == case_obj.id)
        .first()
    )
    if not step:
        raise HTTPException(status_code=404, detail="Action step not found.")
    step.completed = payload.completed
    step.completed_at = datetime.now(timezone.utc) if payload.completed else None

    all_steps = db.query(ActionStep).filter(ActionStep.case_db_id == case_obj.id).all()
    if all_steps and all(s.completed for s in all_steps):
        case_obj.status = "Resolved"
        add_timeline_event(
            db,
            case_obj.id,
            "Resolved",
            "All Citizen Action Steps Completed",
            "Citizen marked all recommended steps as completed.",
            actor_role="citizen",
            actor_name=current_user.full_name if current_user else "Citizen",
        )
    db.commit()
    return serialize_case(case_obj, include_full_details=True)


@router.put("/{case_id}/reply")
def update_reply_draft(
    case_id: str,
    payload: ReplyUpdateRequest,
    x_case_token: Optional[str] = Header(None, alias="X-Case-Token"),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    case_obj = _get_case_or_404(db, case_id)
    _assert_case_access(case_obj, current_user, x_case_token)
    reply = (
        db.query(NoticeReply)
        .filter(NoticeReply.case_db_id == case_obj.id)
        .order_by(NoticeReply.id.desc())
        .first()
    )
    if not reply:
        raise HTTPException(status_code=404, detail="Reply draft not found.")
    if payload.subject:
        reply.subject = payload.subject
    reply.draft_text = payload.draft_text
    reply.user_approved = payload.user_approved
    db.commit()
    return serialize_case(case_obj, include_full_details=True)


@router.post("/{case_id}/reply/submit-demo")
def submit_reply_demo_mode(
    case_id: str,
    payload: ReplySubmitDemoRequest,
    x_case_token: Optional[str] = Header(None, alias="X-Case-Token"),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    if not payload.user_approved:
        raise HTTPException(
            status_code=400,
            detail="Explicit citizen approval is required before simulated submission.",
        )
    case_obj = _get_case_or_404(db, case_id)
    _assert_case_access(case_obj, current_user, x_case_token)
    reply = (
        db.query(NoticeReply)
        .filter(NoticeReply.case_db_id == case_obj.id)
        .order_by(NoticeReply.id.desc())
        .first()
    )
    if not reply:
        raise HTTPException(status_code=404, detail="Reply draft not found.")

    demo_ref = f"DEMO-PORTAL-{uuid.uuid4().hex[:8].upper()}"
    reply.user_approved = True
    reply.submitted_demo_mode = True
    reply.demo_submission_ref = demo_ref
    reply.submitted_at = datetime.now(timezone.utc)

    add_timeline_event(
        db,
        case_obj.id,
        case_obj.status,
        "Reply Submitted in DEMO MODE (Simulated)",
        f"Citizen approved draft and triggered simulated government portal submission. Demo Ref: {demo_ref}. No external government application was filed.",
        actor_role="citizen",
        actor_name=current_user.full_name if current_user else "Citizen",
    )
    db.commit()

    send_case_sms_notification(
        db,
        case_obj.id,
        case_obj.case_id,
        None,
        f"DEMO MODE: Simulated reply logged ({demo_ref}). Download your PDF to submit at official office.",
        language=case_obj.preferred_language,
    )
    record_audit_log(
        db,
        actor_username=current_user.username if current_user else "citizen_portal",
        actor_role=current_user.role if current_user else "citizen",
        action="SUBMIT_REPLY_DEMO",
        resource_type="case",
        resource_id=case_obj.case_id,
        details=f"Simulated portal submission ref={demo_ref}",
    )
    return {
        "demo_mode": True,
        "label": "DEMO MODE - SIMULATED SUBMISSION",
        "disclaimer": "This is a prototype simulation. No real government portal application was filed.",
        "demo_submission_ref": demo_ref,
        "case": serialize_case(case_obj, include_full_details=True),
    }


@router.get("/{case_id}/reply/pdf")
def download_reply_pdf(
    case_id: str,
    x_case_token: Optional[str] = Header(None, alias="X-Case-Token"),
    case_token: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    case_obj = _get_case_or_404(db, case_id)
    _assert_case_access(case_obj, current_user, x_case_token or case_token)
    reply = (
        db.query(NoticeReply)
        .filter(NoticeReply.case_db_id == case_obj.id)
        .order_by(NoticeReply.id.desc())
        .first()
    )
    if not reply:
        raise HTTPException(status_code=404, detail="Reply draft not found.")
    pdf_bytes = generate_reply_pdf(
        case_id=case_obj.case_id,
        subject=reply.subject,
        draft_text=reply.draft_text,
        demo_mode=True,
        demo_ref=reply.demo_submission_ref,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{case_obj.case_id}_reply_draft.pdf"'
        },
    )


@router.get("/{case_id}/sms")
def get_case_sms(
    case_id: str,
    x_case_token: Optional[str] = Header(None, alias="X-Case-Token"),
    case_token: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    case_obj = _get_case_or_404(db, case_id)
    _assert_case_access(case_obj, current_user, x_case_token or case_token)
    logs = (
        db.query(SmsNotification)
        .filter(SmsNotification.case_db_id == case_obj.id)
        .order_by(SmsNotification.created_at.desc())
        .all()
    )
    return [
        {
            "id": s.id,
            "case_id": s.case_id,
            "recipient_masked": s.recipient_masked,
            "message": s.message,
            "provider_mode": s.provider_mode,
            "delivery_status": s.delivery_status,
            "created_at": s.created_at.isoformat() if s.created_at else None,
        }
        for s in logs
    ]
