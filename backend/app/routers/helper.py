import json
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import NoticeCase, OfflineSyncRecord, User
from app.schemas import HelperReviewRequest
from app.security import record_audit_log, require_roles
from app.services.case_pipeline import add_timeline_event, serialize_case
from app.services.explanation_service import generate_full_explanations
from app.services.sms_service import send_case_sms_notification

router = APIRouter(prefix="/api/helper", tags=["Helper Verification"])


@router.get("/cases")
def list_helper_cases(
    filter_status: str = "all",
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("helper", "admin")),
):
    query = db.query(NoticeCase)
    if filter_status == "pending":
        query = query.filter(
            (NoticeCase.status == "Awaiting Human Verification")
            | (NoticeCase.escalation_triggered == True)
        )
    elif filter_status == "urgent":
        query = query.filter(NoticeCase.priority.in_(["URGENT", "HIGH"]))

    cases = query.order_by(
        NoticeCase.escalation_triggered.desc(),
        NoticeCase.created_at.desc(),
    ).all()
    return [serialize_case(c, include_full_details=False) for c in cases]


@router.get("/cases/{case_id}")
def get_helper_case_detail(
    case_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("helper", "admin")),
):
    case_obj = db.query(NoticeCase).filter(NoticeCase.case_id == case_id).first()
    if not case_obj:
        raise HTTPException(status_code=404, detail="Case not found.")
    return serialize_case(case_obj, include_full_details=True)


def _apply_helper_review(
    db: Session,
    case_obj: NoticeCase,
    payload: HelperReviewRequest,
    helper: User,
) -> dict:
    # Idempotency guard for offline synchronization
    if payload.idempotency_key:
        existing_sync = (
            db.query(OfflineSyncRecord)
            .filter(OfflineSyncRecord.idempotency_key == payload.idempotency_key)
            .first()
        )
        if existing_sync:
            return {
                "already_synced": True,
                "idempotency_key": payload.idempotency_key,
                "case": serialize_case(case_obj, include_full_details=True),
            }

    changes = []
    if payload.corrected_scheme_name:
        case_obj.scheme_name = payload.corrected_scheme_name
        changes.append("scheme_name")
    if payload.corrected_notice_category:
        case_obj.notice_category = payload.corrected_notice_category
        changes.append("notice_category")
    if payload.corrected_reason:
        case_obj.hold_or_rejection_reason = payload.corrected_reason
        changes.append("reason")
    if payload.corrected_recommended_action:
        case_obj.recommended_action = payload.corrected_recommended_action
        changes.append("recommended_action")
    if payload.corrected_deadline_text:
        case_obj.deadline_text = payload.corrected_deadline_text
        changes.append("deadline")
    if payload.corrected_required_documents is not None:
        case_obj.required_documents_json = json.dumps(payload.corrected_required_documents)
        changes.append("required_documents")

    case_obj.human_reviewed = True
    case_obj.reviewer_id = helper.id
    case_obj.helper_comments = payload.helper_comments
    case_obj.review_decision = payload.decision

    if payload.new_status:
        case_obj.status = payload.new_status
    elif payload.decision in {"approved", "corrected"}:
        case_obj.status = "Verification Completed"
    elif payload.decision == "rejected":
        case_obj.status = "Action Required"
    else:
        case_obj.status = "Awaiting Human Verification"

    # Refresh explanations if helper corrected core fields
    if changes:
        analysis_snapshot = {
            "masked_text": case_obj.raw_ocr_text_masked or "",
            "scheme_name": case_obj.scheme_name or "Unconfirmed",
            "notice_category": case_obj.notice_category or "Government Notice",
            "application_number": case_obj.application_number or "Unconfirmed",
            "issuing_department": case_obj.issuing_department or "Government Office",
            "hold_or_rejection_reason": case_obj.hold_or_rejection_reason or "",
            "deadline_text": case_obj.deadline_text or "Not specified in notice",
            "required_documents": json.loads(case_obj.required_documents_json or "[]"),
            "rag_verification_status": case_obj.rule_verification_status or "verified",
            "rag_sources": json.loads(case_obj.rag_sources_json or "[]"),
            "confidence_breakdown": json.loads(case_obj.confidence_json or "{}"),
            "unverified_fields": [],
        }
        updated_expl = generate_full_explanations(
            analysis_snapshot,
            preferred_language=case_obj.preferred_language,
            allow_external_llm=False,
        )
        updated_expl["helper_verified_note"] = payload.helper_comments
        case_obj.explanation_json = json.dumps(updated_expl)

    add_timeline_event(
        db,
        case_obj.id,
        case_obj.status,
        f"Helper Verification: {payload.decision.title()}",
        (
            f"Reviewed by {helper.full_name}. "
            + (f"Updated fields: {', '.join(changes)}. " if changes else "")
            + (f"Comments: {payload.helper_comments}" if payload.helper_comments else "")
        ),
        actor_role=helper.role,
        actor_name=helper.full_name,
    )

    if payload.idempotency_key:
        db.add(
            OfflineSyncRecord(
                idempotency_key=payload.idempotency_key,
                case_id=case_obj.case_id,
                helper_username=helper.username,
                payload_json=payload.model_dump_json(),
            )
        )

    db.commit()
    db.refresh(case_obj)

    if payload.notify_citizen:
        send_case_sms_notification(
            db,
            case_obj.id,
            case_obj.case_id,
            None,
            f"Human helper verified your case ({payload.decision}). Status: {case_obj.status}.",
            language=case_obj.preferred_language,
        )

    record_audit_log(
        db,
        actor_username=helper.username,
        actor_role=helper.role,
        action="HELPER_REVIEW",
        resource_type="case",
        resource_id=case_obj.case_id,
        details=f"decision={payload.decision}; updated={changes}",
    )
    return {
        "already_synced": False,
        "idempotency_key": payload.idempotency_key,
        "case": serialize_case(case_obj, include_full_details=True),
    }


@router.post("/cases/{case_id}/review")
def review_case(
    case_id: str,
    payload: HelperReviewRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("helper", "admin")),
):
    case_obj = db.query(NoticeCase).filter(NoticeCase.case_id == case_id).first()
    if not case_obj:
        raise HTTPException(status_code=404, detail="Case not found.")
    return _apply_helper_review(db, case_obj, payload, current_user)


@router.post("/sync-offline")
def sync_offline_queue(
    items: List[dict],
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("helper", "admin")),
):
    """Idempotent offline helper queue synchronization."""
    results = []
    for item in items:
        cid = item.get("case_id")
        case_obj = db.query(NoticeCase).filter(NoticeCase.case_id == cid).first()
        if not case_obj:
            results.append({"case_id": cid, "status": "not_found"})
            continue
        review_req = HelperReviewRequest(**item["review"])
        res = _apply_helper_review(db, case_obj, review_req, current_user)
        results.append(
            {
                "case_id": cid,
                "status": "already_synced" if res["already_synced"] else "synced",
                "idempotency_key": res["idempotency_key"],
            }
        )
    return {"synced_count": len(results), "results": results}
