"""Automated unit tests for CareerLens AI Phase 4 ML infrastructure.

NOTE: Tiny in-memory DataFrames used inside this test file are strictly isolated
UNIT TEST FIXTURES verifying code behaviour only. They are NOT production datasets,
NOT saved to `data/` or `models/`, and NEVER used for model evaluation claims or
application recommendations.
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from gemini.career_assistant import explain_career_prediction
from gemini.gemini_client import GeminiConfig
from modules.career_predictor import (
    EXPECTED_TARGET_CATEGORIES,
    MultiLabelListEncoder,
    clear_model_cache,
    extract_preferred_careers,
    get_model_status,
    load_dataset,
    load_model,
    predict_career,
    prepare_assessment_features,
    resolve_split_strategy,
    save_model,
    select_feature_types,
    split_dataset_safely,
    train_and_evaluate,
    validate_dataset,
    validate_model_metadata,
)
from modules.occupational_data_loader import load_occupational_dataset
from modules.occupational_profiles import build_category_profiles, match_student_to_profile
from scripts.prepare_ml_dataset import apply_explicit_label_mapping, clean_dataset, inspect_dataframe


class _PurePythonStubPipeline:
    """Module-level picklable stub strictly for testing persistence/predict_career contracts."""

    def __init__(self, classes: list[str]) -> None:
        self.classes_ = classes

    def predict(self, X: pd.DataFrame) -> list[str]:
        return [self.classes_[0] for _ in range(len(X))]

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        row = np.array([0.6, 0.25, 0.15], dtype=np.float64)
        return np.tile(row, (len(X), 1))


def _make_unit_test_fixture_df() -> pd.DataFrame:
    """Create a tiny isolated test fixture (NOT real student data; never persisted)."""
    rows = [
        ("BSc", "CS", "Python, Pandas, SQL", 3, "Python, SQL", 2, "Data Science", 4, 4, "Data Scientist"),
        ("MSc", "DS", "Python, Scikit-learn, Statistics", 3, "Python, R", 2, "ML", 5, 3, "Data Scientist"),
        ("BSc", "CS", "Python, SQL, Tableau", 3, "SQL, Python", 2, "Analytics", 4, 4, "Data Scientist"),
        ("BSc", "SE", "Java, Git, Docker", 3, "Java, Python", 2, "Backend", 4, 4, "Software Engineer"),
        ("BSc", "CS", "Git, REST APIs, Linux", 3, "Java, C++", 2, "Systems", 5, 3, "Software Engineer"),
        ("MSc", "SE", "Docker, Unit Testing, OOP", 3, "Java, TypeScript", 2, "Engineering", 4, 5, "Software Engineer"),
        ("BSc", "IT", "Figma, Wireframing, Prototyping", 3, "HTML, CSS", 2, "Design", 3, 5, "UI/UX Designer"),
        ("BSc", "Design", "Figma, UI/UX Design, Research", 3, "CSS", 1, "UX", 4, 5, "UI/UX Designer"),
        ("MSc", "HCI", "Prototyping, Figma, Teamwork", 3, "JavaScript", 1, "Design", 4, 4, "UI/UX Designer"),
        ("BSc", "CS", "Python, Pandas, SQL", 3, "Python", 1, "Data Science", 4, 4, "Data Scientist"),
        ("BSc", "SE", "Java, Git, Unit Testing", 3, "Java", 1, "Backend", 4, 4, "Software Engineer"),
        ("BSc", "Design", "Figma, Prototyping, Research", 3, "HTML", 1, "Design", 3, 5, "UI/UX Designer"),
        ("BSc", "CS", "Python, Machine Learning, NumPy", 3, "Python", 1, "ML", 5, 3, "Data Scientist"),
        ("BSc", "SE", "Docker, Git, REST APIs", 3, "Java, Go", 2, "Systems", 4, 4, "Software Engineer"),
        ("BSc", "HCI", "Wireframing, UI/UX Design, Figma", 3, "CSS", 1, "UX", 4, 5, "UI/UX Designer"),
    ]
    cols = [
        "education_level",
        "field_of_study",
        "technical_skills",
        "technical_skill_count",
        "programming_languages",
        "programming_language_count",
        "areas_of_interest",
        "problem_solving_rating",
        "communication_rating",
        "career_outcome",
    ]
    return pd.DataFrame(rows, columns=cols)


class TestDatasetValidationAndPrep(unittest.TestCase):
    def test_missing_and_empty_dataset_loading(self) -> None:
        with self.assertRaises(FileNotFoundError):
            load_dataset(REPO_ROOT / "data" / "does_not_exist_phase4.csv")
        with tempfile.TemporaryDirectory() as tmp:
            empty_csv = Path(tmp) / "empty.csv"
            empty_csv.write_text("col1,col2\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_dataset(empty_csv)

    def test_validation_rejects_bad_schemas_and_leakage(self) -> None:
        self.assertFalse(validate_dataset(pd.DataFrame(), "career_outcome").is_valid)
        df = _make_unit_test_fixture_df()
        self.assertFalse(validate_dataset(df, "missing_col").is_valid)

        dup = pd.concat([df[["education_level"]], df[["education_level"]], df[["career_outcome"]]], axis=1)
        self.assertFalse(validate_dataset(dup, "career_outcome").is_valid)

        # Target in features
        self.assertFalse(validate_dataset(df, "career_outcome", feature_columns=["education_level", "career_outcome"]).is_valid)

        # Preferred careers leakage column rejected
        leak = df.copy()
        leak["preferred_career_interests"] = leak["career_outcome"]
        res_leak = validate_dataset(leak, "career_outcome")
        self.assertFalse(res_leak.is_valid)
        self.assertTrue(any("preferred_career_interests" in e for e in res_leak.errors))

        # Single class rejected
        one_cls = df[df["career_outcome"] == "Data Scientist"]
        self.assertFalse(validate_dataset(one_cls, "career_outcome").is_valid)

        # Clean valid fixture passes
        res_ok = validate_dataset(df, "career_outcome")
        self.assertTrue(res_ok.is_valid, res_ok.errors)

    def test_prepare_ml_dataset_cleaning_and_label_mapping(self) -> None:
        df = _make_unit_test_fixture_df()
        df_dirty = pd.concat([df, df.iloc[[0]]], ignore_index=True)
        df_dirty.loc[len(df_dirty)] = [None] * len(df_dirty.columns)
        df_dirty["preferred_careers"] = "Data Scientist"

        cleaned, stats = clean_dataset(df_dirty, "career_outcome")
        self.assertEqual(stats["rows_dropped_missing_target"], 1)
        self.assertEqual(stats["rows_dropped_duplicates"], 1)
        self.assertIn("preferred_careers", stats["leakage_columns_dropped"])
        self.assertNotIn("preferred_careers", cleaned.columns)

        with tempfile.TemporaryDirectory() as tmp:
            map_csv = Path(tmp) / "map.csv"
            map_csv.write_text(
                "source_label,careerlens_category,mapping_confidence,include_in_training\n"
                "Data Scientist,Data Scientist,High,Yes\n"
                "Software Engineer,Software Engineer,High,Yes\n"
                "UI/UX Designer,UI/UX Designer,Medium,No\n",
                encoding="utf-8",
            )
            mapped, m_stats = apply_explicit_label_mapping(cleaned, "career_outcome", map_csv)
            self.assertEqual(set(mapped["careerlens_target"].unique()), {"Data Scientist", "Software Engineer"})
            self.assertEqual(m_stats["rows_excluded_unmapped_or_ambiguous"], 5)

        insp = inspect_dataframe(cleaned, "career_outcome")
        self.assertIn("class_distribution", insp)
        self.assertTrue(insp["validation_is_valid"])


class TestPreprocessingAndFeatureEngineering(unittest.TestCase):
    def test_multilabel_encoder_handles_lists_strings_missing_and_unseen(self) -> None:
        enc = MultiLabelListEncoder(prefix="skill")
        train = pd.Series(["Python, SQL", ["python", "Docker"], None, "SQL; Git"])
        mat_tr = enc.fit_transform(train)
        self.assertEqual(list(enc.vocabulary_), ["docker", "git", "python", "sql"])
        self.assertEqual(mat_tr.shape, (4, 4))
        self.assertEqual(list(enc.get_feature_names_out()), ["skill__docker", "skill__git", "skill__python", "skill__sql"])

        # Unseen token 'Rust' and NaN should produce zeros cleanly without crashing
        test = pd.Series(["Rust, Python", np.nan, ""])
        mat_te = enc.transform(test)
        self.assertEqual(mat_te.shape, (3, 4))
        np.testing.assert_array_equal(mat_te[0], np.array([0.0, 0.0, 1.0, 0.0], dtype=np.float32))
        np.testing.assert_array_equal(mat_te[1], np.array([0.0, 0.0, 0.0, 0.0], dtype=np.float32))

    def test_feature_type_routing_and_leakage_exclusion(self) -> None:
        df = _make_unit_test_fixture_df()
        feats = [c for c in df.columns if c != "career_outcome"]
        num_c, cat_c, ml_c = select_feature_types(
            df, feats, multi_label_columns=["technical_skills", "programming_languages", "areas_of_interest"]
        )
        self.assertIn("problem_solving_rating", num_c)
        self.assertIn("education_level", cat_c)
        self.assertEqual(len(ml_c), 3)

        assessment = {
            "education_level": "Undergraduate (Year 3–4)",
            "field_of_study": "Computer Science",
            "technical_skills": ["Python", "SQL"],
            "programming_languages": ["Python"],
            "areas_of_interest": ["Data Science & Analytics"],
            "problem_solving": 4,
            "communication": 3,
            "preferred_careers": ["Data Scientist"],
        }
        prepared = prepare_assessment_features(assessment)
        self.assertNotIn("preferred_careers", prepared)
        self.assertNotIn("preferred_career_interests", prepared)
        self.assertEqual(extract_preferred_careers(assessment), ["Data Scientist"])


class TestSplittingMetadataAndBlockedModelStatus(unittest.TestCase):
    def test_stratified_and_group_split_guards(self) -> None:
        y_ok = pd.Series(["A"] * 10 + ["B"] * 10 + ["C"] * 10)
        self.assertEqual(resolve_split_strategy(y_ok, 0.2), (True, None))

        y_tiny_test = pd.Series(["A", "A", "B", "B", "C", "C", "D", "D"])
        use_s, warn = resolve_split_strategy(y_tiny_test, 0.2)
        self.assertFalse(use_s)
        self.assertIsNotNone(warn)

        df = _make_unit_test_fixture_df()
        X = df.drop(columns=["career_outcome"])
        y = df["career_outcome"]
        groups = pd.Series([f"person_{i // 3}" for i in range(len(df))])
        X_tr, X_te, y_tr, y_te, g_msg = split_dataset_safely(X, y, test_size=0.4, random_state=42, groups=groups)
        self.assertTrue(g_msg and "GroupShuffleSplit" in g_msg)
        self.assertEqual(len(set(groups.loc[X_tr.index]) & set(groups.loc[X_te.index])), 0)

    def test_train_evaluate_persist_predict_using_allowed_models(self) -> None:
        """Runs real sklearn training if allowed; skips honestly if Windows App Control blocks DLLs."""
        df = _make_unit_test_fixture_df()
        try:
            bundle, evals = train_and_evaluate(
                df=df,
                target_column="career_outcome",
                test_size=0.33,
                random_state=42,
                candidate_models=["dummy", "logistic_regression", "svm"],
                multi_label_columns=["technical_skills", "programming_languages", "areas_of_interest"],
                dataset_source="UNIT_TEST_FIXTURE_ONLY",
                is_synthetic=True,
            )
        except ImportError as exc:
            if "Application Control" in str(exc) or "DLL load failed" in str(exc):
                self.skipTest(f"Blocked by Windows Application Control in this environment: {exc}")
            raise

        self.assertEqual(len(evals), 3)
        self.assertEqual({e.model_name for e in evals}, {"DummyClassifier", "LogisticRegression", "SVC"})
        for ev in evals:
            self.assertGreaterEqual(ev.accuracy, 0.0)
            self.assertLessEqual(ev.accuracy, 1.0)
            self.assertIsNotNone(ev.top_3_accuracy)

        # Persist strictly to a temp dir (never touches repo models/)
        with tempfile.TemporaryDirectory() as tmp:
            model_file = Path(tmp) / "fixture_model.joblib"
            save_model(bundle, path=model_file, save_metadata=True)
            self.assertTrue((Path(tmp) / "model_metadata.json").is_file())
            clear_model_cache()
            loaded = load_model(model_file)
            self.assertEqual(loaded["model_name"], bundle["model_name"])
            pred = predict_career(
                {
                    "education_level": "Unseen Degree",
                    "field_of_study": "Physics",
                    "technical_skills": "Python, QuantumComputing",
                    "technical_skill_count": 2,
                    "programming_languages": "Python",
                    "programming_language_count": 1,
                    "areas_of_interest": "Data Science",
                    "problem_solving_rating": 4,
                },
                model_path=model_file,
                top_k=3,
            )
            self.assertTrue(pred.available, pred.message)
            self.assertFalse(pred.is_calibrated)
            self.assertEqual(pred.score_type, "model_score")
            self.assertEqual(len(pred.top_recommendations), 3)

    def test_persistence_and_predict_contract_pure_python_stub(self) -> None:
        """Tests save_model/load_model/metadata/predict_career contracts without blocked sklearn DLLs."""
        bundle = {
            "pipeline": _PurePythonStubPipeline(["Data Scientist", "Software Engineer", "UI/UX Designer"]),
            "model_name": "StubContractModel",
            "feature_columns": [
                "education_level",
                "field_of_study",
                "technical_skills",
                "technical_skill_count",
                "programming_languages",
                "programming_language_count",
                "areas_of_interest",
                "problem_solving_rating",
                "communication_rating",
            ],
            "numeric_columns": ["technical_skill_count", "programming_language_count", "problem_solving_rating", "communication_rating"],
            "categorical_columns": ["education_level", "field_of_study"],
            "multi_label_columns": ["technical_skills", "programming_languages", "areas_of_interest"],
            "target_column": "career_outcome",
            "label_classes": ["Data Scientist", "Software Engineer", "UI/UX Designer"],
            "is_calibrated": False,
            "score_type": "model_score",
            "dataset_info": {"source": "UNIT_TEST_STUB_ONLY", "description": "Contract test", "is_synthetic": True},
            "metrics": {"accuracy": 0.0, "macro_f1": 0.0},
            "comparison": [],
            "trained_at": "2026-12-31T00:00:00+00:00",
        }
        with tempfile.TemporaryDirectory() as tmp:
            model_file = Path(tmp) / "stub_model.joblib"
            save_model(bundle, path=model_file, save_metadata=True)
            meta_file = Path(tmp) / "model_metadata.json"
            self.assertTrue(meta_file.is_file())
            meta_json = json.loads(meta_file.read_text(encoding="utf-8"))
            ok, errs = validate_model_metadata(meta_json)
            self.assertTrue(ok, errs)
            self.assertNotIn("GEMINI_API_KEY", json.dumps(meta_json))

            clear_model_cache()
            loaded = load_model(model_file)
            self.assertEqual(loaded["model_name"], "StubContractModel")

            # Missing communication_rating + unseen education_level
            pred = predict_career(
                {
                    "education_level": "Unseen Degree",
                    "field_of_study": "Physics",
                    "technical_skills": "Python",
                    "technical_skill_count": 1,
                    "programming_languages": "Python",
                    "programming_language_count": 1,
                    "areas_of_interest": "Data",
                    "problem_solving_rating": 4,
                },
                model_path=model_file,
                top_k=3,
            )
            self.assertTrue(pred.available, pred.message)
            self.assertEqual(pred.predicted_career, "Data Scientist")
            self.assertFalse(pred.is_calibrated)
            self.assertEqual(pred.score_type, "model_score")
            self.assertEqual(len(pred.top_recommendations), 3)
            self.assertEqual(len(pred.absent_categories), len(EXPECTED_TARGET_CATEGORIES) - 3)
            self.assertTrue(any("not provided" in w.lower() for w in pred.warnings))
            self.assertTrue(any("not trained" in w.lower() for w in pred.warnings))

    def test_missing_model_and_invalid_metadata_handling(self) -> None:
        with tempfile.TemporaryDirectory() as missing_dir:
            missing_model = Path(missing_dir) / "does_not_exist.joblib"
            status = get_model_status(
                path=missing_model,
                onnx_path=Path(missing_dir) / "absent.onnx",
                metadata_path=Path(missing_dir) / "absent.json",
            )
            self.assertFalse(status["available"])

            pred = predict_career({"education_level": "BSc"}, model_path=missing_model)
            self.assertFalse(pred.available)
            self.assertIn("no trained ml model", pred.message.lower())

        ok, errs = validate_model_metadata({"model_name": "X"})
        self.assertFalse(ok)
        self.assertGreater(len(errs), 0)

        with tempfile.TemporaryDirectory() as tmp:
            onnx_path = Path(tmp) / "career_model.onnx"
            meta_path = Path(tmp) / "model_metadata.json"
            onnx_path.write_bytes(b"placeholder")
            st_no_meta = get_model_status(
                path=Path(tmp) / "absent.joblib",
                onnx_path=onnx_path,
                metadata_path=meta_path,
            )
            self.assertFalse(st_no_meta["available"])
            self.assertIn("model_metadata.json", st_no_meta["message"])

            meta_path.write_text(json.dumps({"model_name": "bad"}), encoding="utf-8")
            st_bad_meta = get_model_status(
                path=Path(tmp) / "absent.joblib",
                onnx_path=onnx_path,
                metadata_path=meta_path,
            )
            self.assertFalse(st_bad_meta["available"])
            self.assertIn("metadata validation failed", st_bad_meta["message"].lower())

    def test_phase3_skill_profile_integration_and_gemini_fallback(self) -> None:
        ds = load_occupational_dataset()
        self.assertTrue(ds.available)
        profiles = build_category_profiles(ds.records)
        res = match_student_to_profile(["Python", "SQL", "Pandas"], profiles["Data Scientist"])
        self.assertGreater(res.esco_essential_total, 0)
        self.assertGreater(res.onet_hot_tech_total, 0)

        fake_cfg = GeminiConfig(
            api_key_present=False,
            model_name=None,
            model_configured=False,
            sdk_available=True,
            is_ready=False,
            status_message="Gemini not configured.",
        )
        with patch("gemini.gemini_client.get_gemini_config", return_value=fake_cfg):
            resp = explain_career_prediction(profile={"education_level": "BSc"}, predicted_career="Data Scientist")
            self.assertFalse(resp.success)
            self.assertEqual(resp.error_type, "configuration")


if __name__ == "__main__":
    unittest.main(verbosity=2)
