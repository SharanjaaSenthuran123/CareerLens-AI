"""Data quality validation script for Phase 2 occupational reference datasets (Task G)."""

from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_RAW = REPO_ROOT / "data" / "raw"
DATA_REF = REPO_ROOT / "data" / "reference"
DATA_PROC = REPO_ROOT / "data" / "processed"

EXPECTED_CATEGORIES = [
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
]

VALID_MAPPING_TYPES = {
    "Direct match",
    "Close occupational equivalent",
    "Related occupation",
    "No reliable match",
}
VALID_CONFIDENCES = {"High", "Medium", "Low", "None"}


def load_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)
    return fieldnames, rows


def count_duplicates(rows: list[dict[str, str]], keys: tuple[str, ...]) -> int:
    seen: set[tuple[str, ...]] = set()
    dups = 0
    for r in rows:
        k = tuple((r.get(col) or "").strip() for col in keys)
        if k in seen:
            dups += 1
        else:
            seen.add(k)
    return dups


def main() -> None:
    required_files: dict[str, tuple[Path, list[str]]] = {
        "esco_occupations": (
            DATA_RAW / "esco_occupations.csv",
            ["occupation_uri", "preferred_label", "description", "alternative_labels", "source_version"],
        ),
        "esco_skills": (
            DATA_RAW / "esco_skills.csv",
            ["skill_uri", "preferred_label", "description", "skill_type", "source_version"],
        ),
        "esco_relations": (
            DATA_RAW / "esco_occupation_skill_relations.csv",
            ["occupation_uri", "skill_uri", "relationship_type", "source_version"],
        ),
        "onet_occupations": (
            DATA_RAW / "onet_occupations.csv",
            ["onet_soc_code", "title", "description", "alternate_titles", "source_version"],
        ),
        "onet_skills": (
            DATA_RAW / "onet_skills.csv",
            ["skill_id", "source_element_id", "element_name", "description", "skill_type", "source_version"],
        ),
        "onet_relations": (
            DATA_RAW / "onet_occupation_skill_relations.csv",
            ["onet_soc_code", "skill_id", "relationship_type", "importance", "level", "source_version"],
        ),
        "career_mapping": (
            DATA_REF / "career_mapping.csv",
            [
                "careerlens_category",
                "source",
                "source_occupation_id",
                "source_occupation_label",
                "mapping_type",
                "mapping_confidence",
                "mapping_method",
                "justification",
                "manual_mapping",
                "limitations",
            ],
        ),
        "occupation_skill_profiles": (
            DATA_PROC / "occupation_skill_profiles.csv",
            [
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
                "mapping_type",
                "mapping_confidence",
                "manual_mapping",
                "evidence_source",
            ],
        ),
    }

    checks: list[dict[str, Any]] = []
    tables: dict[str, list[dict[str, str]]] = {}

    # 1–3. File existence, readability, required columns
    for name, (path, req_cols) in required_files.items():
        if not path.is_file():
            checks.append({"check": f"file_and_schema:{name}", "passed": False, "detail": f"Missing {path}"})
            continue
        try:
            cols, rows = load_csv(path)
            tables[name] = rows
            missing_cols = [c for c in req_cols if c not in cols]
            checks.append(
                {
                    "check": f"file_and_schema:{name}",
                    "passed": len(missing_cols) == 0 and len(rows) > 0,
                    "detail": f"rows={len(rows)}, cols={len(cols)}, missing_cols={missing_cols}",
                }
            )
        except Exception as exc:
            checks.append({"check": f"file_and_schema:{name}", "passed": False, "detail": str(exc)})

    if len(tables) != len(required_files):
        print(json.dumps({"passed": False, "checks": checks}, indent=2))
        sys.exit(1)

    # 4–5. Missing IDs
    missing_occ_ids = {
        "esco_occupations": sum(1 for r in tables["esco_occupations"] if not r["occupation_uri"].strip()),
        "onet_occupations": sum(1 for r in tables["onet_occupations"] if not r["onet_soc_code"].strip()),
        "occupation_skill_profiles": sum(1 for r in tables["occupation_skill_profiles"] if not r["occupation_id"].strip()),
    }
    missing_skill_ids = {
        "esco_skills": sum(1 for r in tables["esco_skills"] if not r["skill_uri"].strip()),
        "onet_skills": sum(1 for r in tables["onet_skills"] if not r["skill_id"].strip()),
        "occupation_skill_profiles": sum(1 for r in tables["occupation_skill_profiles"] if not r["skill_id"].strip()),
    }
    checks.append(
        {
            "check": "missing_occupation_ids",
            "passed": sum(missing_occ_ids.values()) == 0,
            "detail": missing_occ_ids,
        }
    )
    checks.append(
        {
            "check": "missing_skill_ids",
            "passed": sum(missing_skill_ids.values()) == 0,
            "detail": missing_skill_ids,
        }
    )

    # 6–8. Duplicates
    dup_occs = {
        "esco_occupations": count_duplicates(tables["esco_occupations"], ("occupation_uri",)),
        "onet_occupations": count_duplicates(tables["onet_occupations"], ("onet_soc_code",)),
    }
    dup_skills = {
        "esco_skills": count_duplicates(tables["esco_skills"], ("skill_uri",)),
        "onet_skills": count_duplicates(tables["onet_skills"], ("skill_id",)),
    }
    dup_rels = {
        "esco_relations": count_duplicates(tables["esco_relations"], ("occupation_uri", "skill_uri")),
        "onet_relations": count_duplicates(tables["onet_relations"], ("onet_soc_code", "skill_id")),
        "occupation_skill_profiles": count_duplicates(
            tables["occupation_skill_profiles"], ("careerlens_category", "source_system", "occupation_id", "skill_id")
        ),
    }
    checks.append({"check": "duplicate_occupations", "passed": sum(dup_occs.values()) == 0, "detail": dup_occs})
    checks.append({"check": "duplicate_skills", "passed": sum(dup_skills.values()) == 0, "detail": dup_skills})
    checks.append({"check": "duplicate_relationships", "passed": sum(dup_rels.values()) == 0, "detail": dup_rels})

    # 9–10. Foreign keys
    esco_occ_ids = {r["occupation_uri"] for r in tables["esco_occupations"]}
    esco_skill_ids = {r["skill_uri"] for r in tables["esco_skills"]}
    onet_occ_ids = {r["onet_soc_code"] for r in tables["onet_occupations"]}
    onet_skill_ids = {r["skill_id"] for r in tables["onet_skills"]}

    bad_fk = {
        "esco_rel_missing_occ": sum(1 for r in tables["esco_relations"] if r["occupation_uri"] not in esco_occ_ids),
        "esco_rel_missing_skill": sum(1 for r in tables["esco_relations"] if r["skill_uri"] not in esco_skill_ids),
        "onet_rel_missing_occ": sum(1 for r in tables["onet_relations"] if r["onet_soc_code"] not in onet_occ_ids),
        "onet_rel_missing_skill": sum(1 for r in tables["onet_relations"] if r["skill_id"] not in onet_skill_ids),
    }
    checks.append(
        {"check": "foreign_key_integrity", "passed": sum(bad_fk.values()) == 0, "detail": bad_fk}
    )

    # 11. CareerLens categories check
    mapped_cats = {r["careerlens_category"] for r in tables["career_mapping"]}
    invalid_cats = sorted(mapped_cats - set(EXPECTED_CATEGORIES))
    unmapped_cats = sorted(set(EXPECTED_CATEGORIES) - mapped_cats)
    checks.append(
        {
            "check": "careerlens_categories",
            "passed": not invalid_cats and not unmapped_cats,
            "detail": {"invalid": invalid_cats, "unmapped": unmapped_cats, "mapped_count": len(mapped_cats)},
        }
    )

    # 12. Mapping type / confidence / manual_mapping flags
    bad_mapping_type = sum(1 for r in tables["career_mapping"] if r["mapping_type"] not in VALID_MAPPING_TYPES)
    bad_confidence = sum(1 for r in tables["career_mapping"] if r["mapping_confidence"] not in VALID_CONFIDENCES)
    bad_manual_flag = sum(1 for r in tables["career_mapping"] if r["manual_mapping"] not in {"Yes", "No"})
    checks.append(
        {
            "check": "mapping_metadata_validity",
            "passed": (bad_mapping_type + bad_confidence + bad_manual_flag) == 0,
            "detail": {
                "bad_mapping_type": bad_mapping_type,
                "bad_confidence": bad_confidence,
                "bad_manual_flag": bad_manual_flag,
            },
        }
    )

    # 13. Check official ID prefix sanity (no invented IDs)
    bad_esco_uri = sum(
        1 for r in tables["esco_occupations"] if not r["occupation_uri"].startswith("http://data.europa.eu/esco/occupation/")
    )
    bad_esco_skill_uri = sum(
        1 for r in tables["esco_skills"] if not r["skill_uri"].startswith("http://data.europa.eu/esco/skill/")
    )
    checks.append(
        {
            "check": "official_id_format",
            "passed": (bad_esco_uri + bad_esco_skill_uri) == 0,
            "detail": {"bad_esco_occupation_uris": bad_esco_uri, "bad_esco_skill_uris": bad_esco_skill_uri},
        }
    )

    # 14. Additional completeness metrics (informational, reported honestly)
    esco_empty_desc = sum(1 for r in tables["esco_skills"] if not (r.get("description") or "").strip())
    esco_empty_type = sum(1 for r in tables["esco_skills"] if not (r.get("skill_type") or "").strip())
    onet_empty_desc = sum(1 for r in tables["onet_skills"] if not (r.get("description") or "").strip())

    mapping_type_counts = Counter(r["mapping_type"] for r in tables["career_mapping"])
    confidence_counts = Counter(r["mapping_confidence"] for r in tables["career_mapping"])
    esco_rel_types = Counter(r["relationship_type"] for r in tables["esco_relations"])
    esco_skill_types = Counter(r["skill_type"] for r in tables["esco_skills"])
    onet_skill_types = Counter(r["skill_type"] for r in tables["onet_skills"])
    profile_rows_by_cat = Counter(r["careerlens_category"] for r in tables["occupation_skill_profiles"])
    profile_rows_by_src = Counter(r["source_system"] for r in tables["occupation_skill_profiles"])

    summary = {
        "all_checks_passed": all(c["passed"] for c in checks),
        "checks": checks,
        "metrics": {
            "esco_occupations": len(tables["esco_occupations"]),
            "onet_occupations": len(tables["onet_occupations"]),
            "total_occupations": len(tables["esco_occupations"]) + len(tables["onet_occupations"]),
            "esco_unique_skills": len(tables["esco_skills"]),
            "onet_unique_skills_and_elements": len(tables["onet_skills"]),
            "total_unique_skills_across_sources": len(tables["esco_skills"]) + len(tables["onet_skills"]),
            "esco_relations": len(tables["esco_relations"]),
            "onet_relations": len(tables["onet_relations"]),
            "total_official_relations": len(tables["esco_relations"]) + len(tables["onet_relations"]),
            "career_mapping_rows": len(tables["career_mapping"]),
            "mapped_careerlens_categories": len(mapped_cats),
            "unmapped_careerlens_categories": len(unmapped_cats),
            "direct_mappings": mapping_type_counts.get("Direct match", 0),
            "close_mappings": mapping_type_counts.get("Close occupational equivalent", 0),
            "related_mappings": mapping_type_counts.get("Related occupation", 0),
            "no_reliable_match_mappings": mapping_type_counts.get("No reliable match", 0),
            "mapping_confidence_counts": dict(confidence_counts),
            "manual_mapping_rows": sum(1 for r in tables["career_mapping"] if r["manual_mapping"] == "Yes"),
            "unified_profile_rows": len(tables["occupation_skill_profiles"]),
            "unified_profile_rows_by_source": dict(profile_rows_by_src),
            "unified_profile_rows_by_category": dict(profile_rows_by_cat),
            "esco_relation_types": dict(esco_rel_types),
            "esco_skill_types": dict(esco_skill_types),
            "onet_skill_types": dict(onet_skill_types),
            "duplicate_records_total": sum(dup_occs.values()) + sum(dup_skills.values()) + sum(dup_rels.values()),
            "invalid_foreign_keys_total": sum(bad_fk.values()),
            "completeness_notes": {
                "esco_skills_empty_description": esco_empty_desc,
                "esco_skills_empty_type": esco_empty_type,
                "onet_skills_empty_description": onet_empty_desc,
            },
        },
    }

    out_path = DATA_REF / "validation_summary.json"
    out_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    if not summary["all_checks_passed"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
