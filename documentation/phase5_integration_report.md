# Phase 5 — Website Integration, Discovery Fix & Manual-Test Readiness Report

**Project:** CareerLens AI – Intelligent Career Prediction & Guidance Platform  
**Date (UTC):** `2026-12-31`

---

## 1. Option B Proxy Model Discovery & Feature Adapter Fix

Previously, the app only checked `models/career_model.joblib` (the Option A student-outcome slot) and displayed `"No Trained ML Model Available Yet"`. This is now resolved while preserving strict Option A vs. Option B separation:

| File | Key Update |
|---|---|
| `modules/career_predictor.py` | Added `DEFAULT_OPTION_A_MODEL_PATH`, `DEFAULT_OPTION_B_PROXY_MODEL_PATH`, `resolve_active_model_path()`, exact SO 2024 `ASSESSMENT_TO_SO_EDLEVEL` & `SKILL_TO_SO_PROXY_ALIASES`, and `map_assessment_to_proxy_features()`. Auto-discovers `models/option_b_proxy/career_model.joblib` when `path=None` (explicit missing paths still return `available=False` with zero fallback). Added `is_proxy_model`, `model_version`, `model_path`, and `matched_feature_tokens` to `PredictionResult`. |
| `modules/cv_analyzer.py` | Enforced `MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024` (10 MB) inside `validate_uploaded_file()`. |
| `app.py` | Sidebar displays `🟢 ML Model: Ready (Option B Proxy)`. Live ML status card displays `RandomForestClassifier · 4 of 10 classes`, purple badge `Option B Proxy (JOBLIB v1.0.0-proxy)`, and an info banner documenting ODbL practicing-developer provenance and `is_calibrated=False`. |
| `pages/1_Career_Assessment.py` | Added opt-in **Review Skills Detected from Your Uploaded CV** expander, proxy prediction banner, practicing-developer & `is_calibrated=False` disclaimers, matched technology token readout, Phase 3 ESCO/O*NET supporting reference section for all 10 categories, and expanded `ML Model Readiness Details`. |
| `pages/2_CV_Analysis.py` | Clarified that detected CV skills are keyword matches (not verified experience) and added links to Career Assessment & Skill Gap Analysis. |
| `pages/3_Skill_Gap_Analysis.py` | Preserved dual-tab Phase 3 ESCO v1.2.1 / O*NET 31.1 integration and curated checklist view unchanged. |
| `pages/4_Career_Roadmap.py` | Added 4th session context indicator (`Proxy ML: <career>`) and updated `default_career` priority: `skill_gap` → verified `ml_prediction.predicted_career` → `preferred_careers[0]` → first catalog option. |
| `scripts/export_option_b_onnx.py` | Non-destructive ONNX export & parity verification script (exits cleanly with code `2` when `skl2onnx` is absent). |
| `.gitignore` | Ignored `.env`, `data/external/` (159.5 MB CSV), and `models/option_b_proxy/career_model.joblib` (136 MB artifact). |

---

## 2. Prediction Quality Audit (Honest Review of `n = 4,047` Test Split)

- **Class imbalance dominates raw accuracy:** `Full-Stack Web Developer` is **`87.80%`** of the prepared subset (`n=17,764 / 20,233`), so `DummyClassifier` hits **`87.79%` accuracy** while achieving only **`0.2338` Macro F1**. Accuracy alone was **not** used to select the model.
- **Model selection:** `RandomForestClassifier` was selected strictly by **5-fold Stratified CV Macro F1 (`0.4734 ± 0.0092`)**, scoring `Test Macro F1 = 0.4764`, `Weighted F1 = 0.8818`, `Test Acc = 0.9054`, and `Top-3 = 0.9916`.
- **Weakest class — `Cybersecurity Analyst` (`F1 = 0.05`, `precision = 0.33`, `recall = 0.03`, `support = 70`):** Only `2/70` test instances were recalled because general tech-stack checkboxes overlap heavily with web/cloud stacks without security-specific features.
- **Moderate minority classes:** `Cloud / DevOps Engineer` (`F1 = 0.42`, `precision = 0.79`, `recall = 0.29`, `support = 323`) and `Data Analyst` (`F1 = 0.48`, `precision = 0.73`, `recall = 0.36`, `support = 101`).
- **Top-3 accuracy caution:** High Top-3 accuracy (`0.9916`) reflects a **4-class** problem dominated by one class (even `DummyClassifier` scores `0.9202` Top-3).
- **Calibration & scope:** Outputs are **uncalibrated model scores (`is_calibrated=False`)** derived from practicing developers — **never** calibrated job-suitability probabilities or verified university student career predictions.

---

## 3. Manual-Test Readiness vs. Live Browser Testing

- **Automated `AppTest` verification executed:** **PASS (`5/5` views, `0` exceptions)** covering Home (`app.py`), submitted Career Assessment with real proxy inference & disclaimers, CV Analysis with skill extraction & 10 MB guard, Skill Gap Analysis, Career Roadmap (`Proxy ML` context card), and isolated missing-model fallback.
- **Live interactive browser testing:** **NOT performed by the agent** (manual verification in your local browser is recommended after starting `python -m streamlit run app.py`).

---

## 4. Final Regression Test Counts

| Suite | Result |
|---|---|
| `scripts/validate_phase2_datasets.py` | **17 / 17 PASS** |
| `tests/test_phase3_integration.py` | **18 / 18 PASS** |
| `tests/test_phase4_ml.py` | **10 / 10 PASS** |
| `tests/test_phase4_option_ab_onnx.py` | **9 / 9 PASS** |
| `tests/test_phase5_integration.py` | **7 / 7 PASS** |
| `scratch/test_bugfixes.py` | **17 / 17 PASS** |
| `python -m py_compile` (all core modules, pages, scripts, tests) | **PASS (`0` errors)** |
| `scripts/export_option_b_onnx.py` guard test | **PASS (exit `2`, no artifact mutated)** |
| End-to-end `AppTest` manual-readiness suite | **6 / 6 PASS (`0` exceptions)** |
