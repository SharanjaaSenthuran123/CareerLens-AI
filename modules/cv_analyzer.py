"""CV upload validation, PDF text extraction, image preprocessing, and OCR."""

from __future__ import annotations

import os
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

ALLOWED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png"}
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png"}
PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = PROJECT_ROOT / ".env"

try:
    from dotenv import load_dotenv

    DOTENV_AVAILABLE = True
except ImportError:
    load_dotenv = None
    DOTENV_AVAILABLE = False

try:
    import pymupdf as fitz

    PYMUPDF_AVAILABLE = True
except ImportError:
    fitz = None
    PYMUPDF_AVAILABLE = False

try:
    import cv2

    OPENCV_AVAILABLE = True
except ImportError:
    cv2 = None
    OPENCV_AVAILABLE = False

try:
    import numpy as np

    NUMPY_AVAILABLE = True
except ImportError:
    np = None
    NUMPY_AVAILABLE = False

try:
    from PIL import Image

    PIL_AVAILABLE = True
except ImportError:
    Image = None
    PIL_AVAILABLE = False

try:
    import pytesseract

    PYTESSERACT_AVAILABLE = True
except ImportError:
    pytesseract = None
    PYTESSERACT_AVAILABLE = False


WINDOWS_TESSERACT_INSTALL_INSTRUCTIONS = (
    "Tesseract OCR is not currently installed or configured on this system.\n"
    "To enable OCR for scanned PDFs and CV images on Windows:\n"
    "1. Install Tesseract OCR (for example via winget: "
    "`winget install --id UB-Mannheim.TesseractOCR`, or download the Windows installer from "
    "https://github.com/UB-Mannheim/tesseract/wiki).\n"
    "2. Add its folder (typically `C:\\Program Files\\Tesseract-OCR`) to your system PATH, "
    "OR set `TESSERACT_CMD=C:\\Program Files\\Tesseract-OCR\\tesseract.exe` in your `.env` file.\n"
    "3. Restart the Streamlit application.\n\n"
    "Note: Text-based PDFs continue to work without Tesseract using PyMuPDF."
)


@dataclass
class TesseractStatus:
    """Availability status of the Tesseract OCR engine."""

    available: bool
    executable_path: Optional[str] = None
    version: Optional[str] = None
    message: str = ""
    install_instructions: str = WINDOWS_TESSERACT_INSTALL_INSTRUCTIONS


@dataclass
class CVAnalysisResult:
    """Structured result returned after processing an uploaded CV."""

    success: bool
    filename: str
    file_type: str
    page_count: int = 0
    raw_text: str = ""
    cleaned_text: str = ""
    char_count: int = 0
    word_count: int = 0
    used_ocr: bool = False
    is_scanned_pdf: bool = False
    ocr_available: bool = False
    warnings: list[str] = field(default_factory=list)
    error: Optional[str] = None


def _ensure_env_loaded() -> None:
    """Load `.env` independently so `TESSERACT_CMD` is honored even if Gemini hasn't run."""
    if not DOTENV_AVAILABLE or load_dotenv is None:
        return
    if ENV_PATH.is_file():
        load_dotenv(dotenv_path=ENV_PATH, override=False)
    else:
        load_dotenv(override=False)


def _candidate_tesseract_paths() -> list[Path]:
    """Return common locations where Tesseract OCR may be installed on Windows."""
    _ensure_env_loaded()
    candidates: list[Path] = []
    env_cmd = (os.getenv("TESSERACT_CMD") or "").strip()
    if env_cmd:
        candidates.append(Path(env_cmd))

    which_path = shutil.which("tesseract")
    if which_path:
        candidates.append(Path(which_path))

    candidates.extend(
        [
            Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
            Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
        ]
    )

    local_app_data = os.getenv("LOCALAPPDATA")
    if local_app_data:
        candidates.append(Path(local_app_data) / "Programs" / "Tesseract-OCR" / "tesseract.exe")

    return candidates


def detect_tesseract() -> TesseractStatus:
    """Check whether pytesseract and the Tesseract OCR binary are available."""
    if not PYTESSERACT_AVAILABLE:
        return TesseractStatus(
            available=False,
            message="The Python package `pytesseract` is not installed.",
        )

    for candidate in _candidate_tesseract_paths():
        if candidate.is_file():
            try:
                pytesseract.pytesseract.tesseract_cmd = str(candidate)
                version_info = str(pytesseract.get_tesseract_version())
                return TesseractStatus(
                    available=True,
                    executable_path=str(candidate),
                    version=version_info,
                    message=f"Tesseract OCR {version_info} detected at `{candidate}`.",
                    install_instructions="",
                )
            except Exception as exc:
                return TesseractStatus(
                    available=False,
                    executable_path=str(candidate),
                    message=f"Tesseract binary was found at `{candidate}`, but failed to execute: {exc}",
                )

    return TesseractStatus(
        available=False,
        message="Tesseract OCR executable was not found on PATH or standard Windows directories.",
    )


def validate_uploaded_file(filename: str, file_bytes: bytes) -> tuple[bool, str, str]:
    """Validate uploaded file extension and non-empty payload."""
    if not filename:
        return False, "", "No filename was provided."

    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        allowed_list = ", ".join(sorted(e.lstrip(".").upper() for e in ALLOWED_EXTENSIONS))
        return False, ext, f"Unsupported file type `{ext or 'unknown'}`. Allowed formats: {allowed_list}."

    if not file_bytes:
        return False, ext, "The uploaded file appears to be empty."

    return True, ext, ""


def clean_extracted_text(text: str) -> str:
    """Clean extracted PDF/OCR text while preserving line structure for skill matching."""
    if not text:
        return ""

    # Normalize line endings and remove null/control characters (except newline and tab).
    cleaned = text.replace("\r\n", "\n").replace("\r", "\n")
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", cleaned)

    # Collapse repeated horizontal spaces on each line and strip edge whitespace.
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in cleaned.split("\n")]
    cleaned = "\n".join(lines)

    # Collapse 3+ consecutive blank lines into at most one blank line.
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    return cleaned


def preprocess_image_for_ocr(image_input):
    """Apply grayscale conversion, mild upscaling, denoising, and adaptive thresholding.

    Accepts a PIL Image or numpy RGB/grayscale array.
    Returns (preprocessed_gray_array, preview_pil_image).
    """
    if not PIL_AVAILABLE:
        raise RuntimeError("Pillow (`pillow`) is required to load image files.")

    if isinstance(image_input, Image.Image):
        pil_img = image_input.convert("RGB")
    else:
        pil_img = Image.fromarray(image_input).convert("RGB")

    if not (OPENCV_AVAILABLE and NUMPY_AVAILABLE):
        gray_pil = pil_img.convert("L")
        return gray_pil, gray_pil

    rgb_array = np.array(pil_img)
    gray = cv2.cvtColor(rgb_array, cv2.COLOR_RGB2GRAY)

    # Upscale small scans so Tesseract reads small resume fonts more reliably.
    height, width = gray.shape[:2]
    if width < 1400 and width > 0:
        scale = min(2.0, 1400.0 / width)
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)

    denoised = cv2.bilateralFilter(gray, d=7, sigmaColor=50, sigmaSpace=50)
    processed = cv2.adaptiveThreshold(
        denoised,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        31,
        11,
    )
    return processed, Image.fromarray(processed)


def _run_ocr_on_pil_image(pil_image) -> tuple[str, object]:
    """Run OpenCV preprocessing + pytesseract OCR on a PIL Image."""
    status = detect_tesseract()
    if not status.available:
        raise RuntimeError(status.message)

    processed, preview_pil = preprocess_image_for_ocr(pil_image)
    ocr_text = pytesseract.image_to_string(processed, config="--oem 3 --psm 6")
    return ocr_text, preview_pil


def extract_text_from_image(
    file_bytes: bytes,
    filename: str = "uploaded_image",
) -> tuple[CVAnalysisResult, Optional[object], Optional[object]]:
    """Process an uploaded JPG/JPEG/PNG CV image and return result + original/preprocessed previews."""
    is_valid, ext, err = validate_uploaded_file(filename, file_bytes)
    if not is_valid or ext not in IMAGE_EXTENSIONS:
        return (
            CVAnalysisResult(
                success=False,
                filename=filename,
                file_type=ext,
                error=err or f"Expected an image file (JPG, JPEG, PNG), received `{ext}`.",
            ),
            None,
            None,
        )

    if not PIL_AVAILABLE:
        return (
            CVAnalysisResult(
                success=False,
                filename=filename,
                file_type=ext,
                error="Pillow (`pillow`) is not installed, so image files cannot be opened.",
            ),
            None,
            None,
        )

    from io import BytesIO

    try:
        original_pil = Image.open(BytesIO(file_bytes)).convert("RGB")
    except Exception as exc:
        return (
            CVAnalysisResult(
                success=False,
                filename=filename,
                file_type=ext,
                error=f"Could not decode the uploaded image: {exc}",
            ),
            None,
            None,
        )

    preprocessed_pil = None
    warnings: list[str] = []
    try:
        _, preprocessed_pil = preprocess_image_for_ocr(original_pil)
        if not OPENCV_AVAILABLE:
            warnings.append("OpenCV (`opencv-python`) is unavailable; basic grayscale conversion was used instead.")
    except Exception as exc:
        warnings.append(f"Image preprocessing encountered an issue: {exc}")

    ocr_status = detect_tesseract()
    if not ocr_status.available:
        warnings.append(ocr_status.message)
        return (
            CVAnalysisResult(
                success=False,
                filename=filename,
                file_type=ext,
                page_count=1,
                used_ocr=False,
                ocr_available=False,
                warnings=warnings,
                error=(
                    "Image loaded and preprocessed, but text extraction requires Tesseract OCR, "
                    "which is not installed on this machine."
                ),
            ),
            original_pil,
            preprocessed_pil,
        )

    try:
        raw_text, preprocessed_pil = _run_ocr_on_pil_image(original_pil)
        cleaned = clean_extracted_text(raw_text)
        if not cleaned:
            warnings.append("OCR completed, but no readable text was detected. Try a higher-resolution scan.")

        return (
            CVAnalysisResult(
                success=True,
                filename=filename,
                file_type=ext,
                page_count=1,
                raw_text=raw_text,
                cleaned_text=cleaned,
                char_count=len(cleaned),
                word_count=len(cleaned.split()),
                used_ocr=True,
                ocr_available=True,
                warnings=warnings,
            ),
            original_pil,
            preprocessed_pil,
        )
    except Exception as exc:
        return (
            CVAnalysisResult(
                success=False,
                filename=filename,
                file_type=ext,
                page_count=1,
                used_ocr=True,
                ocr_available=ocr_status.available,
                warnings=warnings,
                error=f"OCR failed while reading the image: {exc}",
            ),
            original_pil,
            preprocessed_pil,
        )


def extract_text_from_pdf(
    file_bytes: bytes,
    filename: str = "uploaded.pdf",
    use_ocr_if_scanned: bool = True,
    max_ocr_pages: int = 5,
) -> CVAnalysisResult:
    """Extract text from a PDF using PyMuPDF, with optional OCR fallback for scanned PDFs."""
    is_valid, ext, err = validate_uploaded_file(filename, file_bytes)
    if not is_valid or ext != ".pdf":
        return CVAnalysisResult(
            success=False,
            filename=filename,
            file_type=ext,
            error=err or f"Expected a PDF file, received `{ext}`.",
        )

    if not PYMUPDF_AVAILABLE:
        return CVAnalysisResult(
            success=False,
            filename=filename,
            file_type=ext,
            error="PyMuPDF (`pymupdf`) is not installed, so PDF text extraction is unavailable.",
        )

    ocr_status = detect_tesseract()
    warnings: list[str] = []

    try:
        doc = fitz.open(stream=file_bytes, filetype="pdf")
    except Exception as exc:
        return CVAnalysisResult(
            success=False,
            filename=filename,
            file_type=ext,
            ocr_available=ocr_status.available,
            error=f"Could not open PDF file (it may be corrupted or encrypted): {exc}",
        )

    try:
        page_count = len(doc)
        if page_count == 0:
            return CVAnalysisResult(
                success=False,
                filename=filename,
                file_type=ext,
                ocr_available=ocr_status.available,
                error="The uploaded PDF has no pages.",
            )

        page_texts: list[str] = []
        has_embedded_images = False
        for page in doc:
            page_texts.append(page.get_text("text") or "")
            if page.get_images():
                has_embedded_images = True

        raw_text = "\n\n".join(page_texts)
        cleaned = clean_extracted_text(raw_text)

        # Heuristic: very few characters per page (especially with embedded images) indicates a scanned PDF.
        avg_chars_per_page = len(cleaned) / max(page_count, 1)
        is_scanned = avg_chars_per_page < 80 and (has_embedded_images or len(cleaned) < 40)

        if not is_scanned:
            return CVAnalysisResult(
                success=True,
                filename=filename,
                file_type=ext,
                page_count=page_count,
                raw_text=raw_text,
                cleaned_text=cleaned,
                char_count=len(cleaned),
                word_count=len(cleaned.split()),
                used_ocr=False,
                is_scanned_pdf=False,
                ocr_available=ocr_status.available,
                warnings=warnings,
            )

        warnings.append(
            "This PDF contains very little selectable text and appears to be scanned or image-based."
        )

        if not use_ocr_if_scanned:
            return CVAnalysisResult(
                success=bool(cleaned),
                filename=filename,
                file_type=ext,
                page_count=page_count,
                raw_text=raw_text,
                cleaned_text=cleaned,
                char_count=len(cleaned),
                word_count=len(cleaned.split()),
                used_ocr=False,
                is_scanned_pdf=True,
                ocr_available=ocr_status.available,
                warnings=warnings,
                error=None if cleaned else "Enable OCR to extract text from a scanned PDF.",
            )

        if not ocr_status.available:
            warnings.append(
                "Tesseract OCR is not installed, so scanned pages could not be converted to text."
            )
            return CVAnalysisResult(
                success=False,
                filename=filename,
                file_type=ext,
                page_count=page_count,
                raw_text=raw_text,
                cleaned_text=cleaned,
                char_count=len(cleaned),
                word_count=len(cleaned.split()),
                used_ocr=False,
                is_scanned_pdf=True,
                ocr_available=False,
                warnings=warnings,
                error=(
                    "This looks like a scanned PDF and requires Tesseract OCR to extract text. "
                    "Please install Tesseract OCR (or upload a text-selectable PDF)."
                ),
            )

        if not PIL_AVAILABLE:
            return CVAnalysisResult(
                success=False,
                filename=filename,
                file_type=ext,
                page_count=page_count,
                is_scanned_pdf=True,
                ocr_available=True,
                warnings=warnings,
                error="Pillow (`pillow`) is required to run OCR on rendered PDF pages.",
            )

        from io import BytesIO

        ocr_pages = min(page_count, max_ocr_pages)
        if page_count > max_ocr_pages:
            warnings.append(
                f"OCR was applied to the first {max_ocr_pages} of {page_count} pages to keep processing responsive."
            )

        ocr_page_texts: list[str] = []
        for idx in range(ocr_pages):
            pix = doc[idx].get_pixmap(dpi=200)
            pil_page = Image.open(BytesIO(pix.tobytes("png"))).convert("RGB")
            page_ocr_text, _ = _run_ocr_on_pil_image(pil_page)
            ocr_page_texts.append(page_ocr_text)

        ocr_raw = "\n\n".join(ocr_page_texts)
        ocr_cleaned = clean_extracted_text(ocr_raw)
        if not ocr_cleaned:
            warnings.append("OCR finished, but no readable text could be extracted from the scanned pages.")

        return CVAnalysisResult(
            success=bool(ocr_cleaned),
            filename=filename,
            file_type=ext,
            page_count=page_count,
            raw_text=ocr_raw,
            cleaned_text=ocr_cleaned,
            char_count=len(ocr_cleaned),
            word_count=len(ocr_cleaned.split()),
            used_ocr=True,
            is_scanned_pdf=True,
            ocr_available=True,
            warnings=warnings,
            error=None if ocr_cleaned else "No readable text was found in the scanned PDF.",
        )
    except Exception as exc:
        return CVAnalysisResult(
            success=False,
            filename=filename,
            file_type=ext,
            ocr_available=ocr_status.available,
            warnings=warnings,
            error=f"An error occurred while reading the PDF: {exc}",
        )
    finally:
        doc.close()


def analyze_cv(
    file_bytes: bytes,
    filename: str,
    use_ocr_if_scanned: bool = True,
) -> tuple[CVAnalysisResult, Optional[object], Optional[object]]:
    """Unified entry point for analyzing PDF, JPG, JPEG, or PNG CVs."""
    is_valid, ext, err = validate_uploaded_file(filename, file_bytes)
    if not is_valid:
        return (
            CVAnalysisResult(success=False, filename=filename, file_type=ext, error=err),
            None,
            None,
        )

    if ext == ".pdf":
        result = extract_text_from_pdf(
            file_bytes=file_bytes,
            filename=filename,
            use_ocr_if_scanned=use_ocr_if_scanned,
        )
        return result, None, None

    return extract_text_from_image(file_bytes=file_bytes, filename=filename)
