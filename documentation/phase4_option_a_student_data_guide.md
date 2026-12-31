# Phase 4 — Option A: True Student Career Prediction (Data Guide & Template)

**Date (UTC):** `2026-12-31`  
**Option A Status:** **`BLOCKED`** *(No legitimate, openly downloadable, real, anonymized student-assessment-to-career-outcome CSV matching CareerLens AI's 10 categories is available.)*

> This document covers **Option A only** (genuine student/alumni career outcome data). It is kept strictly separate from Option B (Stack Overflow Developer Survey proxy).

---

## 1. Investigation Summary

As verified during Phase 4 research:
- **Public university graduate tracer studies (Zenodo / Harvard Dataverse):** Real graduate outcome cohorts exist in published papers and aggregate summaries, but raw individual-level CSVs containing both student skill profiles and verified career roles are **restricted** to protect student Personally Identifiable Information (PII) under privacy laws such as GDPR/FERPA.
- **Public Kaggle student career datasets:** Inspected listings were explicitly **synthetic / fictional** (not real university observations) and were rejected.
- **UCI Student Performance:** Real student records, but target label is academic grade (`G3`), not career outcome.
- **ESCO v1.2.1 & O\*NET 31.1:** Occupational reference taxonomies, not individual student records.

**Conclusion:** To train a genuine student career-outcome model, the university/project owner must collect a **consent-based, anonymized cohort survey** from real students/alumni.

---

## 2. Consent-Based Collection Template

- **Header-only CSV template (zero fake rows):** `data/templates/student_survey_template.csv`
- **Excluded on purpose:** `preferred_careers` / `preferred_career_interests` are **never** included in ML training features to prevent target leakage.
- **No PII columns:** Never add student name, email, phone number, student ID, NIC/passport number, or home address.

### Data Dictionary (Aligned to `ASSESSMENT_FEATURE_SCHEMA`)

| Column | Type / Allowed Values | Maps to `ASSESSMENT_FEATURE_SCHEMA` | Notes |
|---|---|---|---|
| `anonymous_record_id` | Random non-reversible ID (e.g., `S0001`) | Metadata only (exclude from `X`) | Never derived from student registration number or email |
| `cohort_id` | String (e.g., `CS_2025`, `SE_2026`) | Group split column (`groups`) | Enables `GroupShuffleSplit` to prevent cohort leakage |
| `consent_given` | `Yes` / `No` | Governance filter | Retain **only** rows with explicit `Yes` |
| `education_level` | Single category matching `EDUCATION_LEVELS` | `education_level` (categorical) | e.g., `Bachelor's Degree (Completed)` |
| `field_of_study` | String | `field_of_study` (categorical) | Standardized major (e.g., `Computer Science`) |
| `technical_skills` | Semicolon- or comma-separated list | `technical_skills` (multi-label) | Skills held **before** entering the role (avoid post-outcome leakage) |
| `technical_skill_count` | Non-negative integer | `technical_skill_count` (numeric) | Count of listed technical skills |
| `programming_languages` | Semicolon- or comma-separated list | `programming_languages` (multi-label) | Languages known **before** entering the role |
| `programming_language_count` | Non-negative integer | `programming_language_count` (numeric) | Count of listed programming languages |
| `areas_of_interest` | Semicolon- or comma-separated list | `areas_of_interest` (multi-label) | Pre-outcome interests |
| `problem_solving_rating` | Integer `1`–`5` | `problem_solving_rating` (numeric) | Self-rated pre-outcome ability |
| `communication_rating` | Integer `1`–`5` | `communication_rating` (numeric) | Self-rated pre-outcome ability |
| `actual_career_outcome` | One of the 10 CareerLens categories | **Target `y`** | Verified first job/internship role entered |
| `outcome_verified_date` | `YYYY-MM` | Metadata only (exclude from `X`) | Supports optional temporal splitting |

---

## 3. Target Categories (10 CareerLens AI Categories)

Record `actual_career_outcome` using only verified outcomes matching one of:
1. `Data Scientist`
2. `Machine Learning Engineer`
3. `Computer Vision Engineer`
4. `Data Analyst`
5. `Software Engineer`
6. `Full-Stack Web Developer`
7. `Cloud / DevOps Engineer`
8. `Cybersecurity Analyst`
9. `UI/UX Designer`
10. `AI / NLP Engineer`

Exclude or keep separate any records whose role does not reliably match a category. Do **not** force unrelated roles into one of the 10 classes.

---

## 4. Privacy, Anonymization & Ethics Checklist

- [ ] Obtain **explicit informed consent** stating that anonymized responses may be used for academic ML evaluation.
- [ ] Obtain university ethics/supervisor approval if required by your department.
- [ ] Collect **no direct identifiers** (names, emails, student IDs, social links).
- [ ] Store raw collection forms outside Git (add any sensitive local CSVs to `.gitignore`; never commit raw student responses without written approval).
- [ ] Verify small-cell suppression (avoid publishing combinations that re-identify a single graduate).
- [ ] Allow participants to withdraw their anonymous record using a locally retained key held separately from the training CSV (if required by your consent form).
- [ ] Record only **pre-outcome** skills/ratings to prevent temporal/target leakage.

---

## 5. Missing-Value Handling Rules

- **Missing target (`actual_career_outcome`):** Rows with blank/null target labels must be **dropped** prior to training (never imputed or invented).
- **Missing consent (`consent_given != 'Yes'`):** Rows must be **excluded** strictly before preprocessing.
- **Missing numeric features (`technical_skill_count`, `programming_language_count`, `problem_solving_rating`, `communication_rating`):** Handled via `SimpleImputer(strategy="median")` **fit on the training split only** inside the sklearn pipeline.
- **Missing categorical features (`education_level`, `field_of_study`):** Handled via `SimpleImputer(strategy="most_frequent")` + `OneHotEncoder(handle_unknown="ignore")` **fit on the training split only**.
- **Missing multi-label lists (`technical_skills`, `programming_languages`, `areas_of_interest`):** Treated as empty token lists (`[]`) — never assume missingness implies confirmed lack of skill in interpretation.
- **All-null feature columns:** Rejected by `validate_dataset()`.

---

## 6. Minimum Readiness Threshold Before Training

- At least **2+ populated classes** (recommended **≥ 30 real records per class** for reliable stratified evaluation).
- Class distribution, missingness, and duplicates verified via:
  ```powershell
  python scripts\prepare_ml_dataset.py --input data\external\student_survey_anonymized.csv --target actual_career_outcome --report data\reference\option_a_prep_report.json
  ```
- Train strictly using `MODE = "OPTION_A_STUDENT"` in `notebooks/phase4_ml_training.ipynb` (separate from Option B).
