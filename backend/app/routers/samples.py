from fastapi import APIRouter
from fastapi.responses import FileResponse

from app.services.seed_service import SAMPLE_NOTICES, ensure_sample_notice_images

router = APIRouter(prefix="/api/samples", tags=["Synthetic Demo Samples"])


@router.get("")
def list_synthetic_samples():
    return {
        "note": "All samples are clearly labeled synthetic government-style notices for hackathon demonstration.",
        "demo_image_url": "/api/samples/demo-pension-image",
        "samples": SAMPLE_NOTICES,
    }


@router.get("/demo-pension-image")
def get_demo_pension_image():
    png_path = ensure_sample_notice_images()
    return FileResponse(
        path=str(png_path),
        media_type="image/png",
        filename="synthetic_pension_hold_notice.png",
    )
