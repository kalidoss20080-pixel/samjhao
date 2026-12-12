import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from typing import Tuple

import cv2
import numpy as np
from pypdf import PdfReader

from app.config import settings

_EASYOCR_READER = None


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
        raise ValueError("Could not decode image file.")

    h, w = img.shape[:2]
    if max(h, w) < 1000:
        scale = 1200.0 / max(h, w)
        img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        steps.append("upscaled_for_readability")

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    steps.append("grayscale_conversion")

    denoised = cv2.bilateralFilter(gray, 7, 50, 50)
    steps.append("bilateral_denoising")

    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(denoised)
    steps.append("clahe_contrast_enhancement")

    return enhanced, steps


def _run_tesseract(preprocessed: np.ndarray, steps: list[str], lap_var: float, blur_warning: bool) -> dict:
    if not shutil.which("tesseract"):
        raise RuntimeError("Tesseract binary not found on PATH.")
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        temp_out = tmp.name
    cv2.imwrite(temp_out, preprocessed)
    try:
        try:
            import pytesseract

            data = pytesseract.image_to_data(
                temp_out, lang="eng", config="--oem 3 --psm 6", output_type=pytesseract.Output.DICT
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
        except Exception:
            proc = subprocess.run(
                ["tesseract", temp_out, "stdout", "--oem", "3", "--psm", "6"],
                capture_output=True,
                text=True,
                timeout=30,
            )
            extracted_text = proc.stdout.strip()
            avg_conf = 0.74 if len(extracted_text) > 30 else 0.35

        if len(extracted_text) < 25:
            avg_conf = min(avg_conf, 0.45)
        if blur_warning and avg_conf > 0.65:
            avg_conf = max(0.45, avg_conf - 0.15)

        return {
            "text": extracted_text,
            "ocr_confidence": round(min(max(avg_conf, 0.0), 0.99), 3),
            "engine": "tesseract+opencv",
            "preprocessing_steps": steps,
            "blur_score": round(lap_var, 2),
            "low_quality_warning": avg_conf < settings.ocr_confidence_threshold or blur_warning,
            "line_count": len(extracted_text.splitlines()),
        }
    finally:
        if os.path.exists(temp_out):
            os.remove(temp_out)


def _run_easyocr(preprocessed: np.ndarray, steps: list[str], lap_var: float, blur_warning: bool) -> dict:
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
    if len(extracted_text) < 25:
        avg_conf = min(avg_conf, 0.45)
    if blur_warning and avg_conf > 0.65:
        avg_conf = max(0.45, avg_conf - 0.15)

    return {
        "text": extracted_text,
        "ocr_confidence": round(min(max(avg_conf, 0.0), 0.99), 3),
        "engine": "easyocr+opencv",
        "preprocessing_steps": steps,
        "blur_score": round(lap_var, 2),
        "low_quality_warning": avg_conf < settings.ocr_confidence_threshold or blur_warning,
        "line_count": len(lines),
    }


def extract_text_from_image(image_path: Path) -> dict:
    """Runs OpenCV preprocessing + configured OCR engine (Tesseract or EasyOCR) with cross-fallback."""
    preprocessed, steps = preprocess_image_for_ocr(image_path)
    lap_var = float(cv2.Laplacian(preprocessed, cv2.CV_64F).var())
    blur_warning = lap_var < 35.0

    prefer_tesseract = settings.ocr_engine == "tesseract"
    runners = [_run_tesseract, _run_easyocr] if prefer_tesseract else [_run_easyocr, _run_tesseract]

    last_exc = None
    for runner in runners:
        try:
            return runner(preprocessed, steps, lap_var, blur_warning)
        except Exception as exc:
            last_exc = exc
            continue
    raise RuntimeError(f"OCR processing failed across configured engines: {last_exc}")


def extract_text_from_pdf(pdf_path: Path) -> dict:
    """Extracts text from PDF using pypdf; estimates extraction confidence."""
    reader = PdfReader(str(pdf_path))
    pages_text = []
    for page in reader.pages:
        t = (page.extract_text() or "").strip()
        if t:
            pages_text.append(t)

    combined = "\n\n".join(pages_text).strip()
    if len(combined) >= 40:
        return {
            "text": combined,
            "ocr_confidence": 0.94,
            "engine": "pypdf_digital_text",
            "preprocessing_steps": ["pdf_page_text_extraction"],
            "blur_score": None,
            "low_quality_warning": False,
            "line_count": len(combined.splitlines()),
        }

    extracted_images_text = []
    for page in reader.pages[:2]:
        try:
            for idx, img_file in enumerate(page.images):
                tmp_img = pdf_path.parent / f"{pdf_path.stem}_p{idx}_{img_file.name}"
                with open(tmp_img, "wb") as f:
                    f.write(img_file.data)
                try:
                    res = extract_text_from_image(tmp_img)
                    if res["text"]:
                        extracted_images_text.append(res)
                finally:
                    if tmp_img.exists():
                        tmp_img.unlink()
        except Exception:
            pass

    if extracted_images_text:
        best_text = "\n".join(r["text"] for r in extracted_images_text)
        avg_conf = sum(r["ocr_confidence"] for r in extracted_images_text) / len(
            extracted_images_text
        )
        return {
            "text": best_text,
            "ocr_confidence": round(avg_conf, 3),
            "engine": "pypdf_embedded_image+ocr",
            "preprocessing_steps": ["pdf_image_extract", "opencv_preprocess"],
            "blur_score": None,
            "low_quality_warning": avg_conf < settings.ocr_confidence_threshold,
            "line_count": len(best_text.splitlines()),
        }

    return {
        "text": combined,
        "ocr_confidence": 0.25 if not combined else 0.50,
        "engine": "pypdf_digital_text",
        "preprocessing_steps": ["pdf_page_text_extraction"],
        "blur_score": None,
        "low_quality_warning": True,
        "line_count": len(combined.splitlines()),
    }
