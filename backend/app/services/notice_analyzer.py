from datetime import datetime, timezone
import re
from typing import Any

from dateutil import parser as date_parser

from app.config import settings
from app.security import mask_sensitive_text
from app.services.rag_service import get_rag_engine


CATEGORY_PATTERNS = [
    (
        "Pension Payment Hold",
        [
            "pension", "old age", "widow", "nsap", "ignoaps", "jeevan pramaan", "life certificate", "oap",
            "ஓய்வூதியம்", "पेंशन", "ପେନସନ",
        ],
    ),
    (
        "Scholarship Rejection / Defect Notice",
        [
            "scholarship", "nsp", "bonafide", "marksheet", "nodal officer", "defective", "otr", "tuition",
            "உதவித்தொகை", "छात्रवृत्ति", "ଛାତ୍ରବୃତ୍ତି",
        ],
    ),
    (
        "Farmer Benefit Hold (PM-KISAN)",
        [
            "pm-kisan", "pmkisan", "kisan", "land seeding", "farmer", "installment",
            "விவசாயி", "किसान", "କୃଷକ",
        ],
    ),
    (
        "Ration Card / PDS Suspension Notice",
        [
            "ration", "nfsa", "pds", "fair price shop", "smart card", "civil supplies",
            "ரேஷன்", "राशन", "ରାସନ",
        ],
    ),
    (
        "Wage Payment Hold (MGNREGA)",
        [
            "mgnrega", "nrega", "job card", "abps", "wage", "gram panchayat",
            "मनरेगा", "ମନରେଗା",
        ],
    ),
]

REASON_PATTERNS = [
    ("Pending e-KYC Verification", ["e-kyc", "ekyc", "kyc pending", "pending kyc", "biometric verification", "re-kyc"]),
    ("Missing or Expired Life Certificate (Jeevan Pramaan)", ["life certificate", "jeevan pramaan", "annual verification"]),
    ("Aadhaar / NPCI Bank Account Seeding Issue", ["npci", "dbt", "aadhaar seeding", "not seeded", "bank mapping", "abps"]),
    ("Missing or Defective Supporting Documents", ["defective", "missing document", "income certificate", "bonafide", "mismatch", "incomplete"]),
    ("Land Record Verification Pending", ["land seeding", "patta", "chitta", "khatauni", "land record"]),
]


def detect_language(text: str) -> str:
    if not text:
        return "unknown"
    tamil_chars = len(re.findall(r"[\u0B80-\u0BFF]", text))
    hindi_chars = len(re.findall(r"[\u0900-\u097F]", text))
    odia_chars = len(re.findall(r"[\u0B00-\u0B7F]", text))
    latin_chars = len(re.findall(r"[A-Za-z]", text))

    counts = {
        "Tamil": tamil_chars,
        "Hindi": hindi_chars,
        "Odia": odia_chars,
        "English": latin_chars,
    }
    best_lang, best_count = max(counts.items(), key=lambda x: x[1])
    if best_count == 0:
        return "unknown"
    # Mixed script detection
    significant = [k for k, v in counts.items() if v >= 10]
    if len(significant) > 1:
        return f"{best_lang} (Mixed: {', '.join(significant)})"
    return best_lang


def _extract_entities(masked_text: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in masked_text.splitlines() if ln.strip()]

    # Application / Reference / Pension ID (word-boundary safe + must contain at least one digit)
    ref_match = re.search(
        r"(?i:\b(?:ref(?:erence)?|app(?:lication)?|pension|beneficiary|reg(?:istration)?|case|id|can)\s*(?:no\.?|number|id)?\s*[:#-]?\s*)((?=[A-Z0-9/-]*\d)[A-Z0-9][A-Z0-9/-]{3,24})\b",
        masked_text,
    )
    application_number = ref_match.group(1).strip() if ref_match else None

    # Beneficiary Name (case-insensitive prefix only; captured name must be Title Case)
    name_match = re.search(
        r"(?i:\b(?:beneficiary\s*name|applicant\s*name|name\s*of\s*beneficiary|dear|shri|smt|mr\.?|mrs\.?|ms\.?)\s*[:,-]?\s*)([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,3})\b",
        masked_text,
    )
    beneficiary_name = None
    if name_match:
        candidate = name_match.group(1).strip()
        if candidate.lower() not in {
            "beneficiary", "citizen", "sir", "madam", "pension",
            "applicant", "notice", "official", "government",
        }:
            beneficiary_name = candidate

    # Issuing department
    dept_match = re.search(
        r"(?i)((?:department|ministry|directorate|office|collectorate|taluk|tahsildar|welfare|panchayat|municipal)[^\n,;.]{3,80})",
        masked_text,
    )
    issuing_department = dept_match.group(1).strip() if dept_match else None

    # Dates & Deadlines
    date_candidates = re.findall(
        r"\b(?:\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}-\d{2}-\d{2}|\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{2,4})\b",
        masked_text,
        flags=re.IGNORECASE,
    )

    important_dates = []
    parsed_deadlines: list[tuple[str, datetime]] = []

    for ln in lines:
        ln_dates = re.findall(
            r"\b(?:\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}-\d{2}-\d{2}|\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{2,4})\b",
            ln,
            flags=re.IGNORECASE,
        )
        for d_str in ln_dates:
            try:
                parsed = date_parser.parse(d_str, dayfirst=True)
                if parsed.tzinfo is None:
                    parsed = parsed.replace(tzinfo=timezone.utc)
                is_deadline_line = bool(
                    re.search(
                        r"(?i)(last\s*date|deadline|due\s*date|before|within|on\s*or\s*before|submit\s*by|valid\s*till|cutoff|cut-off)",
                        ln,
                    )
                )
                important_dates.append(
                    {
                        "raw": d_str,
                        "iso": parsed.strftime("%Y-%m-%d"),
                        "context": ln[:140],
                        "is_deadline": is_deadline_line,
                    }
                )
                if is_deadline_line:
                    parsed_deadlines.append((d_str, parsed))
            except Exception:
                continue

    # Detect conflicting deadlines
    unique_deadline_isos = {dt.strftime("%Y-%m-%d") for _, dt in parsed_deadlines}
    deadline_conflict = len(unique_deadline_isos) > 1
    deadline_date = None
    deadline_text = None
    deadline_status = "not_specified"

    if parsed_deadlines:
        if deadline_conflict:
            # Keep earliest as warning reference, mark conflict
            parsed_deadlines.sort(key=lambda x: x[1])
            deadline_text = f"Conflicting dates detected ({', '.join(sorted(unique_deadline_isos))})"
            deadline_date = parsed_deadlines[0][1]
            deadline_status = "conflict"
        else:
            deadline_raw, deadline_dt = parsed_deadlines[0]
            deadline_date = deadline_dt
            deadline_text = deadline_dt.strftime("%d %b %Y")
            days_left = (deadline_dt - datetime.now(timezone.utc)).days
            if days_left < 0:
                deadline_status = "overdue"
            elif days_left <= 7:
                deadline_status = "urgent"
            else:
                deadline_status = "upcoming"
    elif date_candidates:
        # Dates exist in notice, e.g. notice issue date, but no explicit deadline
        deadline_text = None
        deadline_status = "not_specified"

    # Extract notice-mentioned documents
    doc_keywords = [
        ("Aadhaar Card", ["aadhaar", "aadhar", "uid"]),
        ("Bank Passbook", ["passbook", "bank account", "bank details"]),
        ("Life Certificate (Jeevan Pramaan)", ["life certificate", "jeevan pramaan"]),
        ("Income Certificate", ["income certificate"]),
        ("Bonafide Certificate", ["bonafide"]),
        ("Ration Card", ["ration card", "smart card"]),
        ("Pension Book / Sanction Order", ["pension book", "sanction order", "ppo"]),
        ("Land Record (Patta/Chitta)", ["patta", "chitta", "khatauni", "land record"]),
        ("MGNREGA Job Card", ["job card"]),
    ]
    mentioned_docs = []
    lower_text = masked_text.lower()
    for label, kws in doc_keywords:
        if any(k in lower_text for k in kws):
            mentioned_docs.append(label)

    return {
        "application_number": application_number,
        "beneficiary_name": beneficiary_name,
        "issuing_department": issuing_department,
        "important_dates": important_dates,
        "deadline_date": deadline_date,
        "deadline_text": deadline_text,
        "deadline_status": deadline_status,
        "deadline_conflict": deadline_conflict,
        "mentioned_documents": mentioned_docs,
    }


def _classify_notice(text: str) -> tuple[str, float, str]:
    lower = text.lower()
    best_cat = "Unclassified Government Notice"
    best_hits = 0
    for category, keywords in CATEGORY_PATTERNS:
        hits = sum(1 for kw in keywords if kw in lower)
        if hits > best_hits:
            best_hits = hits
            best_cat = category

    # Classification confidence heuristic
    if best_hits >= 3:
        cls_conf = 0.91
    elif best_hits == 2:
        cls_conf = 0.80
    elif best_hits == 1:
        cls_conf = 0.64
    else:
        cls_conf = 0.30

    # Reason detection
    reason = "Action or verification required as stated in notice"
    for r_label, r_kws in REASON_PATTERNS:
        if any(kw in lower for kw in r_kws):
            reason = r_label
            break
    else:
        if "hold" in lower or "stopped" in lower or "suspended" in lower:
            reason = "Payment or benefit placed on temporary hold (specific code unconfirmed)"
        elif "reject" in lower or "defective" in lower:
            reason = "Application marked defective or rejected (review exact remarks)"

    return best_cat, cls_conf, reason


def analyze_notice(
    raw_text: str,
    ocr_confidence: float,
    ocr_engine: str,
    request_human_help: bool = False,
) -> dict[str, Any]:
    """Runs the full 11-step SAMJHAO Notice Understanding & RAG Verification pipeline."""
    # Step 1: Privacy masking BEFORE downstream reasoning/storage
    masked_text, pii_counts = mask_sensitive_text(raw_text or "")

    # Check if extraction actually yielded readable text (never pretend an empty/garbled file was understood)
    readable_chars = len(re.findall(r"[A-Za-z0-9\u0900-\u097F\u0B00-\u0B7F\u0B80-\u0BFF]", masked_text))
    ocr_unreadable = readable_chars < 15

    # Step 2: Language detection
    detected_language = detect_language(masked_text)

    if ocr_unreadable:
        confidence_breakdown = {
            "ocr_extraction": round(min(float(ocr_confidence), 0.25), 3),
            "notice_classification": 0.0,
            "scheme_identification": 0.0,
            "rule_matching": 0.0,
            "scoring_note": "OCR could not extract sufficient readable text from the uploaded file; automated rule matching was skipped to avoid fabricated guidance.",
        }
        escalation_reasons = [
            "Uploaded document text could not be extracted reliably (blank, blurry, or unsupported scan). Please upload a clearer photo/digital PDF or await Human Helper review."
        ]
        if request_human_help:
            escalation_reasons.append("Citizen explicitly requested human helper assistance.")
        return {
            "masked_text": masked_text,
            "pii_masking_summary": pii_counts,
            "ocr_engine_used": ocr_engine,
            "ocr_unreadable": True,
            "detected_language": detected_language,
            "scheme_name": "Unconfirmed Scheme",
            "notice_category": "Unreadable / Unclear Notice",
            "beneficiary_name": "Unconfirmed",
            "application_number": "Unconfirmed",
            "issuing_department": "Unconfirmed Issuing Department",
            "hold_or_rejection_reason": "Text could not be extracted reliably from this document.",
            "important_dates": [],
            "deadline_date": None,
            "deadline_text": "Not specified in notice",
            "deadline_status": "not_specified",
            "required_documents": [],
            "recommended_action": "Upload a clearer, well-lit image or digital PDF, or wait for a verified human helper to inspect the document.",
            "confidence_breakdown": confidence_breakdown,
            "escalation_triggered": True,
            "escalation_reasons": escalation_reasons,
            "priority": "HIGH",
            "rag_verification_status": "unavailable",
            "rag_message": "Official rule verification skipped because document text could not be read reliably.",
            "rag_sources": [],
            "rag_embedding_backend": get_rag_engine().embedding_backend,
            "unverified_fields": [
                "Entire Notice Content (OCR extraction failed or unreadable)",
                "Scheme & Issuing Department (unconfirmed)",
                "Official Rule Verification (unavailable)",
            ],
        }

    # Step 3: Classification & reason extraction
    notice_category, cls_conf, detected_reason = _classify_notice(masked_text)

    # Step 4: Entity extraction
    entities = _extract_entities(masked_text)

    # Step 5: Official Government Rule RAG retrieval
    rag_engine = get_rag_engine()
    rag_result = rag_engine.retrieve(masked_text, top_k=3)
    matched_rules = rag_result.get("matched_rules", [])
    top_rule = matched_rules[0] if matched_rules else None

    if top_rule:
        scheme_name = top_rule["scheme_name"]
        scheme_conf = min(0.96, round(top_rule["match_score"], 3))
        rule_conf = min(0.95, round(top_rule["vector_similarity"] * 0.6 + top_rule["match_score"] * 0.4, 3))
        issuing_department = entities["issuing_department"] or top_rule["issuing_department"]
        verified_docs = list(
            dict.fromkeys(top_rule.get("required_documents", []) + entities["mentioned_documents"])
        )
        recommended_action = (
            f"Visit {top_rule['official_contact_office']} or check {top_rule['official_url']} "
            f"to resolve: {detected_reason}."
        )
    else:
        scheme_name = "Unconfirmed Scheme"
        scheme_conf = 0.25
        rule_conf = round(rag_result.get("top_score", 0.15), 3)
        issuing_department = entities["issuing_department"] or "Unconfirmed Issuing Department"
        verified_docs = entities["mentioned_documents"]
        recommended_action = (
            "Official rule verification is unavailable. Please contact a government office or verified helper."
        )

    # Combine OCR + reasoning confidence clearly (heuristic reliability scores, not calibrated LLM probabilities)
    confidence_breakdown = {
        "ocr_extraction": round(float(ocr_confidence), 3),
        "notice_classification": round(float(cls_conf), 3),
        "scheme_identification": round(float(scheme_conf), 3),
        "rule_matching": round(float(rule_conf), 3),
        "scoring_note": "Deterministic reliability scores derived from OCR token probabilities, entity coverage, and FAISS vector similarity (not calibrated LLM probabilities).",
    }

    # Step 6: Escalation rules (Human-in-the-Loop)
    escalation_reasons = []
    if ocr_confidence < settings.ocr_confidence_threshold:
        escalation_reasons.append(
            f"Low OCR extraction confidence ({ocr_confidence:.0%} < {settings.ocr_confidence_threshold:.0%}). Please upload a clearer image or await helper review."
        )
    if scheme_conf < 0.55 or scheme_name == "Unconfirmed Scheme":
        escalation_reasons.append("Applicable government scheme could not be confirmed with high confidence.")
    if rag_result["verification_status"] == "unavailable":
        escalation_reasons.append("Official government rule verification unavailable in curated knowledge base.")
    elif rag_result["verification_status"] == "outdated_source":
        escalation_reasons.append("Matched official source is outdated (>24 months old) and needs human verification.")
    if entities["deadline_conflict"]:
        escalation_reasons.append("Conflicting dates/deadlines detected in the notice.")
    if cls_conf < 0.55:
        escalation_reasons.append("Notice category or recommended action is uncertain.")
    if request_human_help:
        escalation_reasons.append("Citizen explicitly requested human helper assistance.")

    escalation_triggered = len(escalation_reasons) > 0

    # Priority calculation
    if entities["deadline_status"] in {"overdue", "urgent", "conflict"}:
        priority = "URGENT"
    elif escalation_triggered:
        priority = "HIGH"
    elif "Hold" in notice_category or "Rejection" in notice_category:
        priority = "MEDIUM"
    else:
        priority = "LOW"

    # Unverified fields tracking (never invent missing data!)
    unverified_fields = []
    if not entities["application_number"]:
        unverified_fields.append("Application / Reference Number (unconfirmed in notice)")
    if not entities["beneficiary_name"]:
        unverified_fields.append("Beneficiary Name (not explicitly detected)")
    if not entities["deadline_text"]:
        unverified_fields.append("Last Date / Deadline (not stated in notice)")
    if not entities["issuing_department"] and not top_rule:
        unverified_fields.append("Issuing Department (unconfirmed)")
    if rag_result["verification_status"] != "verified":
        unverified_fields.append("Official Rule Verification (" + rag_result["verification_status"] + ")")

    return {
        "masked_text": masked_text,
        "pii_masking_summary": pii_counts,
        "ocr_engine_used": ocr_engine,
        "ocr_unreadable": False,
        "detected_language": detected_language,
        "scheme_name": scheme_name,
        "notice_category": notice_category,
        "beneficiary_name": entities["beneficiary_name"] or "Unconfirmed",
        "application_number": entities["application_number"] or "Unconfirmed",
        "issuing_department": issuing_department,
        "hold_or_rejection_reason": detected_reason,
        "important_dates": entities["important_dates"],
        "deadline_date": entities["deadline_date"],
        "deadline_text": entities["deadline_text"] or "Not specified in notice",
        "deadline_status": entities["deadline_status"],
        "required_documents": verified_docs,
        "recommended_action": recommended_action,
        "confidence_breakdown": confidence_breakdown,
        "escalation_triggered": escalation_triggered,
        "escalation_reasons": escalation_reasons,
        "priority": priority,
        "rag_verification_status": rag_result["verification_status"],
        "rag_message": rag_result["message"],
        "rag_sources": matched_rules,
        "rag_embedding_backend": rag_result["embedding_backend"],
        "unverified_fields": unverified_fields,
    }
