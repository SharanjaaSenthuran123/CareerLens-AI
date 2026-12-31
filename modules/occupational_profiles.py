"""Category-level official occupational skill profiles and transparent gap matching.

Key design guarantees:
1. Deduplicates strictly on `(careerlens_category, source_system, skill_id)`.
2. Preserves ALL contributing occupation IDs, mapping types, and mapping confidences.
3. Never merges ESCO and O*NET skill identifiers or converts ESCO `essential`/`optional`
   into numeric O*NET `IM`/`LV` scores.
4. Never invents importance values, fills missing `LV` ratings, or reports matching ratios
   as job probabilities or suitability scores.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Iterable, Optional

from modules.occupational_data_loader import (
    EXPECTED_CATEGORIES,
    OccupationalDatasetResult,
    OccupationalRecord,
)
from modules.skill_normalizer import build_student_comparison_keys, classify_skill_group, get_comparison_key

SKILL_GROUPS: tuple[str, ...] = (
    "Technical Skills",
    "Software & Tools",
    "Transferable Skills",
    "Unclassified",
)


@dataclass(frozen=True)
class OccupationMappingProvenance:
    """Provenance metadata for a single occupation contributing to a category profile."""

    occupation_id: str
    occupation_label: str
    mapping_type: str
    mapping_confidence: str
    source_system: str
    source_version: str


@dataclass
class DeduplicatedSkillEntry:
    """A unique `(careerlens_category, source_system, skill_id)` entry with full provenance."""

    careerlens_category: str
    source_system: str
    skill_id: str
    skill_label: str
    skill_description: str
    skill_type: str
    skill_group: str
    classification_basis: str
    relationship_types: tuple[str, ...]
    primary_relationship_type: str
    contributing_occupation_ids: tuple[str, ...]
    contributing_occupation_labels: tuple[str, ...]
    mapping_types_by_occ: dict[str, str]
    mapping_confidences_by_occ: dict[str, str]
    importance_by_occ: dict[str, Optional[float]]
    level_by_occ: dict[str, Optional[float]]
    hot_technology: Optional[str]
    in_demand: Optional[str]
    reuse_level: str
    comparison_key: str

    @property
    def max_importance(self) -> Optional[float]:
        """Maximum non-null O*NET IM across contributing occupations (None for ESCO/software)."""
        vals = [v for v in self.importance_by_occ.values() if v is not None]
        return max(vals) if vals else None

    @property
    def max_level(self) -> Optional[float]:
        """Maximum non-null O*NET LV across contributing occupations (None if missing/ESCO)."""
        vals = [v for v in self.level_by_occ.values() if v is not None]
        return max(vals) if vals else None

    @property
    def is_esco_essential(self) -> bool:
        return self.source_system == "ESCO" and "essential" in self.relationship_types

    @property
    def is_onet_hot_tech(self) -> bool:
        return self.source_system == "O*NET" and self.hot_technology == "Y"

    @property
    def mapping_types_summary(self) -> str:
        return ", ".join(sorted(set(self.mapping_types_by_occ.values())))

    @property
    def mapping_confidences_summary(self) -> str:
        return ", ".join(sorted(set(self.mapping_confidences_by_occ.values())))


@dataclass
class CategoryOccupationalProfile:
    """Deduplicated official occupational profile for one CareerLens AI category."""

    careerlens_category: str
    skills: list[DeduplicatedSkillEntry] = field(default_factory=list)
    contributing_occupations: list[OccupationMappingProvenance] = field(default_factory=list)
    raw_row_count: int = 0

    @property
    def deduplicated_count(self) -> int:
        return len(self.skills)

    @property
    def esco_skills(self) -> list[DeduplicatedSkillEntry]:
        return [s for s in self.skills if s.source_system == "ESCO"]

    @property
    def onet_skills(self) -> list[DeduplicatedSkillEntry]:
        return [s for s in self.skills if s.source_system == "O*NET"]

    @property
    def duplicates_collapsed(self) -> int:
        return self.raw_row_count - len(self.skills)


@dataclass
class OfficialSkillGapResult:
    """Transparent comparison of student skills against a category's official occupational profile."""

    careerlens_category: str
    student_skill_count: int
    total_profile_skills: int
    matched_skills: list[DeduplicatedSkillEntry] = field(default_factory=list)
    missing_skills: list[DeduplicatedSkillEntry] = field(default_factory=list)
    # Source-separated counts (never conflating ESCO and O*NET scales)
    esco_essential_matched: int = 0
    esco_essential_total: int = 0
    esco_optional_matched: int = 0
    esco_optional_total: int = 0
    onet_high_importance_matched: int = 0
    onet_high_importance_total: int = 0
    onet_hot_tech_matched: int = 0
    onet_hot_tech_total: int = 0
    # Group breakdowns
    matched_by_group: dict[str, list[DeduplicatedSkillEntry]] = field(default_factory=dict)
    missing_by_group: dict[str, list[DeduplicatedSkillEntry]] = field(default_factory=dict)
    # Prioritized learning recommendations (derived strictly from official metadata)
    priority_missing_esco_essential: list[DeduplicatedSkillEntry] = field(default_factory=list)
    priority_missing_onet_hot_tech: list[DeduplicatedSkillEntry] = field(default_factory=list)
    priority_missing_onet_high_im: list[DeduplicatedSkillEntry] = field(default_factory=list)
    contributing_occupations: list[OccupationMappingProvenance] = field(default_factory=list)
    matched_student_labels_by_skill: dict[tuple[str, str], str] = field(default_factory=dict)


def _pick_primary_relationship(source_system: str, rel_types: set[str]) -> str:
    """Choose a transparent primary relationship label without discarding secondary ones."""
    if source_system == "ESCO":
        if "essential" in rel_types:
            return "essential"
        if "optional" in rel_types:
            return "optional"
    return sorted(rel_types)[0] if rel_types else ""


def build_category_profiles(
    records: Iterable[OccupationalRecord],
) -> dict[str, CategoryOccupationalProfile]:
    """Build deduplicated category profiles keyed by `(careerlens_category, source_system, skill_id)`."""
    grouped_rows: dict[tuple[str, str, str], list[OccupationalRecord]] = defaultdict(list)
    raw_counts: dict[str, int] = defaultdict(int)
    occ_prov: dict[str, dict[tuple[str, str], OccupationMappingProvenance]] = defaultdict(dict)

    for rec in records:
        cat = rec.careerlens_category
        raw_counts[cat] += 1
        grouped_rows[(cat, rec.source_system, rec.skill_id)].append(rec)
        occ_key = (rec.source_system, rec.occupation_id)
        if occ_key not in occ_prov[cat]:
            occ_prov[cat][occ_key] = OccupationMappingProvenance(
                occupation_id=rec.occupation_id,
                occupation_label=rec.occupation_label,
                mapping_type=rec.mapping_type,
                mapping_confidence=rec.mapping_confidence,
                source_system=rec.source_system,
                source_version=rec.source_version,
            )

    profiles: dict[str, CategoryOccupationalProfile] = {
        cat: CategoryOccupationalProfile(
            careerlens_category=cat,
            contributing_occupations=sorted(
                occ_prov.get(cat, {}).values(),
                key=lambda p: (p.source_system, p.occupation_id),
            ),
            raw_row_count=raw_counts.get(cat, 0),
        )
        for cat in EXPECTED_CATEGORIES
    }

    for (cat, src, skill_id), rows in sorted(grouped_rows.items()):
        first = rows[0]
        rel_set = {r.relationship_type for r in rows if r.relationship_type}
        occ_ids_sorted = tuple(sorted({r.occupation_id for r in rows}))
        occ_label_map = {r.occupation_id: r.occupation_label for r in rows}
        occ_labels_sorted = tuple(occ_label_map[oid] for oid in occ_ids_sorted)

        mapping_types_by_occ = {r.occupation_id: r.mapping_type for r in rows}
        mapping_confs_by_occ = {r.occupation_id: r.mapping_confidence for r in rows}

        # Preserve per-occupation IM / LV values verbatim without filling missing values.
        importance_by_occ: dict[str, Optional[float]] = {
            oid: None for oid in occ_ids_sorted
        }
        level_by_occ: dict[str, Optional[float]] = {
            oid: None for oid in occ_ids_sorted
        }
        hot_tech_vals: set[str] = set()
        in_demand_vals: set[str] = set()
        for r in rows:
            if r.source_system == "O*NET":
                if r.importance is not None:
                    importance_by_occ[r.occupation_id] = r.importance
                if r.level is not None:
                    level_by_occ[r.occupation_id] = r.level
                if r.hot_technology:
                    hot_tech_vals.add(r.hot_technology)
                if r.in_demand:
                    in_demand_vals.add(r.in_demand)

        hot_tech: Optional[str] = "Y" if "Y" in hot_tech_vals else ("N" if "N" in hot_tech_vals else None)
        in_demand: Optional[str] = "Y" if "Y" in in_demand_vals else ("N" if "N" in in_demand_vals else None)

        group_name, basis = classify_skill_group(
            source_system=src,
            skill_type=first.skill_type,
            skill_id=skill_id,
            reuse_level=first.reuse_level,
        )

        entry = DeduplicatedSkillEntry(
            careerlens_category=cat,
            source_system=src,
            skill_id=skill_id,
            skill_label=first.skill_label,
            skill_description=first.skill_description,
            skill_type=first.skill_type,
            skill_group=group_name,
            classification_basis=basis,
            relationship_types=tuple(sorted(rel_set)),
            primary_relationship_type=_pick_primary_relationship(src, rel_set),
            contributing_occupation_ids=occ_ids_sorted,
            contributing_occupation_labels=occ_labels_sorted,
            mapping_types_by_occ=mapping_types_by_occ,
            mapping_confidences_by_occ=mapping_confs_by_occ,
            importance_by_occ=importance_by_occ,
            level_by_occ=level_by_occ,
            hot_technology=hot_tech,
            in_demand=in_demand,
            reuse_level=first.reuse_level,
            comparison_key=get_comparison_key(first.skill_label),
        )
        profiles[cat].skills.append(entry)

    return profiles


def load_category_profiles(
    dataset_result: OccupationalDatasetResult,
) -> dict[str, CategoryOccupationalProfile]:
    """Convenience wrapper returning category profiles from a loader result."""
    if not dataset_result.available or not dataset_result.records:
        return {}
    return build_category_profiles(dataset_result.records)


def match_student_to_profile(
    student_skills: Iterable[str],
    profile: CategoryOccupationalProfile,
    onet_high_importance_threshold: float = 3.5,
) -> OfficialSkillGapResult:
    """Match student skills against one deduplicated official category profile.

    Matching rules:
    - Exact conservative normalized comparison key match only (no fuzzy guessing).
    - Each `(source_system, skill_id)` entry is counted at most once.
    - ESCO and O*NET counts are reported separately with zero fabricated weights.
    """
    student_key_map = build_student_comparison_keys(student_skills)

    matched: list[DeduplicatedSkillEntry] = []
    missing: list[DeduplicatedSkillEntry] = []
    matched_student_labels: dict[tuple[str, str], str] = {}

    matched_by_group: dict[str, list[DeduplicatedSkillEntry]] = {g: [] for g in SKILL_GROUPS}
    missing_by_group: dict[str, list[DeduplicatedSkillEntry]] = {g: [] for g in SKILL_GROUPS}

    esco_ess_total = esco_ess_matched = 0
    esco_opt_total = esco_opt_matched = 0
    onet_hi_total = onet_hi_matched = 0
    onet_hot_total = onet_hot_matched = 0

    priority_esco_ess: list[DeduplicatedSkillEntry] = []
    priority_onet_hot: list[DeduplicatedSkillEntry] = []
    priority_onet_hi: list[DeduplicatedSkillEntry] = []

    for entry in profile.skills:
        is_match = bool(entry.comparison_key) and (entry.comparison_key in student_key_map)

        if entry.source_system == "ESCO":
            if entry.is_esco_essential:
                esco_ess_total += 1
                if is_match:
                    esco_ess_matched += 1
                else:
                    priority_esco_ess.append(entry)
            else:
                esco_opt_total += 1
                if is_match:
                    esco_opt_matched += 1
        elif entry.source_system == "O*NET":
            max_im = entry.max_importance
            if max_im is not None and max_im >= onet_high_importance_threshold:
                onet_hi_total += 1
                if is_match:
                    onet_hi_matched += 1
                else:
                    priority_onet_hi.append(entry)
            if entry.is_onet_hot_tech:
                onet_hot_total += 1
                if is_match:
                    onet_hot_matched += 1
                else:
                    priority_onet_hot.append(entry)

        if is_match:
            matched.append(entry)
            matched_by_group[entry.skill_group].append(entry)
            matched_student_labels[(entry.source_system, entry.skill_id)] = student_key_map[entry.comparison_key]
        else:
            missing.append(entry)
            missing_by_group[entry.skill_group].append(entry)

    # Sort priorities cleanly: highest IM first for O*NET rated items, alphabetical for ESCO / Hot Tech.
    priority_esco_ess.sort(key=lambda e: e.skill_label.lower())
    priority_onet_hot.sort(key=lambda e: e.skill_label.lower())
    priority_onet_hi.sort(key=lambda e: (-(e.max_importance or 0.0), e.skill_label.lower()))

    return OfficialSkillGapResult(
        careerlens_category=profile.careerlens_category,
        student_skill_count=len(student_key_map),
        total_profile_skills=profile.deduplicated_count,
        matched_skills=matched,
        missing_skills=missing,
        esco_essential_matched=esco_ess_matched,
        esco_essential_total=esco_ess_total,
        esco_optional_matched=esco_opt_matched,
        esco_optional_total=esco_opt_total,
        onet_high_importance_matched=onet_hi_matched,
        onet_high_importance_total=onet_hi_total,
        onet_hot_tech_matched=onet_hot_matched,
        onet_hot_tech_total=onet_hot_total,
        matched_by_group=matched_by_group,
        missing_by_group=missing_by_group,
        priority_missing_esco_essential=priority_esco_ess,
        priority_missing_onet_hot_tech=priority_onet_hot,
        priority_missing_onet_high_im=priority_onet_hi,
        contributing_occupations=list(profile.contributing_occupations),
        matched_student_labels_by_skill=matched_student_labels,
    )


def summarize_all_categories(
    student_skills: Iterable[str],
    profiles: dict[str, CategoryOccupationalProfile],
    onet_high_importance_threshold: float = 3.5,
) -> list[dict[str, Any]]:
    """Build a transparent multi-category summary table using raw matched counts per source.

    Avoids combining ESCO and O*NET into an arbitrary composite probability score.
    """
    rows: list[dict[str, Any]] = []
    for cat in EXPECTED_CATEGORIES:
        profile = profiles.get(cat)
        if not profile:
            continue
        res = match_student_to_profile(
            student_skills=student_skills,
            profile=profile,
            onet_high_importance_threshold=onet_high_importance_threshold,
        )
        rows.append(
            {
                "CareerLens Category": cat,
                "Unique Profile Skills": res.total_profile_skills,
                "ESCO Essential Matched": f"{res.esco_essential_matched} / {res.esco_essential_total}",
                "ESCO Essential Raw": res.esco_essential_matched,
                "ESCO Essential Total": res.esco_essential_total,
                f"O*NET IM ≥ {onet_high_importance_threshold} Matched": (
                    f"{res.onet_high_importance_matched} / {res.onet_high_importance_total}"
                ),
                "O*NET Hot Tech Matched": f"{res.onet_hot_tech_matched} / {res.onet_hot_tech_total}",
                "O*NET Hot Tech Raw": res.onet_hot_tech_matched,
                "Mapping Types": ", ".join(sorted({p.mapping_type for p in profile.contributing_occupations})),
            }
        )
    return rows
