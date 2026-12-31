# Phase 7 — Option A Student Model Readiness Report

**Project:** CareerLens AI – Intelligent Career Prediction & Guidance Platform  
**Date (UTC):** `2026-12-31`  
**Status:** **`BLOCKED` (No Genuine Consent-Based University Student/Alumni Dataset Exists)**

---

## 1. Repository Verification

- **Header-only template:** `data/templates/student_survey_template.csv` (`0` data rows, zero fake records, excludes PII and `preferred_careers` / `preferred_career_interests`).
- **Privacy & missing-value guide:** `documentation/phase4_option_a_student_data_guide.md` (complete).
- **Default Option A slot:** `models/career_model.joblib` — **EMPTY** (strictly separated from Option B proxy at `models/option_b_proxy/career_model.joblib`).
- **Validation & training readiness:** `modules/career_predictor.py` (`ASSESSMENT_FEATURE_SCHEMA`, `validate_dataset()`, `split_dataset_safely()` with `GroupShuffleSplit`) and `notebooks/phase4_ml_training.ipynb` (`MODE = 'OPTION_A_STUDENT'`) are ready.

---

## 2. Why Option A Remains Blocked

- No legitimate, openly downloadable, anonymized student-assessment-to-career-outcome CSV matching CareerLens AI's 10 categories is available.
- Stack Overflow 2024 Developer Survey (Option B) represents practicing professionals and must **never** be substituted as student career-outcome data.
- No synthetic student records or fake labels were fabricated.

---

## 3. Minimum Readiness Requirements to Unblock Option A

1. Obtain informed consent and departmental/ethics approval (if required) before collecting responses.
2. Record anonymized entries strictly matching `data/templates/student_survey_template.csv` (no names, emails, student IDs, or `preferred_careers` in `X`).
3. Collect at least **2+ populated classes** (recommended **≥ 30 real records per class** for reliable stratified evaluation).
4. Validate via `scripts/prepare_ml_dataset.py`, then train strictly with `MODE = 'OPTION_A_STUDENT'` into `models/option_a/`.
