"""Automated tests for remaining Phase 7 tasks: ONNX guards, mocked OCR, and Option A pipeline.

NOTE:
- OCR tests use MOCKED Tesseract (`unittest.mock.patch`) because the Windows Tesseract binary
  is NOT installed on this machine. Real OCR testing requires installing Tesseract OCR.
- Option A training test uses a tiny, clearly labelled TEST-ONLY fixture inside a temporary
  directory (`tempfile.TemporaryDirectory()`). It is NEVER persisted to `data/` or `models/`
  and does NOT represent real university student/alumni data.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import pandas as pd
import pymupdf
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from modules.career_predictor import (
    DEFAULT_MODEL_PATH,
    DEFAULT_OPTION_B_PROXY_MODEL_PATH,
    get_model_status,
    predict_career,
    resolve_active_model_path,
)
from modules.cv_analyzer import (
    INVALID_CV_WARNING,
    TesseractStatus,
    analyze_cv,
    detect_tesseract,
    extract_text_from_pdf,
)
from modules.onnx_predictor import predict_career_onnx
from modules.option_a_dataset_validator import validate_option_a_dataset
from scripts.train_option_a import train_option_a_from_csv


def _make_text_pdf(text: str) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    if text:
        page.insert_text((50, 60), text, fontsize=10)
    data = doc.tobytes()
    doc.close()
    return data


def _make_scanned_pdf() -> bytes:
    """Create a real PDF containing only an embedded blank image (zero selectable text)."""
    img = Image.new("RGB", (400, 500), color="white")
    from io import BytesIO

    buf = BytesIO()
    img.save(buf, format="PNG")
    doc = pymupdf.open()
    page = doc.new_page(width=400, height=500)
    page.insert_image(pymupdf.Rect(0, 0, 400, 500), stream=buf.getvalue())
    data = doc.tobytes()
    doc.close()
    return data


MOCK_GENUINE_STUDENT_CV = """Nadia Perera
nadia.perera@university.edu | +94 77 321 6540 | github.com/nadiaperera

Career Objective
Final-year Computer Science undergraduate seeking a Data Analyst internship.

Education
B.Sc. in Computer Science (Undergraduate), University of Colombo (2023 - 2027)

Technical Skills
Python, SQL, Pandas, Tableau, Excel, Git

Academic Projects
Retail Analytics Dashboard (2025)
- Visualized anonymized sales trends using Python and Plotly.
"""

MOCK_NON_CV_REPORT = """Information Systems — Mini Report
Submitted by: Student Name (Student ID: IS2024001)
Table of Contents
1. Introduction
2. Problem Statement
3. Conclusion and Recommendations

1. Introduction
This mini-report discusses communication, teamwork, and education in digital transformation.
"""


class TestTask1ONNXGuardsAndFallback(unittest.TestCase):
    def test_onnx_export_script_skips_cleanly_when_deps_missing(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(PROJECT_ROOT / "scripts" / "export_option_b_onnx.py")],
            capture_output=True,
            text=True,
            check=False,
        )
        # Missing skl2onnx/onnx must return exit code 2 without modifying Joblib
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        self.assertTrue(DEFAULT_OPTION_B_PROXY_MODEL_PATH.is_file())
        meta = json.loads((DEFAULT_OPTION_B_PROXY_MODEL_PATH.parent / "model_metadata.json").read_text(encoding="utf-8"))
        self.assertFalse(meta.get("onnx_parity_verified"))

    def test_onnx_inference_blocks_unverified_or_invalid_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            onnx_file = Path(tmp) / "career_model.onnx"
            meta_file = Path(tmp) / "model_metadata.json"
            # Missing artifact
            r_missing = predict_career_onnx({"EdLevel": "BSc"}, onnx_path=onnx_file, metadata_path=meta_file)
            self.assertFalse(r_missing.available)

            # Corrupt/unverified artifact with onnx_parity_verified=False
            onnx_file.write_bytes(b"not a real onnx graph")
            meta_file.write_text(
                json.dumps(
                    {
                        "model_name": "RandomForestClassifier",
                        "dataset_source": "TEST",
                        "feature_columns": ["EdLevel"],
                        "label_classes": ["A", "B"],
                        "trained_at": "2026-12-31T00:00:00+00:00",
                        "onnx_parity_verified": False,
                    }
                ),
                encoding="utf-8",
            )
            r_unverified = predict_career_onnx({"EdLevel": "BSc"}, onnx_path=onnx_file, metadata_path=meta_file)
            self.assertFalse(r_unverified.available)
            self.assertIn("onnx_parity_verified", r_unverified.message)

    def test_joblib_option_b_remains_active_fallback(self) -> None:
        status = get_model_status()
        self.assertTrue(status["available"])
        self.assertEqual(status["format"], "joblib")
        self.assertTrue(status["is_proxy_model"])
        self.assertFalse(status["is_calibrated"])
        pred = predict_career({"education_level": "Bachelor's Degree (Completed)", "technical_skills": ["React", "PostgreSQL"], "programming_languages": ["JavaScript"]})
        self.assertTrue(pred.available)
        self.assertEqual(pred.score_type, "model_score")


class TestTask2OCRAndScannedPDF(unittest.TestCase):
    def test_normal_text_pdf_works_without_tesseract(self) -> None:
        unavailable = TesseractStatus(available=False, message="Tesseract missing")
        with patch("modules.cv_analyzer.detect_tesseract", return_value=unavailable):
            res, _, _ = analyze_cv(_make_text_pdf(MOCK_GENUINE_STUDENT_CV), "student_cv.pdf")
        self.assertTrue(res.success)
        self.assertFalse(res.used_ocr)
        self.assertIsNotNone(res.validation)
        self.assertTrue(res.validation.is_valid_cv)

    def test_scanned_pdf_without_tesseract_reports_clear_error(self) -> None:
        unavailable = TesseractStatus(available=False, message="Tesseract missing")
        with patch("modules.cv_analyzer.detect_tesseract", return_value=unavailable):
            res, _, _ = analyze_cv(_make_scanned_pdf(), "scanned_cv.pdf")
        self.assertFalse(res.success)
        self.assertTrue(res.is_scanned_pdf)
        self.assertFalse(res.ocr_available)
        self.assertIn("tesseract ocr", (res.error or "").lower())

    def test_scanned_pdf_mocked_ocr_accepts_genuine_student_cv(self) -> None:
        mock_status = TesseractStatus(available=True, executable_path="tesseract.exe", version="5.4.0-mock")
        mock_pytess = MagicMock()
        mock_pytess.image_to_string.return_value = MOCK_GENUINE_STUDENT_CV
        with patch("modules.cv_analyzer.detect_tesseract", return_value=mock_status), \
             patch("modules.cv_analyzer.pytesseract", mock_pytess):
            res, _, _ = analyze_cv(_make_scanned_pdf(), "scan_student.pdf")
        self.assertTrue(res.success)
        self.assertTrue(res.used_ocr)
        self.assertTrue(res.is_scanned_pdf)
        self.assertIsNotNone(res.validation)
        self.assertTrue(res.validation.is_valid_cv)
        # Ensure English language flag was passed
        _, kwargs = mock_pytess.image_to_string.call_args
        self.assertEqual(kwargs.get("lang"), "eng")

    def test_scanned_pdf_mocked_ocr_rejects_non_cv_report(self) -> None:
        mock_status = TesseractStatus(available=True, executable_path="tesseract.exe", version="5.4.0-mock")
        mock_pytess = MagicMock()
        mock_pytess.image_to_string.return_value = MOCK_NON_CV_REPORT
        with patch("modules.cv_analyzer.detect_tesseract", return_value=mock_status), \
             patch("modules.cv_analyzer.pytesseract", mock_pytess):
            res, _, _ = analyze_cv(_make_scanned_pdf(), "scan_report.pdf")
        self.assertTrue(res.success)
        self.assertTrue(res.used_ocr)
        self.assertIsNotNone(res.validation)
        self.assertFalse(res.validation.is_valid_cv)
        self.assertEqual(res.validation.reason, INVALID_CV_WARNING)

    def test_empty_scanned_pdf_mocked_ocr_fails_safely(self) -> None:
        mock_status = TesseractStatus(available=True, executable_path="tesseract.exe", version="5.4.0-mock")
        mock_pytess = MagicMock()
        mock_pytess.image_to_string.return_value = "   \n  "
        with patch("modules.cv_analyzer.detect_tesseract", return_value=mock_status), \
             patch("modules.cv_analyzer.pytesseract", mock_pytess):
            res = extract_text_from_pdf(_make_scanned_pdf(), "blank_scan.pdf")
        self.assertFalse(res.success)
        self.assertTrue(res.used_ocr)
        self.assertIn("no readable text", (res.error or "").lower())

    def test_scanned_pdf_mocked_ocr_exception_handled_safely(self) -> None:
        mock_status = TesseractStatus(available=True, executable_path="tesseract.exe", version="5.4.0-mock")
        mock_pytess = MagicMock()
        mock_pytess.image_to_string.side_effect = RuntimeError("Simulated Tesseract crash")
        with patch("modules.cv_analyzer.detect_tesseract", return_value=mock_status), \
             patch("modules.cv_analyzer.pytesseract", mock_pytess):
            res = extract_text_from_pdf(_make_scanned_pdf(), "crash_scan.pdf")
        self.assertFalse(res.success)
        self.assertIn("Simulated Tesseract crash", res.error or "")

    def test_corrupted_pdf_handled_safely(self) -> None:
        res, _, _ = analyze_cv(b"invalid binary pdf", "corrupt.pdf")
        self.assertFalse(res.success)
        self.assertTrue(res.error)

    @unittest.skipUnless(detect_tesseract().available, "Tesseract OCR binary not installed")
    def test_real_tesseract_ocr_end_to_end_scanned_cv_and_report(self) -> None:
        from io import BytesIO
        from PIL import ImageDraw, ImageFont

        def render_pdf(lines: list[str]) -> bytes:
            img = Image.new("RGB", (1200, 900), color="white")
            draw = ImageDraw.Draw(img)
            try:
                font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 24)
            except Exception:
                font = ImageFont.load_default()
            y = 40
            for ln in lines:
                draw.text((50, y), ln, fill="black", font=font)
                y += 38
            buf = BytesIO()
            img.save(buf, format="PNG")
            doc = pymupdf.open()
            pg = doc.new_page(width=img.width, height=img.height)
            pg.insert_image(pymupdf.Rect(0, 0, img.width, img.height), stream=buf.getvalue())
            data = doc.tobytes()
            doc.close()
            return data

        cv_pdf = render_pdf([
            "CURRICULUM VITAE",
            "Kasun Perera",
            "kasun.perera@university.edu | +94 77 456 7890",
            "Education",
            "B.Sc. in Computer Science, University of Colombo (2022 - 2026)",
            "Technical Skills",
            "Python, SQL, Pandas, Docker, React, Git",
            "Projects",
            "Student Analytics Dashboard (2025)",
        ])
        r_cv, _, _ = analyze_cv(cv_pdf, "real_scan_cv.pdf", use_ocr_if_scanned=True)
        self.assertTrue(r_cv.success and r_cv.used_ocr and r_cv.is_scanned_pdf)
        self.assertIsNotNone(r_cv.validation)
        self.assertTrue(r_cv.validation.is_valid_cv)

        rep_pdf = render_pdf([
            "Management Information Systems - Mini Report",
            "Submitted by: Student ID IT2023001",
            "Module Code: IT3040",
            "Table of Contents",
            "1. Introduction",
            "Communication, teamwork, and education.",
            "2. Problem Statement",
            "Legacy silos reduce visibility.",
            "3. Conclusion and Recommendations",
            "Invest in training and teamwork.",
        ])
        r_rep, _, _ = analyze_cv(rep_pdf, "real_scan_report.pdf", use_ocr_if_scanned=True)
        self.assertTrue(r_rep.success and r_rep.used_ocr)
        self.assertIsNotNone(r_rep.validation)
        self.assertFalse(r_rep.validation.is_valid_cv)
        self.assertEqual(r_rep.validation.reason, INVALID_CV_WARNING)


def _make_option_a_test_only_fixture() -> pd.DataFrame:
    """Strictly TEST-ONLY fixture (NOT real student data; never persisted outside tempdir)."""
    rows = []
    for i in range(8):
        rows.append(
            {
                "anonymous_record_id": f"TEST_DS_{i}",
                "cohort_id": f"COHORT_{i % 2}",
                "consent_given": "Yes",
                "education_level": "Bachelor's Degree (Completed)",
                "field_of_study": "Data Science",
                "technical_skills": "Python, Pandas, SQL",
                "technical_skill_count": 3,
                "programming_languages": "Python, SQL",
                "programming_language_count": 2,
                "areas_of_interest": "Data Science & Analytics",
                "problem_solving_rating": 4,
                "communication_rating": 4,
                "actual_career_outcome": "Data Scientist",
            }
        )
    for i in range(8):
        rows.append(
            {
                "anonymous_record_id": f"TEST_SE_{i}",
                "cohort_id": f"COHORT_{i % 2}",
                "consent_given": "Yes",
                "education_level": "Bachelor's Degree (Completed)",
                "field_of_study": "Software Engineering",
                "technical_skills": "Git, Docker, REST APIs",
                "technical_skill_count": 3,
                "programming_languages": "Java, TypeScript",
                "programming_language_count": 2,
                "areas_of_interest": "Software Engineering",
                "problem_solving_rating": 4,
                "communication_rating": 3,
                "actual_career_outcome": "Software Engineer",
            }
        )
    return pd.DataFrame(rows)


class TestTask3OptionAPipeline(unittest.TestCase):
    def test_missing_dataset_fails_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                train_option_a_from_csv(
                    input_csv=Path(tmp) / "missing_student_data.csv",
                    output_dir=Path(tmp) / "out",
                    dataset_source="NONE",
                )

    def test_option_a_refuses_to_overwrite_option_b_directory(self) -> None:
        with self.assertRaises(ValueError):
            train_option_a_from_csv(
                input_csv=PROJECT_ROOT / "data" / "templates" / "student_survey_template.csv",
                output_dir=DEFAULT_OPTION_B_PROXY_MODEL_PATH.parent,
                dataset_source="GUARD_CHECK",
            )

    def test_validator_catches_pii_leakage_duplicates_invalid_labels_and_small_classes(self) -> None:
        df = _make_option_a_test_only_fixture()
        # Add PII column, email cell, leakage column, duplicate ID, invalid label
        bad = df.copy()
        bad["email"] = "student@example.edu"
        bad["preferred_careers"] = bad["actual_career_outcome"]
        bad.loc[0, "anonymous_record_id"] = bad.loc[1, "anonymous_record_id"]
        bad.loc[2, "actual_career_outcome"] = "Astronaut"
        rep = validate_option_a_dataset(bad)
        self.assertFalse(rep.is_valid_for_training)
        self.assertIn("email", rep.pii_columns_detected)
        self.assertGreater(rep.pii_pattern_hits, 0)
        self.assertIn("preferred_careers", rep.leakage_columns_detected)
        self.assertGreater(rep.duplicate_respondent_ids, 0)
        self.assertIn("Astronaut", rep.invalid_career_labels)

        # Missing target column rejected
        no_target = df.drop(columns=["actual_career_outcome"])
        self.assertFalse(validate_option_a_dataset(no_target).is_valid_for_training)

        # Small class count rejected (< 5)
        small = pd.concat([df.iloc[:6], df.iloc[8:10]], ignore_index=True)
        rep_small = validate_option_a_dataset(small, min_samples_per_class=5)
        self.assertFalse(rep_small.is_valid_for_training)
        self.assertIn("Software Engineer", rep_small.small_classes)

    def test_training_works_on_isolated_temp_test_fixture_without_touching_repo_models(self) -> None:
        df = _make_option_a_test_only_fixture()
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "test_only_fixture.csv"
            out_dir = Path(tmp) / "option_a_tmp"
            df.to_csv(csv_path, index=False)

            meta = train_option_a_from_csv(
                input_csv=csv_path,
                output_dir=out_dir,
                dataset_source="UNIT_TEST_FIXTURE_ONLY_NOT_REAL_STUDENTS",
                min_samples_per_class=5,
            )
            self.assertEqual(meta["mode"], "OPTION_A_STUDENT")
            self.assertFalse(meta["is_proxy_model"])
            self.assertFalse(meta["is_calibrated"])
            self.assertTrue((out_dir / "career_model.joblib").is_file())
            self.assertTrue((out_dir / "model_metadata.json").is_file())

        # Repo Option A remains strictly absent; Option B remains untouched fallback
        self.assertFalse(DEFAULT_MODEL_PATH.is_file())
        self.assertFalse(get_model_status(allow_proxy_fallback=False)["available"])
        active_path, slot = resolve_active_model_path()
        self.assertEqual(active_path, DEFAULT_OPTION_B_PROXY_MODEL_PATH)
        self.assertEqual(slot, "OPTION_B_PROXY")


if __name__ == "__main__":
    unittest.main(verbosity=2)
