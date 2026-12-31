"""Page 1: Career Assessment & ML Prediction Readiness."""

from __future__ import annotations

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
from modules.occupational_data_loader import load_occupational_dataset
from modules.occupational_profiles import build_category_profiles, match_student_to_profile
from modules.skill_matcher import CAREER_SKILL_PROFILES, SKILL_CATALOG, combine_user_skills, normalize_skill_list

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CSS_PATH = PROJECT_ROOT / "assets" / "styles.css"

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
    if CSS_PATH.is_file():
        st.markdown(f"<style>{CSS_PATH.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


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

    st.markdown(
        """
        <div class="cl-hero-compact">
            <span class="cl-eyebrow">Module 1 · Assessment &amp; ML Preparation</span>
            <h1 class="cl-page-title">Career Assessment</h1>
            <p class="cl-hero-desc">
                Capture your academic background, technical skills, programming experience,
                interests, and core soft-skill ratings. Validated inputs are formatted for the
                scikit-learn ML career prediction module.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    model_status = get_model_status()
    gemini_config = get_gemini_config()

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
    existing_custom_tech = _extract_custom_entries(existing.get("technical_skills", []), tech_options)
    existing_custom_langs = _extract_custom_entries(existing.get("programming_languages", []), language_options)

    with st.form("career_assessment_form", clear_on_submit=False):
        col_left, col_right = st.columns(2)

        with col_left:
            edu_index = (
                EDUCATION_LEVELS.index(existing["education_level"])
                if existing.get("education_level") in EDUCATION_LEVELS
                else 2
            )
            education_level = st.selectbox("Education Level *", EDUCATION_LEVELS, index=edu_index)
            field_of_study = st.text_input(
                "Field of Study / Major *",
                value=existing.get("field_of_study", ""),
                placeholder="e.g., Computer Science, Software Engineering, Data Science",
            )
            selected_tech = st.multiselect(
                "Technical Skills *",
                options=tech_options,
                default=[s for s in existing.get("technical_skills", []) if s in tech_options],
                help="Select skills you have practical familiarity with.",
            )
            custom_tech = st.text_input(
                "Additional Technical Skills (comma-separated)",
                value=", ".join(existing_custom_tech),
                placeholder="e.g., LangChain, Spark, Blender",
            )
            selected_languages = st.multiselect(
                "Programming Languages *",
                options=language_options,
                default=[s for s in existing.get("programming_languages", []) if s in language_options],
            )
            custom_languages = st.text_input(
                "Additional Programming Languages (comma-separated)",
                value=", ".join(existing_custom_langs),
                placeholder="e.g., Julia, Dart",
            )

        with col_right:
            areas_of_interest = st.multiselect(
                "Areas of Interest *",
                options=INTEREST_AREAS,
                default=[i for i in existing.get("areas_of_interest", []) if i in INTEREST_AREAS],
            )
            preferred_careers = st.multiselect(
                "Preferred Career Interests *",
                options=career_options,
                default=[c for c in existing.get("preferred_careers", []) if c in career_options],
            )
            problem_solving = st.slider(
                "Problem-Solving Ability (1 = Developing, 5 = Strong)",
                min_value=1,
                max_value=5,
                value=int(existing.get("problem_solving", 3)),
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
                height=110,
                placeholder="Briefly describe university projects, internships, or coursework...",
            )

        submitted = st.form_submit_button("Save Assessment & Check ML Prediction", type="primary", use_container_width=True)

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
            st.success("Assessment validated and saved to your session.")

    profile = st.session_state.get("assessment_profile")
    if profile:
        st.markdown('<div class="cl-divider"></div>', unsafe_allow_html=True)
        st.markdown('<div class="cl-section-title">ML Career Prediction Status</div>', unsafe_allow_html=True)

        features = st.session_state.get("prepared_ml_features", prepare_assessment_features(profile))
        prediction = predict_career(features)
        st.session_state["ml_prediction"] = prediction

        if not prediction.available:
            st.warning(
                "**No Trained ML Model Available Yet**\n\n"
                f"{prediction.message}\n\n"
                "Your validated feature vector is ready below so it can be passed directly into "
                "the classifier once a verified real dataset is supplied and trained."
            )

            # Separate, clearly labelled Phase 3 rule-based occupational reference matching (NOT ML).
            student_skills = combine_user_skills(
                profile.get("technical_skills", []),
                profile.get("programming_languages", []),
            )
            ds = load_occupational_dataset()
            if ds.available and student_skills:
                occ_profiles = build_category_profiles(ds.records)
                st.markdown('<div class="cl-divider"></div>', unsafe_allow_html=True)
                st.markdown(
                    '<div class="cl-section-title">Supporting Reference: Official Occupational Skill Matching (Not an ML Prediction)</div>',
                    unsafe_allow_html=True,
                )
                st.caption(
                    "Based on deduplicated **ESCO v1.2.1** and **O*NET 31.1** profiles from Phase 3. "
                    "Shows exact skill-overlap counts for your preferred career(s) — NOT predicted career probabilities."
                )
                focus_careers = extract_preferred_careers(profile)[:3] or sorted(occ_profiles.keys())[:3]
                cols = st.columns(len(focus_careers))
                for col, cname in zip(cols, focus_careers):
                    occ_prof = occ_profiles.get(cname)
                    if not occ_prof:
                        continue
                    match_res = match_student_to_profile(student_skills, occ_prof)
                    with col:
                        st.markdown(f"**{cname}**")
                        st.metric("ESCO Essential", f"{match_res.esco_essential_matched} / {match_res.esco_essential_total}")
                        st.metric("O*NET Hot Tech", f"{match_res.onet_hot_tech_matched} / {match_res.onet_hot_tech_total}")
                st.page_link(
                    "pages/3_Skill_Gap_Analysis.py",
                    label="Explore Detailed ESCO & O*NET Skill Gaps",
                    icon="🧩",
                )
        else:
            st.success(f"**ML Predicted Career:** {prediction.predicted_career}")
            if prediction.is_synthetic:
                st.warning(
                    "This model was marked as trained on **synthetic development data**. "
                    "Treat this result as illustrative only—not a real student career outcome prediction."
                )
            score_label = (
                "Calibrated Model Probabilities"
                if prediction.is_calibrated
                else "Model Scores (uncalibrated — not job success probabilities)"
            )
            st.caption(
                f"Model: `{prediction.model_name}` | Dataset source: {prediction.dataset_source}"
            )
            if prediction.top_recommendations:
                st.markdown(f"**Top Ranked Outputs ({score_label})**")
                for label, pct in prediction.top_recommendations:
                    st.progress(min(max(pct / 100.0, 0.0), 1.0), text=f"{label} — {pct:.2f}%")
            for warning_msg in prediction.warnings:
                st.info(warning_msg)
            st.page_link(
                "pages/3_Skill_Gap_Analysis.py",
                label="Explore Skill Gaps for This Career",
                icon="🧩",
            )

        with st.expander("Inspect Prepared ML Feature Payload"):
            st.caption(
                "Note: `preferred_careers` are kept separately for contextual recommendations and "
                "excluded from ML features to prevent target leakage."
            )
            st.json(features)
            preferred_ctx = extract_preferred_careers(profile)
            if preferred_ctx:
                st.write(f"**Preferred Careers (context only):** {', '.join(preferred_ctx)}")

        st.markdown('<div class="cl-divider"></div>', unsafe_allow_html=True)
        st.markdown('<div class="cl-section-title">AI Explanation &amp; Exploration (Gemini)</div>', unsafe_allow_html=True)
        st.caption(
            "Gemini provides narrative explanations and guidance only. "
            "It does not replace the trained scikit-learn ML classifier."
        )

        if not gemini_config.is_ready:
            st.info(gemini_config.status_message)
        else:
            g1, g2 = st.columns(2)
            with g1:
                if prediction.available and st.button("Explain ML Prediction with Gemini", use_container_width=True):
                    with st.spinner("Generating explanation with Gemini..."):
                        resp = explain_career_prediction(
                            profile=profile,
                            predicted_career=prediction.predicted_career or "",
                            top_recommendations=prediction.top_recommendations,
                            is_synthetic=bool(prediction.is_synthetic),
                        )
                    if resp.success:
                        st.markdown(resp.text)
                        st.caption(f"Generated using `{resp.model}`")
                    else:
                        st.error(resp.error)
                elif not prediction.available:
                    st.button(
                        "Explain ML Prediction (Requires Trained Model)",
                        disabled=True,
                        use_container_width=True,
                    )

            with g2:
                if st.button("Get AI Career Exploration Guidance", type="primary", use_container_width=True):
                    with st.spinner("Generating career guidance with Gemini..."):
                        resp = generate_career_recommendations(
                            profile=profile,
                            cv_skills=st.session_state.get("cv_skills"),
                        )
                    if resp.success:
                        st.session_state["gemini_career_guidance"] = resp.text
                        st.markdown(resp.text)
                        st.caption(f"Generated using `{resp.model}` (AI guidance, not ML prediction)")
                    else:
                        st.error(resp.error)

    with st.expander("ML Model Readiness Details"):
        st.write(f"**Artifact path:** `{model_status['path']}`")
        st.write(f"**Status:** {model_status['message']}")
        if model_status.get("available"):
            st.write(f"**Dataset source:** {model_status.get('dataset_source')}")
            st.write(f"**Trained at:** {model_status.get('trained_at')}")


if __name__ == "__main__":
    main()

