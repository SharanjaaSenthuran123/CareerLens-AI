"""CV upload validation, PDF text extraction, image preprocessing, and OCR."""

from __future__ import annotations

import logging
import os
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

ALLOWED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png"}
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png"}
MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB upload limit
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


INVALID_CV_WARNING = (
    "This document does not appear to be a CV or Resume. Please upload a valid CV."
)


@dataclass
class CVValidationResult:
    """Explainable multi-indicator assessment of whether extracted text is a CV/resume."""

    is_valid_cv: bool
    confidence: str
    score: int
    threshold: int = 5
    positive_signals: list[str] = field(default_factory=list)
    negative_signals: list[str] = field(default_factory=list)
    reason: str = ""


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
    validation: Optional[CVValidationResult] = None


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


def validate_uploaded_file(
    filename: str,
    file_bytes: bytes,
    max_size_bytes: int = MAX_FILE_SIZE_BYTES,
) -> tuple[bool, str, str]:
    """Validate uploaded file extension, non-empty payload, and maximum file size."""
    if not filename:
        return False, "", "No filename was provided."

    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        allowed_list = ", ".join(sorted(e.lstrip(".").upper() for e in ALLOWED_EXTENSIONS))
        return False, ext, f"Unsupported file type `{ext or 'unknown'}`. Allowed formats: {allowed_list}."

    if not file_bytes:
        return False, ext, "The uploaded file appears to be empty."

    if len(file_bytes) > max_size_bytes:
        max_mb = max_size_bytes / (1024 * 1024)
        actual_mb = len(file_bytes) / (1024 * 1024)
        return (
            False,
            ext,
            f"File is too large ({actual_mb:.1f} MB). Maximum allowed size is {max_mb:.0f} MB.",
        )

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


def _run_ocr_on_pil_image(pil_image, lang: str = "eng") -> tuple[str, object]:
    """Run OpenCV preprocessing + pytesseract OCR (default English) on a PIL Image."""
    status = detect_tesseract()
    if not status.available:
        raise RuntimeError(status.message)

    processed, preview_pil = preprocess_image_for_ocr(pil_image)
    ocr_text = pytesseract.image_to_string(processed, lang=lang, config="--oem 3 --psm 6")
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
        logger.warning("Failed to decode uploaded image '%s': %s", filename, exc)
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
        logger.warning("OCR failed for image '%s': %s", filename, exc)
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
        logger.warning("Failed to open PDF '%s': %s", filename, exc)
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
        logger.warning("Error reading PDF '%s': %s", filename, exc)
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


def _match_heading_line(lines: list[str], patterns: tuple[str, ...]) -> Optional[str]:
    """Match a short section heading line (tolerating bullets, numbering, pipes, stars, and colons)."""
    combined = r"^(?:" + "|".join(patterns) + r")(?:\s*[:\|\-\u2013\u2014].{0,25})?$"
    rx = re.compile(combined, re.IGNORECASE)
    for line in lines:
        stripped = line.strip()
        if not stripped or len(stripped) > 70:
            continue
        # Strip decorative markdown/banner borders and leading numbering/bullets.
        cleaned_hdr = re.sub(r"^[\-\*\u2022\#\=\_\|~\d\.\)\s]+", "", stripped)
        cleaned_hdr = re.sub(r"[\-\*\u2022\#\=\_\|~:\s]+$", "", cleaned_hdr)
        if not cleaned_hdr or len(cleaned_hdr) > 65:
            continue
        if rx.match(cleaned_hdr):
            return stripped
    return None


def validate_cv_document(text: str, threshold: int = 5) -> CVValidationResult:
    """Conservatively check whether extracted text resembles a genuine CV or Resume.

    Uses multiple weighted structural indicators (explicit CV/Resume labels, contact info,
    section headings, degree/date patterns) minus strong non-CV indicators (academic report,
    research paper, assignment, or invoice structure). Never relies on filenames or a single
    generic word such as 'skills', 'communication', 'teamwork', or 'education'.
    """
    cleaned = clean_extracted_text(text or "")
    if len(cleaned) < 25 or len(cleaned.split()) < 4:
        return CVValidationResult(
            is_valid_cv=False,
            confidence="low",
            score=0,
            threshold=threshold,
            negative_signals=["Document contains too little readable text to be a CV or Resume."],
            reason=INVALID_CV_WARNING,
        )

    lines = [ln.strip() for ln in cleaned.split("\n") if ln.strip()]
    lower = cleaned.lower()
    top_window = "\n".join(lines[:12])

    score = 0
    positive_signals: list[str] = []
    negative_signals: list[str] = []
    distinct_categories: set[str] = set()

    # 1. Explicit CV / Resume title or label (avoiding false match on 'computer vision')
    if re.search(
        r"(?im)^\s*(?:[\-\*\u2022\|\s]{0,4})(?:curriculum\s+vitae|r[eé]sum[eé]|bio[\-\s]?data|c\.?\s*v\.?)(?:\s*[:\|\-\u2013\u2014].{0,35})?$",
        top_window,
    ) or re.search(r"\b(?:curriculum\s+vitae|r[eé]sum[eé])\b", top_window, re.IGNORECASE):
        score += 3
        positive_signals.append("Explicit CV/Resume title or header")
        distinct_categories.add("title")

    # 2. Contact information patterns (capped at +4 so a brochure/cover page cannot pass alone)
    contact_points = 0
    if re.search(r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}\b", cleaned):
        contact_points += 2
        positive_signals.append("Contact email address")
    if re.search(
        r"(?:(?<!\d)(?:\+\d{1,3}[\s\-\.]?)?(?:\(?\d{2,4}\)?[\s\-\.]){1,3}\d{3,5}(?!\d))",
        cleaned,
    ):
        # Confirm matched phone-like segments actually carry >= 7 digits and aren't just dates/years
        phone_candidates = re.findall(
            r"(?<!\d)(?:\+\d{1,3}[\s\-\.]?)?(?:\(?\d{2,4}\)?[\s\-\.]){1,3}\d{3,5}(?!\d)",
            cleaned,
        )
        valid_phone = False
        for cand in phone_candidates:
            digits = re.sub(r"\D", "", cand)
            if 7 <= len(digits) <= 15 and not re.fullmatch(r"(19|20)\d{2}(19|20)\d{2}", digits):
                valid_phone = True
                break
        if valid_phone:
            contact_points += 2
            positive_signals.append("Contact phone number")
    if re.search(
        r"\b(?:linkedin\.com/in/|github\.com/|gitlab\.com/|behance\.net/|kaggle\.com/|dribbble\.com/)\S*",
        cleaned,
        re.IGNORECASE,
    ):
        contact_points += 2
        positive_signals.append("Professional profile link (LinkedIn/GitHub/portfolio)")

    if contact_points > 0:
        score += min(contact_points, 4)
        distinct_categories.add("contact")

    # 3. Resume / CV section headings (line-anchored, NOT prose word hits)
    section_defs: list[tuple[str, str, int, tuple[str, ...]]] = [
        (
            "education",
            "Education / Qualifications section heading",
            2,
            (
                r"education(?:al)?(?:\s+background|\s+qualifications|\s+history)?",
                r"academic\s+(?:background|qualifications|history|profile)",
                r"qualifications",
            ),
        ),
        (
            "skills",
            "Skills / Technical Skills section heading",
            2,
            (
                r"(?:technical|core|key|relevant|professional|soft|digital|programming)?\s*skills(?:\s*(?:&|and)\s*(?:competencies|tools|technologies|interests|languages))?",
                r"core\s+competencies",
                r"technical\s+(?:stack|proficiencies|expertise)",
                r"tools\s*(?:&|and)\s*technologies",
                r"programming\s+languages",
                r"areas\s+of\s+expertise",
            ),
        ),
        (
            "experience",
            "Work / Professional Experience section heading",
            2,
            (
                r"(?:work|professional|employment|career|industry|relevant|practical)?\s*experience",
                r"employment\s+history",
                r"work\s+history",
                r"internships?(?:\s+experience)?",
            ),
        ),
        (
            "projects",
            "Projects section heading",
            2,
            (
                r"(?:academic|personal|selected|key|university|software|major|notable)?\s*projects?",
            ),
        ),
        (
            "summary",
            "Professional Summary / Career Objective section heading",
            2,
            (
                r"(?:professional|career|personal|executive)?\s*summary",
                r"(?:career|professional)\s+objective",
                r"objective",
                r"(?:personal\s+)?profile",
                r"about\s+me",
            ),
        ),
        (
            "certifications",
            "Certifications / Awards section heading",
            1,
            (
                r"certifications?(?:\s*(?:&|and)\s*(?:licenses|courses|training))?",
                r"certificates?",
                r"licenses?\s*(?:&|and)\s*certifications?",
                r"(?:honors?|honours?|awards?)(?:\s*(?:&|and)\s*achievements?)?",
                r"achievements?",
            ),
        ),
        (
            "supporting",
            "Supporting CV section (Languages/Volunteer/Referees)",
            1,
            (
                r"referees?",
                r"references\s+available",
                r"languages?(?:\s+known)?",
                r"volunteer(?:ing)?(?:\s+experience)?",
                r"extra[\-\s]?curricular(?:\s+activities)?",
                r"activities\s*(?:&|and)\s*leadership",
            ),
        ),
    ]

    for cat_id, label, pts, pats in section_defs:
        matched_line = _match_heading_line(lines, pats)
        if matched_line:
            score += pts
            positive_signals.append(f"{label} (`{matched_line[:40]}`)")
            distinct_categories.add(cat_id)

    # 4. Degree / credential tokens and employment/education date ranges (supporting evidence only)
    has_degree = bool(
        re.search(
            r"\b(?:b\.?\s?sc\.?|m\.?\s?sc\.?|b\.?\s?eng\.?|b\.?\s?a\.?|m\.?\s?a\.?|b\.?\s?tech|m\.?\s?tech|"
            r"bachelor\s+of|master\s+of|ph\.?\s?d\.?|cgpa|gpa|undergraduate)\b",
            cleaned,
            re.IGNORECASE,
        )
    )
    has_date_range = bool(
        re.search(
            r"\b(?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+)?(19|20)\d{2}"
            r"\s*(?:\-|–|—|to)\s*"
            r"(?:present|current|ongoing|now|(?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+)?(19|20)\d{2})\b",
            cleaned,
            re.IGNORECASE,
        )
    )
    if has_degree and distinct_categories:
        score += 1
        positive_signals.append("Academic degree or GPA indicator")
    if has_date_range and distinct_categories:
        score += 1
        positive_signals.append("Timeline / date-range entries")

    # 5. Negative non-CV document indicators (reports, assignments, research papers, invoices)
    has_intro = bool(_match_heading_line(lines, (r"introduction", r"background\s*(?:&|and)?\s*context")))
    has_conclusion = bool(_match_heading_line(lines, (r"conclusion(?:s)?(?:\s*(?:&|and)\s*recommendations?)?",)))
    if has_intro and has_conclusion:
        score -= 4
        negative_signals.append("Contains report/paper Introduction and Conclusion sections")

    report_patterns: list[tuple[str, str, int]] = [
        (r"\babstract\b", "Academic paper/report Abstract section", 3),
        (r"\bliterature\s+review\b", "Literature Review section", 3),
        (r"\b(?:research\s+)?methodology\b", "Methodology section", 3),
        (r"\btable\s+of\s+contents\b", "Table of Contents", 3),
        (r"\blist\s+of\s+(?:figures|tables)\b", "List of Figures/Tables", 3),
        (r"\b(?:mini[\-\s]?report|mini[\-\s]?project\s+report|project\s+report|lab\s+report|final\s+report|term\s+paper|coursework|assignment\s+\d*|thesis|dissertation)\b", "Academic report / assignment / thesis terminology", 4),
        (r"\b(?:submitted\s+(?:by|to)|course\s+code|module\s+code|student\s+id|registration\s+no\.?|prepared\s+for|instructor\s*:|lecturer\s*:)\b", "Academic submission metadata", 3),
        (r"\b(?:problem\s+statement|case\s+study|findings\s+and\s+analysis|executive\s+summary|acknowledgements?)\b", "Report/case-study structure terminology", 2),
        (r"\b(?:doi\s*:\s*10\.|issn\b|isbn\b|et\s+al\.|keywords\s*:)\b", "Research publication metadata (DOI/ISSN/et al./Keywords)", 3),
    ]
    for pat, desc, penalty in report_patterns:
        if re.search(pat, lower):
            score -= penalty
            negative_signals.append(desc)

    # Academic reference citation density
    bracket_cites = re.findall(r"\[\d{1,3}\]", cleaned)
    author_year_cites = re.findall(r"\([A-Z][A-Za-z]+(?:\s+et\s+al\.?)?,?\s+(?:19|20)\d{2}\)", cleaned)
    if len(bracket_cites) >= 3 or len(author_year_cites) >= 3:
        score -= 3
        negative_signals.append("Dense academic in-text citations detected")

    # Invoice / billing / financial document markers
    invoice_hits = sum(
        1
        for pat in (
            r"\binvoice(?:\s+(?:no|number|#))?\b",
            r"\bbill\s+to\b",
            r"\bship\s+to\b",
            r"\bsubtotal\b",
            r"\b(?:total|amount)\s+due\b",
            r"\bunit\s+price\b",
            r"\bpurchase\s+order\b",
            r"\bpayment\s+terms\b",
            r"\bvat\b",
        )
        if re.search(pat, lower)
    )
    if invoice_hits >= 2:
        score -= 6
        negative_signals.append("Invoice / billing document indicators detected")

    # Decision rule: require BOTH threshold score AND >= 2 distinct positive indicator categories
    is_valid = (score >= threshold) and (len(distinct_categories) >= 2)
    if is_valid and score >= 9:
        confidence = "high"
    elif is_valid:
        confidence = "medium"
    else:
        confidence = "low"

    if is_valid:
        reason = "Document structure matches typical CV/Resume indicators."
    else:
        reason = INVALID_CV_WARNING

    return CVValidationResult(
        is_valid_cv=is_valid,
        confidence=confidence,
        score=score,
        threshold=threshold,
        positive_signals=positive_signals,
        negative_signals=negative_signals,
        reason=reason,
    )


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
        if result.success and result.cleaned_text:
            result.validation = validate_cv_document(result.cleaned_text)
        return result, None, None

    result, orig_img, prep_img = extract_text_from_image(file_bytes=file_bytes, filename=filename)
    if result.success and result.cleaned_text:
        result.validation = validate_cv_document(result.cleaned_text)
    return result, orig_img, prep_img
