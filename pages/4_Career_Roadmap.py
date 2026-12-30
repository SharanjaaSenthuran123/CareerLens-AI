"""Page 4: Personalised Career Roadmap & AI Career Assistant."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from gemini.career_assistant import answer_career_question
from gemini.gemini_client import get_gemini_config
from gemini.roadmap_ai import generate_personalized_roadmap
from modules.skill_matcher import CAREER_SKILL_PROFILES

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CSS_PATH = PROJECT_ROOT / "assets" / "styles.css"


def load_styles() -> None:
    if CSS_PATH.is_file():
        st.markdown(f"<style>{CSS_PATH.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def main() -> None:
    st.set_page_config(page_title="Career Roadmap | CareerLens AI", page_icon="🗺️", layout="wide")
    load_styles()

    st.markdown(
        """
        <div class="cl-hero-compact">
            <span class="cl-eyebrow">Module 4 · Gemini Learning Planner &amp; Assistant</span>
            <h1 class="cl-page-title">Personalised Career Roadmap</h1>
            <p class="cl-hero-desc">
                Build a tailored roadmap covering short-, medium-, and long-term learning goals,
                recommended technologies, practical projects, milestones, and skill improvements
                grounded in your real session data.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    gemini_config = get_gemini_config()
    profile = st.session_state.get("assessment_profile")
    cv_data = st.session_state.get("cv_analysis")
    skill_gap = st.session_state.get("skill_gap")
    ml_prediction = st.session_state.get("ml_prediction")

    # Show available session context honestly
    st.markdown('<div class="cl-section-title">Loaded Personalization Context</div>', unsafe_allow_html=True)
    ctx1, ctx2, ctx3 = st.columns(3)
    with ctx1:
        if profile:
            st.success(f"Assessment: {profile.get('field_of_study', 'Loaded')}")
        else:
            st.warning("Assessment: Not completed yet")
    with ctx2:
        if cv_data and cv_data.get("cleaned_text"):
            st.success(f"CV: {cv_data['filename']}")
        else:
            st.warning("CV Analysis: No CV loaded")
    with ctx3:
        if skill_gap:
            st.success(f"Skill Gap: {skill_gap['target_career']}")
        else:
            st.warning("Skill Gap: Not run yet")

    if not gemini_config.is_ready:
        st.warning(
            "**Google Gemini API Is Not Configured**\n\n"
            f"{gemini_config.status_message}\n\n"
            "No fabricated roadmap is shown. Once you create a `.env` file in the project root with "
            "valid `GEMINI_API_KEY` and `GEMINI_MODEL` values and refresh this page, you can generate "
            "a personalized roadmap and ask career questions below."
        )
        with st.expander("Example `.env` Configuration"):
            st.code(
                "GEMINI_API_KEY=your_api_key_here\nGEMINI_MODEL=your_available_model_name",
                language="env",
            )

    st.markdown('<div class="cl-section-title">Configure Your Roadmap</div>', unsafe_allow_html=True)
    career_options = sorted(CAREER_SKILL_PROFILES.keys())
    default_career = (
        skill_gap["target_career"]
        if skill_gap and skill_gap.get("target_career") in career_options
        else (
            profile["preferred_careers"][0]
            if profile and profile.get("preferred_careers")
            else career_options[0]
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
        else:
            st.error(resp.error)

    roadmap_data = st.session_state.get("generated_roadmap")
    if roadmap_data:
        st.markdown('<div class="cl-divider"></div>', unsafe_allow_html=True)
        st.markdown(
            f"### Roadmap: {roadmap_data['target_career']} ({roadmap_data['timeframe']})"
        )
        st.caption(f"Generated via Gemini model `{roadmap_data['model']}`")
        st.markdown(roadmap_data["content"])

        st.download_button(
            "Download Roadmap (.md)",
            data=roadmap_data["content"],
            file_name=f"career_roadmap_{roadmap_data['target_career'].lower().replace(' ', '_').replace('/', '_')}.md",
            mime="text/markdown",
        )

    # Interactive Career Assistant Q&A
    st.markdown('<div class="cl-divider"></div>', unsafe_allow_html=True)
    st.markdown('<div class="cl-section-title">Ask CareerLens AI Assistant</div>', unsafe_allow_html=True)
    st.caption("Ask follow-up questions about projects, skills, CVs, or next steps using your loaded context.")

    question = st.text_input(
        "Your question",
        placeholder="e.g., Which single project would best strengthen my portfolio for this role?",
    )
    if st.button("Ask Assistant", disabled=not gemini_config.is_ready):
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
                f"ML prediction: {ml_prediction.predicted_career} (synthetic={ml_prediction.is_synthetic})"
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
                st.markdown(ans.text)
                st.caption(f"Answered using `{ans.model}`")
            else:
                st.error(ans.error)


if __name__ == "__main__":
    main()

