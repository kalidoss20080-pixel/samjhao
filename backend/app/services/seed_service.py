from datetime import datetime, timedelta, timezone
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from sqlalchemy.orm import Session

from app.config import settings
from app.models import NoticeCase, SystemSetting, User
from app.security import hash_password
from app.services.case_pipeline import process_notice_case


SAMPLE_NOTICES = [
    {
        "id": "demo-pension-hold",
        "title": "Demo Scenario: Old Age Pension Payment Hold (e-KYC Pending)",
        "category": "Pension Payment Hold",
        "language_hint": "English",
        "source_type": "image",
        "filename": "synthetic_pension_hold_notice.png",
        "text": (
            "GOVERNMENT SOCIAL WELFARE & RURAL DEVELOPMENT OFFICE\n"
            "NATIONAL SOCIAL ASSISTANCE PROGRAMME (NSAP) - PENSION CELL\n"
            "Ref No: NSAP-TN-2026-88412 | Date: 05 Dec 2026\n"
            "Beneficiary Name: Lakshmi Narayanan\n"
            "Aadhaar: 4512 8890 3314 | Bank A/C: 309912345678\n\n"
            "NOTICE: PENSION PAYMENT HELD - e-KYC PENDING\n"
            "Your pension payment has been placed on hold due to pending e-KYC verification.\n"
            "Please complete the applicable biometric / Jeevan Pramaan verification process\n"
            "with your Aadhaar Card, Pension Passbook, and Bank Passbook\n"
            "on or before 28 Dec 2026 at your nearest Block Welfare Office or CSC centre.\n"
        ),
    },
    {
        "id": "sample-scholarship-defect",
        "title": "NSP Scholarship Application Marked Defective",
        "category": "Scholarship Rejection / Defect Notice",
        "language_hint": "English",
        "source_type": "sms",
        "filename": None,
        "text": (
            "NSP ALERT: Your National Scholarship Portal application ID TN2026004519 "
            "has been marked Defective by the District Nodal Officer due to missing Income Certificate "
            "and unverified Bonafide Certificate. Re-upload clear documents on scholarships.gov.in "
            "before 30 Dec 2026 to avoid rejection."
        ),
    },
    {
        "id": "sample-pmkisan-dbt",
        "title": "PM-KISAN Installment Hold (Aadhaar Bank Seeding & Land Seeding)",
        "category": "Farmer Benefit Hold (PM-KISAN)",
        "language_hint": "English",
        "source_type": "sms",
        "filename": None,
        "text": (
            "PM-KISAN Samman Nidhi Notice: Beneficiary Reg No TN-PMK-771209 installment is on hold. "
            "Reason: Aadhaar Bank Account Not Seeded (NPCI DBT inactive) and e-KYC pending. "
            "Visit CSC or bank branch with Aadhaar, Land Record Patta, and Bank Passbook."
        ),
    },
    {
        "id": "sample-unclear-escalation",
        "title": "Unclear / Unverified Notice (Triggers Human Helper Escalation)",
        "category": "Unclassified / Escalation Test",
        "language_hint": "English",
        "source_type": "manual",
        "filename": None,
        "text": (
            "Notice ref X-99/2026. Your local municipal permit fee adjustment is pending review "
            "under section 4B. Last date 15 Dec 2026 or 22 Dec 2026."
        ),
    },
]


def ensure_sample_notice_images() -> Path:
    samples_dir = settings.generated_dir / "samples"
    samples_dir.mkdir(parents=True, exist_ok=True)
    png_path = samples_dir / "synthetic_pension_hold_notice.png"
    if not png_path.exists():
        img = Image.new("RGB", (1100, 680), color=(250, 250, 246))
        draw = ImageDraw.Draw(img)
        # Border
        draw.rectangle([20, 20, 1080, 660], outline=(24, 56, 107), width=4)
        draw.rectangle([20, 20, 1080, 110], fill=(24, 56, 107))

        try:
            font_title = ImageFont.truetype("arialbd.ttf", 24)
            font_sub = ImageFont.truetype("arial.ttf", 18)
            font_body = ImageFont.truetype("arial.ttf", 20)
        except Exception:
            font_title = ImageFont.load_default()
            font_sub = ImageFont.load_default()
            font_body = ImageFont.load_default()

        draw.text((45, 42), "SYNTHETIC DEMO GOVERNMENT NOTICE (FOR HACKATHON TEST)", fill=(255, 255, 255), font=font_title)
        draw.text((45, 76), "Directorate of Social Welfare - NSAP Pension Verification Cell", fill=(215, 230, 255), font=font_sub)

        lines = [
            "Reference No: NSAP-TN-2026-88412          Issue Date: 05 Dec 2026",
            "Beneficiary Name: Lakshmi Narayanan",
            "Aadhaar No: 4512 8890 3314               Bank A/C: 309912345678",
            "",
            "SUBJECT: PENSION PAYMENT HELD - e-KYC PENDING",
            "",
            "Your pension payment has been placed on hold due to pending e-KYC verification.",
            "Please complete the applicable biometric / Jeevan Pramaan verification process.",
            "",
            "Required Documents: Aadhaar Card, Pension Passbook, Bank Passbook.",
            "Last Date for Verification: 28 Dec 2026",
            "Contact Office: Block Welfare Office / Nearest CSC e-Sevai Centre",
        ]
        y = 145
        for ln in lines:
            color = (180, 30, 30) if "SUBJECT:" in ln or "Last Date" in ln else (25, 30, 40)
            draw.text((45, y), ln, fill=color, font=font_body)
            y += 38

        img.save(png_path, format="PNG")
    return png_path


def seed_database(db: Session) -> None:
    ensure_sample_notice_images()

    # Seed System Settings
    default_settings = [
        ("file_retention_days", str(settings.file_retention_days), "Number of days before uploaded notice files are permanently deleted."),
        ("ocr_confidence_threshold", str(settings.ocr_confidence_threshold), "OCR confidence below this threshold automatically escalates to a human helper."),
        ("rag_similarity_threshold", str(settings.rag_similarity_threshold), "Minimum RAG similarity required to verify official rules."),
        ("sms_provider_mode", "SIMULATED" if not settings.twilio_account_sid else "TWILIO", "Active SMS gateway mode."),
    ]
    for k, v, desc in default_settings:
        if not db.query(SystemSetting).filter(SystemSetting.key == k).first():
            db.add(SystemSetting(key=k, value=v, description=desc, updated_by="system_seed"))
    db.commit()

    # Optional production admin bootstrap from environment variables
    if settings.initial_admin_username and settings.initial_admin_password:
        existing_admin = (
            db.query(User).filter(User.username == settings.initial_admin_username).first()
        )
        if not existing_admin:
            db.add(
                User(
                    username=settings.initial_admin_username,
                    email=settings.initial_admin_email or "admin@samjhao.local",
                    full_name="SAMJHAO Administrator",
                    role="admin",
                    password_hash=hash_password(settings.initial_admin_password),
                    preferred_language="en",
                )
            )
            db.commit()

    # Never seed public demo accounts or sample cases in production when ENABLE_DEMO_SEED is false
    if not settings.enable_demo_seed:
        return

    # Seed Demo Users (Development / Hackathon Demo Only)
    demo_users = [
        ("citizen", "citizen@samjhao.in", "Lakshmi Citizen", "citizen", "Citizen@123", "ta", "9876543210"),
        ("helper", "helper@samjhao.in", "Arjun Verified Helper", "helper", "Helper@123", "en", "9840011223"),
        ("admin", "admin@samjhao.in", "Meera System Admin", "admin", "Admin@123", "en", "9444099887"),
    ]
    user_map: dict[str, User] = {}
    for uname, email, fname, role, pw, lang, phone in demo_users:
        existing = db.query(User).filter(User.username == uname).first()
        if not existing:
            u = User(
                username=uname,
                email=email,
                full_name=fname,
                role=role,
                password_hash=hash_password(pw),
                preferred_language=lang,
                phone_masked=f"XXXXXX{phone[-4:]}",
            )
            db.add(u)
            db.commit()
            db.refresh(u)
            user_map[uname] = u
        else:
            user_map[uname] = existing

    # Seed initial cases if database has 0 cases
    if db.query(NoticeCase).count() == 0:
        citizen = user_map["citizen"]
        # Case 1: Clean SMS Pension Notice in Tamil
        c1 = process_notice_case(
            db,
            preferred_language="ta",
            source_type="sms",
            consent_given=True,
            allow_external_llm=False,
            citizen_user=citizen,
            citizen_phone="9876543210",
            raw_text_input=SAMPLE_NOTICES[0]["text"],
        )
        # Case 2: Scholarship Defect Notice in Hindi
        c2 = process_notice_case(
            db,
            preferred_language="hi",
            source_type="sms",
            consent_given=True,
            allow_external_llm=False,
            citizen_user=citizen,
            citizen_phone="9876543210",
            raw_text_input=SAMPLE_NOTICES[1]["text"],
        )
        # Case 3: Escalated Unclear Notice (awaiting human helper)
        c3 = process_notice_case(
            db,
            preferred_language="or",
            source_type="manual",
            consent_given=True,
            allow_external_llm=False,
            citizen_user=citizen,
            citizen_phone="9876543210",
            raw_text_input=SAMPLE_NOTICES[3]["text"],
            request_human_help=True,
        )
        # Mark Case 2 as resolved for realistic analytics
        c2.status = "Resolved"
        c2.human_reviewed = True
        c2.review_decision = "approved"
        c2.helper_comments = "Verified NSP defect instructions and confirmed income certificate upload."
        db.commit()
