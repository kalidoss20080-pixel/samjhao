from pathlib import Path
import sys
import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import Settings
from app.main import app
from app.security import create_case_access_token, mask_sensitive_text, verify_case_access_token
from app.services.rag_service import UNAVAILABLE_MESSAGE, get_rag_engine
from app.services.seed_service import ensure_sample_notice_images


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_health_and_docs(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    docs = client.get("/docs")
    assert docs.status_code == 200


def test_pii_masking():
    raw = "Aadhaar 4512 8890 3314, Bank A/C: 309912345678, PAN ABCDE1234F, Phone 9876543210"
    masked, counts = mask_sensitive_text(raw)
    assert "4512 8890 3314" not in masked
    assert "XXXX-XXXX-3314" in masked
    assert "309912345678" not in masked
    assert "ABCDE1234F" not in masked
    assert "9876543210" not in masked
    assert counts["aadhaar_masked"] >= 1
    assert counts["bank_masked"] >= 1


def test_rag_retrieval_verified_and_unavailable():
    rag = get_rag_engine()
    res_pension = rag.retrieve("Your pension payment has been placed on hold due to pending e-KYC verification.")
    assert res_pension["verification_status"] == "verified"
    assert len(res_pension["matched_rules"]) >= 1
    assert "nsap.nic.in" in res_pension["matched_rules"][0]["official_url"]

    res_unknown = rag.retrieve("Random private shopping invoice for bicycle tire repair xyz123.")
    assert res_unknown["verification_status"] == "unavailable"
    assert res_unknown["message"] == UNAVAILABLE_MESSAGE


def test_consent_required_before_processing(client):
    r = client.post(
        "/api/cases/text",
        json={
            "notice_text": "Your pension payment is on hold due to e-KYC pending.",
            "preferred_language": "ta",
            "consent_given": False,
        },
    )
    assert r.status_code == 400


def test_full_demo_workflow_and_helper_review(client):
    # 1. Submit notice in Tamil
    r = client.post(
        "/api/cases/text",
        json={
            "notice_text": (
                "NSAP Pension Notice Ref: NSAP-2026-9910. Beneficiary Name: Murugan K. "
                "Your pension payment has been placed on hold due to pending e-KYC verification. "
                "Aadhaar 1234 5678 9012. Complete before 28 Dec 2026."
            ),
            "preferred_language": "ta",
            "source_type": "sms",
            "consent_given": True,
            "request_human_help": True,
        },
    )
    assert r.status_code == 200
    data = r.json()
    case_id = data["case_id"]
    assert case_id.startswith("SAM-")
    assert "1234 5678 9012" not in data["raw_ocr_text_masked"]
    assert data["escalation_triggered"] is True
    assert data["status"] == "Awaiting Human Verification"
    assert len(data["explanations"]["local_languages"]["ta"]["sections"]) == 7
    assert len(data["action_plan"]) >= 3

    # 2. Toggle action step
    step_id = data["action_plan"][0]["id"]
    t_res = client.patch(f"/api/cases/{case_id}/actions/{step_id}", json={"completed": True})
    assert t_res.status_code == 200
    assert t_res.json()["action_plan"][0]["completed"] is True

    # 3. Download reply PDF & submit demo mode
    pdf_res = client.get(f"/api/cases/{case_id}/reply/pdf")
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content[:4] == b"%PDF"

    demo_res = client.post(
        f"/api/cases/{case_id}/reply/submit-demo",
        json={"user_approved": True},
    )
    assert demo_res.status_code == 200
    assert demo_res.json()["demo_mode"] is True

    # 4. Citizen role cannot access helper dashboard
    cit_login = client.post("/api/auth/login", json={"username": "citizen", "password": "Citizen@123"})
    cit_token = cit_login.json()["access_token"]
    forbidden = client.get(
        "/api/helper/cases",
        headers={"Authorization": f"Bearer {cit_token}"},
    )
    assert forbidden.status_code == 403

    # 5. Helper logs in and approves/corrects case with idempotency key
    help_login = client.post("/api/auth/login", json={"username": "helper", "password": "Helper@123"})
    assert help_login.status_code == 200
    help_token = help_login.json()["access_token"]

    review_res = client.post(
        f"/api/helper/cases/{case_id}/review",
        headers={"Authorization": f"Bearer {help_token}"},
        json={
            "decision": "approved",
            "helper_comments": "Verified pension e-KYC instructions and official NSAP citation.",
            "notify_citizen": True,
            "idempotency_key": f"idem-{case_id}-1",
        },
    )
    assert review_res.status_code == 200
    assert review_res.json()["case"]["status"] == "Verification Completed"
    assert review_res.json()["case"]["human_reviewed"] is True

    # Duplicate offline sync check
    dup_res = client.post(
        f"/api/helper/cases/{case_id}/review",
        headers={"Authorization": f"Bearer {help_token}"},
        json={
            "decision": "approved",
            "helper_comments": "Duplicate sync",
            "idempotency_key": f"idem-{case_id}-1",
        },
    )
    assert dup_res.status_code == 200
    assert dup_res.json()["already_synced"] is True

    # 6. Case tracking & simulated SMS
    track = client.get(f"/api/cases/track/{case_id}")
    assert track.status_code == 200
    assert len(track.json()["timeline"]) >= 4
    assert len(track.json()["sms_notifications"]) >= 1

    # 7. Voice assistant query
    v_res = client.post(
        "/api/voice/ask",
        json={"case_id": case_id, "question": "Why was my pension stopped?", "language": "ta"},
    )
    assert v_res.status_code == 200
    assert v_res.json()["grounded_in_case"] is True

    # 8. Analytics summary
    an_res = client.get("/api/analytics/summary")
    assert an_res.status_code == 200
    assert an_res.json()["total_cases"] >= 1


def test_real_image_ocr_upload_and_delete(client):
    img_path = ensure_sample_notice_images()
    with open(img_path, "rb") as f:
        r = client.post(
            "/api/cases/upload",
            data={
                "preferred_language": "ta",
                "source_type": "upload",
                "consent_given": "true",
            },
            files={"file": ("synthetic_pension_hold_notice.png", f, "image/png")},
        )
    assert r.status_code == 200
    body = r.json()
    assert "easyocr" in body["ocr_engine_used"] or "tesseract" in body["ocr_engine_used"]
    assert body["has_uploaded_file"] is True
    assert "4512 8890 3314" not in (body["raw_ocr_text_masked"] or "")

    # User-requested immediate deletion of uploaded file
    del_res = client.delete(f"/api/cases/{body['case_id']}/document")
    assert del_res.status_code == 200
    after = client.get(f"/api/cases/{body['case_id']}").json()
    assert after["file_deleted"] is True
    assert after["has_uploaded_file"] is False


def test_citizen_registration_and_case_isolation(client):
    import uuid

    u1 = f"cit_{uuid.uuid4().hex[:6]}"
    u2 = f"cit_{uuid.uuid4().hex[:6]}"

    r1 = client.post(
        "/api/auth/register",
        json={
            "username": u1,
            "email": f"{u1}@example.com",
            "full_name": "Citizen One",
            "password": "Password123!",
            "preferred_language": "ta",
        },
    )
    assert r1.status_code == 200
    tok1 = r1.json()["access_token"]

    r2 = client.post(
        "/api/auth/register",
        json={
            "username": u2,
            "email": f"{u2}@example.com",
            "full_name": "Citizen Two",
            "password": "Password123!",
            "preferred_language": "hi",
        },
    )
    assert r2.status_code == 200
    tok2 = r2.json()["access_token"]

    # Citizen 1 submits a private notice
    c_res = client.post(
        "/api/cases/text",
        headers={"Authorization": f"Bearer {tok1}"},
        json={
            "notice_text": "NSAP pension payment held due to pending e-KYC verification.",
            "preferred_language": "ta",
            "consent_given": True,
        },
    )
    assert c_res.status_code == 200
    cid = c_res.json()["case_id"]

    # Citizen 2 cannot read Citizen 1's case
    forbidden = client.get(
        f"/api/cases/{cid}",
        headers={"Authorization": f"Bearer {tok2}"},
    )
    assert forbidden.status_code == 403

    # Unauthenticated cannot read Citizen 1's case
    anon = client.get(f"/api/cases/{cid}")
    assert anon.status_code == 403


def test_production_guards_and_guest_case_token():
    token = create_case_access_token("SAM-2026-0099")
    assert verify_case_access_token("SAM-2026-0099", token) is True
    assert verify_case_access_token("SAM-2026-0099", "wrong-token") is False

    prod_bad = Settings(app_env="production")
    with pytest.raises(RuntimeError):
        prod_bad.validate_production_settings()


def test_rag_substring_trap_and_indic_matching():
    rag = get_rag_engine()
    trap = rag.retrieve("Your private gym membership was cancelled after 5 days because you cannot attend.")
    assert trap["verification_status"] == "unavailable"
    assert trap["matched_rules"] == []

    tamil = rag.retrieve("உங்கள் முதியோர் ஓய்வூதியம் e-KYC சரிபார்ப்பு நிலுவையில் உள்ளது.")
    assert tamil["verification_status"] == "verified"
    assert tamil["matched_rules"][0]["rule_id"] == "NSAP-PENSION-EKYC-2026"


def test_entity_extraction_avoids_false_positives():
    from app.services.notice_analyzer import analyze_notice

    res = analyze_notice(
        raw_text="Dear sir, the candidate application is valid for review under local circular.",
        ocr_confidence=0.92,
        ocr_engine="direct_text_manual",
    )
    assert res["application_number"] == "Unconfirmed"
    assert res["beneficiary_name"] == "Unconfirmed"


def test_blank_and_corrupt_uploads_handled_safely(client, tmp_path):
    from PIL import Image

    # 1. Blank image must not fabricate scheme details
    blank_path = tmp_path / "blank.png"
    Image.new("RGB", (400, 200), color=(255, 255, 255)).save(blank_path)
    with open(blank_path, "rb") as f:
        r_blank = client.post(
            "/api/cases/upload",
            data={"preferred_language": "en", "source_type": "upload", "consent_given": "true"},
            files={"file": ("blank.png", f, "image/png")},
        )
    assert r_blank.status_code == 200
    body = r_blank.json()
    assert body["notice_category"] == "Unreadable / Unclear Notice"
    assert body["scheme_name"] == "Unconfirmed Scheme"
    assert body["rule_verification_status"] == "unavailable"
    assert body["escalation_triggered"] is True
    assert "could not reliably read text" in body["explanations"]["simplified_english"]["sections"][0]["content"]

    # 2. Corrupt image returns 422 cleanly (not 500)
    r_corrupt = client.post(
        "/api/cases/upload",
        data={"preferred_language": "en", "source_type": "upload", "consent_given": "true"},
        files={"file": ("corrupt.png", b"not-a-real-png-file", "image/png")},
    )
    assert r_corrupt.status_code == 422

    # 3. Corrupt PDF returns 422 cleanly (not 500)
    r_pdf = client.post(
        "/api/cases/upload",
        data={"preferred_language": "en", "source_type": "upload", "consent_given": "true"},
        files={"file": ("bad.pdf", b"%PDF-corrupt-bytes", "application/pdf")},
    )
    assert r_pdf.status_code == 422


def test_security_sms_isolation_and_admin_validation(client):
    import uuid

    uname = f"sec_{uuid.uuid4().hex[:6]}"
    # Invalid email rejected
    bad_reg = client.post(
        "/api/auth/register",
        json={
            "username": uname,
            "email": "not-an-email",
            "full_name": "Bad Email User",
            "password": "Password123!",
        },
    )
    assert bad_reg.status_code == 422

    reg = client.post(
        "/api/auth/register",
        json={
            "username": uname,
            "email": f"{uname}@example.com",
            "full_name": "Sec User",
            "password": "Password123!",
        },
    )
    assert reg.status_code == 200
    tok = reg.json()["access_token"]

    c_res = client.post(
        "/api/cases/text",
        headers={"Authorization": f"Bearer {tok}"},
        json={
            "notice_text": "PM-KISAN installment hold due to NPCI Aadhaar seeding pending.",
            "preferred_language": "hi",
            "consent_given": True,
        },
    )
    cid = c_res.json()["case_id"]

    # Unauthenticated cannot read /sms for citizen-owned case
    sms_anon = client.get(f"/api/cases/{cid}/sms")
    assert sms_anon.status_code == 403

    # Admin invalid retention setting rejected
    adm = client.post("/api/auth/login", json={"username": "admin", "password": "Admin@123"})
    adm_tok = adm.json()["access_token"]
    bad_setting = client.put(
        "/api/admin/settings/file_retention_days",
        headers={"Authorization": f"Bearer {adm_tok}"},
        json={"value": "abc"},
    )
    assert bad_setting.status_code == 400

