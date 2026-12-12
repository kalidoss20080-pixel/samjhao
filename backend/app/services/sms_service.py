from typing import Optional
import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.models import SmsNotification
from app.security import mask_phone


def send_case_sms_notification(
    db: Session,
    case_db_id: int,
    case_id: str,
    recipient_phone: Optional[str],
    message: str,
    language: str = "en",
) -> SmsNotification:
    """Sends SMS via configured provider or falls back to clearly labeled SIMULATED SMS log."""
    masked = mask_phone(recipient_phone) or "XXXXXX0000 (Demo)"
    provider_mode = "SIMULATED"
    delivery_status = "SIMULATED_DELIVERED"

    if (
        settings.sms_provider.lower() == "twilio"
        and settings.twilio_account_sid
        and settings.twilio_auth_token
        and settings.twilio_from_number
        and recipient_phone
    ):
        try:
            url = (
                f"https://api.twilio.com/2010-04-01/Accounts/"
                f"{settings.twilio_account_sid}/Messages.json"
            )
            with httpx.Client(timeout=10.0) as client:
                resp = client.post(
                    url,
                    auth=(settings.twilio_account_sid, settings.twilio_auth_token),
                    data={
                        "From": settings.twilio_from_number,
                        "To": recipient_phone,
                        "Body": f"[SAMJHAO {case_id}] {message}",
                    },
                )
                if 200 <= resp.status_code < 300:
                    provider_mode = "TWILIO"
                    delivery_status = "SENT"
                else:
                    provider_mode = "SIMULATED_FALLBACK"
                    delivery_status = f"TWILIO_ERROR_{resp.status_code}_SIMULATED"
        except Exception:
            provider_mode = "SIMULATED_FALLBACK"
            delivery_status = "SIMULATED_DELIVERED"

    notif = SmsNotification(
        case_db_id=case_db_id,
        case_id=case_id,
        recipient_masked=masked,
        message=f"[{'SIMULATED SMS' if 'SIMULATED' in provider_mode else 'SMS'}] {message}",
        language=language,
        provider_mode=provider_mode,
        delivery_status=delivery_status,
    )
    db.add(notif)
    db.commit()
    db.refresh(notif)
    return notif
