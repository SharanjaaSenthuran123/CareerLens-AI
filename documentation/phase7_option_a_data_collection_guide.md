# Phase 7 — Option A Student/Alumni Data Collection, Consent & Privacy Guide

**Project:** CareerLens AI – Intelligent Career Prediction & Guidance Platform  
**Status:** **`BLOCKED` (No genuine dataset collected yet — NO ethical approval claimed)**

> **Strict Integrity Statement:** This guide prepares CareerLens AI for future legitimate data collection. **Do NOT fabricate, simulate, or substitute Stack Overflow proxy data as Option A student records.**

---

## 1. Purpose of Data Collection

To train and honestly evaluate a **true student/alumni career-outcome classifier** (`OPTION_A_STUDENT`) predicting suitable CareerLens AI categories from pre-outcome university assessment inputs.

## 2. Voluntary Participation & Informed Consent

- Participation must be **strictly voluntary** with zero academic penalty for declining.
- Display a clear consent checkbox (`consent_given = Yes / No`). Only rows with explicit `Yes` are retained for training.
- Explain clearly: what fields are collected, why they are used (academic ML modeling & evaluation), that participation does not guarantee career placement, and how responses are anonymized.

## 3. Data Minimization (Required vs. Optional vs. Forbidden Fields)

Template: `data/templates/student_survey_template.csv`

| Field Category | Columns | Notes |
|---|---|---|
| **Governance** (Required) | `anonymous_record_id`, `consent_given` | Random non-reversible ID (e.g., `S0001`). Never derived from student ID. |
| **Cohort** (Optional, Recommended) | `cohort_id`, `outcome_verified_date` | Supports group/temporal splitting to prevent cohort leakage. |
| **Input Features `X`** (Required) | `education_level`, `field_of_study`, `technical_skills`, `programming_languages`, `areas_of_interest`, `problem_solving_rating`, `communication_rating` | Pre-outcome values only (collected before entering the verified role). |
| **Derived Counts** (Optional) | `technical_skill_count`, `programming_language_count` | Auto-computed if omitted by `scripts/train_option_a.py`. |
| **Target Label `y`** (Required) | `actual_career_outcome` | Must match one of the 10 CareerLens AI categories. |
| **Forbidden / Never Collect** | Names, emails, phone numbers, student registration numbers, NIC/passport numbers, home addresses, passwords, `preferred_careers` | Rejected automatically by `modules/option_a_dataset_validator.py`. |

## 4. Anonymization, Storage & Retention

- Strip any direct identifiers at export time before saving to CSV.
- Store collected CSVs **outside Git** (e.g., inside git-ignored `data/external/`).
- Restrict access solely to authorized project supervisors/researchers on encrypted university/personal storage.
- Define a clear retention window (e.g., delete raw survey exports after thesis grading/archiving) and record deletion dates.

## 5. Withdrawal Procedure

- If your consent form offers post-submission withdrawal, keep the random-ID lookup key offline and separate from the training CSV, delete the matching row upon request, and re-run validation + retraining.

## 6. University Authority Permission

- Obtain departmental supervisor or Institutional Ethics Committee approval **before** distributing any survey to students or alumni. **Do NOT claim ethical approval has been obtained until written confirmation is on file.**

## 7. Known Dataset Limitations & Potential Bias

- Self-reported skills and ratings reflect perceived ability rather than standardized exams.
- Small alumni cohorts may exhibit severe class imbalance (e.g., more Software Engineers than Computer Vision Engineers).
- `scripts/train_option_a.py` automatically reports class imbalance ratio, per-class precision/recall, Macro F1, and Weighted F1 so weak classes are never hidden.
