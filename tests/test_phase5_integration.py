"""Phase 5 verification tests: CV upload limits, SO 2024 proxy prep, notebook audit, and separation guards."""

from __future__ import annotations

import ast
import json
import sys
import unittest
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from modules.career_predictor import (
    DEFAULT_MODEL_PATH,
    DEFAULT_OPTION_B_PROXY_MODEL_PATH,
    PredictionResult,
    get_model_status,
    predict_career,
    prepare_assessment_features,
    resolve_active_model_path,
)
from modules.cv_analyzer import MAX_FILE_SIZE_BYTES, validate_uploaded_file


class TestPhase5Integration(unittest.TestCase):
    def test_cv_file_size_validation(self) -> None:
        ok, ext, err = validate_uploaded_file("cv.pdf", b"%PDF-1.4 sample")
        self.assertTrue(ok)
        self.assertEqual(ext, ".pdf")
        self.assertEqual(err, "")

        oversized = b"x" * (MAX_FILE_SIZE_BYTES + 1)
        ok_big, ext_big, err_big = validate_uploaded_file("big.pdf", oversized)
        self.assertFalse(ok_big)
        self.assertEqual(ext_big, ".pdf")
        self.assertIn("too large", err_big.lower())

        ok_empty, _, err_empty = validate_uploaded_file("empty.pdf", b"")
        self.assertFalse(ok_empty)
        self.assertIn("empty", err_empty.lower())

    def test_so_2024_mapping_integrity(self) -> None:
        map_path = PROJECT_ROOT / "data" / "reference" / "stackoverflow_devtype_mapping.csv"
        self.assertTrue(map_path.is_file())
        df = pd.read_csv(map_path)
        self.assertIn("so_2024_count", df.columns)
        self.assertIn("approval_status", df.columns)
        self.assertIn("include_in_training", df.columns)

        approved = df[
            (df["approval_status"].astype(str).str.upper() == "APPROVED_PROXY")
            & (df["include_in_training"].astype(str).str.lower() == "yes")
        ]
        self.assertEqual(approved["careerlens_category"].nunique(), 4)
        unsupported = df[df["approval_status"].astype(str).str.upper() == "UNSUPPORTED"]
        self.assertTrue((unsupported["include_in_training"].astype(str).str.lower() == "no").all())

    def test_so_2024_prepared_proxy_dataset_integrity(self) -> None:
        prep_path = PROJECT_ROOT / "data" / "processed" / "stackoverflow_2024_proxy_prepared.csv"
        report_path = PROJECT_ROOT / "data" / "reference" / "stackoverflow_2024_prep_report.json"
        self.assertTrue(prep_path.is_file())
        self.assertTrue(report_path.is_file())

        df = pd.read_csv(prep_path, low_memory=False)
        report = json.loads(report_path.read_text(encoding="utf-8"))

        self.assertEqual(len(df), report["prepared_row_count"])
        self.assertEqual(int(df.duplicated().sum()), 0)
        self.assertEqual(int(df["proxy_career_target"].isna().sum()), 0)
        self.assertEqual(df["proxy_career_target"].nunique(), 4)

        leakage_cols = {
            "YearsCodePro",
            "ConvertedCompYearly",
            "CompTotal",
            "OrgSize",
            "Employment",
            "WorkExp",
            "Industry",
            "JobSat",
            "preferred_careers",
            "preferred_career_interests",
        }
        self.assertTrue(leakage_cols.isdisjoint(set(df.columns)))
        self.assertIn("MiscTechHaveWorkedWith", df.columns)
        self.assertIn("ToolsTechHaveWorkedWith", df.columns)

    def test_option_a_student_template_has_no_fake_rows(self) -> None:
        tpl_path = PROJECT_ROOT / "data" / "templates" / "student_survey_template.csv"
        df = pd.read_csv(tpl_path)
        self.assertEqual(len(df), 0)
        self.assertIn("actual_career_outcome", df.columns)
        self.assertIn("consent_given", df.columns)
        self.assertNotIn("preferred_careers", df.columns)
        self.assertNotIn("preferred_career_interests", df.columns)

    def test_colab_notebook_valid_and_updated(self) -> None:
        nb_path = PROJECT_ROOT / "notebooks" / "phase4_ml_training.ipynb"
        nb = json.loads(nb_path.read_text(encoding="utf-8"))
        self.assertIn("cells", nb)
        code_text = []
        for cell in nb["cells"]:
            if cell["cell_type"] == "code":
                src = "".join(cell["source"])
                ast.parse(src)
                code_text.append(src)
        joined = "\n".join(code_text)
        self.assertIn("MiscTechHaveWorkedWith", joined)
        self.assertIn("MODEL_VERSION", joined)
        self.assertIn("cv_macro_f1", joined)
        self.assertIn("missing_and_unseen", joined)

    def test_prediction_result_proxy_fields_and_separation(self) -> None:
        res = PredictionResult(available=False, message="No Option A model")
        self.assertFalse(res.is_proxy_model)
        self.assertIsNone(res.model_version)

        # Ensure Option A default slot is NOT silently populated with a proxy model
        self.assertFalse(DEFAULT_MODEL_PATH.is_file())
        status_opt_a_only = get_model_status(allow_proxy_fallback=False)
        self.assertFalse(status_opt_a_only["available"])

    def test_option_b_proxy_discovery_loading_and_inference(self) -> None:
        # Ensure real proxy model artifact exists and is discovered separately from Option A
        self.assertTrue(DEFAULT_OPTION_B_PROXY_MODEL_PATH.is_file())
        found_path, slot = resolve_active_model_path()
        self.assertEqual(found_path, DEFAULT_OPTION_B_PROXY_MODEL_PATH)
        self.assertEqual(slot, "OPTION_B_PROXY")

        status = get_model_status()
        self.assertTrue(status["available"], status["message"])
        self.assertTrue(status["is_proxy_model"])
        self.assertFalse(status["is_calibrated"])
        self.assertEqual(status["mode"], "OPTION_B_PROXY")
        self.assertEqual(status["model_version"], "1.0.0-proxy")
        self.assertEqual(status["path"], "models/option_b_proxy/career_model.joblib")
        self.assertEqual(
            set(status["label_classes"]),
            {
                "Cloud / DevOps Engineer",
                "Cybersecurity Analyst",
                "Data Analyst",
                "Full-Stack Web Developer",
            },
        )

        # Explicit missing path must NOT fall back to the proxy model
        missing = PROJECT_ROOT / "models" / "__nonexistent_test__.joblib"
        self.assertFalse(get_model_status(path=missing)["available"])
        self.assertFalse(predict_career({"education_level": "BSc"}, model_path=missing).available)

        # Real inference using standard Career Assessment form schema (with preferred_careers excluded)
        features = prepare_assessment_features(
            {
                "education_level": "Bachelor's Degree (Completed)",
                "field_of_study": "Computer Science",
                "technical_skills": ["React", "Node.js", "PostgreSQL", "HTML", "CSS"],
                "programming_languages": ["JavaScript", "TypeScript"],
                "areas_of_interest": ["Web & Mobile Development"],
                "problem_solving": 4,
                "communication": 4,
                "preferred_careers": ["Cybersecurity Analyst"],  # must NOT affect ML prediction
            }
        )
        pred = predict_career(features, top_k=3)
        self.assertTrue(pred.available, pred.message)
        self.assertTrue(pred.is_proxy_model)
        self.assertFalse(pred.is_calibrated)
        self.assertEqual(pred.score_type, "model_score")
        self.assertEqual(pred.model_path, "models/option_b_proxy/career_model.joblib")
        self.assertEqual(len(pred.top_recommendations), 3)
        self.assertEqual(len(pred.absent_categories), 6)
        self.assertIn("react", pred.matched_feature_tokens)
        self.assertIn("postgresql", pred.matched_feature_tokens)
        self.assertIn("html/css", pred.matched_feature_tokens)


if __name__ == "__main__":
    unittest.main()
