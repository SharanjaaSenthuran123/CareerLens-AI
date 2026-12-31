"""Automated tests for CareerLens AI Phase 3 official occupational skill integration.

Covers:
- Dataset loading, missing files, invalid columns, invalid occupation/skill IDs
- All 10 categories present
- Strict deduplication on `(careerlens_category, source_system, skill_id)`
- Preservation of contributing occupation IDs, mapping types, and confidences
- ESCO essential/optional semantics & O*NET IM/LV semantics (including missing LV values)
- Skill normalisation and C / R false-positive protection
- Source-grounded technical / software & tools / transferable classification
- Student skill matching, missing skills, empty student profile, career comparison
- Gemini unavailable fallback and existing skill_matcher/cv_analyzer regression checks
"""

from __future__ import annotations

import csv
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from gemini.career_assistant import generate_skill_gap_advice
from gemini.gemini_client import GeminiConfig
from modules.occupational_data_loader import (
    EXPECTED_CATEGORIES,
    REQUIRED_PROFILE_COLUMNS,
    clear_dataset_cache,
    load_occupational_dataset,
)
from modules.occupational_profiles import (
    build_category_profiles,
    match_student_to_profile,
    summarize_all_categories,
)
from modules.skill_matcher import analyze_skill_gap, extract_flat_skills
from modules.skill_normalizer import (
    build_student_comparison_keys,
    classify_skill_group,
    get_comparison_key,
)


def _write_temp_csv(path: Path, cols: list[str], rows: list[dict[str, str]]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)


class TestOccupationalDataLoader(unittest.TestCase):
    def setUp(self) -> None:
        clear_dataset_cache()

    def test_load_real_phase2_dataset(self) -> None:
        ds = load_occupational_dataset()
        self.assertTrue(ds.available, f"Errors: {ds.errors}")
        self.assertEqual(len(ds.records), 4972)
        self.assertEqual(ds.skipped_rows, 0)
        self.assertEqual(len(ds.mappings), 25)
        self.assertIn("sources", ds.manifest)

    def test_missing_file_handled_gracefully(self) -> None:
        ds = load_occupational_dataset(profiles_path=REPO_ROOT / "data" / "nonexistent_file.csv", use_cache=False)
        self.assertFalse(ds.available)
        self.assertTrue(any("not found" in e.lower() for e in ds.errors))

    def test_invalid_columns_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.csv"
            _write_temp_csv(bad, ["col_a", "col_b"], [{"col_a": "x", "col_b": "y"}])
            ds = load_occupational_dataset(profiles_path=bad, use_cache=False)
            self.assertFalse(ds.available)
            self.assertTrue(any("missing required column" in e.lower() for e in ds.errors))

    def test_invalid_occupation_and_skill_ids_skipped(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "profiles.csv"
            base = {c: "" for c in REQUIRED_PROFILE_COLUMNS}
            valid_row = {
                **base,
                "careerlens_category": "Data Scientist",
                "source_system": "ESCO",
                "source_version": "ESCO v1.2.1 (API)",
                "occupation_id": "http://data.europa.eu/esco/occupation/258e46f9-0075-4a2e-adae-1ff0477e0f30",
                "occupation_label": "data scientist",
                "skill_id": "http://data.europa.eu/esco/skill/598de5b0-5b58-4ea7-8058-a4bc4d18c742",
                "skill_label": "SQL",
                "skill_type": "knowledge",
                "relationship_type": "essential",
                "mapping_type": "Direct match",
                "mapping_confidence": "High",
                "manual_mapping": "Yes",
            }
            bad_occ = {**valid_row, "occupation_id": "INVALID_URI"}
            bad_skill = {**valid_row, "skill_id": "INVALID_SKILL"}
            _write_temp_csv(p, list(REQUIRED_PROFILE_COLUMNS), [valid_row, bad_occ, bad_skill])

            ds = load_occupational_dataset(profiles_path=p, use_cache=False)
            self.assertTrue(ds.available)
            self.assertEqual(len(ds.records), 1)
            self.assertEqual(ds.skipped_rows, 2)
            self.assertEqual(len(ds.errors), 2)

    def test_esco_never_keeps_fabricated_im_lv(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "profiles.csv"
            base = {c: "" for c in REQUIRED_PROFILE_COLUMNS}
            row = {
                **base,
                "careerlens_category": "Data Scientist",
                "source_system": "ESCO",
                "occupation_id": "http://data.europa.eu/esco/occupation/258e46f9-0075-4a2e-adae-1ff0477e0f30",
                "skill_id": "http://data.europa.eu/esco/skill/598de5b0-5b58-4ea7-8058-a4bc4d18c742",
                "skill_label": "SQL",
                "relationship_type": "essential",
                "importance": "4.5",
                "level": "5.0",
            }
            _write_temp_csv(p, list(REQUIRED_PROFILE_COLUMNS), [row])
            ds = load_occupational_dataset(profiles_path=p, use_cache=False)
            self.assertTrue(ds.available)
            self.assertIsNone(ds.records[0].importance)
            self.assertIsNone(ds.records[0].level)


class TestSkillNormalizerAndClassifier(unittest.TestCase):
    def test_whitespace_case_and_official_aliases(self) -> None:
        self.assertEqual(get_comparison_key("  Python   (computer programming) "), "python")
        self.assertEqual(get_comparison_key("Java (computer programming)"), "java")
        self.assertEqual(get_comparison_key("Microsoft Power BI"), "power bi")
        self.assertEqual(get_comparison_key("React.js"), "react")
        self.assertEqual(get_comparison_key("sklearn"), "scikit-learn")

    def test_unrelated_skills_not_merged(self) -> None:
        self.assertNotEqual(get_comparison_key("Java"), get_comparison_key("JavaScript"))
        self.assertNotEqual(get_comparison_key("SQL"), get_comparison_key("NoSQL"))
        self.assertNotEqual(get_comparison_key("Data Analysis"), get_comparison_key("Data Visualization"))

    def test_single_letter_c_and_r_protection(self) -> None:
        self.assertEqual(get_comparison_key("C"), "c")
        self.assertEqual(get_comparison_key("R"), "r")
        self.assertEqual(get_comparison_key("c"), "")
        self.assertEqual(get_comparison_key("r"), "")
        keys = build_student_comparison_keys(["C", "Python"])
        self.assertIn("c", keys)
        self.assertNotIn("r", keys)

        prose = "Candidate R. Smith earned Grade C in Physics and worked in R&D."
        extracted = extract_flat_skills(prose)
        self.assertNotIn("C", extracted)
        self.assertNotIn("R", extracted)

        valid_langs = "Programming Languages: Python, C, R, Java"
        extracted_ok = extract_flat_skills(valid_langs)
        self.assertTrue({"Python", "C", "R", "Java"}.issubset(extracted_ok))

    def test_source_grounded_classification(self) -> None:
        self.assertEqual(classify_skill_group("O*NET", "software_skill", "2.E.7.e::Python")[0], "Software & Tools")
        self.assertEqual(classify_skill_group("O*NET", "essential_skill", "2.A.2.a")[0], "Transferable Skills")
        self.assertEqual(classify_skill_group("O*NET", "transferable_skill", "2.B.3.e")[0], "Technical Skills")
        self.assertEqual(classify_skill_group("O*NET", "transferable_skill", "2.B.5.a")[0], "Transferable Skills")
        self.assertEqual(classify_skill_group("O*NET", "knowledge", "2.C.3.a")[0], "Technical Skills")
        self.assertEqual(classify_skill_group("O*NET", "ability", "1.A.1.a.1")[0], "Transferable Skills")
        self.assertEqual(
            classify_skill_group("ESCO", "skill", "http://data.europa.eu/esco/skill/1", "transversal")[0],
            "Transferable Skills",
        )
        self.assertEqual(
            classify_skill_group("ESCO", "knowledge", "http://data.europa.eu/esco/skill/2", "sector specific skills and competences")[0],
            "Technical Skills",
        )
        self.assertEqual(
            classify_skill_group("ESCO", "", "http://data.europa.eu/esco/skill/3", "")[0],
            "Unclassified",
        )


class TestOccupationalProfilesAndMatching(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        clear_dataset_cache()
        cls.ds = load_occupational_dataset()
        assert cls.ds.available, f"Failed to load real dataset: {cls.ds.errors}"
        cls.profiles = build_category_profiles(cls.ds.records)

    def test_all_10_categories_present(self) -> None:
        self.assertEqual(set(self.profiles.keys()), set(EXPECTED_CATEGORIES))
        for cat, prof in self.profiles.items():
            self.assertGreater(prof.deduplicated_count, 0, f"{cat} has empty profile")
            self.assertGreater(len(prof.esco_skills), 0, f"{cat} missing ESCO skills")
            self.assertGreater(len(prof.onet_skills), 0, f"{cat} missing O*NET skills")

    def test_deduplication_cloud_devops_and_provenance(self) -> None:
        cloud = self.profiles["Cloud / DevOps Engineer"]
        self.assertEqual(cloud.raw_row_count, 1012)
        # 60 unique ESCO + 602 unique O*NET = 662 unique (source_system, skill_id)
        self.assertEqual(len(cloud.esco_skills), 60)
        self.assertEqual(len(cloud.onet_skills), 602)
        self.assertEqual(cloud.deduplicated_count, 662)
        self.assertEqual(cloud.duplicates_collapsed, 350)

        # Verify unique keys & preserved contributing occupation IDs
        keys = {(s.careerlens_category, s.source_system, s.skill_id) for s in cloud.skills}
        self.assertEqual(len(keys), len(cloud.skills))

        shared_onet = [s for s in cloud.onet_skills if len(s.contributing_occupation_ids) == 2]
        self.assertEqual(len(shared_onet), 335)
        for s in shared_onet[:5]:
            self.assertEqual(set(s.contributing_occupation_ids), {"15-1252.00", "15-1299.08"})

    def test_esco_and_onet_semantics_preserved(self) -> None:
        all_entries = [s for p in self.profiles.values() for s in p.skills]
        esco_entries = [s for s in all_entries if s.source_system == "ESCO"]
        onet_entries = [s for s in all_entries if s.source_system == "O*NET"]

        for s in esco_entries:
            self.assertIsNone(s.max_importance)
            self.assertIsNone(s.max_level)
            self.assertTrue(set(s.relationship_types).issubset({"essential", "optional"}))

        missing_lv_count = 0
        for s in onet_entries:
            if s.skill_type != "software_skill":
                self.assertIsNotNone(s.max_importance)
                if any(v is None for v in s.level_by_occ.values()):
                    missing_lv_count += 1
        self.assertGreater(missing_lv_count, 0, "Expected preserved blank O*NET LV entries")

    def test_student_matching_and_no_double_counting(self) -> None:
        prof = self.profiles["Cloud / DevOps Engineer"]
        res = match_student_to_profile(["Python", "Docker", "Kubernetes", "Git", "Linux"], prof)
        matched_keys = {(s.source_system, s.skill_id) for s in res.matched_skills}
        self.assertEqual(len(matched_keys), len(res.matched_skills))
        self.assertGreater(res.onet_hot_tech_matched, 0)
        self.assertGreater(len(res.missing_skills), 0)
        self.assertEqual(len(res.matched_skills) + len(res.missing_skills), res.total_profile_skills)

    def test_empty_student_profile_handled(self) -> None:
        prof = self.profiles["Data Scientist"]
        res = match_student_to_profile([], prof)
        self.assertEqual(res.student_skill_count, 0)
        self.assertEqual(len(res.matched_skills), 0)
        self.assertEqual(len(res.missing_skills), prof.deduplicated_count)
        self.assertEqual(res.esco_essential_matched, 0)
        self.assertEqual(res.onet_hot_tech_matched, 0)

    def test_career_comparison_all_10(self) -> None:
        rows = summarize_all_categories(["Python", "SQL", "Machine Learning", "Pandas"], self.profiles)
        self.assertEqual(len(rows), 10)
        for row in rows:
            self.assertIn("ESCO Essential Matched", row)
            self.assertIn("O*NET Hot Tech Matched", row)

    def test_existing_skill_matcher_regression(self) -> None:
        gap = analyze_skill_gap(["Python", "SQL", "Pandas", "Machine Learning"], "Data Scientist")
        self.assertEqual(len(gap.matching_core), 4)
        self.assertNotIn("Computer Vision", extract_flat_skills("My CV\nSkills: Python, SQL"))


class TestGeminiFallbackAndPageSmoke(unittest.TestCase):
    def test_gemini_unavailable_fallback(self) -> None:
        fake_cfg = GeminiConfig(
            api_key_present=False,
            model_name=None,
            model_configured=False,
            sdk_available=True,
            is_ready=False,
            status_message="Gemini API is not configured.",
        )
        with patch("gemini.gemini_client.get_gemini_config", return_value=fake_cfg):
            resp = generate_skill_gap_advice(
                target_career="Data Scientist",
                matching_skills=["Python"],
                missing_skills=["SQL"],
                official_context="ESCO essential: SQL",
            )
            self.assertFalse(resp.success)
            self.assertEqual(resp.error_type, "configuration")

    def test_skill_gap_page_imports_cleanly(self) -> None:
        page_path = REPO_ROOT / "pages" / "3_Skill_Gap_Analysis.py"
        spec = importlib.util.spec_from_file_location("page3_smoke", str(page_path))
        self.assertIsNotNone(spec)
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertTrue(callable(mod.main))


if __name__ == "__main__":
    unittest.main(verbosity=2)
