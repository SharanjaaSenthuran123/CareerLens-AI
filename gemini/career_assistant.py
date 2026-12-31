"""AI-powered career explanations, recommendations, and Q&A powered by Gemini.

Role boundary:
- Gemini provides explanations, reflections, and structured guidance.
- Gemini does NOT replace the trained scikit-learn ML classifier in `modules/career_predictor.py`.
"""

from __future__ import annotations

from typing import Any, Optional

from gemini.gemini_client import GeminiResponse, generate_text

SYSTEM_INSTRUCTION = (
    "You are CareerLens AI, a practical, honest university career guidance assistant. "
    "Provide clear, structured, actionable advice tailored strictly to the user information provided. "
    "Never invent credentials, job offers, test scores, or ML model predictions that were not supplied. "
    "When referencing career suggestions, clearly frame them as guidance rather than guaranteed outcomes."
)


def _format_profile_context(profile: Optional[dict[str, Any]]) -> str:
    if not profile:
        return "Student assessment profile: Not provided yet."

    lines = [
        "Student assessment profile:",
        f"- Education level: {profile.get('education_level', 'Not specified')}",
        f"- Field of study: {profile.get('field_of_study', 'Not specified')}",
        f"- Technical skills: {', '.join(profile.get('technical_skills', [])) or 'None listed'}",
        f"- Programming languages: {', '.join(profile.get('programming_languages', [])) or 'None listed'}",
        f"- Areas of interest: {', '.join(profile.get('areas_of_interest', [])) or 'None listed'}",
        f"- Problem-solving self-rating: {profile.get('problem_solving', 'N/A')}/5",
        f"- Communication self-rating: {profile.get('communication', 'N/A')}/5",
        f"- Preferred career interests: {', '.join(profile.get('preferred_careers', [])) or 'None listed'}",
    ]
    notes = (profile.get("experience_notes") or "").strip()
    if notes:
        lines.append(f"- Additional notes/projects: {notes}")
    return "\n".join(lines)


def explain_career_prediction(
    profile: Optional[dict[str, Any]],
    predicted_career: str,
    top_recommendations: Optional[list[tuple[str, float]]] = None,
    is_synthetic: bool = False,
) -> GeminiResponse:
    """Explain an actual ML model prediction in clear, student-friendly language."""
    rec_text = ""
    if top_recommendations:
        rec_text = "Model probability breakdown:\n" + "\n".join(
            f"- {label}: {score:.2f}%" for label, score in top_recommendations
        )

    synthetic_note = (
        "Note: The underlying model was trained on synthetic development data; emphasize that "
        "this output is illustrative only.\n"
        if is_synthetic
        else ""
    )

    prompt = (
        f"{_format_profile_context(profile)}\n\n"
        f"ML Classifier Predicted Career: {predicted_career}\n"
        f"{rec_text}\n"
        f"{synthetic_note}\n"
        "Please provide:\n"
        "1. A concise explanation of why this profile could align with the predicted career.\n"
        "2. Key strengths the student already demonstrates.\n"
        "3. Practical areas to validate or strengthen next.\n"
        "4. One brief reminder that ML predictions support—but do not replace—personal exploration."
    )
    return generate_text(prompt, system_instruction=SYSTEM_INSTRUCTION, temperature=0.35)


def generate_career_recommendations(
    profile: Optional[dict[str, Any]],
    cv_skills: Optional[list[str]] = None,
    skill_gap_summary: Optional[str] = None,
) -> GeminiResponse:
    """Generate personalized career exploration guidance (separate from ML classification)."""
    cv_section = (
        f"Skills extracted from uploaded CV: {', '.join(cv_skills)}"
        if cv_skills
        else "Skills extracted from uploaded CV: No CV analyzed yet."
    )
    gap_section = skill_gap_summary or "Skill gap analysis: Not run yet."

    prompt = (
        f"{_format_profile_context(profile)}\n\n"
        f"{cv_section}\n"
        f"{gap_section}\n\n"
        "Please act as a career advisor and suggest 3 realistic career directions for this student "
        "to explore (clearly noting these are AI guidance suggestions, NOT ML classifier predictions).\n"
        "For each direction include:\n"
        "- Why it fits the stated background/interests\n"
        "- Core skills to verify or build\n"
        "- One concrete beginner-friendly project idea"
    )
    return generate_text(prompt, system_instruction=SYSTEM_INSTRUCTION, temperature=0.45)


def generate_skill_gap_advice(
    target_career: str,
    matching_skills: list[str],
    missing_skills: list[str],
    profile: Optional[dict[str, Any]] = None,
    official_context: Optional[str] = None,
) -> GeminiResponse:
    """Explain how to close identified skill gaps for a target career."""
    official_block = (
        f"\nOfficial Occupational Reference Context (ESCO / O*NET — do NOT invent additional official relationships):\n"
        f"{official_context}\n"
        if official_context
        else ""
    )

    prompt = (
        f"{_format_profile_context(profile)}\n\n"
        f"Target Career: {target_career}\n"
        f"Matching Skills (from user profile/CV): {', '.join(matching_skills) or 'None matched yet'}\n"
        f"Missing Skills (from reference checklist/profile): {', '.join(missing_skills) or 'None missing'}\n"
        f"{official_block}\n"
        "Provide a focused, practical skill improvement plan:\n"
        "1. Recommended learning order for the missing skills (explain prerequisites).\n"
        "2. Suggested hands-on mini-projects or exercises to practice them.\n"
        "3. How to highlight the already-matching skills on a CV or GitHub portfolio.\n"
        "4. Realistic self-assessment checks to confirm readiness.\n"
        "Do not invent official ESCO or O*NET identifiers, importance ratings, or relationships not provided above."
    )
    return generate_text(prompt, system_instruction=SYSTEM_INSTRUCTION, temperature=0.4)


def answer_career_question(
    question: str,
    profile: Optional[dict[str, Any]] = None,
    cv_summary: Optional[str] = None,
    skill_gap_summary: Optional[str] = None,
    prediction_summary: Optional[str] = None,
) -> GeminiResponse:
    """Answer an open-ended student career question grounded in session context."""
    context_parts = [_format_profile_context(profile)]
    if cv_summary:
        context_parts.append(f"CV summary context:\n{cv_summary}")
    if skill_gap_summary:
        context_parts.append(f"Skill gap context:\n{skill_gap_summary}")
    if prediction_summary:
        context_parts.append(f"ML prediction context:\n{prediction_summary}")

    prompt = (
        "\n\n".join(context_parts)
        + f"\n\nStudent Question:\n{question.strip()}\n\n"
        "Answer clearly, concisely, and honestly using Markdown formatting."
    )
    return generate_text(prompt, system_instruction=SYSTEM_INSTRUCTION, temperature=0.45)

