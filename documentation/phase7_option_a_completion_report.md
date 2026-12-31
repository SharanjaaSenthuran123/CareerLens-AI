# Phase 7 — Task 3: Option A Student/Alumni ML Pipeline Completion Report

**Project:** CareerLens AI – Intelligent Career Prediction & Guidance Platform  
**Date (UTC):** `2026-12-31`  
**Pipeline Status:** **`INFRASTRUCTURE COMPLETE` / Genuine Training `BLOCKED` (No Real Consented Dataset Exists)**

---

## 1. What Was Built & Preserved

- **Template preserved:** `data/templates/student_survey_template.csv` (header-only, `0` fake rows, excludes PII & `preferred_careers`).
- **Consent & privacy guide created:** `documentation/phase7_option_a_data_collection_guide.md` (voluntary participation, informed consent, data minimization, withdrawal, university ethics approval requirement, anonymization, retention/deletion). **No ethical approval is claimed.**
- **Reusable validator created:** `modules/option_a_dataset_validator.py`
  - Checks required columns, forbidden PII columns, **email-pattern regex scan (fixed pandas 3 `StringDtype` compatibility during testing!)**, leakage columns (`preferred_careers`, `preferred_career_interests`), duplicate `anonymous_record_id`, consent counts, valid CareerLens labels, skill cell formats, and small-class counts.
  - **Never silently deletes records.**
- **Separate Option A training CLI created:** `scripts/train_option_a.py`
  - Requires an explicit `--input` CSV and `--source` reference.
  - Validates first via `validate_option_a_dataset()`.
  - Uses `GroupShuffleSplit` (when `cohort_id` has 2+ cohorts) or safe stratified splitting, compares 4 baselines (`DummyClassifier`, `DecisionTreeClassifier`, `RandomForestClassifier`, `LogisticRegression`) via CV Macro F1, flags severe class imbalance (`>= 4:1`), and saves artifacts strictly under `models/option_a/` (never overwriting Option B).
  - **Guard verified:** Running with a missing CSV exits cleanly with code `2`.

---

## 2. Option A Discovery & Option B Separation

- `models/career_model.joblib` remains **empty**.
- `get_model_status(allow_proxy_fallback=False)` returns `available=False`.
- `resolve_active_model_path()` checks Option A slots first, then falls back cleanly to `models/option_b_proxy/career_model.joblib` (clearly flagged `is_proxy_model=True`, `is_calibrated=False`).

---

## 3. Tests Executed (`tests/test_phase7_completion.py`)

- `test_missing_dataset_fails_cleanly`: **PASS**
- `test_validator_catches_pii_leakage_duplicates_invalid_labels_and_small_classes`: **PASS** *(caught & fixed pandas 3 `StringDtype` email regex bug!)*
- `test_training_works_on_isolated_temp_test_fixture_without_touching_repo_models`: **PASS** *(uses a clearly labelled **TEST-ONLY** fixture strictly inside `tempfile.TemporaryDirectory()`, never saved to `data/` or `models/`)*
