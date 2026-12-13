from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import AuditLog, SystemSetting, User
from app.schemas import SettingUpdateRequest
from app.security import record_audit_log, require_roles
from app.services.case_pipeline import purge_expired_files
from app.services.rag_service import get_rag_engine

router = APIRouter(prefix="/api/admin", tags=["Admin & Privacy Governance"])


@router.get("/public-config")
def get_public_system_info(db: Session = Depends(get_db)):
    rag = get_rag_engine()
    retention_setting = (
        db.query(SystemSetting).filter(SystemSetting.key == "file_retention_days").first()
    )
    return {
        "app_name": settings.app_name,
        "file_retention_days": int(retention_setting.value) if retention_setting else settings.file_retention_days,
        "storage_provider": settings.cloud_storage_provider,
        "ocr_engine": settings.ocr_engine,
        "rag_embedding_backend": rag.embedding_backend,
        "rag_rule_count": len(rag.rules),
        "external_llm_configured": bool(settings.llm_api_key),
        "sms_provider_mode": "TWILIO" if settings.twilio_account_sid else "SIMULATED",
    }


@router.get("/settings")
def list_settings(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "helper")),
):
    rows = db.query(SystemSetting).order_by(SystemSetting.key).all()
    return [
        {
            "key": r.key,
            "value": r.value,
            "description": r.description,
            "updated_by": r.updated_by,
            "updated_at": r.updated_at.isoformat() if r.updated_at else None,
        }
        for r in rows
    ]


def _validate_setting_value(key: str, value: str) -> str:
    val = (value or "").strip()
    if key == "file_retention_days":
        try:
            days = int(val)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="file_retention_days must be an integer between 1 and 90.") from exc
        if days < 1 or days > 90:
            raise HTTPException(status_code=400, detail="file_retention_days must be between 1 and 90.")
        return str(days)
    if key == "ocr_confidence_threshold":
        try:
            thresh = float(val)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="ocr_confidence_threshold must be a decimal between 0.1 and 0.99.") from exc
        if thresh < 0.1 or thresh > 0.99:
            raise HTTPException(status_code=400, detail="ocr_confidence_threshold must be between 0.1 and 0.99.")
        return str(thresh)
    if key == "rag_similarity_threshold":
        try:
            thresh = float(val)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="rag_similarity_threshold must be a decimal between 0.05 and 0.95.") from exc
        if thresh < 0.05 or thresh > 0.95:
            raise HTTPException(status_code=400, detail="rag_similarity_threshold must be between 0.05 and 0.95.")
        return str(thresh)
    if not val:
        raise HTTPException(status_code=400, detail="Setting value cannot be empty.")
    return val


@router.put("/settings/{key}")
def update_setting(
    key: str,
    payload: SettingUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    validated_val = _validate_setting_value(key, payload.value)
    row = db.query(SystemSetting).filter(SystemSetting.key == key).first()
    if not row:
        row = SystemSetting(
            key=key,
            value=validated_val,
            description=payload.description or "",
            updated_by=current_user.username,
        )
        db.add(row)
    else:
        row.value = validated_val
        if payload.description is not None:
            row.description = payload.description
        row.updated_by = current_user.username
    db.commit()
    record_audit_log(
        db,
        actor_username=current_user.username,
        actor_role=current_user.role,
        action="UPDATE_SETTING",
        resource_type="setting",
        resource_id=key,
        details=f"Updated {key}={validated_val}",
    )
    return {"key": row.key, "value": row.value, "updated_by": row.updated_by}


@router.post("/purge-expired")
def trigger_retention_purge(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    purged = purge_expired_files(db, actor_username=current_user.username)
    return {"purged_files": purged}


@router.get("/audit-logs")
def get_audit_logs(
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "helper")),
):
    safe_limit = max(1, min(limit, 500))
    logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(safe_limit).all()
    return [
        {
            "id": l.id,
            "actor_username": l.actor_username,
            "actor_role": l.actor_role,
            "action": l.action,
            "resource_type": l.resource_type,
            "resource_id": l.resource_id,
            "details_masked": l.details_masked,
            "created_at": l.created_at.isoformat() if l.created_at else None,
        }
        for l in logs
    ]


@router.get("/rag-sources")
def get_rag_knowledge_base():
    rag = get_rag_engine()
    items = []
    for r in rag.rules:
        outdated, age_days = rag._is_outdated(r.get("published_date", ""))
        items.append(
            {
                "rule_id": r["rule_id"],
                "scheme_name": r["scheme_name"],
                "issuing_department": r["issuing_department"],
                "source_name": r["source_name"],
                "official_url": r["official_url"],
                "published_date": r["published_date"],
                "is_outdated": outdated,
                "age_days": age_days,
                "required_documents": r["required_documents"],
            }
        )
    return {"embedding_backend": rag.embedding_backend, "sources": items}
