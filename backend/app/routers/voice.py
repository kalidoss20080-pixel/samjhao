import json
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import NoticeCase
from app.schemas import VoiceQueryRequest
from app.services.explanation_service import answer_voice_question

router = APIRouter(prefix="/api/voice", tags=["Multilingual Voice Assistant"])


@router.get("/config")
def get_voice_config():
    bhashini_ready = bool(settings.bhashini_api_key and settings.bhashini_user_id)
    return {
        "speech_provider": "bhashini" if bhashini_ready else "browser_webspeech_plus_local",
        "bhashini_configured": bhashini_ready,
        "supported_languages": [
            {"code": "ta", "label": "Tamil (தமிழ்)", "bcp47": "ta-IN"},
            {"code": "hi", "label": "Hindi (हिन्दी)", "bcp47": "hi-IN"},
            {"code": "or", "label": "Odia (ଓଡ଼ିଆ)", "bcp47": "or-IN"},
            {"code": "en", "label": "English", "bcp47": "en-IN"},
        ],
        "typed_fallback_available": True,
    }


@router.post("/ask")
def ask_voice_assistant(payload: VoiceQueryRequest, db: Session = Depends(get_db)):
    case_data = None
    if payload.case_id:
        case_obj = db.query(NoticeCase).filter(NoticeCase.case_id == payload.case_id).first()
        if case_obj:
            case_data = {
                "case_id": case_obj.case_id,
                "scheme_name": case_obj.scheme_name,
                "application_number": case_obj.application_number,
                "issuing_department": case_obj.issuing_department,
                "hold_or_rejection_reason": case_obj.hold_or_rejection_reason,
                "deadline_text": case_obj.deadline_text,
                "required_documents": json.loads(case_obj.required_documents_json or "[]"),
                "rule_verification_status": case_obj.rule_verification_status,
                "rag_sources": json.loads(case_obj.rag_sources_json or "[]"),
            }

    return answer_voice_question(
        question=payload.question,
        language=payload.language,
        case_data=case_data,
    )
