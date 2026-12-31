"""Transparent, rule-based NLP skill extraction, normalization, and gap analysis."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable

# Categorized technical & professional skill taxonomy.
SKILL_CATALOG: dict[str, list[str]] = {
    "Programming Languages": [
        "Python",
        "Java",
        "JavaScript",
        "TypeScript",
        "C",
        "C++",
        "C#",
        "Go",
        "Rust",
        "R",
        "SQL",
        "PHP",
        "Kotlin",
        "Swift",
        "MATLAB",
        "Scala",
        "Bash",
    ],
    "Data Science & AI/ML": [
        "Machine Learning",
        "Deep Learning",
        "NLP",
        "Computer Vision",
        "Pandas",
        "NumPy",
        "Scikit-learn",
        "TensorFlow",
        "PyTorch",
        "Keras",
        "OpenCV",
        "Statistics",
        "Data Visualization",
        "Matplotlib",
        "Plotly",
        "Power BI",
        "Tableau",
        "Excel",
        "Feature Engineering",
        "Generative AI",
        "Prompt Engineering",
        "OCR",
    ],
    "Web & Software Engineering": [
        "HTML",
        "CSS",
        "React",
        "Next.js",
        "Angular",
        "Vue.js",
        "Node.js",
        "Django",
        "Flask",
        "FastAPI",
        "Streamlit",
        "REST APIs",
        "GraphQL",
        "Git",
        "GitHub",
        "Docker",
        "Kubernetes",
        "CI/CD",
        "Linux",
        "Unit Testing",
        "OOP",
        "Data Structures",
        "Algorithms",
        "System Design",
    ],
    "Databases & Cloud": [
        "MySQL",
        "PostgreSQL",
        "MongoDB",
        "SQLite",
        "Redis",
        "Firebase",
        "AWS",
        "Azure",
        "Google Cloud",
        "BigQuery",
    ],
    "Cybersecurity & Networking": [
        "Cybersecurity",
        "Network Security",
        "Penetration Testing",
        "Encryption",
        "TCP/IP",
        "Firewalls",
        "SIEM",
        "OWASP",
        "Wireshark",
    ],
    "Design & Professional Skills": [
        "UI/UX Design",
        "Figma",
        "Wireframing",
        "Prototyping",
        "Agile",
        "Scrum",
        "Communication",
        "Problem Solving",
        "Teamwork",
        "Project Management",
        "Technical Writing",
        "Research",
    ],
}

# Build lowercase canonical lookup.
_CANONICAL_LOOKUP: dict[str, str] = {}
_SKILL_TO_CATEGORY: dict[str, str] = {}
for _category, _skills in SKILL_CATALOG.items():
    for _skill in _skills:
        _CANONICAL_LOOKUP[_skill.lower()] = _skill
        _SKILL_TO_CATEGORY[_skill] = _category

# Explicit aliases mapped to canonical names.
SKILL_ALIASES: dict[str, str] = {
    "py": "Python",
    "python3": "Python",
    "js": "JavaScript",
    "javascript (es6)": "JavaScript",
    "es6": "JavaScript",
    "ts": "TypeScript",
    "cpp": "C++",
    "csharp": "C#",
    "c sharp": "C#",
    "golang": "Go",
    "shell": "Bash",
    "shell scripting": "Bash",
    "ml": "Machine Learning",
    "dl": "Deep Learning",
    "natural language processing": "NLP",
    "sklearn": "Scikit-learn",
    "scikit learn": "Scikit-learn",
    "tf": "TensorFlow",
    "optical character recognition": "OCR",
    "powerbi": "Power BI",
    "microsoft excel": "Excel",
    "ms excel": "Excel",
    "data viz": "Data Visualization",
    "genai": "Generative AI",
    "gen ai": "Generative AI",
    "llm": "Generative AI",
    "llms": "Generative AI",
    "html5": "HTML",
    "css3": "CSS",
    "react.js": "React",
    "reactjs": "React",
    "nextjs": "Next.js",
    "vue": "Vue.js",
    "vuejs": "Vue.js",
    "node": "Node.js",
    "nodejs": "Node.js",
    "rest": "REST APIs",
    "rest api": "REST APIs",
    "restful api": "REST APIs",
    "restful apis": "REST APIs",
    "k8s": "Kubernetes",
    "ci cd": "CI/CD",
    "object oriented programming": "OOP",
    "object-oriented programming": "OOP",
    "dsa": "Data Structures",
    "data structures and algorithms": "Data Structures",
    "postgres": "PostgreSQL",
    "amazon web services": "AWS",
    "microsoft azure": "Azure",
    "gcp": "Google Cloud",
    "google cloud platform": "Google Cloud",
    "info sec": "Cybersecurity",
    "infosec": "Cybersecurity",
    "pentesting": "Penetration Testing",
    "pen testing": "Penetration Testing",
    "ui/ux": "UI/UX Design",
    "ux design": "UI/UX Design",
    "ui design": "UI/UX Design",
    "problem-solving": "Problem Solving",
    "team work": "Teamwork",
}

# Short/ambiguous tokens matched strictly in safer contexts during free-text scanning
# so normal English prose (e.g., "go to", "r", "c") does not produce false positives.
_CASE_SENSITIVE_SINGLE_TOKENS = {"R", "C", "Go"}

# Curated educational reference skill profiles for common computing careers.
# NOTE: These are transparent reference checklists for skill-gap comparison,
# NOT trained ML model outputs or empirical hiring statistics.
CAREER_SKILL_PROFILES: dict[str, dict[str, list[str]]] = {
    "Data Scientist": {
        "core": [
            "Python",
            "SQL",
            "Statistics",
            "Machine Learning",
            "Pandas",
            "NumPy",
            "Scikit-learn",
            "Data Visualization",
            "Feature Engineering",
        ],
        "supporting": [
            "Matplotlib",
            "Plotly",
            "Deep Learning",
            "NLP",
            "Git",
            "Communication",
            "Problem Solving",
            "Research",
        ],
    },
    "Machine Learning Engineer": {
        "core": [
            "Python",
            "Machine Learning",
            "Deep Learning",
            "Scikit-learn",
            "PyTorch",
            "TensorFlow",
            "Docker",
            "Git",
            "Algorithms",
        ],
        "supporting": [
            "NumPy",
            "Pandas",
            "FastAPI",
            "CI/CD",
            "AWS",
            "Google Cloud",
            "Feature Engineering",
            "System Design",
        ],
    },
    "Computer Vision Engineer": {
        "core": [
            "Python",
            "Computer Vision",
            "OpenCV",
            "Deep Learning",
            "PyTorch",
            "TensorFlow",
            "NumPy",
            "Machine Learning",
        ],
        "supporting": [
            "C++",
            "OCR",
            "Keras",
            "Docker",
            "Git",
            "Algorithms",
            "Research",
        ],
    },
    "Data Analyst": {
        "core": [
            "SQL",
            "Excel",
            "Python",
            "Statistics",
            "Data Visualization",
            "Power BI",
            "Tableau",
            "Pandas",
        ],
        "supporting": [
            "Matplotlib",
            "Plotly",
            "BigQuery",
            "Communication",
            "Problem Solving",
            "R",
        ],
    },
    "Software Engineer": {
        "core": [
            "Python",
            "Java",
            "Git",
            "Data Structures",
            "Algorithms",
            "OOP",
            "SQL",
            "REST APIs",
            "Unit Testing",
        ],
        "supporting": [
            "Docker",
            "CI/CD",
            "Linux",
            "System Design",
            "Agile",
            "Communication",
            "Problem Solving",
            "GitHub",
        ],
    },
    "Full-Stack Web Developer": {
        "core": [
            "HTML",
            "CSS",
            "JavaScript",
            "TypeScript",
            "React",
            "Node.js",
            "REST APIs",
            "SQL",
            "Git",
        ],
        "supporting": [
            "Next.js",
            "PostgreSQL",
            "MongoDB",
            "Docker",
            "CI/CD",
            "UI/UX Design",
            "Unit Testing",
        ],
    },
    "Cloud / DevOps Engineer": {
        "core": [
            "Linux",
            "Docker",
            "Kubernetes",
            "CI/CD",
            "Git",
            "AWS",
            "Bash",
            "Python",
        ],
        "supporting": [
            "Azure",
            "Google Cloud",
            "System Design",
            "Network Security",
            "REST APIs",
            "PostgreSQL",
        ],
    },
    "Cybersecurity Analyst": {
        "core": [
            "Cybersecurity",
            "Network Security",
            "TCP/IP",
            "Linux",
            "SIEM",
            "Firewalls",
            "OWASP",
        ],
        "supporting": [
            "Penetration Testing",
            "Encryption",
            "Wireshark",
            "Python",
            "Bash",
            "Technical Writing",
            "Problem Solving",
        ],
    },
    "UI/UX Designer": {
        "core": [
            "UI/UX Design",
            "Figma",
            "Wireframing",
            "Prototyping",
            "Research",
            "Communication",
        ],
        "supporting": [
            "HTML",
            "CSS",
            "Agile",
            "Teamwork",
            "Problem Solving",
            "React",
        ],
    },
    "AI / NLP Engineer": {
        "core": [
            "Python",
            "NLP",
            "Machine Learning",
            "Deep Learning",
            "Generative AI",
            "Prompt Engineering",
            "PyTorch",
            "REST APIs",
        ],
        "supporting": [
            "Scikit-learn",
            "FastAPI",
            "Streamlit",
            "Docker",
            "Git",
            "Research",
            "Google Cloud",
        ],
    },
}


@dataclass
class SkillGapResult:
    """Transparent comparison between a user's skills and a reference career profile."""

    target_career: str
    matching_core: list[str] = field(default_factory=list)
    missing_core: list[str] = field(default_factory=list)
    matching_supporting: list[str] = field(default_factory=list)
    missing_supporting: list[str] = field(default_factory=list)
    additional_skills: list[str] = field(default_factory=list)
    core_match_pct: float = 0.0
    supporting_match_pct: float = 0.0
    overall_match_pct: float = 0.0
    recommendations: list[str] = field(default_factory=list)


def get_all_known_skills() -> list[str]:
    """Return sorted list of all canonical skills in the taxonomy."""
    return sorted(_CANONICAL_LOOKUP.values())


def get_skill_category(skill: str) -> str:
    """Return category name for a canonical skill, or 'Other / Custom'."""
    canonical = normalize_skill(skill)
    return _SKILL_TO_CATEGORY.get(canonical, "Other / Custom")


def normalize_skill(raw_skill: str) -> str:
    """Normalize a single skill string to its canonical taxonomy name when known."""
    cleaned = re.sub(r"\s+", " ", (raw_skill or "").strip())
    if not cleaned:
        return ""

    key = cleaned.lower()
    if key in _CANONICAL_LOOKUP:
        return _CANONICAL_LOOKUP[key]
    if key in SKILL_ALIASES:
        return SKILL_ALIASES[key]

    return cleaned


def normalize_skill_list(skills: Iterable[str]) -> list[str]:
    """Normalize and deduplicate skills while preserving insertion order."""
    seen: set[str] = set()
    normalized: list[str] = []
    for item in skills:
        norm = normalize_skill(item)
        if norm and norm.lower() not in seen:
            seen.add(norm.lower())
            normalized.append(norm)
    return normalized


def _pattern_matches_text(term: str, text: str, case_sensitive: bool = False) -> bool:
    """Check whether `term` appears in `text` with symbol-safe word boundaries."""
    escaped = re.escape(term)
    # Use lookarounds rather than \b because tokens like C++, C#, CI/CD, Node.js contain punctuation.
    pattern = rf"(?<![A-Za-z0-9]){escaped}(?![A-Za-z0-9])"
    flags = 0 if case_sensitive else re.IGNORECASE
    return re.search(pattern, text, flags=flags) is not None


def _matches_single_letter_language(canonical: str, text: str) -> bool:
    """Detect standalone single-letter languages (C, R) only in credible programming contexts.

    Avoids false positives on headings, grades, or initials such as 'Grade C', 'Section C',
    'Appendix C', 'R. Smith', or 'R&D'.
    """
    if canonical == "C":
        # Direct C programming phrasing (e.g., 'C programming', 'C language', 'C/C++', 'ANSI C', 'Embedded C').
        if re.search(
            r"(?<![A-Za-z0-9])(?:(?:ANSI|ISO|Embedded)\s+C|C\s+(?:programming|language|code|compiler|developer|engineer)|C\s*/\s*C\+\+|C\+\+\s*/\s*C)(?![A-Za-z0-9+#])",
            text,
            flags=re.IGNORECASE,
        ):
            return True
        # Explicit skill-list / languages line containing standalone uppercase 'C' (not C++ or C#).
        for line in text.splitlines():
            if re.search(r"\b(?:skills?|languages?|programming|tech\s*stack|proficient|experience|tools?)\b", line, flags=re.IGNORECASE):
                if re.search(r"(?:^|[,:;•|/(&\s])C(?=[,;/|)&]|\s+(?:and|or)\b|$)", line):
                    if not re.search(r"\b(?:grade|section|appendix|part|option|class|level)\s+C\b", line, flags=re.IGNORECASE):
                        return True
        return False

    if canonical == "R":
        # Direct R phrasing (e.g., 'R programming', 'R language', 'RStudio', 'Tidyverse').
        if re.search(
            r"(?<![A-Za-z0-9])(?:R\s+(?:programming|language|Studio|script|scripts|package|packages|Shiny)|RStudio)(?![A-Za-z0-9])",
            text,
            flags=re.IGNORECASE,
        ):
            return True
        # Explicit skill-list / languages line containing standalone uppercase 'R' (not 'R&D' or 'R.').
        for line in text.splitlines():
            if re.search(r"\b(?:skills?|languages?|programming|tech\s*stack|analytics|statistics|proficient|tools?)\b", line, flags=re.IGNORECASE):
                if re.search(r"(?:^|[,:;•|/(]\s*|\s(?:and|or)\s)R(?=[,;/|)]|\s+(?:and|or)\b|$)", line):
                    if not re.search(r"\bR\s*&\s*D\b|\bR\.\s*[A-Z]|\b(?:grade|section|appendix|part)\s+R\b", line, flags=re.IGNORECASE):
                        return True
        return False

    return False


def extract_skills_from_text(text: str) -> dict[str, list[str]]:
    """Extract canonical skills present in free text, grouped by category.

    Strictly matches only terms found in the supplied text; never invents skills.
    """
    if not text or not text.strip():
        return {}

    found: dict[str, set[str]] = {}

    def _record(canonical: str) -> None:
        cat = _SKILL_TO_CATEGORY.get(canonical, "Other / Custom")
        found.setdefault(cat, set()).add(canonical)

    # Check canonical terms first.
    for canonical in _SKILL_TO_CATEGORY:
        if canonical in _CASE_SENSITIVE_SINGLE_TOKENS:
            # Avoid false positives on single-letter prose unless phrased with language context.
            if canonical == "Go":
                if re.search(
                    r"\b(Go|Golang)\b(?:\s+(?:language|programming|developer|engineer|backend))|\b(?:Skills?|Languages?|Tech Stack|Tools?)[^\n]{0,80}\bGo\b",
                    text,
                ):
                    _record(canonical)
            elif _matches_single_letter_language(canonical, text):
                _record(canonical)
        elif _pattern_matches_text(canonical, text, case_sensitive=False):
            _record(canonical)

    # Check explicit aliases (skip ultra-short ambiguous aliases unless explicitly uppercase).
    # Note: 'cv' is intentionally excluded from SKILL_ALIASES so resume headings ('CV') do not
    # falsely trigger 'Computer Vision'.
    uppercase_strict_aliases = {"ml", "dl", "tf", "js", "ts", "py", "dsa"}
    for alias, canonical in SKILL_ALIASES.items():
        if alias in uppercase_strict_aliases:
            if _pattern_matches_text(alias.upper(), text, case_sensitive=True):
                _record(canonical)
        else:
            if _pattern_matches_text(alias, text, case_sensitive=False):
                _record(canonical)

    # Return ordered by catalog order for clean presentation.
    ordered: dict[str, list[str]] = {}
    for category in SKILL_CATALOG:
        if category in found:
            ordered[category] = sorted(found[category])
    return ordered


def extract_flat_skills(text: str) -> list[str]:
    """Return a sorted, deduplicated flat list of skills extracted from text."""
    grouped = extract_skills_from_text(text)
    all_skills: list[str] = []
    for skills in grouped.values():
        all_skills.extend(skills)
    return normalize_skill_list(all_skills)


def combine_user_skills(*skill_groups: Iterable[str]) -> list[str]:
    """Combine multiple skill lists (e.g., assessment + CV + manual) without duplicates."""
    combined: list[str] = []
    for group in skill_groups:
        if group:
            combined.extend(group)
    return normalize_skill_list(combined)


def generate_improvement_recommendations(gap: SkillGapResult) -> list[str]:
    """Build explainable, rule-based recommendations from a SkillGapResult."""
    recs: list[str] = []

    if gap.missing_core:
        top_core = ", ".join(gap.missing_core[:4])
        recs.append(
            f"Prioritize missing core skills for {gap.target_career}: **{top_core}**. "
            "Building one focused mini-project using these tools is the fastest way to close the primary gap."
        )
    else:
        recs.append(
            f"You match all core skills listed in the reference profile for {gap.target_career}. "
            "Focus on depth, real-world projects, and portfolio documentation."
        )

    if gap.missing_supporting:
        top_support = ", ".join(gap.missing_supporting[:4])
        recs.append(
            f"Strengthen supporting skills next: **{top_support}**. "
            "These complement the core stack and improve readiness for technical interviews and team workflows."
        )

    if gap.core_match_pct < 50:
        recs.append(
            "Start with structured fundamentals and guided exercises before attempting full end-to-end projects."
        )
    elif gap.core_match_pct < 80:
        recs.append(
            "Combine your existing strengths with 1–2 missing core technologies in a single capstone-style project."
        )
    else:
        recs.append(
            "Consider writing clear project READMEs, adding tests or deployment, and practicing role-specific problem solving."
        )

    return recs


def analyze_skill_gap(user_skills: Iterable[str], target_career: str) -> SkillGapResult:
    """Compare normalized user skills against a reference career skill profile."""
    if target_career not in CAREER_SKILL_PROFILES:
        available = ", ".join(sorted(CAREER_SKILL_PROFILES.keys()))
        raise ValueError(f"Unknown career profile `{target_career}`. Available profiles: {available}")

    norm_user = normalize_skill_list(user_skills)
    user_lookup = {s.lower(): s for s in norm_user}

    profile = CAREER_SKILL_PROFILES[target_career]
    core_req = profile["core"]
    support_req = profile["supporting"]

    matching_core = [s for s in core_req if s.lower() in user_lookup]
    missing_core = [s for s in core_req if s.lower() not in user_lookup]

    matching_supporting = [s for s in support_req if s.lower() in user_lookup]
    missing_supporting = [s for s in support_req if s.lower() not in user_lookup]

    required_lower = {s.lower() for s in core_req} | {s.lower() for s in support_req}
    additional = [s for s in norm_user if s.lower() not in required_lower]

    core_pct = (len(matching_core) / len(core_req) * 100.0) if core_req else 0.0
    support_pct = (len(matching_supporting) / len(support_req) * 100.0) if support_req else 0.0

    # Transparent weighted coverage: core skills carry 70% weight, supporting carry 30%.
    overall_pct = (0.7 * core_pct) + (0.3 * support_pct)

    result = SkillGapResult(
        target_career=target_career,
        matching_core=matching_core,
        missing_core=missing_core,
        matching_supporting=matching_supporting,
        missing_supporting=missing_supporting,
        additional_skills=additional,
        core_match_pct=round(core_pct, 1),
        supporting_match_pct=round(support_pct, 1),
        overall_match_pct=round(overall_pct, 1),
    )
    result.recommendations = generate_improvement_recommendations(result)
    return result


def compare_all_careers(user_skills: Iterable[str]) -> list[SkillGapResult]:
    """Run transparent rule-based skill overlap analysis across all reference careers."""
    results = [analyze_skill_gap(user_skills, career) for career in CAREER_SKILL_PROFILES]
    return sorted(results, key=lambda r: (r.overall_match_pct, r.core_match_pct), reverse=True)
