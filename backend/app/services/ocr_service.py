import logging
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from typing import Tuple

import cv2
import numpy as np
from PIL import Image
from pypdf import PdfReader

from app.config import settings

logger = logging.getLogger("samjhao.ocr")
if settings.ocr_engine == "tesseract":
    os.environ.setdefault("OMP_THREAD_LIMIT", "1")
_EASYOCR_READER = None
_TESSERACT_AVAILABLE_LANGS: set[str] | None = None

REGIONAL_TESS_MAP = {
    "ta": "tam",
    "hi": "hin",
    "or": "ori",
}


def _is_readable_text(text: str) -> bool:
    """Returns True when extracted text contains enough alphanumeric/Indic characters to analyze."""
    cleaned = re.findall(r"[A-Za-z0-9\u0900-\u097F\u0B00-\u0B7F\u0B80-\u0BFF]", text or "")
    return len(cleaned) >= 15


def _readable_char_count(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9\u0900-\u097F\u0B00-\u0B7F\u0B80-\u0BFF]", text or ""))


def _get_available_tesseract_langs() -> set[str]:
    global _TESSERACT_AVAILABLE_LANGS
    if _TESSERACT_AVAILABLE_LANGS is not None:
        return _TESSERACT_AVAILABLE_LANGS
    try:
        proc = subprocess.run(
            ["tesseract", "--list-langs"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        _TESSERACT_AVAILABLE_LANGS = {
            ln.strip() for ln in (proc.stdout + "\n" + proc.stderr).splitlines() if ln.strip()
        }
    except Exception:
        _TESSERACT_AVAILABLE_LANGS = {"eng"}
    return _TESSERACT_AVAILABLE_LANGS


def _get_easyocr_reader():
    global _EASYOCR_READER
    if _EASYOCR_READER is None:
        import easyocr

        _EASYOCR_READER = easyocr.Reader(["en"], gpu=False, verbose=False)
    return _EASYOCR_READER


def preprocess_image_for_ocr(image_path: Path) -> Tuple[np.ndarray, list[str]]:
    """Applies OpenCV preprocessing: load, upscale if small, grayscale, denoise, CLAHE contrast."""
    steps = []
    img = cv2.imread(str(image_path))
    if img is None:
        try:
            with Image.open(image_path) as pil_img:
                rgb = pil_img.convert("RGB")
                img = cv2.cvtColor(np.array(rgb), cv2.COLOR_RGB2BGR)
                steps.append("pil_image_decode_fallback")
        except Exception as exc:
            raise ValueError("Could not decode image file. Please upload a valid JPG, PNG, or WEBP image.") from exc

    h, w = img.shape[:2]
    if max(h, w) < 1000:
        scale = 1200.0 / max(h, w)
        img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        steps.append("upscaled_for_readability")
    elif max(h, w) > 1600:
        scale = 1600.0 / max(h, w)
        img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        steps.append("downscaled_for_memory_safety")

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    steps.append("grayscale_conversion")

    denoised = cv2.bilateralFilter(gray, 7, 50, 50)
    steps.append("bilateral_denoising")

    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(denoised)
    steps.append("clahe_contrast_enhancement")

    return enhanced, steps


def _tess_single_pass(temp_out: str, tess_lang: str) -> tuple[str, float]:
    try:
        import pytesseract

        data = pytesseract.image_to_data(
            temp_out, lang=tess_lang, config="--oem 3 --psm 6", output_type=pytesseract.Output.DICT
        )
        words = []
        confs = []
        for txt, conf in zip(data.get("text", []), data.get("conf", [])):
            clean = (txt or "").strip()
            try:
                c_val = float(conf)
            except Exception:
                c_val = -1.0
            if clean:
                words.append(clean)
                if c_val >= 0:
                    confs.append(c_val / 100.0)
        extracted_text = " ".join(words)
        avg_conf = (sum(confs) / len(confs)) if confs else (0.72 if len(extracted_text) > 30 else 0.35)
        return extracted_text, avg_conf
    except Exception:
        proc = subprocess.run(
            ["tesseract", temp_out, "stdout", "-l", tess_lang, "--oem", "3", "--psm", "6"],
            capture_output=True,
            text=True,
            timeout=25,
            env={**os.environ, "OMP_THREAD_LIMIT": "1"},
        )
        extracted_text = proc.stdout.strip()
        avg_conf = 0.74 if len(extracted_text) > 30 else 0.35
        return extracted_text, avg_conf


def _run_tesseract(
    preprocessed: np.ndarray,
    steps: list[str],
    lap_var: float,
    blur_warning: bool,
    preferred_language: str = "en",
) -> dict:
    if not shutil.which("tesseract"):
        raise RuntimeError("Tesseract binary not found on PATH.")
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        temp_out = tmp.name
    cv2.imwrite(temp_out, preprocessed)
    try:
        # Run single lightweight "eng" model first to prevent 512MB OOM on low-RAM hosts
        used_lang = "eng"
        extracted_text, avg_conf = _tess_single_pass(temp_out, "eng")

        # Only run a single regional model pass if English OCR yielded insufficient text
        regional_code = REGIONAL_TESS_MAP.get((preferred_language or "").lower())
        if _readable_char_count(extracted_text) < 40 and regional_code:
            avail = _get_available_tesseract_langs()
            if regional_code in avail:
                reg_text, reg_conf = _tess_single_pass(temp_out, regional_code)
                if _readable_char_count(reg_text) > _readable_char_count(extracted_text):
                    extracted_text, avg_conf = reg_text, reg_conf
                    used_lang = regional_code

        readable = _is_readable_text(extracted_text)
        if not readable:
            avg_conf = min(avg_conf, 0.25)
        elif len(extracted_text) < 25:
            avg_conf = min(avg_conf, 0.45)
        if blur_warning and avg_conf > 0.65:
            avg_conf = max(0.45, avg_conf - 0.15)

        return {
            "text": extracted_text,
            "ocr_confidence": round(min(max(avg_conf, 0.0), 0.99), 3),
            "engine": f"tesseract+opencv ({used_lang})",
            "preprocessing_steps": steps,
            "blur_score": round(lap_var, 2),
            "low_quality_warning": (not readable) or avg_conf < settings.ocr_confidence_threshold or blur_warning,
            "ocr_unreadable": not readable,
            "line_count": len(extracted_text.splitlines()),
        }
    finally:
        if os.path.exists(temp_out):
            os.remove(temp_out)


def _run_easyocr(
    preprocessed: np.ndarray,
    steps: list[str],
    lap_var: float,
    blur_warning: bool,
    preferred_language: str = "en",
) -> dict:
    reader = _get_easyocr_reader()
    results = reader.readtext(preprocessed, detail=1, paragraph=False)
    if not results:
        return {
            "text": "",
            "ocr_confidence": 0.15,
            "engine": "easyocr+opencv",
            "preprocessing_steps": steps,
            "blur_score": round(lap_var, 2),
            "low_quality_warning": True,
            "ocr_unreadable": True,
            "line_count": 0,
        }

    lines = []
    confidences = []
    for _bbox, txt, conf in results:
        clean = (txt or "").strip()
        if clean:
            lines.append(clean)
            confidences.append(float(conf))

    extracted_text = "\n".join(lines)
    avg_conf = sum(confidences) / len(confidences) if confidences else 0.0
    readable = _is_readable_text(extracted_text)
    if not readable:
        avg_conf = min(avg_conf, 0.25)
    elif len(extracted_text) < 25:
        avg_conf = min(avg_conf, 0.45)
    if blur_warning and avg_conf > 0.65:
        avg_conf = max(0.45, avg_conf - 0.15)

    return {
        "text": extracted_text,
        "ocr_confidence": round(min(max(avg_conf, 0.0), 0.99), 3),
        "engine": "easyocr+opencv",
        "preprocessing_steps": steps,
        "blur_score": round(lap_var, 2),
        "low_quality_warning": (not readable) or avg_conf < settings.ocr_confidence_threshold or blur_warning,
        "ocr_unreadable": not readable,
        "line_count": len(lines),
    }


def extract_text_from_image(image_path: Path, preferred_language: str = "en") -> dict:
    """Runs OpenCV preprocessing + configured OCR engine (Tesseract or EasyOCR) with cross-fallback."""
    preprocessed, steps = preprocess_image_for_ocr(image_path)
    lap_var = float(cv2.Laplacian(preprocessed, cv2.CV_64F).var())
    blur_warning = lap_var < 35.0

    prefer_tesseract = settings.ocr_engine == "tesseract"
    runners = [_run_tesseract, _run_easyocr] if prefer_tesseract else [_run_easyocr, _run_tesseract]

    last_exc = None
    for runner in runners:
        try:
            return runner(preprocessed, steps, lap_var, blur_warning, preferred_language)
        except Exception as exc:
            last_exc = exc
            continue
    raise RuntimeError(f"OCR processing failed across configured engines: {last_exc}")


def extract_text_from_pdf(pdf_path: Path, preferred_language: str = "en") -> dict:
    """Extracts text from multi-page PDF using pypdf, with embedded image OCR fallback."""
    try:
        reader = PdfReader(str(pdf_path))
        if getattr(reader, "is_encrypted", False):
            raise ValueError("PDF is password-protected. Please upload an unencrypted PDF or photo.")
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Could not read PDF file. It may be corrupted or not a valid PDF.") from exc

    pages_text = []
    for page in reader.pages:
        try:
            t = (page.extract_text() or "").strip()
            if t:
                pages_text.append(t)
        except Exception as exc:
            logger.warning("PDF page text extraction warning: %s", exc)

    combined = "\n\n".join(pages_text).strip()
    if len(combined) >= 40 and _is_readable_text(combined):
        return {
            "text": combined,
            "ocr_confidence": 0.94,
            "engine": "pypdf_digital_text",
            "preprocessing_steps": [f"pdf_page_text_extraction ({len(reader.pages)} pages)"],
            "blur_score": None,
            "low_quality_warning": False,
            "ocr_unreadable": False,
            "line_count": len(combined.splitlines()),
        }

    extracted_images_text = []
    for page_idx, page in enumerate(reader.pages[:10]):
        try:
            for idx, img_file in enumerate(page.images):
                safe_ext = Path(img_file.name or "img.png").suffix or ".png"
                tmp_img = pdf_path.parent / f"{pdf_path.stem}_p{page_idx}_{idx}{safe_ext}"
                with open(tmp_img, "wb") as f:
                    f.write(img_file.data)
                try:
                    res = extract_text_from_image(tmp_img, preferred_language=preferred_language)
                    if res["text"]:
                        extracted_images_text.append(res)
                finally:
                    if tmp_img.exists():
                        tmp_img.unlink()
        except Exception as exc:
            logger.warning("PDF embedded image OCR warning on page %s: %s", page_idx + 1, exc)

    if extracted_images_text:
        best_text = "\n".join(r["text"] for r in extracted_images_text)
        avg_conf = sum(r["ocr_confidence"] for r in extracted_images_text) / len(
            extracted_images_text
        )
        readable = _is_readable_text(best_text)
        return {
            "text": best_text,
            "ocr_confidence": round(avg_conf, 3),
            "engine": "pypdf_embedded_image+ocr",
            "preprocessing_steps": ["pdf_image_extract", "opencv_preprocess"],
            "blur_score": None,
            "low_quality_warning": (not readable) or avg_conf < settings.ocr_confidence_threshold,
            "ocr_unreadable": not readable,
            "line_count": len(best_text.splitlines()),
        }

    readable = _is_readable_text(combined)
    return {
        "text": combined,
        "ocr_confidence": 0.20 if not readable else 0.50,
        "engine": "pypdf_digital_text",
        "preprocessing_steps": ["pdf_page_text_extraction"],
        "blur_score": None,
        "low_quality_warning": True,
        "ocr_unreadable": not readable,
        "line_count": len(combined.splitlines()),
    }
