"""Page 3: Transparent NLP Skill Matching & Skill Gap Analysis."""

from __future__ import annotations

import html
from pathlib import Path

import plotly.graph_objects as go
import streamlit as st

from gemini.career_assistant import generate_skill_gap_advice
from gemini.gemini_client import get_gemini_config
from modules.skill_matcher import (
    CAREER_SKILL_PROFILES,
    analyze_skill_gap,
    combine_user_skills,
    compare_all_careers,
    get_all_known_skills,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CSS_PATH = PROJECT_ROOT / "assets" / "styles.css"


def load_styles() -> None:
    if CSS_PATH.is_file():
        st.markdown(f"<style>{CSS_PATH.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def _render_badges(skills: list[str], badge_class: str) -> None:
    if not skills:
        st.caption("None")
        return
    safe_cls = html.escape(str(badge_class), quote=True)
    rendered = " ".join(
        f'<span class="cl-badge {safe_cls}">{html.escape(str(skill), quote=True)}</span>' for skill in skills
    )
    st.markdown(rendered, unsafe_allow_html=True)


def _build_donut_chart(matched: int, missing: int, title: str) -> go.Figure:
    fig = go.Figure(
        data=[
            go.Pie(
                labels=["Matched", "Missing"],
                values=[matched, missing],
                hole=0.64,
                marker=dict(colors=["#3B82F6", "#312E81"]),
                textinfo="value",
                textfont=dict(color="#F8FAFC", size=14),
            )
        ]
    )
    total = matched + missing
    pct = round((matched / total * 100.0) if total else 0.0, 1)
    fig.update_layout(
        title=dict(text=title, font=dict(color="#F8FAFC", size=15)),
        annotations=[dict(text=f"{pct}%", x=0.5, y=0.5, font=dict(size=20, color="#E2E8F0"), showarrow=False)],
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        legend=dict(font=dict(color="#CBD5E1"), orientation="h", y=-0.12),
        margin=dict(t=46, b=30, l=16, r=16),
        height=270,
    )
    return fig


def _build_career_comparison_chart(comparisons) -> go.Figure:
    careers = [c.target_career for c in reversed(comparisons)]
    overall = [c.overall_match_pct for c in reversed(comparisons)]

    fig = go.Figure(
        go.Bar(
            x=overall,
            y=careers,
            orientation="h",
            marker=dict(
                color=overall,
                colorscale=[[0.0, "#312E81"], [0.5, "#2563EB"], [1.0, "#7C3AED"]],
                cmin=0,
                cmax=100,
            ),
            text=[f"{val:.1f}%" for val in overall],
            textposition="outside",
            textfont=dict(color="#E2E8F0"),
        )
    )
    fig.update_layout(
        title=dict(
            text="Reference Skill Profile Coverage Across Careers (Rule-Based Overlap)",
            font=dict(color="#F8FAFC", size=15),
        ),
        xaxis=dict(range=[0, 112], title="Weighted Overlap (%)", color="#CBD5E1", gridcolor="rgba(148,163,184,0.16)"),
        yaxis=dict(color="#E2E8F0"),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(t=50, b=40, l=10, r=20),
        height=390,
    )
    return fig


def main() -> None:
    st.set_page_config(page_title="Skill Gap Analysis | CareerLens AI", page_icon="🧩", layout="wide")
    load_styles()

    st.markdown(
        """
        <div class="cl-hero-compact">
            <span class="cl-eyebrow">Module 3 · Transparent NLP Matching</span>
            <h1 class="cl-page-title">Skill Gap Analysis</h1>
            <p class="cl-hero-desc">
                Compare skills from your Career Assessment, uploaded CV, or manual input against
                curated reference checklists for computing roles. Matching uses transparent
                normalization and exact overlap—not fabricated predictions.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    profile = st.session_state.get("assessment_profile") or {}
    assessment_skills = combine_user_skills(
        profile.get("technical_skills", []),
        profile.get("programming_languages", []),
    )
    cv_skills = st.session_state.get("cv_skills") or []

    st.markdown('<div class="cl-section-title">1. Skill Sources</div>', unsafe_allow_html=True)
    src1, src2, src3 = st.columns(3)
    with src1:
        use_assessment = st.checkbox(
            f"Include Assessment Skills ({len(assessment_skills)})",
            value=bool(assessment_skills),
            disabled=not assessment_skills,
        )
    with src2:
        use_cv = st.checkbox(
            f"Include CV Extracted Skills ({len(cv_skills)})",
            value=bool(cv_skills),
            disabled=not cv_skills,
        )
    with src3:
        st.caption("Sources are combined and deduplicated without adding unstated skills.")

    manual_extra = st.multiselect(
        "Optionally add skills manually for comparison",
        options=get_all_known_skills(),
        default=[],
    )

    active_skills = combine_user_skills(
        assessment_skills if use_assessment else [],
        cv_skills if use_cv else [],
        manual_extra,
    )

    if not active_skills:
        st.info(
            "No skills are currently loaded. Complete the **Career Assessment**, upload a CV in "
            "**CV Analysis**, or pick skills manually above to run a gap analysis."
        )
        return

    with st.expander(f"Active Normalized Skills ({len(active_skills)})", expanded=False):
        _render_badges(active_skills, "cl-badge-blue")

    st.markdown('<div class="cl-section-title">2. Select Target Career</div>', unsafe_allow_html=True)
    preferred = profile.get("preferred_careers") or []
    career_list = sorted(CAREER_SKILL_PROFILES.keys())
    default_career = preferred[0] if preferred and preferred[0] in career_list else career_list[0]
    target_career = st.selectbox(
        "Target career reference profile",
        options=career_list,
        index=career_list.index(default_career),
    )

    gap = analyze_skill_gap(active_skills, target_career)
    all_comparisons = compare_all_careers(active_skills)

    st.session_state["skill_gap"] = {
        "target_career": gap.target_career,
        "matching_core": gap.matching_core,
        "missing_core": gap.missing_core,
        "matching_supporting": gap.matching_supporting,
        "missing_supporting": gap.missing_supporting,
        "core_match_pct": gap.core_match_pct,
        "supporting_match_pct": gap.supporting_match_pct,
        "overall_match_pct": gap.overall_match_pct,
        "active_skills": active_skills,
    }

    st.caption(
        "Coverage formula: **70% Core Skills + 30% Supporting Skills** against a curated educational "
        "reference checklist. This is a transparent rule-based metric, not an ML accuracy or hiring probability."
    )

    m1, m2, m3 = st.columns(3)
    m1.metric("Overall Reference Overlap", f"{gap.overall_match_pct:.1f}%")
    m2.metric("Core Skills Matched", f"{len(gap.matching_core)} / {len(gap.matching_core) + len(gap.missing_core)}")
    m3.metric(
        "Supporting Skills Matched",
        f"{len(gap.matching_supporting)} / {len(gap.matching_supporting) + len(gap.missing_supporting)}",
    )

    ch1, ch2 = st.columns(2)
    with ch1:
        st.plotly_chart(
            _build_donut_chart(len(gap.matching_core), len(gap.missing_core), f"{target_career} — Core Skills"),
            use_container_width=True,
        )
    with ch2:
        st.plotly_chart(
            _build_donut_chart(
                len(gap.matching_supporting),
                len(gap.missing_supporting),
                f"{target_career} — Supporting Skills",
            ),
            use_container_width=True,
        )

    st.markdown('<div class="cl-section-title">3. Detailed Skill Breakdown</div>', unsafe_allow_html=True)
    b1, b2 = st.columns(2)
    with b1:
        st.markdown("**Matching Core Skills**")
        _render_badges(gap.matching_core, "cl-badge-green")
        st.markdown("**Matching Supporting Skills**")
        _render_badges(gap.matching_supporting, "cl-badge-blue")
    with b2:
        st.markdown("**Missing Core Skills (Priority)**")
        _render_badges(gap.missing_core, "cl-badge-red")
        st.markdown("**Missing Supporting Skills**")
        _render_badges(gap.missing_supporting, "cl-badge-amber")

    if gap.additional_skills:
        with st.expander(f"Additional Skills Outside This Role's Checklist ({len(gap.additional_skills)})"):
            _render_badges(gap.additional_skills, "cl-badge-purple")

    st.markdown('<div class="cl-section-title">4. Rule-Based Improvement Recommendations</div>', unsafe_allow_html=True)
    for rec in gap.recommendations:
        st.markdown(f"- {rec}")

    st.markdown('<div class="cl-divider"></div>', unsafe_allow_html=True)
    st.plotly_chart(_build_career_comparison_chart(all_comparisons), use_container_width=True)

    st.markdown('<div class="cl-divider"></div>', unsafe_allow_html=True)
    st.markdown('<div class="cl-section-title">5. AI Skill-Gap Recommendations (Gemini)</div>', unsafe_allow_html=True)
    gemini_config = get_gemini_config()
    if not gemini_config.is_ready:
        st.info(gemini_config.status_message)
    else:
        if st.button("Generate Gemini Improvement Advice", type="primary"):
            all_matched = gap.matching_core + gap.matching_supporting
            all_missing = gap.missing_core + gap.missing_supporting
            with st.spinner("Generating tailored skill-gap recommendations..."):
                resp = generate_skill_gap_advice(
                    target_career=gap.target_career,
                    matching_skills=all_matched,
                    missing_skills=all_missing,
                    profile=profile or None,
                )
            if resp.success:
                st.markdown(resp.text)
                st.caption(f"Generated using `{resp.model}`")
            else:
                st.error(resp.error)

    st.page_link("pages/4_Career_Roadmap.py", label="Proceed to Personalised Career Roadmap", icon="🗺️")


if __name__ == "__main__":
    main()

