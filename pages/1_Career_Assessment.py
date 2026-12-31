"""Page 1: Career Assessment & ML Prediction Readiness."""

from __future__ import annotations

import html
from pathlib import Path

import streamlit as st

from gemini.career_assistant import explain_career_prediction, generate_career_recommendations
from gemini.gemini_client import get_gemini_config
from modules.career_predictor import (
    extract_preferred_careers,
    get_model_status,
    predict_career,
    prepare_assessment_features,
)
from modules.cv_analyzer import detect_tesseract
from modules.occupational_data_loader import load_occupational_dataset
from modules.occupational_profiles import build_category_profiles, match_student_to_profile
from modules.skill_matcher import CAREER_SKILL_PROFILES, SKILL_CATALOG, combine_user_skills, normalize_skill_list
from modules.ui_theme import (
    inject_theme_css,
    render_page_header,
    render_section_heading,
    render_sidebar,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent

EDUCATION_LEVELS = [
    "High School / A-Level",
    "Diploma / Associate Degree",
    "Undergraduate (Year 1–2)",
    "Undergraduate (Year 3–4)",
    "Bachelor's Degree (Completed)",
    "Postgraduate / Master's Student",
    "Master's Degree or Higher",
]

INTEREST_AREAS = [
    "Artificial Intelligence & Machine Learning",
    "Data Science & Analytics",
    "Computer Vision & Robotics",
    "Natural Language Processing",
    "Software Engineering",
    "Web & Mobile Development",
    "Cloud Computing & DevOps",
    "Cybersecurity & Networking",
    "UI/UX & Product Design",
    "Research & Academia",
]


def load_styles() -> None:
    inject_theme_css()


def _split_custom(raw: str) -> list[str]:
    if not raw.strip():
        return []
    return [item.strip() for item in raw.split(",") if item.strip()]


def _extract_custom_entries(existing_items: list[str], standard_options: list[str]) -> list[str]:
    """Preserve previously saved custom entries that are not in the standard multiselect options."""
    standard_lower = {opt.lower() for opt in standard_options}
    return [item for item in existing_items if item.lower() not in standard_lower]


def main() -> None:
    st.set_page_config(page_title="Career Assessment | CareerLens AI", page_icon="🎯", layout="wide")
    load_styles()

    model_status = get_model_status()
    gemini_config = get_gemini_config()
    render_sidebar(
        active_page="assessment",
        model_info=model_status,
        ocr_info=detect_tesseract(),
        gemini_info=gemini_config,
    )

    render_page_header(
        eyebrow="Career Discovery",
        title="Career Assessment",
        description=(
            "Tell us about your education, technical skills, programming languages, interests, "
            "and strengths to explore career suggestions and tailored guidance."
        ),
        step_label="Step 1 of 4",
    )

    tech_options = sorted(
        set(
            SKILL_CATALOG["Data Science & AI/ML"]
            + SKILL_CATALOG["Web & Software Engineering"]
            + SKILL_CATALOG["Databases & Cloud"]
            + SKILL_CATALOG["Cybersecurity & Networking"]
            + SKILL_CATALOG["Design & Professional Skills"]
        )
    )
    language_options = SKILL_CATALOG["Programming Languages"]
    career_options = sorted(CAREER_SKILL_PROFILES.keys())

    existing = st.session_state.get("assessment_profile", {})
    cv_skills = st.session_state.get("cv_skills", [])
    cv_prefill_tech: list[str] = []
    cv_prefill_langs: list[str] = []
    if cv_skills:
        with st.expander(f"Review Skills Detected from Your Uploaded CV ({len(cv_skills)})"):
            st.caption(
                "Detected CV skills are keyword matches only — they are **not** automatically "
                "treated as verified experience. Check the box below if you want to pre-select "
                "matching skills in the form for review."
            )
            st.write(", ".join(cv_skills))
            if st.checkbox(
                "Pre-select matching CV skills in the assessment form for review",
                value=False,
                key="chk_import_cv_skills",
            ):
                tech_lower = {opt.lower(): opt for opt in tech_options}
                lang_lower = {opt.lower(): opt for opt in language_options}
                cv_prefill_tech = [tech_lower[s.lower()] for s in cv_skills if s.lower() in tech_lower]
                cv_prefill_langs = [lang_lower[s.lower()] for s in cv_skills if s.lower() in lang_lower]

    existing_custom_tech = _extract_custom_entries(existing.get("technical_skills", []), tech_options)
    existing_custom_langs = _extract_custom_entries(existing.get("programming_languages", []), language_options)
    default_tech = list(
        dict.fromkeys([s for s in existing.get("technical_skills", []) if s in tech_options] + cv_prefill_tech)
    )
    default_langs = list(
        dict.fromkeys([s for s in existing.get("programming_languages", []) if s in language_options] + cv_prefill_langs)
    )

    render_section_heading(
        "Your Profile Details",
        "Fields marked with * are required to generate career suggestions.",
    )

    with st.form("career_assessment_form", clear_on_submit=False):
        st.markdown(
            '<div class="cl-form-group-header"><span class="cl-form-group-num">1</span>Education &amp; Background</div>',
            unsafe_allow_html=True,
        )
        col_edu, col_field = st.columns(2)
        with col_edu:
            edu_index = (
                EDUCATION_LEVELS.index(existing["education_level"])
                if existing.get("education_level") in EDUCATION_LEVELS
                else 2
            )
            education_level = st.selectbox("Education Level *", EDUCATION_LEVELS, index=edu_index)
        with col_field:
            field_of_study = st.text_input(
                "Field of Study / Major *",
                value=existing.get("field_of_study", ""),
                placeholder="e.g., Computer Science, Software Engineering, Data Science",
            )

        st.markdown(
            '<div class="cl-form-group-header"><span class="cl-form-group-num">2</span>Technical Skills &amp; Languages</div>',
            unsafe_allow_html=True,
        )
        col_left, col_right = st.columns(2)
        with col_left:
            selected_tech = st.multiselect(
                "Technical Skills *",
                options=tech_options,
                default=default_tech,
                help="Select skills you have practical familiarity with.",
            )
            custom_tech = st.text_input(
                "Additional Technical Skills (comma-separated)",
                value=", ".join(existing_custom_tech),
                placeholder="e.g., LangChain, Spark, Blender",
            )
        with col_right:
            selected_languages = st.multiselect(
                "Programming Languages *",
                options=language_options,
                default=default_langs,
            )
            custom_languages = st.text_input(
                "Additional Programming Languages (comma-separated)",
                value=", ".join(existing_custom_langs),
                placeholder="e.g., Julia, Dart",
            )

        st.markdown(
            '<div class="cl-form-group-header"><span class="cl-form-group-num">3</span>Interests, Preferences &amp; Strengths</div>',
            unsafe_allow_html=True,
        )
        i_left, i_right = st.columns(2)
        with i_left:
            areas_of_interest = st.multiselect(
                "Areas of Interest *",
                options=INTEREST_AREAS,
                default=[i for i in existing.get("areas_of_interest", []) if i in INTEREST_AREAS],
            )
            problem_solving = st.slider(
                "Problem-Solving Ability (1 = Developing, 5 = Strong)",
                min_value=1,
                max_value=5,
                value=int(existing.get("problem_solving", 3)),
            )
        with i_right:
            preferred_careers = st.multiselect(
                "Preferred Career Interests *",
                options=career_options,
                default=[c for c in existing.get("preferred_careers", []) if c in career_options],
            )
            communication = st.slider(
                "Communication Ability (1 = Developing, 5 = Strong)",
                min_value=1,
                max_value=5,
                value=int(existing.get("communication", 3)),
            )

        experience_notes = st.text_area(
            "Relevant Projects or Experience (Optional)",
            value=existing.get("experience_notes", ""),
            height=96,
            placeholder="Briefly describe university projects, internships, or coursework...",
        )

        submitted = st.form_submit_button("Save Assessment & View Career Suggestions", type="primary", use_container_width=True)

    if submitted:
        tech_all = normalize_skill_list(selected_tech + _split_custom(custom_tech))
        langs_all = normalize_skill_list(selected_languages + _split_custom(custom_languages))

        errors: list[str] = []
        if not field_of_study.strip():
            errors.append("Please enter your **Field of Study / Major**.")
        if not tech_all and not langs_all:
            errors.append("Please select or enter at least one **Technical Skill** or **Programming Language**.")
        if not areas_of_interest:
            errors.append("Please select at least one **Area of Interest**.")
        if not preferred_careers:
            errors.append("Please select at least one **Preferred Career Interest**.")

        if errors:
            for msg in errors:
                st.error(msg)
        else:
            profile = {
                "education_level": education_level,
                "field_of_study": field_of_study.strip(),
                "technical_skills": tech_all,
                "programming_languages": langs_all,
                "areas_of_interest": areas_of_interest,
                "problem_solving": problem_solving,
                "communication": communication,
                "preferred_careers": preferred_careers,
                "experience_notes": experience_notes.strip(),
            }
            st.session_state["assessment_profile"] = profile
            st.session_state["prepared_ml_features"] = prepare_assessment_features(profile)
            st.session_state["preferred_careers_context"] = extract_preferred_careers(profile)
            st.success("Career assessment completed and saved.")
            st.toast("Career assessment completed.", icon="✅")

    profile = st.session_state.get("assessment_profile")
    if profile:
        st.markdown('<div class="cl-divider"></div>', unsafe_allow_html=True)
        render_section_heading(
            "Career Prediction Results",
            "Review your suggestion, score breakdown, and official occupational skill overlap.",
        )

        features = st.session_state.get("prepared_ml_features", prepare_assessment_features(profile))
        prediction = predict_career(features)
        st.session_state["ml_prediction"] = prediction

        if not prediction.available:
            st.warning(
                "**Career Prediction Service Unavailable**\n\n"
                "We cannot generate a career prediction right now. You can still explore "
                "official occupational skill matches below."
            )

            # Separate, clearly labelled rule-based occupational reference matching (NOT ML).
            student_skills = combine_user_skills(
                profile.get("technical_skills", []),
                profile.get("programming_languages", []),
            )
            ds = load_occupational_dataset()
            if ds.available and student_skills:
                occ_profiles = build_category_profiles(ds.records)
                st.markdown('<div class="cl-divider"></div>', unsafe_allow_html=True)
                render_section_heading(
                    "Skill Match Overview (All 10 Career Categories)",
                    "Based on official ESCO and O*NET skill profiles — shows overlap counts rather than predicted probabilities.",
                )
                focus_careers = extract_preferred_careers(profile)[:3] or sorted(occ_profiles.keys())[:3]
                cols = st.columns(len(focus_careers))
                for col, cname in zip(cols, focus_careers):
                    occ_prof = occ_profiles.get(cname)
                    if not occ_prof:
                        continue
                    match_res = match_student_to_profile(student_skills, occ_prof)
                    with col:
                        st.markdown(
                            f'<div class="cl-info-tile cl-info-tile-brand"><div class="cl-info-tile-label">Preferred Role</div>'
                            f'<div class="cl-info-tile-val">{html.escape(cname, quote=True)}</div></div>',
                            unsafe_allow_html=True,
                        )
                        st.metric("ESCO Essential", f"{match_res.esco_essential_matched} / {match_res.esco_essential_total}")
                        st.metric("O*NET Hot Tech", f"{match_res.onet_hot_tech_matched} / {match_res.onet_hot_tech_total}")
                st.page_link(
                    "pages/3_Skill_Gap_Analysis.py",
                    label="Explore Detailed Skill Gaps",
                    icon="🧩",
                )
        else:
            safe_career = html.escape(str(prediction.predicted_career), quote=True)
            st.markdown(
                f"""
                <div class="cl-result-spotlight">
                    <div class="cl-result-label">Suggested Career</div>
                    <div class="cl-result-career">{safe_career}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if prediction.is_proxy_model:
                st.warning(
                    "This suggestion comes from a model trained on **Stack Overflow 2024 practicing-developer survey data** "
                    "(not university student outcomes). It currently supports **4 of 10** career categories, "
                    "and scores are **uncalibrated** — they are not probabilities of career suitability."
                )
            if prediction.is_synthetic:
                st.warning(
                    "This model uses development test data. Treat this result as illustrative only."
                )
            score_label = (
                "Estimated Probabilities"
                if prediction.is_calibrated
                else "Relative Model Scores (uncalibrated — not probabilities of career suitability)"
            )
            if prediction.matched_feature_tokens:
                badges_html = " ".join(
                    f'<span class="cl-badge cl-badge-blue">{html.escape(str(tok), quote=True)}</span>'
                    for tok in prediction.matched_feature_tokens
                )
                st.markdown(
                    f'<div style="margin:0.35rem 0 0.8rem 0;">'
                    f'<div class="cl-info-tile-label" style="margin-bottom:0.3rem;">'
                    f'Matched Skills Considered ({len(prediction.matched_feature_tokens)})</div>'
                    f'{badges_html}</div>',
                    unsafe_allow_html=True,
                )
            if prediction.top_recommendations:
                st.markdown(f"**Top Ranked Options ({score_label})**")
                for label, pct in prediction.top_recommendations:
                    st.progress(min(max(pct / 100.0, 0.0), 1.0), text=f"{label} — {pct:.1f}%")
            if prediction.absent_categories:
                with st.expander("Career categories not covered by the current prediction model"):
                    st.write(
                        "The current prediction model supports 4 categories only. These 6 categories "
                        "can still be explored in **Skill Gap Analysis** using official occupational profiles:"
                    )
                    st.write(", ".join(prediction.absent_categories))
            st.page_link(
                "pages/3_Skill_Gap_Analysis.py",
                label="Explore Skill Gaps for This Career",
                icon="🧩",
            )

            # For partial-coverage models, also show official occupational skill overlap across all 10 categories
            if prediction.is_proxy_model:
                student_skills = combine_user_skills(
                    profile.get("technical_skills", []),
                    profile.get("programming_languages", []),
                )
                ds = load_occupational_dataset()
                if ds.available and student_skills:
                    occ_profiles = build_category_profiles(ds.records)
                    st.markdown('<div class="cl-divider"></div>', unsafe_allow_html=True)
                    render_section_heading(
                        "Skill Match Overview (All 10 Career Categories)",
                        "Based on official ESCO and O*NET occupational profiles — covering your preferred careers, including categories outside the 4-category prediction model.",
                    )
                    focus_careers = extract_preferred_careers(profile)[:3] or sorted(occ_profiles.keys())[:3]
                    cols = st.columns(len(focus_careers))
                    for col, cname in zip(cols, focus_careers):
                        occ_prof = occ_profiles.get(cname)
                        if not occ_prof:
                            continue
                        match_res = match_student_to_profile(student_skills, occ_prof)
                        with col:
                            st.markdown(
                                f'<div class="cl-info-tile cl-info-tile-brand"><div class="cl-info-tile-label">Preferred Role</div>'
                                f'<div class="cl-info-tile-val">{html.escape(cname, quote=True)}</div></div>',
                                unsafe_allow_html=True,
                            )
                            st.metric("ESCO Essential", f"{match_res.esco_essential_matched} / {match_res.esco_essential_total}")
                            st.metric("O*NET Hot Tech", f"{match_res.onet_hot_tech_matched} / {match_res.onet_hot_tech_total}")

        st.markdown('<div class="cl-divider"></div>', unsafe_allow_html=True)
        render_section_heading(
            "AI Career Explanation & Guidance",
            "AI-generated explanations provide helpful guidance alongside your own goals. Preferred career choices are used only for context and do not influence the prediction model.",
        )

        if not gemini_config.is_ready:
            st.info("The AI guidance assistant is currently unavailable. Please try again later.")
        else:
            g1, g2 = st.columns(2)
            with g1:
                if prediction.available and st.button("Explain This Suggestion with AI", use_container_width=True):
                    with st.spinner("Generating explanation..."):
                        resp = explain_career_prediction(
                            profile=profile,
                            predicted_career=prediction.predicted_career or "",
                            top_recommendations=prediction.top_recommendations,
                            is_synthetic=bool(prediction.is_synthetic),
                            is_proxy_model=bool(prediction.is_proxy_model),
                            is_calibrated=bool(prediction.is_calibrated),
                        )
                    if resp.success:
                        st.markdown(resp.text)
                        st.caption("AI-generated guidance — please verify alongside your own research.")
                    else:
                        st.error(resp.error)
                elif not prediction.available:
                    st.button(
                        "Explain Suggestion (Unavailable)",
                        disabled=True,
                        use_container_width=True,
                    )

            with g2:
                if st.button("Get AI Career Exploration Guidance", type="primary", use_container_width=True):
                    with st.spinner("Generating personalized guidance..."):
                        resp = generate_career_recommendations(
                            profile=profile,
                            cv_skills=st.session_state.get("cv_skills"),
                        )
                    if resp.success:
                        st.session_state["gemini_career_guidance"] = resp.text
                        st.markdown(resp.text)
                        st.caption("AI-generated guidance — not a model prediction.")
                    else:
                        st.error(resp.error)

    st.markdown("<div style='height:0.6rem'></div>", unsafe_allow_html=True)
    with st.expander("About This Prediction Model"):
        if model_status.get("available"):
            if model_status.get("is_proxy_model"):
                st.write(
                    "The active prediction model uses **Stack Overflow 2024 practicing-developer survey data** "
                    "and is **not** trained on university student career outcomes. It currently supports "
                    f"**{len(model_status.get('label_classes', []))} of 10** career categories: "
                    f"{', '.join(model_status.get('label_classes', []))}."
                )
                st.write(
                    "Scores are **uncalibrated** and should not be interpreted as probabilities of career suitability."
                )
            else:
                st.write(
                    f"The career prediction model is active and supports "
                    f"{len(model_status.get('label_classes', []))} career categories."
                )
        else:
            st.write("The career prediction model is currently unavailable. Skill matching remains available.")


if __name__ == "__main__":
    main()
