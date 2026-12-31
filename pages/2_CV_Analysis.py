"""Page 2: Computer Vision & CV Analysis (PDF, JPG, JPEG, PNG)."""

from __future__ import annotations

import hashlib
import html
import logging
from pathlib import Path

import streamlit as st

from gemini.gemini_client import get_gemini_config
from modules.career_predictor import get_model_status
from modules.cv_analyzer import (
    INVALID_CV_WARNING,
    analyze_cv,
    detect_tesseract,
    validate_cv_document,
)
from modules.skill_matcher import extract_skills_from_text, normalize_skill_list
from modules.ui_theme import (
    SVG_ICONS,
    inject_theme_css,
    render_page_header,
    render_section_heading,
    render_sidebar,
)

logger = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _friendly_cv_error(raw_error: str | None, file_type: str | None, is_scanned_pdf: bool) -> str:
    """Log detailed extraction errors server-side and return clean user-facing copy."""
    if raw_error:
        logger.warning("CV analysis error (type=%s, scanned=%s): %s", file_type, is_scanned_pdf, raw_error)
    msg = (raw_error or "").lower()
    if "too large" in msg:
        return "This file is too large. Please upload a CV under 10 MB."
    if "unsupported file type" in msg:
        return "This file format is not supported. Please upload a PDF, JPG, JPEG, or PNG file."
    if "empty" in msg:
        return "The uploaded file appears to be empty. Please upload another valid CV."
    if "no readable text" in msg:
        return "We couldn't find readable text in this file. Please upload a clearer scan or text-based PDF."
    if "tesseract" in msg or "scanned pdf" in msg or is_scanned_pdf:
        return "We couldn't read this scanned file right now. Please upload a text-selectable PDF or try again later."
    if "open pdf" in msg or "corrupted" in msg or "no pages" in msg or file_type == ".pdf":
        return "We couldn't read this PDF. Please upload another valid PDF file."
    if "decode" in msg or "image" in msg:
        return "We couldn't read this image. Please upload a clear JPG, JPEG, or PNG file."
    return "We couldn't process this file. Please upload another valid CV."


def _friendly_cv_warning(raw_warning: str) -> str:
    """Translate internal OCR/library warnings into plain language for users."""
    lower = raw_warning.lower()
    if "opencv" in lower or "grayscale" in lower:
        logger.info("CV preprocessing note: %s", raw_warning)
        return "Standard image cleanup was used while preparing your file."
    if "tesseract" in lower:
        logger.info("OCR availability note: %s", raw_warning)
        return "Scanned text reading is temporarily unavailable. Please upload a text-selectable PDF."
    if "very little selectable text" in lower:
        return "This PDF appears to be scanned or image-based. Text reading may take a moment."
    if "no readable text" in lower:
        return "No readable text was found. Try uploading a sharper scan or a text-based PDF."
    if "first " in lower and "pages" in lower:
        return raw_warning.replace("OCR was applied to", "Text reading was applied to")
    if "preprocessing encountered" in lower:
        logger.warning("CV image preprocessing issue: %s", raw_warning)
        return "We encountered a minor issue enhancing this image, but analysis continued."
    return raw_warning


def load_styles() -> None:
    inject_theme_css()


def _render_badges(skills: list[str], badge_class: str = "cl-badge-blue") -> None:
    safe_cls = html.escape(str(badge_class), quote=True)
    rendered = " ".join(
        f'<span class="cl-badge {safe_cls}">{html.escape(str(skill), quote=True)}</span>' for skill in skills
    )
    st.markdown(rendered, unsafe_allow_html=True)


def main() -> None:
    st.set_page_config(page_title="CV Analysis | CareerLens AI", page_icon="📄", layout="wide")
    load_styles()

    ocr_status = detect_tesseract()
    render_sidebar(
        active_page="cv",
        model_info=get_model_status(),
        ocr_info=ocr_status,
        gemini_info=get_gemini_config(),
    )

    render_page_header(
        eyebrow="CV Screening",
        title="CV Analysis",
        description=(
            "Upload your CV in PDF, JPG, JPEG, or PNG format (up to 10 MB). CareerLens AI verifies "
            "that the file is a valid resume, extracts readable text including from scanned documents, "
            "and highlights skills found in your profile."
        ),
        step_label="Step 2 of 4",
        image_path="images/cv_analysis_visual.jpg",
        image_alt="CV Analysis Illustration",
    )

    c1, c2 = st.columns(2)
    with c1:
        st.markdown(
            """
            <div class="cl-info-tile cl-info-tile-brand">
                <div class="cl-info-tile-label">Accepted Formats</div>
                <div class="cl-info-tile-val">PDF, JPG, JPEG, or PNG · Maximum 10 MB</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c2:
        if ocr_status.available:
            st.markdown(
                """
                <div class="cl-info-tile cl-info-tile-ok">
                    <div class="cl-info-tile-label">Scanned CV Support</div>
                    <div class="cl-info-tile-val">Available for image and scanned PDF resumes</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                """
                <div class="cl-info-tile cl-info-tile-warn">
                    <div class="cl-info-tile-label">Scanned CV Support</div>
                    <div class="cl-info-tile-val">Unavailable right now · Text-selectable PDFs still work</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown(
        f"""
        <div class="cl-upload-head">
            <span class="cl-upload-icon">{SVG_ICONS["upload"]}</span>
            <div>
                <div class="cl-upload-title">Upload Your CV or Resume</div>
                <div class="cl-upload-sub">Drag and drop your file below or browse from your device.</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    uploaded_file = st.file_uploader(
        "Upload your CV or Resume",
        type=["pdf", "jpg", "jpeg", "png"],
        help="Accepted formats: PDF, JPG, JPEG, PNG (max 10 MB).",
        label_visibility="collapsed",
    )

    use_ocr_for_scanned = st.checkbox(
        "Automatically read scanned PDFs when needed",
        value=True,
        disabled=not ocr_status.available,
        help="Uses text recognition when a PDF contains scanned images instead of selectable text.",
    )

    if uploaded_file is not None:
        file_bytes = uploaded_file.getvalue()
        upload_signature = f"{uploaded_file.name}:{hashlib.sha256(file_bytes).hexdigest()[:16]}"

        if st.session_state.get("last_cv_upload_sig") != upload_signature:
            with st.spinner(f"Analyzing {uploaded_file.name}..."):
                result, original_img, preprocessed_img = analyze_cv(
                    file_bytes=file_bytes,
                    filename=uploaded_file.name,
                    use_ocr_if_scanned=use_ocr_for_scanned,
                )

            validation = result.validation
            if result.success and validation is None and result.cleaned_text:
                validation = validate_cv_document(result.cleaned_text)
            is_valid_cv = bool(validation.is_valid_cv) if validation is not None else False

            st.session_state["last_cv_upload_sig"] = upload_signature
            st.session_state["last_cv_upload_result"] = {
                "filename": result.filename,
                "file_type": result.file_type,
                "success": result.success,
                "is_valid_cv": is_valid_cv,
                "validation": (
                    {
                        "is_valid_cv": validation.is_valid_cv,
                        "confidence": validation.confidence,
                        "score": validation.score,
                        "threshold": validation.threshold,
                        "positive_signals": list(validation.positive_signals),
                        "negative_signals": list(validation.negative_signals),
                        "reason": validation.reason,
                    }
                    if validation is not None
                    else None
                ),
                "page_count": result.page_count,
                "word_count": result.word_count,
                "char_count": result.char_count,
                "used_ocr": result.used_ocr,
                "is_scanned_pdf": result.is_scanned_pdf,
                "raw_text": result.raw_text,
                "cleaned_text": result.cleaned_text,
                "warnings": list(result.warnings),
                "error": result.error,
                "original_img": original_img,
                "preprocessed_img": preprocessed_img,
            }

            if result.success and is_valid_cv:
                # Only update the active session CV when extraction succeeds AND it passes CV validation.
                st.session_state["cv_analysis"] = {
                    "signature": upload_signature,
                    "filename": result.filename,
                    "file_type": result.file_type,
                    "success": True,
                    "is_valid_cv": True,
                    "page_count": result.page_count,
                    "word_count": result.word_count,
                    "char_count": result.char_count,
                    "used_ocr": result.used_ocr,
                    "is_scanned_pdf": result.is_scanned_pdf,
                    "raw_text": result.raw_text,
                    "cleaned_text": result.cleaned_text,
                }
                grouped_skills = extract_skills_from_text(result.cleaned_text)
                st.session_state["cv_skills_grouped"] = grouped_skills
                st.session_state["cv_skills"] = normalize_skill_list(
                    [s for items in grouped_skills.values() for s in items]
                )
                st.toast("CV uploaded and analyzed successfully.", icon="✅")

        last_attempt = st.session_state.get("last_cv_upload_result")
        if last_attempt:
            if last_attempt.get("original_img") is not None:
                render_section_heading("Image Preview")
                img_col1, img_col2 = st.columns(2)
                with img_col1:
                    st.image(last_attempt["original_img"], caption="Uploaded Image", use_container_width=True)
                with img_col2:
                    if last_attempt.get("preprocessed_img") is not None:
                        st.image(
                            last_attempt["preprocessed_img"],
                            caption="Enhanced for Text Reading",
                            use_container_width=True,
                        )

            for warning_msg in last_attempt.get("warnings", []):
                st.warning(_friendly_cv_warning(warning_msg))

            if not last_attempt.get("success"):
                st.error(
                    _friendly_cv_error(
                        last_attempt.get("error"),
                        last_attempt.get("file_type"),
                        bool(last_attempt.get("is_scanned_pdf")),
                    )
                )
                if not ocr_status.available and (
                    last_attempt.get("file_type") != ".pdf" or last_attempt.get("is_scanned_pdf")
                ):
                    st.info("Scanned PDFs and image uploads are temporarily unavailable. Please upload a text-selectable PDF.")
                if st.session_state.get("cv_analysis", {}).get("success"):
                    st.info(
                        f"Your previous valid CV (**{st.session_state['cv_analysis']['filename']}**) is still loaded."
                    )
            elif not last_attempt.get("is_valid_cv", False):
                st.warning(INVALID_CV_WARNING)
                val_info = last_attempt.get("validation") or {}
                with st.expander("Why was this document not accepted?"):
                    pos = val_info.get("positive_signals") or []
                    neg = val_info.get("negative_signals") or []
                    st.write(
                        "A valid CV typically includes at least two clear sections such as contact details, "
                        "education, skills, projects, or work experience."
                    )
                    if pos:
                        st.write("**Resume sections recognized:** " + ", ".join(pos))
                    if neg:
                        st.write("**Signals of a non-CV document:** " + ", ".join(neg))
                if st.session_state.get("cv_analysis", {}).get("success"):
                    st.info(
                        f"Your previous valid CV (**{st.session_state['cv_analysis']['filename']}**) is still loaded."
                    )

    active_cv = st.session_state.get("cv_analysis")
    if active_cv and active_cv.get("success") and active_cv.get("cleaned_text"):
        # Safety check: if session state somehow holds an unvalidated doc, verify before rendering skills.
        if active_cv.get("is_valid_cv") is False:
            active_cv = None
    if active_cv and active_cv.get("success") and active_cv.get("cleaned_text"):
        st.success(
            f"CV analysis ready: **{active_cv['filename']}** "
            f"({'read from scanned document' if active_cv.get('used_ocr') else 'read from text PDF'})."
        )

        # Extracted text preview (edits directly drive skill extraction & downloads)
        render_section_heading(
            "Extracted Text Preview",
            "Review or edit your extracted text below. Detected skills update automatically.",
        )
        editor_key = f"cv_text_editor_{active_cv.get('signature', active_cv['filename'])}"
        edited_text = st.text_area(
            "Review or edit your extracted CV text (skill matches update automatically)",
            value=active_cv["cleaned_text"],
            height=260,
            key=editor_key,
            label_visibility="collapsed",
        )

        if edited_text != active_cv["cleaned_text"]:
            active_cv["cleaned_text"] = edited_text
            active_cv["char_count"] = len(edited_text)
            active_cv["word_count"] = len(edited_text.split())
            st.session_state["cv_analysis"] = active_cv

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Pages", active_cv.get("page_count", 0))
        m2.metric("Words", len(edited_text.split()))
        m3.metric("Characters", len(edited_text))
        m4.metric("Reading Mode", "Scanned" if active_cv.get("used_ocr") else "Text PDF")

        st.download_button(
            "Download Extracted Text (.txt)",
            data=edited_text,
            file_name=f"{Path(active_cv['filename']).stem}_extracted.txt",
            mime="text/plain",
        )

        # Re-extract skills strictly from the current (possibly user-edited) text
        grouped_skills = extract_skills_from_text(edited_text)
        flat_skills = normalize_skill_list([s for items in grouped_skills.values() for s in items])
        st.session_state["cv_skills"] = flat_skills
        st.session_state["cv_skills_grouped"] = grouped_skills

        st.markdown('<div class="cl-divider"></div>', unsafe_allow_html=True)
        render_section_heading(
            f"Skills Detected in CV ({len(flat_skills)})",
            "Matched strictly from the extracted text above. No unstated skills are added or assumed.",
        )

        if not grouped_skills:
            st.info(
                "No recognized skills were detected in this CV yet. You can add additional "
                "skills manually in Career Assessment or Skill Gap Analysis."
            )
        else:
            for category, items in grouped_skills.items():
                st.markdown(f"**{category}**")
                _render_badges(items, badge_class="cl-badge-purple")

            st.info(
                "Note: Detected CV skills are keyword matches extracted from your uploaded document, "
                "not verified work experience or assessment ratings. Review and confirm them in "
                "Career Assessment or Skill Gap Analysis."
            )
            nav_col1, nav_col2 = st.columns(2)
            with nav_col1:
                st.page_link(
                    "pages/1_Career_Assessment.py",
                    label="Review in Career Assessment",
                    icon="🎯",
                    use_container_width=True,
                )
            with nav_col2:
                st.page_link(
                    "pages/3_Skill_Gap_Analysis.py",
                    label="Proceed to Skill Gap Analysis",
                    icon="🧩",
                    use_container_width=True,
                )


if __name__ == "__main__":
    main()
