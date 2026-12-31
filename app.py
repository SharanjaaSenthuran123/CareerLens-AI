"""CareerLens AI — Intelligent Career Prediction & Guidance Platform."""

from __future__ import annotations

import html
from pathlib import Path

import streamlit as st

from gemini.gemini_client import get_gemini_config, verify_gemini_connection
from modules.career_predictor import get_model_status
from modules.cv_analyzer import detect_tesseract

PROJECT_ROOT = Path(__file__).resolve().parent
CSS_PATH = PROJECT_ROOT / "assets" / "styles.css"


def load_styles() -> None:
    """Inject the shared navy, royal blue, and purple SaaS stylesheet."""
    if CSS_PATH.is_file():
        css = CSS_PATH.read_text(encoding="utf-8")
        st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def render_sidebar_status() -> None:
    """Render branding and real-time component readiness in the sidebar."""
    model_info = get_model_status()
    ocr_info = detect_tesseract()
    gemini_info = get_gemini_config()

    gemini_health = st.session_state.get("gemini_health")
    if gemini_health is not None:
        gemini_badge = f"🟢 Gemini API: {gemini_health.status_label}" if gemini_health.connected else f"🔴 Gemini API: {gemini_health.status_label}"
    elif gemini_info.is_ready:
        gemini_badge = "🟡 Gemini API: Configured (Untested)"
    else:
        gemini_badge = "🟡 Gemini API: Not Configured"

    with st.sidebar:
        st.markdown(
            """
            <div class="cl-brand">
                <div class="cl-brand-name">CareerLens AI</div>
                <div class="cl-brand-sub">Discover Your Potential. Shape Your Future.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown("**System Readiness**")
        st.markdown(
            f"{'🟢' if model_info['available'] else '🟡'} ML Model: "
            f"{'Ready' if model_info['available'] else 'Not Trained'}"
        )
        st.markdown(
            f"{'🟢' if ocr_info.available else '🟡'} Tesseract OCR: "
            f"{'Available' if ocr_info.available else 'Not Installed'}"
        )
        st.markdown(gemini_badge)

        st.markdown('<div class="cl-divider"></div>', unsafe_allow_html=True)
        st.markdown("**Session Progress**")
        st.markdown(
            f"{'✅' if st.session_state.get('assessment_profile') else '⬜'} Career Assessment"
        )
        st.markdown(
            f"{'✅' if st.session_state.get('cv_analysis') else '⬜'} CV Analysis"
        )
        st.markdown(
            f"{'✅' if st.session_state.get('skill_gap') else '⬜'} Skill Gap Analysis"
        )
        st.markdown(
            f"{'✅' if st.session_state.get('generated_roadmap') else '⬜'} Career Roadmap"
        )


def main() -> None:
    st.set_page_config(
        page_title="CareerLens AI — Intelligent Career Prediction & Guidance",
        page_icon="🎯",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    load_styles()
    render_sidebar_status()

    model_info = get_model_status()
    ocr_info = detect_tesseract()
    gemini_info = get_gemini_config()

    # Hero Banner
    st.markdown(
        """
        <div class="cl-hero">
            <span class="cl-eyebrow">Intelligent Career Guidance Platform</span>
            <h1 class="cl-hero-title">CareerLens AI</h1>
            <div class="cl-tagline">Discover Your Potential. Shape Your Future.</div>
            <p class="cl-hero-desc">
                An integrated university AI platform combining structured career assessment,
                scikit-learn machine learning readiness, Computer Vision &amp; OCR CV analysis,
                transparent NLP skill-gap matching, and Google Gemini guidance to help students
                plan their career journey with clarity and honesty.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Real System Status Row (zero fabricated statistics)
    st.markdown('<div class="cl-section-title">Live Platform Status</div>', unsafe_allow_html=True)
    s1, s2, s3, s4 = st.columns(4)

    with s1:
        badge_cls = "cl-badge-green" if model_info["available"] else "cl-badge-amber"
        label = "Model Loaded" if model_info["available"] else "Awaiting Dataset"
        detail = model_info.get("model_name", "No trained model yet") if model_info["available"] else "No trained model file"
        st.markdown(
            f"""
            <div class="cl-status-card">
                <div class="cl-status-label">ML Career Predictor</div>
                <div class="cl-status-value">{html.escape(str(detail), quote=True)}</div>
                <span class="cl-badge {badge_cls}">{html.escape(str(label), quote=True)}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with s2:
        badge_cls = "cl-badge-green" if ocr_info.available else "cl-badge-amber"
        label = f"v{ocr_info.version}" if ocr_info.available and ocr_info.version else ("Ready" if ocr_info.available else "Not Installed")
        detail = "PDF & Image OCR" if ocr_info.available else "Text PDFs Only"
        st.markdown(
            f"""
            <div class="cl-status-card">
                <div class="cl-status-label">CV Analysis &amp; OCR</div>
                <div class="cl-status-value">{html.escape(str(detail), quote=True)}</div>
                <span class="cl-badge {badge_cls}">{html.escape(str(label), quote=True)}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with s3:
        gemini_health = st.session_state.get("gemini_health")
        if gemini_health is not None and gemini_health.connected:
            badge_cls = "cl-badge-green"
            label = "Verified Live"
            detail = gemini_health.model or gemini_info.model_name or "Gemini Ready"
        elif gemini_health is not None and not gemini_health.connected:
            badge_cls = "cl-badge-red"
            label = gemini_health.status_label
            detail = gemini_health.model or "Check .env"
        elif gemini_info.is_ready:
            badge_cls = "cl-badge-purple"
            label = "Configured (Click to Test)"
            detail = gemini_info.model_name or "Configured"
        else:
            badge_cls = "cl-badge-amber"
            label = "Setup Needed"
            detail = "No API Key / Model"
        st.markdown(
            f"""
            <div class="cl-status-card">
                <div class="cl-status-label">Google Gemini AI</div>
                <div class="cl-status-value">{html.escape(str(detail), quote=True)}</div>
                <span class="cl-badge {badge_cls}">{html.escape(str(label), quote=True)}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if gemini_info.is_ready:
            if st.button("Verify Gemini Connection", key="btn_verify_gemini", use_container_width=True):
                with st.spinner("Testing Gemini API & model..."):
                    check = verify_gemini_connection()
                st.session_state["gemini_health"] = check
                st.rerun()

    with s4:
        completed = sum(
            [
                bool(st.session_state.get("assessment_profile")),
                bool(st.session_state.get("cv_analysis")),
                bool(st.session_state.get("skill_gap")),
                bool(st.session_state.get("generated_roadmap")),
            ]
        )
        badge_cls = "cl-badge-blue" if completed == 0 else ("cl-badge-green" if completed == 4 else "cl-badge-purple")
        st.markdown(
            f"""
            <div class="cl-status-card">
                <div class="cl-status-label">Your Session Progress</div>
                <div class="cl-status-value">{completed} of 4 modules used</div>
                <span class="cl-badge {badge_cls}">{'Ready to Start' if completed == 0 else 'In Progress'}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

    gemini_health = st.session_state.get("gemini_health")
    if gemini_health is not None and not gemini_health.connected:
        st.error(f"**Gemini API Check Failed ({gemini_health.status_label}):** {gemini_health.message}")
    elif gemini_health is not None and gemini_health.connected:
        st.success(f"**Gemini API Verified:** {gemini_health.message}")

    # Core Capabilities
    st.markdown('<div class="cl-section-title">Platform Capabilities</div>', unsafe_allow_html=True)

    c1, c2 = st.columns(2)
    with c1:
        st.markdown(
            """
            <div class="cl-card">
                <div class="cl-card-icon">🎯</div>
                <div class="cl-card-title">Career Prediction &amp; Assessment</div>
                <p class="cl-card-body">
                    Complete a structured assessment covering your education, technical skills,
                    programming languages, interests, and core abilities. Inputs are validated and
                    prepared for a scikit-learn Random Forest classifier (strictly separated from
                    Gemini explanations). No fake predictions are shown before a real model is trained.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.page_link("pages/1_Career_Assessment.py", label="Open Career Assessment", icon="🎯", use_container_width=True)

    with c2:
        st.markdown(
            """
            <div class="cl-card">
                <div class="cl-card-icon">📄</div>
                <div class="cl-card-title">Computer Vision &amp; CV Analysis</div>
                <p class="cl-card-body">
                    Upload PDF, JPG, JPEG, or PNG resumes. Text-based PDFs are parsed directly with
                    PyMuPDF, while images and scanned PDFs go through OpenCV preprocessing and
                    pytesseract OCR (with clear guidance whenever Tesseract is not installed).
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.page_link("pages/2_CV_Analysis.py", label="Open CV Analysis", icon="📄", use_container_width=True)

    st.markdown("<div style='height:0.6rem'></div>", unsafe_allow_html=True)

    c3, c4 = st.columns(2)
    with c3:
        st.markdown(
            """
            <div class="cl-card">
                <div class="cl-card-icon">🧩</div>
                <div class="cl-card-title">Skill Gap Analysis</div>
                <p class="cl-card-body">
                    Identify and normalize technical skills from your assessment profile and uploaded
                    CV. Compare them transparently against curated reference skill profiles to see
                    exact matching skills, missing core requirements, and prioritized next steps.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.page_link("pages/3_Skill_Gap_Analysis.py", label="Open Skill Gap Analysis", icon="🧩", use_container_width=True)

    with c4:
        st.markdown(
            """
            <div class="cl-card">
                <div class="cl-card-icon">🗺️</div>
                <div class="cl-card-title">Personalised Career Roadmap</div>
                <p class="cl-card-body">
                    Generate a structured short-, medium-, and long-term learning roadmap powered by
                    Google Gemini using your real assessment, CV, and skill-gap context—complete with
                    technologies, progressive project ideas, milestones, and interactive Q&amp;A.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.page_link("pages/4_Career_Roadmap.py", label="Open Career Roadmap", icon="🗺️", use_container_width=True)

    # Get Started Workflow
    st.markdown('<div class="cl-divider"></div>', unsafe_allow_html=True)
    st.markdown('<div class="cl-section-title">Get Started in 4 Steps</div>', unsafe_allow_html=True)

    st.markdown(
        """
        <div class="cl-step">
            <div class="cl-step-num">Step 1</div>
            <div class="cl-step-title">Complete Your Career Assessment</div>
            <p class="cl-step-desc">Enter your education level, skills, languages, interests, and problem-solving/communication ratings.</p>
        </div>
        <div class="cl-step">
            <div class="cl-step-num">Step 2</div>
            <div class="cl-step-title">Upload &amp; Parse Your CV</div>
            <p class="cl-step-desc">Extract clean text and automatically detect skills from a PDF or image resume.</p>
        </div>
        <div class="cl-step">
            <div class="cl-step-num">Step 3</div>
            <div class="cl-step-title">Inspect Your Skill Gap</div>
            <p class="cl-step-desc">Compare your detected skills against target computing roles to pinpoint core gaps.</p>
        </div>
        <div class="cl-step">
            <div class="cl-step-num">Step 4</div>
            <div class="cl-step-title">Generate Your Personalised Roadmap</div>
            <p class="cl-step-desc">Configure your Gemini API key in <code>.env</code> to turn your profile into a tailored action plan.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not gemini_info.is_ready or not model_info["available"] or not ocr_info.available:
        with st.expander("Setup Notes for Optional Integrations"):
            if not model_info["available"]:
                st.info(
                    "**ML Model:** No trained artifact exists at `models/career_model.joblib` yet. "
                    "Add a verified, documented dataset to `data/` and train using `modules/career_predictor.py`."
                )
            if not ocr_info.available:
                st.info(
                    "**Tesseract OCR:** Not installed on this machine. Text-selectable PDFs work immediately "
                    "via PyMuPDF; install Tesseract OCR on Windows to enable image and scanned PDF extraction."
                )
            if not gemini_info.is_ready:
                st.info(
                    "**Google Gemini API:** Copy `.env.example` to `.env` and set `GEMINI_API_KEY` and "
                    "`GEMINI_MODEL` (an available model for your key) to enable AI explanations and roadmaps."
                )


if __name__ == "__main__":
    main()

