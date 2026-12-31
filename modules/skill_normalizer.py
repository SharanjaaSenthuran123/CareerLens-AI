"""Conservative skill normalization and source-grounded classification for Phase 3.

Reuses `modules.skill_matcher` aliases and canonical names without destroying official
ESCO URIs or O*NET Element IDs and without fuzzy-merging unrelated skills.
"""

from __future__ import annotations

import re
from typing import Iterable

from modules.skill_matcher import SKILL_ALIASES, normalize_skill

# Exact verified cross-source label equivalents mapped strictly to lowercase comparison keys.
# Original official source labels and IDs are ALWAYS preserved separately in the profiles.
OFFICIAL_LABEL_COMPARISON_ALIASES: dict[str, str] = {
    "python (computer programming)": "python",
    "java (computer programming)": "java",
    "javascript framework": "javascript",
    "c++ (computer programming)": "c++",
    "c# (computer programming)": "c#",
    "c (computer programming)": "c",
    "r (computer programming)": "r",
    "microsoft excel": "excel",
    "microsoft power bi": "power bi",
    "amazon web services aws": "aws",
    "amazon web services (aws)": "aws",
    "google cloud platform": "google cloud",
    "google cloud platform (gcp)": "google cloud",
    "microsoft azure": "azure",
    "structured query language": "sql",
    "structured query language (sql)": "sql",
    "utilise machine learning": "machine learning",
    "perform data analysis": "data analysis",
    "develop computer vision system": "computer vision",
    "design user interface": "ui/ux design",
    "create prototype of user experience solutions": "prototyping",
    "handle cybersecurity incidents": "cybersecurity",
    "communicate with stakeholders": "communication",
    "solve ict system problems": "problem solving",
    "complex problem solving": "problem solving",
    "critical thinking": "critical thinking",
    "time management": "time management",
    "git software": "git",
}

# O*NET `transferable_skills.csv` elements that are strictly technical engineering skills.
_ONET_TECHNICAL_IN_TRANSFERABLE_IDS: frozenset[str] = frozenset(
    {
        "2.B.3.b",  # Technology Design
        "2.B.3.e",  # Programming
        "2.B.3.g",  # Operations Monitoring
        "2.B.3.k",  # Troubleshooting
        "2.B.3.m",  # Quality Control Analysis
        "2.B.4.g",  # Systems Analysis
        "2.B.4.h",  # Systems Evaluation
    }
)

# O*NET `knowledge.csv` Element IDs representing computing, engineering, math, or science domains.
_ONET_TECHNICAL_KNOWLEDGE_IDS: frozenset[str] = frozenset(
    {
        "2.C.3.a",  # Computers and Electronics
        "2.C.3.b",  # Engineering and Technology
        "2.C.3.c",  # Design
        "2.C.3.d",  # Building and Construction
        "2.C.3.e",  # Mechanical
        "2.C.4.a",  # Mathematics
        "2.C.4.b",  # Physics
        "2.C.4.c",  # Chemistry
        "2.C.4.d",  # Biology
        "2.C.4.e",  # Psychology (excluded below)
        "2.C.9.a",  # Telecommunications
    }
) - {"2.C.4.e"}

# O*NET `knowledge.csv` Element IDs representing communication/management/business transferable domains.
_ONET_TRANSFERABLE_KNOWLEDGE_IDS: frozenset[str] = frozenset(
    {
        "2.C.1.a",  # Administration and Management
        "2.C.1.b",  # Administrative
        "2.C.1.c",  # Economics and Accounting
        "2.C.1.d",  # Sales and Marketing
        "2.C.1.e",  # Customer and Personal Service
        "2.C.1.f",  # Personnel and Human Resources
        "2.C.6",    # Education and Training
        "2.C.7.a",  # English Language
        "2.C.7.b",  # Foreign Language
        "2.C.8.b",  # Law and Government
        "2.C.9.b",  # Communications and Media
    }
)

# Canonical single-letter languages matched strictly with uppercase/exact comparison key only.
_EXACT_SINGLE_TOKEN_KEYS: frozenset[str] = frozenset({"c", "r"})


def normalize_whitespace_case(text: str) -> str:
    """Collapse internal whitespace and lowercase text for safe exact comparison."""
    return re.sub(r"\s+", " ", (text or "").strip()).lower()


def get_comparison_key(raw_label: str) -> str:
    """Return a conservative normalized comparison key for an official or student skill label.

    Never mutates or discards the caller's original official label or source ID.
    """
    raw_stripped = re.sub(r"\s+", " ", (raw_label or "").strip())
    if not raw_stripped:
        return ""

    # Protect single-letter languages C and R from accidental lowercase prose collisions.
    if raw_stripped in {"C", "R"}:
        return raw_stripped.lower()
    if raw_stripped in {"c", "r"}:
        # Treat lone lowercase 'c' or 'r' only as invalid ambiguous input unless explicitly normalized earlier.
        return ""

    key = raw_stripped.lower()

    if key in OFFICIAL_LABEL_COMPARISON_ALIASES:
        return OFFICIAL_LABEL_COMPARISON_ALIASES[key]

    if key in SKILL_ALIASES:
        return SKILL_ALIASES[key].lower()

    # Reuse skill_matcher canonical normalization (e.g., 'react.js' -> 'React', 'sklearn' -> 'Scikit-learn').
    canon = normalize_skill(raw_stripped)
    canon_key = normalize_whitespace_case(canon)
    if canon_key in OFFICIAL_LABEL_COMPARISON_ALIASES:
        return OFFICIAL_LABEL_COMPARISON_ALIASES[canon_key]

    # Strip trailing parenthetical qualifiers like "(computer programming)" ONLY when explicit.
    if key.endswith(" (computer programming)"):
        base = key[: -len(" (computer programming)")].strip()
        if base:
            return base

    return canon_key


def build_student_comparison_keys(student_skills: Iterable[str]) -> dict[str, str]:
    """Map conservative comparison keys to the student's normalized display skill label."""
    key_map: dict[str, str] = {}
    for raw in student_skills:
        display = normalize_skill(raw)
        if not display:
            continue
        comp_key = get_comparison_key(display)
        if comp_key and comp_key not in key_map:
            key_map[comp_key] = display
        # Keep exact raw comparison key too (for non-single-letter terms like exact tool names).
        raw_key = normalize_whitespace_case(raw)
        if raw_key and raw_key not in _EXACT_SINGLE_TOKEN_KEYS and raw_key not in key_map:
            key_map[raw_key] = display
    return key_map


def classify_skill_group(
    source_system: str,
    skill_type: str,
    skill_id: str,
    reuse_level: str = "",
) -> tuple[str, str]:
    """Classify an official skill into Technical Skills, Software & Tools, Transferable Skills, or Unclassified.

    Uses actual official source metadata (O*NET table/Element ID, ESCO skill_type/reuse_level)
    rather than arbitrary word matching. Returns `(group_name, classification_basis)`.
    """
    src = (source_system or "").strip()
    stype = (skill_type or "").strip().lower()
    sid = (skill_id or "").strip()
    rlevel = (reuse_level or "").strip().lower()

    if src == "O*NET":
        if stype == "software_skill":
            return "Software & Tools", "O*NET software_skills.csv"
        if stype == "essential_skill":
            return "Transferable Skills", "O*NET essential_skills.csv"
        if stype == "transferable_skill":
            if sid in _ONET_TECHNICAL_IN_TRANSFERABLE_IDS:
                return "Technical Skills", f"O*NET transferable_skills.csv (technical Element ID {sid})"
            return "Transferable Skills", "O*NET transferable_skills.csv"
        if stype == "ability":
            return "Transferable Skills", "O*NET abilities.csv (worker ability)"
        if stype == "knowledge":
            if sid in _ONET_TECHNICAL_KNOWLEDGE_IDS:
                return "Technical Skills", f"O*NET knowledge.csv (STEM/computing Element ID {sid})"
            if sid in _ONET_TRANSFERABLE_KNOWLEDGE_IDS:
                return "Transferable Skills", f"O*NET knowledge.csv (cross-domain Element ID {sid})"
            return "Unclassified", f"O*NET knowledge.csv (Element ID {sid} not mapped)"
        return "Unclassified", f"O*NET unknown skill_type `{stype or 'blank'}`"

    if src == "ESCO":
        if not stype:
            return "Unclassified", "ESCO API omitted hasSkillType"
        if rlevel == "transversal":
            return "Transferable Skills", "ESCO reuse_level=transversal"
        if stype in {"skill", "knowledge"}:
            return "Technical Skills", f"ESCO skill_type={stype} ({rlevel or 'sector/occupation'})"
        return "Unclassified", f"ESCO skill_type={stype}"

    return "Unclassified", f"Unknown source `{src}`"
