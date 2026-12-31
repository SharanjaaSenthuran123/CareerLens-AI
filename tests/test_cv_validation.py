"""Automated tests for conservative multi-indicator CV / Resume document validation."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import pymupdf

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from modules.cv_analyzer import (
    INVALID_CV_WARNING,
    analyze_cv,
    validate_cv_document,
)


def _make_pdf(text: str) -> bytes:
    """Create a real in-memory text-selectable PDF for testing."""
    doc = pymupdf.open()
    page = doc.new_page()
    if text:
        page.insert_text((50, 60), text, fontsize=10)
    data = doc.tobytes()
    doc.close()
    return data


EXPERIENCED_CV = """CURRICULUM VITAE
Amara Perera
amara.perera@example.com | +94 77 456 7890 | linkedin.com/in/amaraperera | github.com/amaraperera

Professional Summary
Senior software engineer with 6 years of experience building scalable cloud APIs and data pipelines.

Work Experience
Senior Software Engineer — LankaTech Systems (2022 - Present)
- Designed FastAPI microservices deployed on AWS and Kubernetes.
- Mentored junior developers and improved CI/CD deployment speed.

Software Engineer — Colombo Digital (2019 - 2022)
- Built React and PostgreSQL web applications for enterprise clients.

Education
B.Sc. (Hons) in Computer Science, University of Colombo (2015 - 2019)

Technical Skills
Python, SQL, FastAPI, React, PostgreSQL, Docker, Kubernetes, AWS, Git

Certifications
AWS Certified Solutions Architect

Referees
Available upon request.
"""

STUDENT_CV_NO_EXPERIENCE = """Kasun Silva
kasun.silva@university.edu | +94 71 234 5678 | github.com/kasunsilva

Career Objective
Motivated final-year Computer Science undergraduate seeking a Data Analyst internship.

Education
B.Sc. in Computer Science (Undergraduate), University of Moratuwa (2023 - 2027)
CGPA: 3.65 / 4.00

Technical Skills
Python, SQL, Pandas, NumPy, Tableau, Excel, Git, Machine Learning

Academic Projects
Student Performance Dashboard (2025)
- Built an interactive Plotly dashboard analysing anonymized course metrics.
Movie Recommendation Prototype (2024)
- Implemented cosine similarity recommendations using Python and Scikit-learn.

Languages
English, Sinhala, Tamil
"""

UNUSUAL_FORMAT_CV = """| MAYA FERNANDO |
maya.f@domain.org  //  (555) 234-5678  //  gitlab.com/mayafernando

*** CORE COMPETENCIES ***
• TypeScript, Node.js, React, PostgreSQL, Docker, Linux, REST APIs

*** SELECTED PROJECTS ***
• Inventory Tracker App (2024 - 2025) — full-stack React + Node.js build
• Automated Log Parser (2023 - 2024) — Python CLI utility

*** ACADEMIC BACKGROUND ***
• Bachelor of Software Engineering, SLIIT (2021 - 2025)
"""

MIS_MINI_REPORT = """Management Information Systems — Mini Report
Submitted by: Student Name (Student ID: IT2023001)
Submitted to: Lecturer Dr. A. Fernando
Module Code: IT3040 | Semester 2

Table of Contents
1. Introduction
2. Problem Statement
3. Findings and Analysis
4. Conclusion and Recommendations

1. Introduction
This mini-report examines how modern organizations adopt Management Information Systems
to support decision-making, strengthen communication, and encourage teamwork across departments.
Strong education and digital skills play an important role in employee adoption.

2. Problem Statement
Legacy spreadsheets create data silos and reduce visibility for managers.

3. Findings and Analysis
Survey participants highlighted communication, teamwork, problem solving, and basic SQL
training as key factors for successful ERP adoption.

4. Conclusion and Recommendations
Management should invest in continuous education and collaborative workflows.
"""

RESEARCH_PAPER = """Deep Learning Approaches for Urban Traffic Forecasting
Author A, Author B (author@university.edu)

Abstract
This paper evaluates temporal graph networks for short-term traffic prediction [1], [2].
Keywords: deep learning, traffic forecasting, time series

1. Introduction
Urban congestion motivates accurate forecasting models (Smith et al., 2021).

2. Literature Review
Prior studies explore LSTM and Transformer baselines [3], [4], [5].

3. Methodology
Experiments evaluate RMSE and MAE across two municipal datasets.

4. Conclusion
Graph attention improves peak-hour forecasting accuracy (Lee, 2023).

References
[1] Smith et al., 2021. doi:10.1000/xyz123
"""

GENERIC_SKILLS_ONLY = """Our Team Values and Candidate Expectations
We believe strong communication, teamwork, analytical thinking, and continuous education
are essential in today's workplace. Important skills include Python, SQL, Excel,
leadership, creativity, and adaptability. Everyone should keep learning new skills
every semester to stay competitive in the modern economy.
"""

INVOICE_TEXT = """TAX INVOICE
Invoice No: INV-2026-0042
Bill To: Acme Solutions Ltd
Ship To: Colombo 03
Payment Terms: Net 30
Subtotal: $1,200.00
VAT (15%): $180.00
Total Due: $1,380.00
Unit Price: $600.00 | Qty: 2
Contact: billing@vendor.example
"""


class TestCVDocumentValidation(unittest.TestCase):
    def test_genuine_experienced_professional_cv_accepted(self) -> None:
        res, _, _ = analyze_cv(_make_pdf(EXPERIENCED_CV), "experienced_profile.pdf")
        self.assertTrue(res.success)
        self.assertIsNotNone(res.validation)
        self.assertTrue(res.validation.is_valid_cv, res.validation)
        self.assertEqual(res.validation.confidence, "high")

    def test_student_cv_without_work_experience_accepted(self) -> None:
        res, _, _ = analyze_cv(_make_pdf(STUDENT_CV_NO_EXPERIENCE), "fresh_grad.pdf")
        self.assertTrue(res.success)
        self.assertIsNotNone(res.validation)
        self.assertTrue(res.validation.is_valid_cv, res.validation)
        self.assertGreaterEqual(res.validation.score, res.validation.threshold)

    def test_unusually_formatted_cv_accepted(self) -> None:
        res, _, _ = analyze_cv(_make_pdf(UNUSUAL_FORMAT_CV), "modern_layout.pdf")
        self.assertTrue(res.success)
        self.assertIsNotNone(res.validation)
        self.assertTrue(res.validation.is_valid_cv, res.validation)

    def test_mis_academic_mini_report_rejected(self) -> None:
        # Use a completely neutral filename to confirm NO filename hardcoding is used.
        res, _, _ = analyze_cv(_make_pdf(MIS_MINI_REPORT), "upload_001.pdf")
        self.assertTrue(res.success)
        self.assertIsNotNone(res.validation)
        self.assertFalse(res.validation.is_valid_cv, res.validation)
        self.assertEqual(res.validation.reason, INVALID_CV_WARNING)
        self.assertTrue(len(res.validation.negative_signals) >= 2)

    def test_research_paper_rejected(self) -> None:
        res, _, _ = analyze_cv(_make_pdf(RESEARCH_PAPER), "document_2.pdf")
        self.assertTrue(res.success)
        self.assertIsNotNone(res.validation)
        self.assertFalse(res.validation.is_valid_cv, res.validation)
        self.assertEqual(res.validation.reason, INVALID_CV_WARNING)

    def test_generic_skills_without_resume_structure_rejected(self) -> None:
        val = validate_cv_document(GENERIC_SKILLS_ONLY)
        self.assertFalse(val.is_valid_cv, val)
        self.assertEqual(val.reason, INVALID_CV_WARNING)

        # Single generic keyword lines alone must never pass.
        for single_word in ("Skills", "Communication", "Teamwork", "Education"):
            self.assertFalse(validate_cv_document(single_word).is_valid_cv)

    def test_invoice_pdf_rejected(self) -> None:
        res, _, _ = analyze_cv(_make_pdf(INVOICE_TEXT), "doc_3.pdf")
        self.assertTrue(res.success)
        self.assertIsNotNone(res.validation)
        self.assertFalse(res.validation.is_valid_cv, res.validation)

    def test_empty_and_invalid_pdf_rejected(self) -> None:
        r_empty, _, _ = analyze_cv(_make_pdf(""), "blank.pdf")
        self.assertFalse(r_empty.success)

        r_invalid, _, _ = analyze_cv(b"not a real pdf binary", "broken.pdf")
        self.assertFalse(r_invalid.success)
        self.assertTrue(r_invalid.error)

    def test_no_hardcoded_filename_bias_on_valid_cv(self) -> None:
        # Even if a genuine CV has a weird filename like 'mis_report_final.pdf', content wins.
        res, _, _ = analyze_cv(_make_pdf(STUDENT_CV_NO_EXPERIENCE), "mis_report_final.pdf")
        self.assertTrue(res.success)
        self.assertTrue(res.validation.is_valid_cv)

    def test_page2_rejects_non_cv_and_preserves_prior_valid_cv(self) -> None:
        from unittest.mock import patch
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "cv_page_test_mod", PROJECT_ROOT / "pages" / "2_CV_Analysis.py"
        )
        page_mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(page_mod)

        prior_cv = {
            "signature": "valid.pdf:aaaa",
            "filename": "valid.pdf",
            "file_type": ".pdf",
            "success": True,
            "is_valid_cv": True,
            "page_count": 1,
            "word_count": 80,
            "char_count": 500,
            "used_ocr": False,
            "is_scanned_pdf": False,
            "raw_text": STUDENT_CV_NO_EXPERIENCE,
            "cleaned_text": STUDENT_CV_NO_EXPERIENCE,
        }
        fake_state = {"cv_analysis": dict(prior_cv), "cv_skills": ["Python", "SQL"]}
        warnings_shown: list[str] = []

        class FakeUpload:
            name = "upload_001.pdf"

            def __init__(self, data: bytes) -> None:
                self._data = data

            def getvalue(self) -> bytes:
                return self._data

        class DummyCtx:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def metric(self, *args, **kwargs):
                return None

        upload = FakeUpload(_make_pdf(MIS_MINI_REPORT))
        with patch.object(page_mod.st, "session_state", fake_state), \
             patch.object(page_mod.st, "set_page_config"), \
             patch.object(page_mod.st, "markdown"), \
             patch.object(page_mod.st, "info"), \
             patch.object(page_mod.st, "success"), \
             patch.object(page_mod.st, "error"), \
             patch.object(page_mod.st, "caption"), \
             patch.object(page_mod.st, "write"), \
             patch.object(page_mod.st, "text"), \
             patch.object(page_mod.st, "download_button"), \
             patch.object(page_mod.st, "page_link"), \
             patch.object(page_mod.st, "columns", side_effect=lambda n: [DummyCtx() for _ in range(n)]), \
             patch.object(page_mod.st, "expander", side_effect=lambda *a, **kw: DummyCtx()), \
             patch.object(page_mod.st, "spinner", side_effect=lambda *a, **kw: DummyCtx()), \
             patch.object(page_mod.st, "file_uploader", return_value=upload), \
             patch.object(page_mod.st, "checkbox", return_value=False), \
             patch.object(page_mod.st, "text_area", return_value=STUDENT_CV_NO_EXPERIENCE), \
             patch.object(page_mod.st, "metric"), \
             patch.object(page_mod.st, "warning", side_effect=lambda msg: warnings_shown.append(str(msg))):
            page_mod.main()

        self.assertIn(INVALID_CV_WARNING, warnings_shown)
        self.assertEqual(fake_state["cv_analysis"]["filename"], "valid.pdf")
        self.assertTrue(fake_state["last_cv_upload_result"]["is_valid_cv"] is False)


if __name__ == "__main__":
    unittest.main(verbosity=2)
