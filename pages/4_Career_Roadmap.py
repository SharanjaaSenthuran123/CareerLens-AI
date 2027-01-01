"""Page 4: Personalised Career Roadmap & AI Career Assistant."""

from __future__ import annotations

import html
import re
from pathlib import Path

import streamlit as st

from gemini.career_assistant import answer_career_question
from gemini.gemini_client import get_gemini_config
from gemini.roadmap_ai import generate_personalized_roadmap
from modules.career_predictor import get_model_status
from modules.cv_analyzer import detect_tesseract
from modules.skill_matcher import CAREER_SKILL_PROFILES
from modules.ui_theme import (
    inject_theme_css,
    render_page_header,
    render_section_heading,
    render_sidebar,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_styles() -> None:
    inject_theme_css()


def _profile_tile(label: str, value: str, ready: bool) -> str:
    cls = "cl-info-tile cl-info-tile-ok" if ready else "cl-info-tile cl-info-tile-warn"
    return (
        f'<div class="{cls}">'
        f'<div class="cl-info-tile-label">{html.escape(label, quote=True)}</div>'
        f'<div class="cl-info-tile-val">{html.escape(value, quote=True)}</div>'
        f"</div>"
    )


def _format_safe_chat_html(text: str) -> str:
    """Safely render basic Markdown from AI chat replies with full HTML escaping."""
    escaped = html.escape(str(text or ""), quote=True)
    # Apply safe inline formatting strictly on already-escaped text (prevents XSS).
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"(?<!\*)\*(?!\s)(.+?)(?<!\s)\*(?!\*)", r"<em>\1</em>", escaped)
    escaped = re.sub(r"`([^`]+)`", r"<code>\1</code>", escaped)
    formatted_lines: list[str] = []
    for raw_line in escaped.splitlines():
        stripped = raw_line.strip()
        if re.match(r"^[-*]\s+", stripped):
            formatted_lines.append("• " + re.sub(r"^[-*]\s+", "", stripped))
        elif re.match(r"^#{1,4}\s+", stripped):
            formatted_lines.append("<strong>" + re.sub(r"^#{1,4}\s+", "", stripped) + "</strong>")
        else:
            formatted_lines.append(raw_line)
    return "<br/>".join(formatted_lines)


def _render_chat_history(history: list[dict[str, str]]) -> None:
    """Render session Q&A messages in a sleek conversational layout."""
    if not history:
        st.markdown(
            '<div class="cl-chat-shell">'
            '<div class="cl-chat-header">'
            '<div class="cl-chat-avatar">AI</div>'
            '<div>'
            '<div style="font-weight:700; font-size:0.93rem;">CareerLens AI Assistant</div>'
            '<div style="font-size:0.78rem; opacity:0.75;">Ask about projects, skills, CVs, or your learning roadmap</div>'
            '</div></div>'
            '<div class="cl-chat-row">'
            '<div class="cl-chat-avatar">AI</div>'
            '<div class="cl-chat-bubble cl-chat-bubble-ai">'
            '<div class="cl-chat-role">Assistant</div>'
            'Ask a question below to get personalized guidance based on your loaded profile, CV, and skill gaps.'
            '</div></div></div>',
            unsafe_allow_html=True,
        )
        return

    rows_html = []
    for msg in history:
        role = msg.get("role", "assistant")
        if role == "user":
            safe_text = html.escape(str(msg.get("text", "")), quote=True).replace("\n", "<br/>")
            rows_html.append(
                f'<div class="cl-chat-row cl-chat-row-user">'
                f'<div class="cl-chat-avatar cl-chat-avatar-user">You</div>'
                f'<div class="cl-chat-bubble cl-chat-bubble-user">'
                f'<div class="cl-chat-role">You</div>{safe_text}</div></div>'
            )
        else:
            safe_text = _format_safe_chat_html(str(msg.get("text", "")))
            rows_html.append(
                f'<div class="cl-chat-row">'
                f'<div class="cl-chat-avatar">AI</div>'
                f'<div class="cl-chat-bubble cl-chat-bubble-ai">'
                f'<div class="cl-chat-role">CareerLens AI</div>{safe_text}</div></div>'
            )

    st.markdown(
        '<div class="cl-chat-shell">'
        '<div class="cl-chat-header">'
        '<div class="cl-chat-avatar">AI</div>'
        '<div>'
        '<div style="font-weight:700; font-size:0.93rem;">CareerLens AI Assistant</div>'
        '<div style="font-size:0.78rem; opacity:0.75;">Context-aware guidance for your current session</div>'
        '</div></div>'
        + "".join(rows_html)
        + '</div>',
        unsafe_allow_html=True,
    )


def main() -> None:
    st.set_page_config(page_title="Career Roadmap | CareerLens AI", page_icon="🗺️", layout="wide")
    load_styles()

    gemini_config = get_gemini_config()
    render_sidebar(
        active_page="roadmap",
        model_info=get_model_status(),
        ocr_info=detect_tesseract(),
        gemini_info=gemini_config,
    )

    render_page_header(
        eyebrow="Personalized Planning",
        title="Personalised Career Roadmap",
        description=(
            "Build a tailored roadmap covering short-, medium-, and long-term learning goals, "
            "recommended technologies, practical projects, and milestones based on your profile."
        ),
        step_label="Step 4 of 4",
        image_path="images/roadmap_growth_visual.jpg",
        image_alt="Career Roadmap Illustration",
    )

    profile = st.session_state.get("assessment_profile")
    cv_data = st.session_state.get("cv_analysis")
    skill_gap = st.session_state.get("skill_gap")
    ml_prediction = st.session_state.get("ml_prediction")

    # Show available session context clearly
    render_section_heading("Your Loaded Profile", "Every completed step enriches your roadmap and AI answers.")
    ctx1, ctx2, ctx3, ctx4 = st.columns(4)
    with ctx1:
        st.markdown(
            _profile_tile(
                "Assessment",
                profile.get("field_of_study", "Completed") if profile else "Not completed yet",
                bool(profile),
            ),
            unsafe_allow_html=True,
        )
    with ctx2:
        has_cv = bool(cv_data and cv_data.get("cleaned_text"))
        st.markdown(
            _profile_tile("CV Analysis", cv_data["filename"] if has_cv else "Not uploaded yet", has_cv),
            unsafe_allow_html=True,
        )
    with ctx3:
        st.markdown(
            _profile_tile(
                "Skill Gap",
                skill_gap["target_career"] if skill_gap else "Not checked yet",
                bool(skill_gap),
            ),
            unsafe_allow_html=True,
        )
    with ctx4:
        has_pred = bool(ml_prediction and getattr(ml_prediction, "available", False))
        st.markdown(
            _profile_tile(
                "Career Predictor",
                ml_prediction.predicted_career if has_pred else "Unavailable",
                has_pred,
            ),
            unsafe_allow_html=True,
        )

    if not gemini_config.is_ready:
        st.markdown("<div style='height:0.4rem'></div>", unsafe_allow_html=True)
        st.warning(
            "**AI Roadmap Service Is Currently Unavailable**\n\n"
            "Please try again later once the AI service is connected. "
            "You can still review your assessment, CV analysis, and skill gaps."
        )

    render_section_heading("Configure Your Roadmap", "Choose your target role, timeline, and study commitment.")
    career_options = sorted(CAREER_SKILL_PROFILES.keys())
    default_career = (
        skill_gap["target_career"]
        if skill_gap and skill_gap.get("target_career") in career_options
        else (
            ml_prediction.predicted_career
            if ml_prediction
            and getattr(ml_prediction, "available", False)
            and getattr(ml_prediction, "predicted_career", None) in career_options
            else (
                profile["preferred_careers"][0]
                if profile and profile.get("preferred_careers")
                else career_options[0]
            )
        )
    )

    c1, c2, c3 = st.columns(3)
    with c1:
        target_career = st.selectbox(
            "Target Career",
            options=career_options,
            index=career_options.index(default_career) if default_career in career_options else 0,
        )
    with c2:
        timeframe = st.selectbox("Target Timeframe", ["3 months", "6 months", "9 months", "12 months"], index=1)
    with c3:
        learning_pace = st.selectbox("Learning Pace", ["Steady", "Moderate", "Intensive"], index=1)

    weekly_hours = st.slider("Estimated Study Hours per Week", min_value=2, max_value=35, value=8)
    focus_notes = st.text_area(
        "Optional Goals or Focus Notes",
        placeholder="e.g., Preparing for a final-year project, internship applications, or strengthening Python...",
        height=85,
    )

    generate_clicked = st.button(
        "Generate Personalised Roadmap",
        type="primary",
        disabled=not gemini_config.is_ready,
        use_container_width=True,
    )

    if generate_clicked:
        matching = None
        missing = None
        if skill_gap and skill_gap.get("target_career") == target_career:
            matching = skill_gap.get("matching_core", []) + skill_gap.get("matching_supporting", [])
            missing = skill_gap.get("missing_core", []) + skill_gap.get("missing_supporting", [])

        with st.spinner(f"Building your {timeframe} roadmap for {target_career}..."):
            resp = generate_personalized_roadmap(
                target_career=target_career,
                timeframe=timeframe,
                learning_pace=learning_pace,
                weekly_hours=weekly_hours,
                focus_notes=focus_notes,
                profile=profile,
                matching_skills=matching,
                missing_skills=missing,
                cv_excerpt=(cv_data or {}).get("cleaned_text"),
            )

        if resp.success:
            st.session_state["generated_roadmap"] = {
                "target_career": target_career,
                "timeframe": timeframe,
                "model": resp.model,
                "content": resp.text,
            }
            st.toast("Career roadmap generated successfully.", icon="✅")
        else:
            st.error(resp.error)

    roadmap_data = st.session_state.get("generated_roadmap")
    if roadmap_data:
        st.markdown('<div class="cl-divider"></div>', unsafe_allow_html=True)
        safe_role = html.escape(str(roadmap_data["target_career"]), quote=True)
        safe_tf = html.escape(str(roadmap_data["timeframe"]), quote=True)
        st.markdown(
            f"""
            <div class="cl-roadmap-header">
                <div>
                    <div class="cl-roadmap-title">{safe_role}</div>
                    <div class="cl-roadmap-meta">Target timeframe: {safe_tf} · AI-generated learning plan</div>
                </div>
                <span class="cl-badge cl-badge-blue">Personalized Roadmap</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.caption("AI-generated guidance — please adapt milestones to your own schedule and goals.")
        st.markdown(roadmap_data["content"])

        st.download_button(
            "Download Roadmap (.md)",
            data=roadmap_data["content"],
            file_name=f"career_roadmap_{roadmap_data['target_career'].lower().replace(' ', '_').replace('/', '_')}.md",
            mime="text/markdown",
        )

    # Interactive AI Career Assistant Chat UI
    st.markdown('<div class="cl-divider"></div>', unsafe_allow_html=True)
    render_section_heading(
        "AI Career Assistant",
        "Ask follow-up questions about projects, skills, CVs, or next steps using your loaded context.",
    )

    chat_history: list[dict[str, str]] = st.session_state.get("assistant_chat_history", [])
    _render_chat_history(chat_history)

    q_col, b_col = st.columns([4.2, 1.0])
    with q_col:
        question = st.text_input(
            "Your question",
            placeholder="e.g., Which single project would best strengthen my portfolio for this role?",
            label_visibility="collapsed",
        )
    with b_col:
        ask_clicked = st.button(
            "Ask Assistant",
            type="primary",
            disabled=not gemini_config.is_ready,
            use_container_width=True,
        )

    if ask_clicked:
        if not question.strip():
            st.error("Please enter a question first.")
        else:
            cv_summary = (
                f"Uploaded CV `{cv_data['filename']}` ({cv_data['word_count']} words). "
                f"Detected skills: {', '.join(st.session_state.get('cv_skills', [])) or 'None matched'}."
                if cv_data and cv_data.get("cleaned_text")
                else None
            )
            gap_summary = (
                f"Target: {skill_gap['target_career']}. "
                f"Matching core: {', '.join(skill_gap['matching_core']) or 'None'}. "
                f"Missing core: {', '.join(skill_gap['missing_core']) or 'None'}."
                if skill_gap
                else None
            )
            pred_summary = (
                f"ML prediction: {ml_prediction.predicted_career} "
                f"(is_proxy_model={bool(getattr(ml_prediction, 'is_proxy_model', False))}, "
                f"is_calibrated={bool(getattr(ml_prediction, 'is_calibrated', False))}, "
                f"synthetic={ml_prediction.is_synthetic})"
                if ml_prediction and getattr(ml_prediction, "available", False)
                else "No trained ML prediction available yet."
            )
            with st.spinner("Thinking..."):
                ans = answer_career_question(
                    question=question,
                    profile=profile,
                    cv_summary=cv_summary,
                    skill_gap_summary=gap_summary,
                    prediction_summary=pred_summary,
                )
            if ans.success:
                updated_history = list(chat_history)
                updated_history.append({"role": "user", "text": question.strip()})
                updated_history.append({"role": "assistant", "text": ans.text})
                st.session_state["assistant_chat_history"] = updated_history
                st.toast("Assistant response ready.", icon="✅")
                st.rerun()
            else:
                st.error(ans.error)


if __name__ == "__main__":
    main()
