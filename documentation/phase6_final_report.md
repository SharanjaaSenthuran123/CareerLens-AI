# Phase 6 — Final QA, Readiness & Project Closure Report

**Project:** CareerLens AI – Intelligent Career Prediction & Guidance Platform  
**Date (UTC):** `2026-12-31`  
**Overall Project Readiness:** **`READY FOR UNIVERSITY DEMO & MANUAL BROWSER QA (Option B Proxy + Joblib) — NOT A PRODUCTION STUDENT-OUTCOME PREDICTOR`**

---

## 1. Phase 6 Scope & Defect Fixes Completed

Initial read-only audit documented in `documentation/phase6_initial_audit.md` identified 5 concrete defects, all resolved safely without altering existing trained artifacts or Phase 1–5 architecture:

| ID | File | Fix Applied | Status |
|---|---|---|---|
| **P6-D1** | `gemini/career_assistant.py` | Replaced hardcoded `"Model probability breakdown:"` in `explain_career_prediction()` with `is_calibrated` / `is_proxy_model`-aware labeling so uncalibrated Option B proxy scores are never described as career probabilities. Added prompt-injection defense + `<untrusted_cv_data>` delimiters in `answer_career_question()`. | **COMPLETED / TESTED** |
| **P6-D2** | `pages/1_Career_Assessment.py` | Passed `is_proxy_model` and `is_calibrated` flags from `prediction` to `explain_career_prediction()`. | **COMPLETED / TESTED** |
| **P6-D3** | `gemini/roadmap_ai.py` | Wrapped `cv_excerpt` inside `<untrusted_cv_data>...</untrusted_cv_data>` tags with explicit system-instruction defense against embedded prompt injections. | **COMPLETED / TESTED** |
| **P6-D4** | `pages/4_Career_Roadmap.py` | Updated `pred_summary` passed to the AI Assistant to explicitly include `is_proxy_model` and `is_calibrated`. | **COMPLETED / TESTED** |
| **P6-D5** | `app.py` | Updated Capability Card 1 text to accurately describe Option A vs. Option B separation and uncalibrated proxy disclaimers. | **COMPLETED / TESTED** |

---

## 2. Live Realistic Option B Profile Verification (Unforced)

Tested directly against `models/option_b_proxy/career_model.joblib` (`RandomForestClassifier`, `v1.0.0-proxy`, `223` features, `is_calibrated=False`, `preferred_careers` excluded):

| Input Profile | Predicted Career | Top-3 Uncalibrated Model Scores | Matched SO 2024 Tokens |
|---|---|---|---|
| Full-Stack Web (`React`, `Node.js`, `PostgreSQL`, `HTML`, `CSS`, `JavaScript`, `TypeScript`) | **Full-Stack Web Developer** | `Full-Stack` `100.0%`, `Cloud/DevOps` `0.0%`, `Cybersecurity` `0.0%` | `react`, `node.js`, `postgresql`, `html/css`, `javascript`, `typescript` (`6`) |
| Data Analyst (`Pandas`, `BigQuery`, `Snowflake`, `Excel`, `Tableau`, `SQL`, `Python`, `R`) | **Data Analyst** | `Data Analyst` `95.0%`, `Full-Stack` `5.0%`, `Cloud/DevOps` `0.0%` | `pandas`, `bigquery`, `snowflake`, `sql`, `python`, `r` (`6`) |
| Cloud / DevOps (`Docker`, `Kubernetes`, `Terraform`, `AWS`, `Ansible`, `Linux`, `Bash`, `Python`, `Go`) | **Cloud / DevOps Engineer** | `Cloud/DevOps` `100.0%`, `Cybersecurity` `0.0%`, `Data Analyst` `0.0%` | `docker`, `kubernetes`, `terraform`, `amazon web services (aws)`, `ansible`, `bash/shell (all shells)`, `python`, `go` (`8`) |
| Cybersecurity (`Cybersecurity`, `Network Security`, `Penetration Testing`, `SIEM`, `Wireshark`, `Linux`, `Python`, `Bash`) | **Cloud / DevOps Engineer** *(honest minority limitation)* | `Cloud/DevOps` `38.27%`, `Full-Stack` `37.5%`, `Data Analyst` `12.5%` | `python`, `bash/shell (all shells)` (`2`) |

> **Root-cause proof for Cybersecurity Analyst (`recall=0.03`, `F1=0.05`):** Stack Overflow 2024 survey questions lack dedicated security-tool checkboxes (`SIEM`, `Wireshark`, `Penetration Testing`, `Network Security`), so only general scripting languages (`python`, `bash/shell (all shells)`) activate in the 223-feature vector.

---

## 3. Automated Verification Results

| Suite | Result |
|---|---|
| `python -m unittest discover -s tests` (Phase 3 + Phase 4 ML + Phase 4 Option A/B/ONNX + Phase 5 + Phase 6 QA + **CV Validation**) | **64 / 64 PASS** (`14.726s`) |
| `scripts/validate_phase2_datasets.py` | **17 / 17 PASS** |
| `scratch/test_bugfixes.py` | **17 / 17 PASS** |
| `python -m py_compile` (modified files + `tests/test_phase6_qa.py`) | **PASS (`0` errors)** |
| `AppTest` end-to-end manual-readiness suite (`app.py` + all 4 pages + missing model) | **6 / 6 PASS (`0` exceptions)** |
| `scripts/export_option_b_onnx.py` guard check | **PASS (clean exit `2`, artifacts preserved)** |
| `pytest` | **NOT INSTALLED** (stdlib `unittest` used instead) |
| Live manual browser click-through | **PENDING** (see `documentation/phase6_manual_browser_testing.md`) |

---

## 4. CV Document Validation Fix (Post-Audit Update)

Added conservative, generalizable, content-based CV/resume detection (`validate_cv_document()` + `CVValidationResult`) in `modules/cv_analyzer.py` and gated CV skill display/session updates in `pages/2_CV_Analysis.py`:

- **Positive indicators (line-anchored headings & structured patterns):** explicit CV/Resume title (`+3`), contact patterns (`+2` each, capped at `+4`: email, phone, profile link), section headings (`Education`, `Skills`, `Experience`, `Projects`, `Summary`/`Objective` `+2`; `Certifications`, `Supporting` `+1`), and degree/date-range cues (`+1` each). Tolerates decorative Markdown/banner borders (`***`, `##`, `===`, `|`).
- **Negative indicators:** `Introduction`+`Conclusion` pair (`-4`), report/assignment/thesis keywords (`-4`), `Abstract`/`Literature Review`/`Methodology`/`Table of Contents`/submission metadata/DOI (`-3`), citation density (`-3`), and invoice/billing markers (`-6`).
- **Decision rule:** Requires `score >= 5` AND at least `2` distinct positive indicator categories — single generic words (`"skills"`, `"communication"`, `"teamwork"`, `"education"`) cannot pass, and no filename hardcoding is used.
- **UI behaviour:** Rejected documents show `"This document does not appear to be a CV or Resume. Please upload a valid CV."`, hide CV skill extraction, explain detected indicators, preserve any prior valid CV in session, and allow immediate retry.
- **Tests:** `tests/test_cv_validation.py` (`10 / 10 PASS`), covering experienced CV, student CV without work experience, unusually formatted CV, MIS mini-report, research paper, generic skills prose, invoice PDF, empty/invalid PDFs, neutral/misleading filename invariance, and `pages/2_CV_Analysis.py` session preservation.
- **Limitation:** Heuristic content validation may still flag extremely terse/minimal image-only CVs lacking headings/contact text or heavily unconventional creative portfolios.

---

## 5. Honest Project Status Summary

- **Option B Proxy Model (Joblib):** **COMPLETED & TESTED** (`RandomForestClassifier`, `v1.0.0-proxy`, `4/10` classes, `CV Macro F1 = 0.4734 ± 0.0092`, `Test Macro F1 = 0.4764`, `is_calibrated=False`).
- **Option A Student Outcome Model:** **BLOCKED** (no genuine consent-based student/alumni dataset available; `models/career_model.joblib` empty).
- **ONNX Export & Parity:** **PENDING / BLOCKED** (`onnxruntime 1.32.0` installed; `skl2onnx` / `onnx` / `onnxmltools` missing; `onnx_parity_verified=false`).
- **Tesseract OCR (Windows):** **OPTIONAL / NOT INSTALLED** (text-selectable PDFs work via PyMuPDF).
- **Security & Git Hygiene:** Verified clean; `.env`, `data/external/`, and `models/option_b_proxy/career_model.joblib` remain git-ignored; zero commits or pushes performed.
