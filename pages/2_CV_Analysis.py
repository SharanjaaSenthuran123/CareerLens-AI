"""Page 2: Computer Vision & CV Analysis (PDF, JPG, JPEG, PNG)."""

from __future__ import annotations

import hashlib
import html
from pathlib import Path

import streamlit as st

from modules.cv_analyzer import (
    OPENCV_AVAILABLE,
    PYMUPDF_AVAILABLE,
    analyze_cv,
    detect_tesseract,
)
from modules.skill_matcher import extract_skills_from_text, normalize_skill_list

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CSS_PATH = PROJECT_ROOT / "assets" / "styles.css"


def load_styles() -> None:
    if CSS_PATH.is_file():
        st.markdown(f"<style>{CSS_PATH.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def _render_badges(skills: list[str], badge_class: str = "cl-badge-blue") -> None:
    safe_cls = html.escape(str(badge_class), quote=True)
    rendered = " ".join(
        f'<span class="cl-badge {safe_cls}">{html.escape(str(skill), quote=True)}</span>' for skill in skills
    )
    st.markdown(rendered, unsafe_allow_html=True)


def main() -> None:
    st.set_page_config(page_title="CV Analysis | CareerLens AI", page_icon="📄", layout="wide")
    load_styles()

    st.markdown(
        """
        <div class="cl-hero-compact">
            <span class="cl-eyebrow">Module 2 · Computer Vision &amp; Document Parsing</span>
            <h1 class="cl-page-title">CV Analysis</h1>
            <p class="cl-hero-desc">
                Upload your CV in <strong>PDF, JPG, JPEG, or PNG</strong> format. Text-based PDFs
                are extracted with PyMuPDF; images and scanned PDFs use OpenCV preprocessing and
                pytesseract OCR when Tesseract OCR is installed.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    ocr_status = detect_tesseract()
    c1, c2, c3 = st.columns(3)
    with c1:
        st.info(f"**PyMuPDF (PDF Parsing):** {'Available' if PYMUPDF_AVAILABLE else 'Missing'}")
    with c2:
        st.info(f"**OpenCV (Preprocessing):** {'Available' if OPENCV_AVAILABLE else 'Missing'}")
    with c3:
        if ocr_status.available:
            st.success(f"**Tesseract OCR:** v{ocr_status.version}")
        else:
            st.warning("**Tesseract OCR:** Not installed (optional for text PDFs)")

    if not ocr_status.available:
        with st.expander("How to install Tesseract OCR on Windows (for scanned PDFs & images)"):
            st.markdown(ocr_status.install_instructions)

    uploaded_file = st.file_uploader(
        "Upload your CV file",
        type=["pdf", "jpg", "jpeg", "png"],
        help="Accepted formats: PDF, JPG, JPEG, PNG.",
    )

    use_ocr_for_scanned = st.checkbox(
        "Use OCR fallback automatically if a PDF appears to be scanned",
        value=True,
        disabled=not ocr_status.available,
        help="Requires Tesseract OCR to be installed on your system.",
    )

    if uploaded_file is not None:
        file_bytes = uploaded_file.getvalue()
        upload_signature = f"{uploaded_file.name}:{hashlib.sha256(file_bytes).hexdigest()[:16]}"

        if st.session_state.get("last_cv_upload_sig") != upload_signature:
            with st.spinner(f"Analyzing `{uploaded_file.name}`..."):
                result, original_img, preprocessed_img = analyze_cv(
                    file_bytes=file_bytes,
                    filename=uploaded_file.name,
                    use_ocr_if_scanned=use_ocr_for_scanned,
                )

            st.session_state["last_cv_upload_sig"] = upload_signature
            st.session_state["last_cv_upload_result"] = {
                "filename": result.filename,
                "file_type": result.file_type,
                "success": result.success,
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

            if result.success:
                # Only update the active session CV when extraction succeeds.
                st.session_state["cv_analysis"] = {
                    "signature": upload_signature,
                    "filename": result.filename,
                    "file_type": result.file_type,
                    "success": True,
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

        last_attempt = st.session_state.get("last_cv_upload_result")
        if last_attempt:
            if last_attempt.get("original_img") is not None:
                st.markdown('<div class="cl-section-title">Image Preprocessing Preview</div>', unsafe_allow_html=True)
                img_col1, img_col2 = st.columns(2)
                with img_col1:
                    st.image(last_attempt["original_img"], caption="Original Uploaded Image", use_container_width=True)
                with img_col2:
                    if last_attempt.get("preprocessed_img") is not None:
                        st.image(
                            last_attempt["preprocessed_img"],
                            caption="Preprocessed for OCR (Grayscale, Denoised & Adaptive Threshold)",
                            use_container_width=True,
                        )

            for warning_msg in last_attempt.get("warnings", []):
                st.warning(warning_msg)

            if not last_attempt.get("success"):
                st.error(last_attempt.get("error") or "Unable to extract text from the uploaded file.")
                if not ocr_status.available and (
                    last_attempt.get("file_type") != ".pdf" or last_attempt.get("is_scanned_pdf")
                ):
                    st.info(ocr_status.install_instructions)
                if st.session_state.get("cv_analysis", {}).get("success"):
                    st.info(
                        f"Keeping your previous successful CV analysis (**{st.session_state['cv_analysis']['filename']}**) "
                        "in session."
                    )

    active_cv = st.session_state.get("cv_analysis")
    if active_cv and active_cv.get("success") and active_cv.get("cleaned_text"):
        st.success(
            f"Active CV: **{active_cv['filename']}** "
            f"({'OCR via pytesseract' if active_cv.get('used_ocr') else 'Direct text via PyMuPDF'})."
        )

        # Extracted text preview (edits directly drive skill extraction & downloads)
        st.markdown('<div class="cl-section-title">Extracted Text Preview</div>', unsafe_allow_html=True)
        editor_key = f"cv_text_editor_{active_cv.get('signature', active_cv['filename'])}"
        edited_text = st.text_area(
            "Cleaned CV Text (edits update detected skills automatically)",
            value=active_cv["cleaned_text"],
            height=260,
            key=editor_key,
        )

        if edited_text != active_cv["cleaned_text"]:
            active_cv["cleaned_text"] = edited_text
            active_cv["char_count"] = len(edited_text)
            active_cv["word_count"] = len(edited_text.split())
            st.session_state["cv_analysis"] = active_cv

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Pages", active_cv.get("page_count", 0))
        m2.metric("Words Extracted", len(edited_text.split()))
        m3.metric("Characters", len(edited_text))
        m4.metric("OCR Used", "Yes" if active_cv.get("used_ocr") else "No")

        st.download_button(
            "Download Extracted Text (.txt)",
            data=edited_text,
            file_name=f"{Path(active_cv['filename']).stem}_extracted.txt",
            mime="text/plain",
        )

        if active_cv.get("raw_text"):
            with st.expander("View Raw Uncleaned Text"):
                st.text(active_cv["raw_text"])

        # Re-extract skills strictly from the current (possibly user-edited) text
        grouped_skills = extract_skills_from_text(edited_text)
        flat_skills = normalize_skill_list([s for items in grouped_skills.values() for s in items])
        st.session_state["cv_skills"] = flat_skills
        st.session_state["cv_skills_grouped"] = grouped_skills

        st.markdown('<div class="cl-divider"></div>', unsafe_allow_html=True)
        st.markdown(
            f'<div class="cl-section-title">Skills Detected in CV ({len(flat_skills)})</div>',
            unsafe_allow_html=True,
        )
        st.caption(
            "Skills below are matched strictly against terms found in the text box above using "
            "transparent word-boundary rules. No skills are fabricated."
        )

        if not grouped_skills:
            st.info(
                "No taxonomy skills were matched in the extracted text. You can add additional "
                "skills manually on the Career Assessment or Skill Gap Analysis pages."
            )
        else:
            for category, items in grouped_skills.items():
                st.markdown(f"**{category}**")
                _render_badges(items, badge_class="cl-badge-purple")

            st.page_link(
                "pages/3_Skill_Gap_Analysis.py",
                label="Proceed to Skill Gap Analysis",
                icon="🧩",
            )


if __name__ == "__main__":
    main()

