"""Unit tests for Phase 4 Option A, Option B, Colab notebook, and ONNX utilities.

Strictly uses zero synthetic student data in `data/` or `models/`.
Tiny in-memory DataFrames/temp files are isolated unit test fixtures only.
"""

from __future__ import annotations

import ast
import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from modules.career_predictor import ASSESSMENT_FEATURE_SCHEMA, EXPECTED_TARGET_CATEGORIES
from modules.onnx_predictor import (
    ONNXRUNTIME_AVAILABLE,
    SKL2ONNX_AVAILABLE,
    build_onnx_initial_types,
    dataframe_to_onnx_inputs,
    export_pipeline_to_onnx,
    load_onnx_metadata,
    predict_career_onnx,
    verify_onnx_parity,
)
from scripts.inspect_stackoverflow_survey import inspect_stackoverflow_csv


class TestOptionATemplate(unittest.TestCase):
    def test_template_headers_and_zero_fake_rows(self) -> None:
        template_path = REPO_ROOT / "data" / "templates" / "student_survey_template.csv"
        self.assertTrue(template_path.is_file())
        with open(template_path, "r", encoding="utf-8", newline="") as f:
            reader = list(csv.reader(f))
        self.assertEqual(len(reader), 1, "Template must be header-only with ZERO fake student rows.")
        headers = reader[0]
        for feat in ASSESSMENT_FEATURE_SCHEMA:
            self.assertIn(feat, headers, f"Missing schema feature {feat} in template.")
        self.assertIn("actual_career_outcome", headers)
        self.assertIn("consent_given", headers)
        self.assertIn("cohort_id", headers)
        self.assertNotIn("preferred_careers", headers)
        self.assertNotIn("preferred_career_interests", headers)


class TestOptionBStackOverflowProxy(unittest.TestCase):
    def test_mapping_table_has_honest_pending_status(self) -> None:
        map_path = REPO_ROOT / "data" / "reference" / "stackoverflow_devtype_mapping.csv"
        self.assertTrue(map_path.is_file())
        with open(map_path, "r", encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertGreaterEqual(len(rows), 10)
        allowed_statuses = {
            "PENDING_CSV_INSPECTION",
            "APPROVED_PROXY",
            "EXCLUDED_AMBIGUOUS",
            "PENDING_REVIEW",
            "UNSUPPORTED",
        }
        self.assertTrue(all(r["approval_status"] in allowed_statuses for r in rows))
        unsupported = [r for r in rows if r["approval_status"] == "UNSUPPORTED"]
        self.assertTrue(all(r["include_in_training"] == "No" for r in unsupported))
        cats_covered = {r["careerlens_category"] for r in rows}
        self.assertEqual(cats_covered, set(EXPECTED_TARGET_CATEGORIES) - {"Machine Learning Engineer"} | {"Machine Learning Engineer"})

    def test_inspector_missing_file_raises(self) -> None:
        with self.assertRaises(FileNotFoundError):
            inspect_stackoverflow_csv(REPO_ROOT / "data" / "external" / "missing_survey.csv")

    def test_inspector_handles_single_and_multi_label_devtype(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "tiny_survey_fixture.csv"
            pd.DataFrame(
                [
                    {"EdLevel": "Bachelor's", "LanguageHaveWorkedWith": "Python;SQL", "DevType": "Data or business analyst"},
                    {"EdLevel": "Master's", "LanguageHaveWorkedWith": "JavaScript;TypeScript", "DevType": "Developer, full-stack;Developer, back-end"},
                    {"EdLevel": "Bachelor's", "LanguageHaveWorkedWith": "Python", "DevType": None},
                ]
            ).to_csv(p, index=False)
            rep = inspect_stackoverflow_csv(p)
            self.assertEqual(rep["row_count"], 3)
            self.assertEqual(rep["devtype_summary"]["single_label_responses"], 1)
            self.assertEqual(rep["devtype_summary"]["multi_label_responses"], 1)
            self.assertIn("problem_solving_rating", rep["unavailable_assessment_features_do_not_fabricate"])


class TestColabNotebook(unittest.TestCase):
    def test_notebook_valid_json_and_all_code_cells_parse(self) -> None:
        nb_path = REPO_ROOT / "notebooks" / "phase4_ml_training.ipynb"
        self.assertTrue(nb_path.is_file())
        nb = json.loads(nb_path.read_text(encoding="utf-8"))
        self.assertEqual(nb["nbformat"], 4)
        code_cells = [c for c in nb["cells"] if c["cell_type"] == "code"]
        self.assertGreaterEqual(len(code_cells), 6)
        combined = "\n".join("".join(c["source"]) for c in code_cells)
        self.assertIn("OPTION_A_STUDENT", combined)
        self.assertIn("OPTION_B_PROXY", combined)
        self.assertIn("DummyClassifier", combined)
        self.assertIn("RandomForestClassifier", combined)
        self.assertIn("DecisionTreeClassifier", combined)
        self.assertIn("LogisticRegression", combined)
        self.assertIn("SVC", combined)
        self.assertIn("GroupShuffleSplit", combined)
        self.assertIn("onnx_parity_verified", combined)
        for idx, cell in enumerate(code_cells):
            src = "".join(cell["source"])
            ast.parse(src, filename=f"colab_cell_{idx}")


class TestONNXPredictorModule(unittest.TestCase):
    def test_dataframe_to_onnx_inputs_handles_missing_and_lists(self) -> None:
        df = pd.DataFrame(
            [
                {"education_level": "BSc", "problem_solving_rating": 4, "technical_skills": ["Python", "SQL"]},
                {"education_level": None, "problem_solving_rating": np.nan, "technical_skills": None},
            ]
        )
        feed = dataframe_to_onnx_inputs(
            df,
            feature_columns=["education_level", "problem_solving_rating", "technical_skills"],
            numeric_columns=["problem_solving_rating"],
            multi_label_columns=["technical_skills"],
        )
        self.assertEqual(list(feed.keys()), ["education_level", "problem_solving_rating", "technical_skills"])
        self.assertEqual(feed["problem_solving_rating"].dtype, np.float32)
        self.assertEqual(feed["education_level"][1, 0], "")
        self.assertTrue(np.isnan(feed["problem_solving_rating"][1, 0]))
        self.assertEqual(feed["technical_skills"][0, 0], "python, sql")
        self.assertEqual(feed["technical_skills"][1, 0], "")

    def test_export_and_initial_types_guard_when_skl2onnx_missing(self) -> None:
        if not SKL2ONNX_AVAILABLE:
            with self.assertRaises(RuntimeError):
                build_onnx_initial_types(["a", "b"], ["a"])
            with self.assertRaises(RuntimeError):
                export_pipeline_to_onnx({"pipeline": object(), "feature_columns": ["a"]})
        else:
            types = build_onnx_initial_types(["a", "b"], ["a"])
            self.assertEqual(len(types), 2)

    def test_missing_and_unverified_onnx_blocked(self) -> None:
        self.assertTrue(ONNXRUNTIME_AVAILABLE)
        missing_res = predict_career_onnx({"education_level": "BSc"}, onnx_path=REPO_ROOT / "models" / "absent.onnx")
        self.assertFalse(missing_res.available)

        with tempfile.TemporaryDirectory() as tmp:
            onnx_f = Path(tmp) / "m.onnx"
            meta_f = Path(tmp) / "model_metadata.json"
            onnx_f.write_bytes(b"placeholder")
            meta_f.write_text(
                json.dumps(
                    {
                        "model_name": "RF",
                        "dataset_source": "TEST",
                        "feature_columns": ["education_level"],
                        "numeric_columns": [],
                        "label_classes": ["Data Scientist", "Software Engineer"],
                        "trained_at": "2026-12-31T00:00:00+00:00",
                        "onnx_parity_verified": False,
                    }
                ),
                encoding="utf-8",
            )
            ok, meta, errs = load_onnx_metadata(meta_f)
            self.assertTrue(ok, errs)
            self.assertFalse(meta["onnx_parity_verified"])

            res = predict_career_onnx({"education_level": "BSc"}, onnx_path=onnx_f, metadata_path=meta_f)
            self.assertFalse(res.available)
            self.assertIn("onnx_parity_verified", res.message)

    def test_verify_onnx_parity_logic_with_mock_session(self) -> None:
        fake_pipe = MagicMock()
        fake_pipe.predict.return_value = np.array(["Data Scientist", "Software Engineer"])
        fake_pipe.predict_proba.return_value = np.array([[0.8, 0.2], [0.3, 0.7]])

        fake_sess = MagicMock()
        fake_sess.run.return_value = [
            np.array(["Data Scientist", "Software Engineer"]),
            np.array([[0.8, 0.2], [0.3, 0.7]], dtype=np.float32),
        ]

        test_df = pd.DataFrame([{"x": 1.0}, {"x": 2.0}])
        with patch("modules.onnx_predictor.ort.InferenceSession", return_value=fake_sess):
            parity = verify_onnx_parity(
                sklearn_pipeline=fake_pipe,
                onnx_path="dummy.onnx",
                test_df=test_df,
                feature_columns=["x"],
                numeric_columns=["x"],
                label_classes=["Data Scientist", "Software Engineer"],
            )
        self.assertTrue(parity.passed)
        self.assertEqual(parity.label_mismatches, 0)
        self.assertLessEqual(parity.max_score_diff, 1e-4)

        # Verify mismatch fails honestly
        fake_sess.run.return_value = [
            np.array(["Software Engineer", "Software Engineer"]),
            np.array([[0.4, 0.6], [0.3, 0.7]], dtype=np.float32),
        ]
        with patch("modules.onnx_predictor.ort.InferenceSession", return_value=fake_sess):
            parity_fail = verify_onnx_parity(
                sklearn_pipeline=fake_pipe,
                onnx_path="dummy.onnx",
                test_df=test_df,
                feature_columns=["x"],
                numeric_columns=["x"],
                label_classes=["Data Scientist", "Software Engineer"],
            )
        self.assertFalse(parity_fail.passed)
        self.assertEqual(parity_fail.label_mismatches, 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
