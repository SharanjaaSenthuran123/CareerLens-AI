"""Reusable, validated loader for CareerLens AI Phase 2 official occupational datasets.

Reads existing local CSV/JSON files produced in Phase 2 without downloading or modifying them:
- data/processed/occupation_skill_profiles.csv
- data/reference/career_mapping.csv (optional provenance enrichment)
- data/reference/source_manifest.json (optional metadata)
- data/raw/esco_skills.csv (optional `reuse_level` enrichment for conservative skill classification)
"""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PROFILES_PATH = PROJECT_ROOT / "data" / "processed" / "occupation_skill_profiles.csv"
DEFAULT_MAPPING_PATH = PROJECT_ROOT / "data" / "reference" / "career_mapping.csv"
DEFAULT_MANIFEST_PATH = PROJECT_ROOT / "data" / "reference" / "source_manifest.json"
DEFAULT_ESCO_SKILLS_PATH = PROJECT_ROOT / "data" / "raw" / "esco_skills.csv"

EXPECTED_CATEGORIES: tuple[str, ...] = (
    "Data Scientist",
    "Machine Learning Engineer",
    "Computer Vision Engineer",
    "Data Analyst",
    "Software Engineer",
    "Full-Stack Web Developer",
    "Cloud / DevOps Engineer",
    "Cybersecurity Analyst",
    "UI/UX Designer",
    "AI / NLP Engineer",
)

VALID_SOURCES: frozenset[str] = frozenset({"ESCO", "O*NET"})

REQUIRED_PROFILE_COLUMNS: tuple[str, ...] = (
    "careerlens_category",
    "source_system",
    "source_version",
    "occupation_id",
    "occupation_label",
    "occupation_description",
    "skill_id",
    "skill_label",
    "skill_description",
    "skill_type",
    "relationship_type",
    "relationship_strength",
    "importance",
    "level",
    "hot_technology",
    "in_demand",
    "mapping_type",
    "mapping_confidence",
    "manual_mapping",
    "evidence_source",
)

ESCO_OCC_PREFIX = "http://data.europa.eu/esco/occupation/"
ESCO_SKILL_PREFIX = "http://data.europa.eu/esco/skill/"


@dataclass(frozen=True)
class OccupationalRecord:
    """One validated source-preserving row from `occupation_skill_profiles.csv`."""

    careerlens_category: str
    source_system: str
    source_version: str
    occupation_id: str
    occupation_label: str
    occupation_description: str
    skill_id: str
    skill_label: str
    skill_description: str
    skill_type: str
    relationship_type: str
    relationship_strength: Optional[str]
    importance: Optional[float]
    level: Optional[float]
    hot_technology: Optional[str]
    in_demand: Optional[str]
    mapping_type: str
    mapping_confidence: str
    manual_mapping: str
    evidence_source: str
    reuse_level: str = ""


@dataclass
class OccupationalDatasetResult:
    """Outcome of loading and validating the Phase 2 occupational reference dataset."""

    available: bool
    records: list[OccupationalRecord] = field(default_factory=list)
    mappings: list[dict[str, str]] = field(default_factory=list)
    manifest: dict[str, Any] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    profiles_path: str = ""
    skipped_rows: int = 0


# In-process cache keyed by (profiles_path, mtime, esco_skills_mtime) to avoid repeated disk reads.
_DATASET_CACHE: dict[tuple[str, Optional[float], Optional[float]], OccupationalDatasetResult] = {}


def _safe_mtime(path: Path) -> Optional[float]:
    try:
        return path.stat().st_mtime if path.is_file() else None
    except OSError:
        return None


def _parse_optional_float(raw: str, field_name: str, row_num: int, warnings: list[str]) -> Optional[float]:
    cleaned = (raw or "").strip()
    if not cleaned:
        return None
    try:
        return float(cleaned)
    except ValueError:
        warnings.append(f"Row {row_num}: invalid numeric value `{cleaned}` in `{field_name}`; treated as missing.")
        return None


def _load_esco_reuse_levels(esco_skills_path: Path) -> dict[str, str]:
    """Load optional ESCO `reuse_level` metadata keyed by official `skill_uri`."""
    if not esco_skills_path.is_file():
        return {}
    reuse_map: dict[str, str] = {}
    try:
        with open(esco_skills_path, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            if not reader.fieldnames or "skill_uri" not in reader.fieldnames:
                return {}
            for row in reader:
                uri = (row.get("skill_uri") or "").strip()
                if uri:
                    reuse_map[uri] = (row.get("reuse_level") or "").strip()
    except OSError:
        return {}
    return reuse_map


def _load_optional_mappings(mapping_path: Path, warnings: list[str]) -> list[dict[str, str]]:
    if not mapping_path.is_file():
        warnings.append(f"Optional mapping file not found: `{mapping_path}`.")
        return []
    try:
        with open(mapping_path, "r", encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))
    except Exception as exc:
        warnings.append(f"Could not read mapping file `{mapping_path}`: {exc}")
        return []


def _load_optional_manifest(manifest_path: Path, warnings: list[str]) -> dict[str, Any]:
    if not manifest_path.is_file():
        warnings.append(f"Optional source manifest not found: `{manifest_path}`.")
        return {}
    try:
        return json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception as exc:
        warnings.append(f"Could not parse source manifest `{manifest_path}`: {exc}")
        return {}


def clear_dataset_cache() -> None:
    """Clear the in-process loader cache (useful in tests)."""
    _DATASET_CACHE.clear()


def load_occupational_dataset(
    profiles_path: str | Path = DEFAULT_PROFILES_PATH,
    mapping_path: str | Path = DEFAULT_MAPPING_PATH,
    manifest_path: str | Path = DEFAULT_MANIFEST_PATH,
    esco_skills_path: str | Path = DEFAULT_ESCO_SKILLS_PATH,
    use_cache: bool = True,
) -> OccupationalDatasetResult:
    """Load and validate the Phase 2 official occupational reference CSV dataset.

    Returns an `OccupationalDatasetResult` with explicit errors/warnings instead of raising
    unexpectedly in the Streamlit UI.
    """
    prof_path = Path(profiles_path)
    map_path = Path(mapping_path)
    man_path = Path(manifest_path)
    es_path = Path(esco_skills_path)

    cache_key = (str(prof_path.resolve()), _safe_mtime(prof_path), _safe_mtime(es_path))
    if use_cache and cache_key in _DATASET_CACHE:
        return _DATASET_CACHE[cache_key]

    if not prof_path.is_file():
        return OccupationalDatasetResult(
            available=False,
            profiles_path=str(prof_path),
            errors=[
                f"Official occupational reference dataset not found at `{prof_path}`. "
                "Ensure Phase 2 outputs exist in `data/processed/occupation_skill_profiles.csv`."
            ],
        )

    warnings: list[str] = []
    errors: list[str] = []
    records: list[OccupationalRecord] = []
    skipped = 0

    try:
        with open(prof_path, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            fieldnames = list(reader.fieldnames or [])
            missing_cols = [col for col in REQUIRED_PROFILE_COLUMNS if col not in fieldnames]
            if missing_cols:
                return OccupationalDatasetResult(
                    available=False,
                    profiles_path=str(prof_path),
                    errors=[
                        f"Occupational dataset is missing required column(s): {', '.join(missing_cols)}."
                    ],
                )

            reuse_levels = _load_esco_reuse_levels(es_path)
            valid_cats = set(EXPECTED_CATEGORIES)

            for row_num, row in enumerate(reader, start=2):
                category = (row.get("careerlens_category") or "").strip()
                source = (row.get("source_system") or "").strip()
                occ_id = (row.get("occupation_id") or "").strip()
                skill_id = (row.get("skill_id") or "").strip()

                if not category or category not in valid_cats:
                    skipped += 1
                    errors.append(f"Row {row_num}: invalid or unrecognized careerlens_category `{category}`.")
                    continue
                if source not in VALID_SOURCES:
                    skipped += 1
                    errors.append(f"Row {row_num}: invalid source_system `{source}`.")
                    continue
                if not occ_id:
                    skipped += 1
                    errors.append(f"Row {row_num}: missing occupation_id.")
                    continue
                if not skill_id:
                    skipped += 1
                    errors.append(f"Row {row_num}: missing skill_id.")
                    continue
                if source == "ESCO" and not occ_id.startswith(ESCO_OCC_PREFIX):
                    skipped += 1
                    errors.append(f"Row {row_num}: invalid ESCO occupation_id format `{occ_id}`.")
                    continue
                if source == "ESCO" and not skill_id.startswith(ESCO_SKILL_PREFIX):
                    skipped += 1
                    errors.append(f"Row {row_num}: invalid ESCO skill_id format `{skill_id}`.")
                    continue

                im_val = _parse_optional_float(row.get("importance", ""), "importance", row_num, warnings)
                lv_val = _parse_optional_float(row.get("level", ""), "level", row_num, warnings)

                # Guard against invented numeric scores in ESCO rows.
                if source == "ESCO" and (im_val is not None or lv_val is not None):
                    warnings.append(
                        f"Row {row_num}: unexpected numeric IM/LV value on ESCO row `{skill_id}`; ignored."
                    )
                    im_val = None
                    lv_val = None

                rel_strength = (row.get("relationship_strength") or "").strip() or None
                hot_tech = (row.get("hot_technology") or "").strip() or None
                in_demand = (row.get("in_demand") or "").strip() or None

                records.append(
                    OccupationalRecord(
                        careerlens_category=category,
                        source_system=source,
                        source_version=(row.get("source_version") or "").strip(),
                        occupation_id=occ_id,
                        occupation_label=(row.get("occupation_label") or "").strip(),
                        occupation_description=(row.get("occupation_description") or "").strip(),
                        skill_id=skill_id,
                        skill_label=(row.get("skill_label") or "").strip(),
                        skill_description=(row.get("skill_description") or "").strip(),
                        skill_type=(row.get("skill_type") or "").strip(),
                        relationship_type=(row.get("relationship_type") or "").strip(),
                        relationship_strength=rel_strength,
                        importance=im_val,
                        level=lv_val,
                        hot_technology=hot_tech,
                        in_demand=in_demand,
                        mapping_type=(row.get("mapping_type") or "").strip(),
                        mapping_confidence=(row.get("mapping_confidence") or "").strip(),
                        manual_mapping=(row.get("manual_mapping") or "").strip(),
                        evidence_source=(row.get("evidence_source") or "").strip(),
                        reuse_level=reuse_levels.get(skill_id, "") if source == "ESCO" else "",
                    )
                )
    except Exception as exc:
        return OccupationalDatasetResult(
            available=False,
            profiles_path=str(prof_path),
            errors=[f"Failed to read occupational dataset `{prof_path}`: {exc}"],
        )

    if not records:
        return OccupationalDatasetResult(
            available=False,
            profiles_path=str(prof_path),
            errors=errors or ["Occupational dataset contains no valid records."],
            warnings=warnings,
            skipped_rows=skipped,
        )

    mappings = _load_optional_mappings(map_path, warnings)
    manifest = _load_optional_manifest(man_path, warnings)

    result = OccupationalDatasetResult(
        available=True,
        records=records,
        mappings=mappings,
        manifest=manifest,
        errors=errors,
        warnings=warnings,
        profiles_path=str(prof_path),
        skipped_rows=skipped,
    )

    if use_cache:
        _DATASET_CACHE[cache_key] = result
    return result
