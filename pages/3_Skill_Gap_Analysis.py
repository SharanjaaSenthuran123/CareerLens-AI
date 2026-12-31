"""Page 3: Skill Gap Analysis — Official ESCO & O*NET Profiles + Curated Checklist View."""

from __future__ import annotations

import html
import logging
from pathlib import Path
from typing import Any

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from gemini.career_assistant import generate_skill_gap_advice
from gemini.gemini_client import get_gemini_config
from modules.career_predictor import get_model_status
from modules.cv_analyzer import detect_tesseract
from modules.occupational_data_loader import load_occupational_dataset
from modules.occupational_profiles import (
    CategoryOccupationalProfile,
    DeduplicatedSkillEntry,
    OfficialSkillGapResult,
    SKILL_GROUPS,
    build_category_profiles,
    match_student_to_profile,
    summarize_all_categories,
)
from modules.skill_matcher import (
    CAREER_SKILL_PROFILES,
    analyze_skill_gap,
    combine_user_skills,
    compare_all_careers,
    get_all_known_skills,
)
from modules.ui_theme import (
    get_plotly_theme,
    inject_theme_css,
    render_page_header,
    render_section_heading,
    render_sidebar,
)

logger = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_styles() -> None:
    inject_theme_css()


def _render_badges(skills: list[str], badge_class: str) -> None:
    if not skills:
        st.caption("None")
        return
    safe_cls = html.escape(str(badge_class), quote=True)
    rendered = " ".join(
        f'<span class="cl-badge {safe_cls}">{html.escape(str(skill), quote=True)}</span>' for skill in skills
    )
    st.markdown(rendered, unsafe_allow_html=True)


@st.cache_data(show_spinner=False)
def _get_cached_official_data() -> tuple[dict[str, Any], dict[str, CategoryOccupationalProfile]]:
    """Load and deduplicate Phase 2 official occupational reference profiles once per session."""
    ds = load_occupational_dataset()
    meta = {
        "available": ds.available,
        "errors": list(ds.errors),
        "warnings": list(ds.warnings),
        "manifest": ds.manifest,
        "raw_count": len(ds.records),
        "skipped_rows": ds.skipped_rows,
        "profiles_path": ds.profiles_path,
    }
    if not ds.available:
        return meta, {}
    return meta, build_category_profiles(ds.records)


def _build_donut_chart(matched: int, missing: int, title: str) -> go.Figure:
    pt = get_plotly_theme()
    fig = go.Figure(
        data=[
            go.Pie(
                labels=["Matched", "Missing"],
                values=[matched, missing],
                hole=0.66,
                marker=dict(colors=[pt["matched"], pt["missing"]]),
                textinfo="value",
                textfont=dict(color=pt["text"], size=13),
                hoverlabel=dict(bgcolor=pt["hover_bg"], bordercolor=pt["hover_border"], font=dict(color=pt["text"])),
            )
        ]
    )
    total = matched + missing
    pct = round((matched / total * 100.0) if total else 0.0, 1)
    fig.update_layout(
        title=dict(text=title, font=dict(color=pt["text"], size=15)),
        annotations=[dict(text=f"<b>{pct}%</b>", x=0.5, y=0.5, font=dict(size=20, color=pt["text"]), showarrow=False)],
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        legend=dict(font=dict(color=pt["muted"]), orientation="h", y=-0.12),
        margin=dict(t=48, b=30, l=16, r=16),
        height=275,
    )
    return fig


def _build_career_comparison_chart(comparisons) -> go.Figure:
    pt = get_plotly_theme()
    careers = [c.target_career for c in reversed(comparisons)]
    overall = [c.overall_match_pct for c in reversed(comparisons)]

    fig = go.Figure(
        go.Bar(
            x=overall,
            y=careers,
            orientation="h",
            marker=dict(
                color=overall,
                colorscale=pt["colorscale"],
                cmin=0,
                cmax=100,
            ),
            text=[f"{val:.1f}%" for val in overall],
            textposition="outside",
            textfont=dict(color=pt["text"], size=12),
            hoverlabel=dict(bgcolor=pt["hover_bg"], bordercolor=pt["hover_border"], font=dict(color=pt["text"])),
        )
    )
    fig.update_layout(
        title=dict(
            text="Skill Checklist Overlap Across Career Paths",
            font=dict(color=pt["text"], size=15),
        ),
        xaxis=dict(range=[0, 114], title="Weighted Overlap (%)", color=pt["muted"], gridcolor=pt["grid"]),
        yaxis=dict(color=pt["text"]),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(t=52, b=42, l=10, r=24),
        height=400,
    )
    return fig


def _build_official_group_chart(res: OfficialSkillGapResult) -> go.Figure:
    pt = get_plotly_theme()
    groups = [g for g in SKILL_GROUPS if (res.matched_by_group.get(g) or res.missing_by_group.get(g))]
    matched_counts = [len(res.matched_by_group.get(g, [])) for g in groups]
    missing_counts = [len(res.missing_by_group.get(g, [])) for g in groups]

    fig = go.Figure(
        data=[
            go.Bar(name="Matched (Unique)", x=groups, y=matched_counts, marker_color=pt["matched"]),
            go.Bar(name="Missing / Unstated", x=groups, y=missing_counts, marker_color=pt["missing"]),
        ]
    )
    fig.update_layout(
        barmode="stack",
        title=dict(
            text=f"{res.careerlens_category} — Official Skills by Category",
            font=dict(color=pt["text"], size=15),
        ),
        xaxis=dict(color=pt["text"]),
        yaxis=dict(title="Number of Skills", color=pt["muted"], gridcolor=pt["grid"]),
        legend=dict(font=dict(color=pt["muted"]), orientation="h", y=-0.2),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        hoverlabel=dict(bgcolor=pt["hover_bg"], bordercolor=pt["hover_border"], font=dict(color=pt["text"])),
        margin=dict(t=52, b=52, l=20, r=20),
        height=335,
    )
    return fig


def _format_im_lv(entry: DeduplicatedSkillEntry) -> tuple[str, str]:
    """Display actual per-occupation O*NET IM/LV values without inventing missing data."""
    if entry.source_system != "O*NET":
        return "—", "—"
    im_parts = [f"{v:.2f}" for _, v in sorted(entry.importance_by_occ.items()) if v is not None]
    lv_parts = [f"{v:.2f}" for _, v in sorted(entry.level_by_occ.items()) if v is not None]
    im_str = " / ".join(im_parts) if im_parts else "—"
    lv_str = " / ".join(lv_parts) if lv_parts else "—"
    return im_str, lv_str


def _entries_to_df(entries: list[DeduplicatedSkillEntry], status_label: str) -> pd.DataFrame:
    rows: list[dict[str, str]] = []
    for e in entries:
        im_str, lv_str = _format_im_lv(e)
        rows.append(
            {
                "Status": status_label,
                "Source": e.source_system,
                "Official Skill Label": e.skill_label,
                "Official Skill ID": e.skill_id,
                "Skill Group": e.skill_group,
                "Relationship": ", ".join(e.relationship_types),
                "O*NET IM": im_str,
                "O*NET LV": lv_str,
                "Hot Tech": e.hot_technology or "—",
                "Contributing Occ ID(s)": ", ".join(e.contributing_occupation_ids),
                "Mapping Type": e.mapping_types_summary,
                "Confidence": e.mapping_confidences_summary,
            }
        )
    return pd.DataFrame(rows)


def _render_official_profile_tab(
    target_career: str,
    active_skills: list[str],
    profile_ctx: dict[str, Any],
    meta: dict[str, Any],
    official_profiles: dict[str, CategoryOccupationalProfile],
) -> None:
    if not meta["available"]:
        logger.error("Official occupational reference dataset unavailable: %s", meta.get("errors", []))
        st.error(
            "**Occupational Skill Profiles Are Currently Unavailable**\n\n"
            "Please try again later. You can still review your skills using the **Curated Checklist View** tab."
        )
        return

    for warn_msg in meta.get("warnings", []):
        logger.warning("Occupational dataset warning: %s", warn_msg)

    official_profile = official_profiles.get(target_career)
    if not official_profile:
        st.warning(f"No skill profile is currently available for **{target_career}**.")
        return

    res = match_student_to_profile(active_skills, official_profile, onet_high_importance_threshold=3.5)

    if not active_skills:
        st.info(
            "No skills are loaded yet, so matched counts are currently 0. "
            "You can still explore the official ESCO & O*NET skill profile below, "
            "or add skills via **Career Assessment**, **CV Analysis**, or manual selection above."
        )

    st.caption(
        "Each official skill is counted once per source so overlapping occupations never inflate totals. "
        "**ESCO** (essential/optional) and **O*NET** (importance 1–5, level 0–7, Hot Technology) are shown "
        "separately with no invented scores or job probabilities. Unavailable ratings appear as —."
    )

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Unique Profile Skills", f"{res.total_profile_skills}", help="Duplicate skills across overlapping occupations are counted once.")
    m2.metric("ESCO Essential Matched", f"{res.esco_essential_matched} / {res.esco_essential_total}")
    m3.metric("O*NET IM ≥ 3.5 Matched", f"{res.onet_high_importance_matched} / {res.onet_high_importance_total}")
    m4.metric("O*NET Hot Tech Matched", f"{res.onet_hot_tech_matched} / {res.onet_hot_tech_total}")

    # Store safe summary for downstream roadmap/assistant context
    st.session_state["official_skill_gap"] = {
        "target_career": res.careerlens_category,
        "total_profile_skills": res.total_profile_skills,
        "esco_essential_matched": res.esco_essential_matched,
        "esco_essential_total": res.esco_essential_total,
        "onet_high_importance_matched": res.onet_high_importance_matched,
        "onet_high_importance_total": res.onet_high_importance_total,
        "onet_hot_tech_matched": res.onet_hot_tech_matched,
        "onet_hot_tech_total": res.onet_hot_tech_total,
        "priority_missing_esco": [e.skill_label for e in res.priority_missing_esco_essential[:10]],
        "priority_missing_onet_hot": [e.skill_label for e in res.priority_missing_onet_hot_tech[:10]],
    }

    st.plotly_chart(_build_official_group_chart(res), use_container_width=True)

    # Priority Gaps (Non-Gemini rule-based summary)
    render_section_heading(
        "Priority Missing Skills (Official Sources)",
        "Focus on these high-value gaps first to strengthen your readiness for this career path.",
    )
    p1, p2, p3 = st.columns(3)
    with p1:
        st.markdown("**ESCO Essential Gaps**")
        esco_labels = [e.skill_label for e in res.priority_missing_esco_essential[:15]]
        _render_badges(esco_labels, "cl-badge-red")
        if len(res.priority_missing_esco_essential) > 15:
            st.caption(f"Showing first 15 of {len(res.priority_missing_esco_essential)}. See tables below for all.")
    with p2:
        st.markdown("**O*NET Hot Technology Gaps**")
        hot_labels = [e.skill_label for e in res.priority_missing_onet_hot_tech[:15]]
        _render_badges(hot_labels, "cl-badge-amber")
        if len(res.priority_missing_onet_hot_tech) > 15:
            st.caption(f"Showing first 15 of {len(res.priority_missing_onet_hot_tech)}. See tables below for all.")
    with p3:
        st.markdown("**O*NET High-Importance (IM ≥ 3.5) Gaps**")
        hi_labels = [f"{e.skill_label} ({e.max_importance:.2f})" for e in res.priority_missing_onet_high_im[:15]]
        _render_badges(hi_labels, "cl-badge-purple")
        if len(res.priority_missing_onet_high_im) > 15:
            st.caption(f"Showing first 15 of {len(res.priority_missing_onet_high_im)}. See tables below for all.")

    # Matched Skills Preview
    render_section_heading("Matched Official Skills")
    if res.matched_skills:
        matched_df = _entries_to_df(res.matched_skills, "Matched")
        st.dataframe(matched_df, use_container_width=True, hide_index=True)
    else:
        st.info("No official ESCO or O*NET entries matched your current normalized skill labels yet.")

    # Missing Skills Grouped by Technical / Software & Tools / Transferable
    render_section_heading("Missing Official Skills by Group")
    for group_name in SKILL_GROUPS:
        group_missing = res.missing_by_group.get(group_name, [])
        group_matched = res.matched_by_group.get(group_name, [])
        if not group_missing and not group_matched:
            continue
        with st.expander(
            f"{group_name} — {len(group_matched)} matched / {len(group_missing)} missing",
            expanded=(group_name == "Technical Skills" and bool(active_skills)),
        ):
            if group_missing:
                st.dataframe(_entries_to_df(group_missing, "Missing"), use_container_width=True, hide_index=True)
            else:
                st.success(f"No missing skills in {group_name}.")

    # All-10-Category Comparison (raw counts only — no misleading composite %!)
    st.markdown('<div class="cl-divider"></div>', unsafe_allow_html=True)
    render_section_heading("All 10 Career Categories — Official Reference Summary")
    st.caption(
        "Shown as **raw matched / total counts per source** because each category maps to a different "
        "number of reference occupations (broader categories contain larger skill lists). "
        "These counts are not job probabilities or suitability rankings."
    )
    summary_rows = summarize_all_categories(active_skills, official_profiles, onet_high_importance_threshold=3.5)
    display_cols = [
        "CareerLens Category",
        "Unique Profile Skills",
        "ESCO Essential Matched",
        "O*NET IM ≥ 3.5 Matched",
        "O*NET Hot Tech Matched",
        "Mapping Types",
    ]
    summary_df = pd.DataFrame(summary_rows)[display_cols]
    st.dataframe(summary_df, use_container_width=True, hide_index=True)

    # Provenance & Mandatory Attribution (preserved verbatim)
    with st.expander(f"Official Contributing Occupations & Data Attribution ({len(official_profile.contributing_occupations)})"):
        prov_rows = [
            {
                "Source": p.source_system,
                "Version": p.source_version,
                "Official Occupation ID": p.occupation_id,
                "Official Label": p.occupation_label,
                "Mapping Type": p.mapping_type,
                "Confidence": p.mapping_confidence,
            }
            for p in official_profile.contributing_occupations
        ]
        st.dataframe(pd.DataFrame(prov_rows), use_container_width=True, hide_index=True)
        st.markdown(
            "**Required Attribution Notices:**\n"
            "- **ESCO:** *This service uses the ESCO classification of the European Commission.* "
            "(Reused under Commission Decision 2011/833/EU; filtered and mapped to CareerLens AI categories.)\n"
            "- **O*NET 31.1:** This page includes information from the O*NET 31.1 Database by the U.S. Department "
            "of Labor, Employment and Training Administration (USDOL/ETA). Used under the CC BY 4.0 license "
            "(https://creativecommons.org/licenses/by/4.0/). O*NET® is a trademark of USDOL/ETA. "
            "CareerLens AI has modified all or some of this information. USDOL/ETA has not approved, "
            "endorsed, or tested these modifications."
        )

    # Grounded AI Advice + Clear Fallback
    st.markdown('<div class="cl-divider"></div>', unsafe_allow_html=True)
    render_section_heading("AI Skill-Gap Guidance")
    gemini_config = get_gemini_config()
    if not gemini_config.is_ready:
        st.info(
            "The AI guidance assistant is currently unavailable. "
            "You can still review your prioritized ESCO Essential, O*NET Hot Technology, and High-Importance gaps above."
        )
    else:
        if st.button("Get AI Skill-Gap Advice", type="primary", key="btn_gemini_official"):
            matched_labels = [e.skill_label for e in res.matched_skills[:20]]
            missing_priority = (
                [e.skill_label for e in res.priority_missing_esco_essential[:10]]
                + [e.skill_label for e in res.priority_missing_onet_hot_tech[:10]]
            )
            occ_lines = "\n".join(
                f"- {p.source_system} {p.occupation_id} ({p.occupation_label}) [{p.mapping_type}, {p.mapping_confidence}]"
                for p in res.contributing_occupations
            )
            official_ctx = (
                f"Contributing official occupations:\n{occ_lines}\n"
                f"ESCO Essential matched: {res.esco_essential_matched}/{res.esco_essential_total}\n"
                f"O*NET High-Importance (IM >= 3.5) matched: {res.onet_high_importance_matched}/{res.onet_high_importance_total}\n"
                f"O*NET Hot Technology matched: {res.onet_hot_tech_matched}/{res.onet_hot_tech_total}\n"
                f"Top missing ESCO essential: {', '.join(e.skill_label for e in res.priority_missing_esco_essential[:10]) or 'None'}\n"
                f"Top missing O*NET Hot Tech: {', '.join(e.skill_label for e in res.priority_missing_onet_hot_tech[:10]) or 'None'}"
            )
            with st.spinner("Generating personalized skill-gap advice..."):
                resp = generate_skill_gap_advice(
                    target_career=res.careerlens_category,
                    matching_skills=matched_labels,
                    missing_skills=missing_priority,
                    profile=profile_ctx or None,
                    official_context=official_ctx,
                )
            if resp.success:
                st.markdown(resp.text)
                st.caption("AI-generated guidance based on official ESCO and O*NET skill gaps — please verify alongside your own goals.")
            else:
                st.error(resp.error)


def _render_curated_checklist_tab(
    target_career: str,
    active_skills: list[str],
    profile: dict[str, Any],
) -> None:
    if not active_skills:
        st.info(
            "No skills are currently loaded. Complete the **Career Assessment**, upload a CV in "
            "**CV Analysis**, or pick skills manually above to run a checklist gap analysis."
        )
        return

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
        "Based on a weighted checklist (**70% core skills + 30% supporting skills**) for educational "
        "exploration — not a hiring probability."
    )

    m1, m2, m3 = st.columns(3)
    m1.metric("Overall Checklist Overlap", f"{gap.overall_match_pct:.1f}%")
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

    render_section_heading("Detailed Skill Breakdown")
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

    render_section_heading("Rule-Based Improvement Recommendations")
    for rec in gap.recommendations:
        st.markdown(f"- {rec}")

    st.markdown('<div class="cl-divider"></div>', unsafe_allow_html=True)
    st.plotly_chart(_build_career_comparison_chart(all_comparisons), use_container_width=True)

    st.markdown('<div class="cl-divider"></div>', unsafe_allow_html=True)
    render_section_heading("AI Skill-Gap Recommendations")
    gemini_config = get_gemini_config()
    if not gemini_config.is_ready:
        st.info("The AI guidance assistant is currently unavailable. Please try again later.")
    else:
        if st.button("Get AI Improvement Advice", type="primary", key="btn_gemini_curated"):
            all_matched = gap.matching_core + gap.matching_supporting
            all_missing = gap.missing_core + gap.missing_supporting
            with st.spinner("Generating personalized skill-gap recommendations..."):
                resp = generate_skill_gap_advice(
                    target_career=gap.target_career,
                    matching_skills=all_matched,
                    missing_skills=all_missing,
                    profile=profile or None,
                )
            if resp.success:
                st.markdown(resp.text)
                st.caption("AI-generated guidance — please verify alongside your own goals.")
            else:
                st.error(resp.error)


def main() -> None:
    st.set_page_config(page_title="Skill Gap Analysis | CareerLens AI", page_icon="🧩", layout="wide")
    load_styles()

    render_sidebar(
        active_page="skill_gap",
        model_info=get_model_status(),
        ocr_info=detect_tesseract(),
        gemini_info=get_gemini_config(),
    )

    render_page_header(
        eyebrow="Skill Insights",
        title="Skill Gap Analysis",
        description=(
            "Compare skills from your Career Assessment, uploaded CV, or manual selection against "
            "official ESCO & O*NET occupational skill profiles and a curated learning checklist "
            "to pinpoint your next priorities."
        ),
        step_label="Step 3 of 4",
    )

    profile = st.session_state.get("assessment_profile") or {}
    assessment_skills = combine_user_skills(
        profile.get("technical_skills", []),
        profile.get("programming_languages", []),
    )
    cv_skills = st.session_state.get("cv_skills") or []

    render_section_heading("1. Skill Sources", "Combine your saved skills or add extras for quick comparison.")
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

    if active_skills:
        with st.expander(f"Active Normalized Student Skills ({len(active_skills)})", expanded=False):
            _render_badges(active_skills, "cl-badge-blue")

    render_section_heading("2. Select Target Career")
    preferred = profile.get("preferred_careers") or []
    career_list = sorted(CAREER_SKILL_PROFILES.keys())
    default_career = preferred[0] if preferred and preferred[0] in career_list else career_list[0]
    target_career = st.selectbox(
        "Target Career Path",
        options=career_list,
        index=career_list.index(default_career),
    )

    meta, official_profiles = _get_cached_official_data()

    tab_official, tab_curated = st.tabs(
        ["Official ESCO & O*NET Profiles", "Curated Checklist View"]
    )
    with tab_official:
        _render_official_profile_tab(
            target_career=target_career,
            active_skills=active_skills,
            profile_ctx=profile,
            meta=meta,
            official_profiles=official_profiles,
        )
    with tab_curated:
        _render_curated_checklist_tab(
            target_career=target_career,
            active_skills=active_skills,
            profile=profile,
        )

    st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)
    st.page_link("pages/4_Career_Roadmap.py", label="Proceed to Personalised Career Roadmap", icon="🗺️")


if __name__ == "__main__":
    main()
