"""CareerLens AI — Intelligent Career Prediction & Guidance Platform."""

from __future__ import annotations

import html
from pathlib import Path

import streamlit as st

from gemini.gemini_client import get_gemini_config, verify_gemini_connection
from modules.career_predictor import get_model_status
from modules.cv_analyzer import detect_tesseract
from modules.ui_theme import (
    SVG_ICONS,
    get_active_theme,
    inject_theme_css,
    render_asset_image_html,
    render_brand_logo_html,
    render_section_heading,
    render_sidebar,
)

PROJECT_ROOT = Path(__file__).resolve().parent


def load_styles() -> None:
    """Inject the active Light/Dark SaaS theme variables and shared stylesheet."""
    inject_theme_css()


def render_sidebar_status() -> None:
    """Render branded global sidebar navigation, theme switcher, and real-time service status."""
    render_sidebar(
        active_page="home",
        model_info=get_model_status(),
        ocr_info=detect_tesseract(),
        gemini_info=get_gemini_config(),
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
    active_theme = get_active_theme()
    hero_logo_html = render_brand_logo_html(variant="full", height=74, theme=active_theme)
    hero_visual_html = render_asset_image_html("images/hero_career_ai.jpg", alt="CareerLens AI visual")

    # Branded SaaS Hero Banner with cohesive 3D illustration
    st.markdown(
        f"""
        <div class="cl-hero">
            <div class="cl-hero-grid">
                <div>
                    <div class="cl-hero-logo">{hero_logo_html}</div>
                    <div class="cl-hero-eyebrow-row">
                        <span class="cl-eyebrow">Intelligent Career Guidance Platform</span>
                    </div>
                    <h1 class="cl-hero-title">Discover Your Potential. <span>Shape Your Future.</span></h1>
                    <p class="cl-hero-desc">
                        An integrated career guidance workspace combining structured assessments,
                        intelligent career matching, automated CV analysis, skill-gap insights,
                        and AI-powered learning roadmaps to help you plan every next step with clarity.
                    </p>
                    <div class="cl-hero-meta">
                        <span class="cl-hero-meta-item">{SVG_ICONS["check"]} Guided 4-step workflow</span>
                        <span class="cl-hero-meta-item">{SVG_ICONS["shield"]} Transparent ESCO &amp; O*NET references</span>
                        <span class="cl-hero-meta-item">{SVG_ICONS["sparkle"]} AI-assisted career planning</span>
                    </div>
                </div>
                <div>{hero_visual_html}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    cta1, cta2, cta_spacer = st.columns([1.2, 1.2, 2.6])
    with cta1:
        st.page_link(
            "pages/1_Career_Assessment.py",
            label="Start Career Assessment",
            icon="🎯",
            use_container_width=True,
        )
    with cta2:
        st.page_link(
            "pages/2_CV_Analysis.py",
            label="Analyze Your CV",
            icon="📄",
            use_container_width=True,
        )

    # Real System Status Row (zero fabricated statistics)
    render_section_heading(
        "Platform Status",
        "Live availability across CareerLens AI services and your current session.",
    )
    s1, s2, s3, s4 = st.columns(4)

    with s1:
        if model_info["available"]:
            is_proxy = bool(model_info.get("is_proxy_model", False))
            badge_cls = "cl-badge-purple" if is_proxy else "cl-badge-green"
            cls_count = len(model_info.get("label_classes", []))
            label = f"Active · {cls_count} of 10 careers" if is_proxy else "Active"
            detail = "AI Career Predictor"
        else:
            badge_cls = "cl-badge-amber"
            label = "Unavailable"
            detail = "Skill Matching Only"
        st.markdown(
            f"""
            <div class="cl-status-card">
                <div class="cl-status-label">Career Predictor</div>
                <div class="cl-status-value">{html.escape(str(detail), quote=True)}</div>
                <span class="cl-badge {badge_cls}">{html.escape(str(label), quote=True)}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with s2:
        badge_cls = "cl-badge-green" if ocr_info.available else "cl-badge-amber"
        label = "Ready" if ocr_info.available else "Text PDFs Only"
        detail = "PDF & Image CVs" if ocr_info.available else "PDF CVs"
        st.markdown(
            f"""
            <div class="cl-status-card">
                <div class="cl-status-label">CV Analysis</div>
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
            label = "Connected"
            detail = "Ready"
        elif gemini_health is not None and not gemini_health.connected:
            badge_cls = "cl-badge-red"
            label = gemini_health.status_label
            detail = "Temporarily Unavailable"
        elif gemini_info.is_ready:
            badge_cls = "cl-badge-blue"
            label = "Ready to Check"
            detail = "AI Guidance"
        else:
            badge_cls = "cl-badge-amber"
            label = "Not Connected"
            detail = "Unavailable"
        st.markdown(
            f"""
            <div class="cl-status-card">
                <div class="cl-status-label">AI Career Assistant</div>
                <div class="cl-status-value">{html.escape(str(detail), quote=True)}</div>
                <span class="cl-badge {badge_cls}">{html.escape(str(label), quote=True)}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if gemini_info.is_ready:
            if st.button("Check AI Connection", key="btn_verify_gemini", use_container_width=True):
                with st.spinner("Checking AI service availability..."):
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

    if model_info.get("available") and model_info.get("is_proxy_model"):
        classes_txt = ", ".join(model_info.get("label_classes", []))
        with st.expander("About the Current Career Prediction Model"):
            st.info(
                "**AI Career Prediction Model is Active.**\n\n"
                "- **Data source:** Trained on the **Stack Overflow 2024 Developer Survey** (practicing developers), "
                "not on university student career outcomes.\n"
                f"- **Supported career categories ({len(model_info.get('label_classes', []))} of 10):** {classes_txt}.\n"
                "- **Important:** Model scores are **uncalibrated** and must **not** be interpreted as probabilities "
                "of career suitability or future job success."
            )

    gemini_health = st.session_state.get("gemini_health")
    if gemini_health is not None and not gemini_health.connected:
        st.error(gemini_health.message)
    elif gemini_health is not None and gemini_health.connected:
        st.success("AI Career Assistant is connected and ready.")

    # Core Capabilities (5 Feature Cards)
    render_section_heading(
        "Platform Capabilities",
        "Five connected modules designed to guide you from self-assessment to an actionable career plan.",
    )

    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown(
            f"""
            <div class="cl-card">
                <div class="cl-card-icon">{SVG_ICONS["target"]}</div>
                <div class="cl-card-title">Career Assessment</div>
                <p class="cl-card-body">
                    Complete a structured assessment covering your education, technical skills,
                    programming languages, interests, and core strengths to explore career suggestions.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.page_link("pages/1_Career_Assessment.py", label="Open Career Assessment", icon="🎯", use_container_width=True)

    with c2:
        st.markdown(
            f"""
            <div class="cl-card">
                <div class="cl-card-icon cl-card-icon-violet">{SVG_ICONS["document"]}</div>
                <div class="cl-card-title">CV Analysis</div>
                <p class="cl-card-body">
                    Upload your CV in PDF, JPG, JPEG, or PNG format (up to 10 MB). Verify resume
                    structure, extract text including scanned documents, and review matched skills.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.page_link("pages/2_CV_Analysis.py", label="Open CV Analysis", icon="📄", use_container_width=True)

    with c3:
        st.markdown(
            f"""
            <div class="cl-card">
                <div class="cl-card-icon">{SVG_ICONS["layers"]}</div>
                <div class="cl-card-title">Skill Gap Analysis</div>
                <p class="cl-card-body">
                    Compare skills from your assessment and CV against official ESCO &amp; O*NET
                    occupational profiles and curated checklists to pinpoint priority gaps.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.page_link("pages/3_Skill_Gap_Analysis.py", label="Open Skill Gap Analysis", icon="🧩", use_container_width=True)

    st.markdown("<div style='height:0.65rem'></div>", unsafe_allow_html=True)

    c4, c5 = st.columns(2)
    with c4:
        st.markdown(
            f"""
            <div class="cl-card">
                <div class="cl-card-icon cl-card-icon-violet">{SVG_ICONS["compass"]}</div>
                <div class="cl-card-title">Career Roadmap</div>
                <p class="cl-card-body">
                    Build a structured short-, medium-, and long-term learning roadmap tailored to
                    your timeframe, study pace, skills, and project goals—ready to download.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.page_link("pages/4_Career_Roadmap.py", label="Open Career Roadmap", icon="🗺️", use_container_width=True)

    with c5:
        st.markdown(
            f"""
            <div class="cl-card">
                <div class="cl-card-icon">{SVG_ICONS["sparkle"]}</div>
                <div class="cl-card-title">AI Career Assistant</div>
                <p class="cl-card-body">
                    Ask follow-up questions about projects, CVs, skills, and learning paths in a
                    clean conversational interface grounded in your loaded session profile.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.page_link("pages/4_Career_Roadmap.py", label="Ask AI Career Assistant", icon="💬", use_container_width=True)

    # Get Started 4-Step Grid
    st.markdown('<div class="cl-divider"></div>', unsafe_allow_html=True)
    render_section_heading(
        "How It Works",
        "Follow a clear four-step journey to turn your current profile into a practical career plan.",
    )

    st.markdown(
        """
        <div class="cl-step-grid">
            <div class="cl-step">
                <div class="cl-step-num">Step 01</div>
                <div class="cl-step-title">Career Assessment</div>
                <p class="cl-step-desc">Share your education, skills, languages, interests, and problem-solving strengths.</p>
            </div>
            <div class="cl-step cl-step-violet">
                <div class="cl-step-num">Step 02</div>
                <div class="cl-step-title">CV Analysis</div>
                <p class="cl-step-desc">Extract clean text and verify skills automatically from your PDF or scanned resume.</p>
            </div>
            <div class="cl-step">
                <div class="cl-step-num">Step 03</div>
                <div class="cl-step-title">Skill Gap Analysis</div>
                <p class="cl-step-desc">Benchmark your skills against target careers to highlight strengths and missing essentials.</p>
            </div>
            <div class="cl-step cl-step-violet">
                <div class="cl-step-num">Step 04</div>
                <div class="cl-step-title">Career Roadmap</div>
                <p class="cl-step-desc">Generate a personalized action plan and ask follow-up questions with AI guidance.</p>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not gemini_info.is_ready or not model_info["available"] or not ocr_info.available:
        st.markdown("<div style='height:0.6rem'></div>", unsafe_allow_html=True)
        with st.expander("Service Availability Notes"):
            if not model_info["available"]:
                st.info("The career prediction service is temporarily unavailable. Skill matching remains available.")
            if not ocr_info.available:
                st.info("Text-selectable PDF CVs are supported right now. Scanned PDFs and image uploads are temporarily unavailable.")
            if not gemini_info.is_ready:
                st.info("The AI guidance assistant is currently unavailable. All other platform tools continue to work normally.")


if __name__ == "__main__":
    main()
