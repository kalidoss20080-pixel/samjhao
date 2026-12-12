from collections import Counter
import json
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import NoticeCase

router = APIRouter(prefix="/api/analytics", tags=["Analytics"])


@router.get("/summary")
def get_analytics_summary(db: Session = Depends(get_db)):
    cases = db.query(NoticeCase).all()
    total = len(cases)
    if total == 0:
        return {
            "total_cases": 0,
            "processed_successfully": 0,
            "awaiting_verification": 0,
            "resolved": 0,
            "avg_processing_time_ms": 0.0,
            "ocr_failure_rate": 0.0,
            "human_escalation_rate": 0.0,
            "category_distribution": [],
            "language_distribution": [],
            "deadline_alerts": {"urgent": 0, "overdue": 0, "conflict": 0},
        }

    awaiting = sum(1 for c in cases if c.status == "Awaiting Human Verification")
    resolved = sum(1 for c in cases if c.status == "Resolved")
    processed_ok = sum(
        1
        for c in cases
        if c.status in {"AI Analysis Completed", "Action Required", "Verification Completed", "Resolved"}
    )
    escalated = sum(1 for c in cases if c.escalation_triggered)

    low_ocr = 0
    for c in cases:
        conf = json.loads(c.confidence_json or "{}")
        if conf.get("ocr_extraction", 1.0) < settings.ocr_confidence_threshold:
            low_ocr += 1

    avg_ms = round(sum(c.processing_time_ms or 0.0 for c in cases) / total, 1)

    cat_counts = Counter((c.notice_category or "Unclassified") for c in cases)
    lang_map = {"ta": "Tamil", "hi": "Hindi", "or": "Odia", "en": "English"}
    lang_counts = Counter(lang_map.get(c.preferred_language, c.preferred_language) for c in cases)

    urgent_deadlines = sum(1 for c in cases if c.deadline_status == "urgent")
    overdue_deadlines = sum(1 for c in cases if c.deadline_status == "overdue")
    conflict_deadlines = sum(1 for c in cases if c.deadline_status == "conflict")

    return {
        "total_cases": total,
        "processed_successfully": processed_ok,
        "awaiting_verification": awaiting,
        "resolved": resolved,
        "avg_processing_time_ms": avg_ms,
        "ocr_failure_rate": round((low_ocr / total) * 100.0, 1),
        "human_escalation_rate": round((escalated / total) * 100.0, 1),
        "category_distribution": [
            {"name": k, "count": v} for k, v in cat_counts.most_common()
        ],
        "language_distribution": [
            {"name": k, "count": v} for k, v in lang_counts.most_common()
        ],
        "deadline_alerts": {
            "urgent": urgent_deadlines,
            "overdue": overdue_deadlines,
            "conflict": conflict_deadlines,
        },
    }
