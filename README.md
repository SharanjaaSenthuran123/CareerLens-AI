# CareerLens-AI
AI-Powered Career Prediction and Guidance System


---

# CareerLens AI – Intelligent Career Prediction & Guidance Platform

**Tagline:** *Discover Your Potential. Shape Your Future.*

## Project Overview

CareerLens AI is a modular Python and Streamlit university application designed to support students exploring computing and technology careers. It combines structured career assessment, a scikit-learn machine learning pipeline, Computer Vision / OCR CV parsing, transparent NLP skill-gap matching, and Google Gemini guidance inside a unified dashboard.

## Problem Statement

Students frequently struggle to evaluate how their current academic background, technical skills, and CV experience align with target career paths—and how to turn identified skill gaps into a realistic learning plan. Existing tools are often fragmented, opaque, or rely on generic advice disconnected from the student's actual profile.

## Project Objectives

- Provide a structured career assessment form validated and prepared for ML classification.
- Extract and clean text from PDF, JPG, JPEG, and PNG resumes using PyMuPDF, OpenCV, and pytesseract.
- Perform transparent, explainable skill normalization and gap comparison against reference career profiles.
- Implement a reusable scikit-learn ML module (`RandomForestClassifier` with optional `DecisionTreeClassifier` comparison) kept strictly separate from generative AI explanations.
- Integrate the official Google Gemini SDK (`google-genai`) for explanations, skill-gap advice, personalized roadmaps, and Q&A without hardcoding keys or assuming unverified model names.
- Handle missing optional components (trained ML model, Tesseract OCR, Gemini API key) gracefully without fabricating outputs.

## Main Features

1. **Dashboard Home (`app.py`):** Modern navy, royal blue, and purple AI SaaS interface with live readiness status for ML, OCR, and Gemini.
2. **Career Assessment (`pages/1_Career_Assessment.py`):** Collects education level, field of study, technical skills, programming languages, areas of interest, problem-solving/communication ratings, and preferred careers, with input validation and ML prediction readiness checks.
3. **CV Analysis (`pages/2_CV_Analysis.py`):** Validates PDF/JPG/JPEG/PNG uploads, extracts selectable PDF text with PyMuPDF, detects scanned PDFs, preprocesses images with OpenCV, runs pytesseract OCR when Tesseract is available, previews cleaned text, and detects skills.
4. **Skill Gap Analysis (`pages/3_Skill_Gap_Analysis.py`):** Combines assessment, CV, and manual skills, normalizes aliases, compares against curated reference career checklists with interactive Plotly charts, and provides rule-based + optional Gemini recommendations.
5. **Personalised Career Roadmap (`pages/4_Career_Roadmap.py`):** Uses Google Gemini and session context to generate structured short-, medium-, and long-term goals, recommended technologies, project ideas, milestones, skill recommendations, and interactive Q&A.

## Technology Stack

- **Frontend / Web App:** Streamlit, Custom CSS, Plotly, Matplotlib
- **Data & ML:** Pandas, NumPy, scikit-learn, Joblib
- **Computer Vision & Document Parsing:** PyMuPDF (`pymupdf`), OpenCV (`opencv-python`), Pillow, pytesseract
- **Generative AI:** Google Gemini via official `google-genai` SDK
- **Configuration:** `python-dotenv`

## System Architecture

```text
Streamlit UI (app.py + pages/)
   ├── Career Assessment  ──► modules/career_predictor.py  ──► models/career_model.joblib
   ├── CV Analysis        ──► modules/cv_analyzer.py       ──► PyMuPDF / OpenCV / Tesseract
   ├── Skill Gap Analysis ──► modules/skill_matcher.py     ──► Taxonomy & Reference Profiles
   └── Career Roadmap     ──► gemini/roadmap_ai.py         ──► gemini/gemini_client.py (google-genai)
                          └── gemini/career_assistant.py
```

ML classification and Gemini-generated explanations are intentionally separated: Gemini explains results and offers guidance, while career prediction relies strictly on a trained scikit-learn classifier saved via Joblib.

## Project Folder Structure

```text
CareerLens-AI/
│
├── app.py
├── requirements.txt
├── README.md
├── .gitignore
├── .env.example
│
├── data/
│   └── README.md
│
├── models/
│   └── README.md
│
├── notebooks/
│   └── README.md
│
├── modules/
│   ├── __init__.py
│   ├── career_predictor.py
│   ├── cv_analyzer.py
│   └── skill_matcher.py
│
├── gemini/
│   ├── __init__.py
│   ├── gemini_client.py
│   ├── career_assistant.py
│   └── roadmap_ai.py
│
├── pages/
│   ├── 1_Career_Assessment.py
│   ├── 2_CV_Analysis.py
│   ├── 3_Skill_Gap_Analysis.py
│   └── 4_Career_Roadmap.py
│
└── assets/
    ├── README.md
    └── styles.css
```

## Installation Instructions

### 1. Python Environment Setup (Windows PowerShell)

Use Python 3.11 or later. From inside the `CareerLens-AI` repository folder:

```powershell
python --version
python -m venv venv
.\venv\Scripts\Activate.ps1
```

If PowerShell blocks script execution, run:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

### 2. Dependency Installation

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 3. Optional: Tesseract OCR Installation (Windows)

`pytesseract` is a Python wrapper; it requires the separate Tesseract OCR engine to read image CVs (JPG/JPEG/PNG) and scanned PDFs:

```powershell
winget install --id UB-Mannheim.TesseractOCR
```

Alternatively, install from the UB-Mannheim Windows builds page and either add `C:\Program Files\Tesseract-OCR` to your system `PATH` or set `TESSERACT_CMD` in `.env`. Text-selectable PDFs work without Tesseract via PyMuPDF.

### 4. Gemini API Configuration

Copy `.env.example` to `.env`:

```powershell
Copy-Item .env.example .env
```

Edit `.env` and supply real credentials available to your account:

```env
GEMINI_API_KEY=your_api_key_here
GEMINI_MODEL=your_available_model_name
```

Never commit `.env` to version control (it is listed in `.gitignore`).

## How to Run the Application

```powershell
.\venv\Scripts\Activate.ps1
streamlit run app.py
```

The application starts cleanly even if `GEMINI_API_KEY`, Tesseract OCR, or a trained ML model is not yet configured.

## Dataset Requirements

- Place a real, documented student career outcome dataset inside `data/` (do not confuse occupational skill matrices with labelled student outcome records).
- Document source, license, features, and target label definitions in `data/README.md`.
- Train and persist the model to `models/career_model.joblib` using `modules/career_predictor.py`.
- If synthetic data is ever used for development testing, explicitly set `is_synthetic=True` so the UI clearly labels predictions as illustrative only.

## Current Limitations

- **ML Model:** No dataset or trained model artifact (`models/career_model.joblib`) is included yet; the Career Assessment page validates and prepares inputs without fabricating predictions.
- **Tesseract OCR:** Must be installed separately on Windows for image and scanned-PDF OCR.
- **Skill Matching:** Uses a transparent, curated taxonomy and reference role checklists; uncommon or domain-specific skills outside the taxonomy should be added manually.
- **Gemini AI:** Requires a valid `GEMINI_API_KEY` and an accessible `GEMINI_MODEL` in `.env`.


---

## Official Occupational Reference Integration (Phase 2 & Phase 3)

The **Skill Gap Analysis** page (`pages/3_Skill_Gap_Analysis.py`) now integrates official occupational reference profiles from **ESCO v1.2.1** and **O\*NET 31.1** alongside the existing curated checklist view:

- **Deduplication:** Category profiles deduplicate strictly on `(careerlens_category, source_system, skill_id)` (`4,972` raw unified rows → `4,568` unique category-source-skill entries), preserving all contributing occupation IDs, mapping types, and confidence levels.
- **Source Separation:** ESCO (`essential`/`optional`) and O\*NET (`IM` 1–5, `LV` 0–7, `Hot Technology`) metrics remain distinct with no fabricated composite probabilities.
- **Modules:** `modules/occupational_data_loader.py`, `modules/skill_normalizer.py`, `modules/occupational_profiles.py`.
- **Documentation & Validation:** See `documentation/phase2_dataset_report.md`, `documentation/phase2_final_audit.md`, `documentation/phase2_final_validation.md`, and `documentation/phase3_implementation_report.md`.
- **Tests:** Run `python tests/test_phase3_integration.py` inside the activated virtual environment.

### Data Attribution Notices

- **ESCO:** *This service uses the ESCO classification of the European Commission.* (Reused under Commission Decision 2011/833/EU; filtered and mapped to CareerLens AI categories.)
- **O\*NET 31.1:** This project includes information from the O\*NET 31.1 Database by the U.S. Department of Labor, Employment and Training Administration (USDOL/ETA). Used under the CC BY 4.0 license (https://creativecommons.org/licenses/by/4.0/). O\*NET® is a trademark of USDOL/ETA. CareerLens AI has modified all or some of this information. USDOL/ETA has not approved, endorsed, or tested these modifications.


---

## Machine Learning Career Prediction Status (Phase 4)

- **ML Infrastructure:** Extended in `modules/career_predictor.py` with a formal `ASSESSMENT_FEATURE_SCHEMA`, `MultiLabelListEncoder`, leakage guards, stratified/group-aware splitting, 5 candidate algorithms (`DummyClassifier`, `DecisionTreeClassifier`, `RandomForestClassifier`, `LogisticRegression`, `SVC`), secret-free `model_metadata.json` validation, `mtime`-cached loading, and honest score/calibration labelling.
- **Dataset Preparation CLI:** `scripts/prepare_ml_dataset.py` (inspect, deduplicate, remove leakage columns, apply explicit reviewed label mappings).
- **Current Training Status:** **Not trained / blocked** — no verified real student-outcome dataset is currently present in `data/`, and Windows Application Control blocks specific `scikit-learn` C-extension DLLs locally. No synthetic student data or fake model artifacts are included.
- **Assessment Fallback:** When no trained model exists, `pages/1_Career_Assessment.py` clearly reports ML unavailability and displays Phase 3 official ESCO/O\*NET skill-overlap counts as a **separate** reference (never labelled as ML predictions).
- **Phase 4 Documentation:** `documentation/phase4_dataset_feasibility.md`, `documentation/phase4_model_evaluation.md`, and `documentation/phase4_implementation_report.md`.
- **Tests:** Run `python tests/test_phase4_ml.py` inside the activated `venv`.
- **Windows Run Command:** If `streamlit.exe` is blocked by Application Control, run `python -m streamlit run app.py`.


---

## Phase 5 Status: Option B Proxy ML Training, Discovery Fix & Final Closure

- **Option A (True Student Career Outcomes):** **BLOCKED** — awaiting consent-based anonymized university student/alumni survey data (`data/templates/student_survey_template.csv`). Default `models/career_model.joblib` slot remains strictly empty with zero fake data.
- **Option B (Stack Overflow 2024 Developer Survey Proxy, ODbL):** **COMPLETE** — official CSV (`65,437` rows, SHA-256 verified) inspected and prepared (`20,233` rows, `4/10` approved proxy classes) via `scripts/prepare_stackoverflow_proxy.py`. Clearly labelled as a **practicing-developer proxy**, NOT student outcomes.
- **5-Algorithm Evaluation (`scripts/train_option_b_proxy.py`):** 5-fold Stratified CV + untouched `20%` test split (`n=4,047`, `223` features). Selected **`RandomForestClassifier`** (`CV Macro F1 = 0.4734 ± 0.0092`, `Test Acc = 0.9054`, `Test Macro F1 = 0.4764`, `Top-3 = 0.9916`; weak minority recall on `Cybersecurity Analyst`, `F1=0.05`). Artifacts saved separately under `models/option_b_proxy/` (large `.joblib` git-ignored).
- **Live Model Discovery & Adapter:** `modules/career_predictor.py` resolves Option A slots first and then discovers `models/option_b_proxy/career_model.joblib` (`v1.0.0-proxy`), transparently mapping Career Assessment education & skills into the 223-feature SO 2024 schema while excluding `preferred_careers` and displaying `is_calibrated=False` proxy disclaimers.
- **ONNX Export:** **PENDING** (`onnxruntime 1.32.0` installed; `skl2onnx` / `onnx` / `onnxmltools` not installed locally — `onnx_parity_verified = false`). Ready-to-run script: `scripts/export_option_b_onnx.py` (Colab Cell 8 also ready); Joblib pipeline remains active.
- **Phase 5 Polish:** 10 MB CV upload size limit, opt-in CV→Assessment skill review, proxy-model badges & disclaimers, Roadmap `Proxy ML` context indicator, and `.gitignore` exclusions for >100 MB raw/model files.
- **Phase 4 & 5 Reports:** See `documentation/phase4_final_completion_report.md` and `documentation/phase5_*_report.md`.
- **Tests:** Phase 2 (`17/17`), Phase 3 (`18/18`), Phase 4 ML (`10/10`), Phase 4 Option A/B/ONNX (`9/9`), Phase 5 (`7/7`), **Phase 6 QA (`10/10`)**, `unittest discover` (`54/54`), bugfix regression (`17/17`), `AppTest` manual-readiness (`6/6`). *(Note: repository uses Python stdlib `unittest`; `pytest` is not installed.)*


---

## Phase 6: Final QA, Security Hardening & Readiness Summary

- **Audit & Defect Fixes:** Completed initial read-only audit (`documentation/phase6_initial_audit.md`) and fixed all 5 identified defects:
  1. `explain_career_prediction()` in `gemini/career_assistant.py` now labels uncalibrated Option B proxy scores accurately instead of calling them probabilities.
  2. `pages/1_Career_Assessment.py` passes `is_proxy_model` and `is_calibrated` to Gemini explanations.
  3. `gemini/roadmap_ai.py` and `gemini/career_assistant.py` wrap uploaded CV text inside `<untrusted_cv_data>` delimiters with prompt-injection defense instructions.
  4. `pages/4_Career_Roadmap.py` includes `is_proxy_model` and `is_calibrated` in the assistant's `pred_summary`.
  5. `app.py` Capability Card 1 reflects accurate Option A vs. Option B separation.
- **Model Scope & Honest Limitations:**
  - **Option B (`models/option_b_proxy/career_model.joblib`, `v1.0.0-proxy`):** Stack Overflow 2024 **practicing-developer proxy** (`4/10` classes supported: `Full-Stack Web Developer`, `Cloud / DevOps Engineer`, `Data Analyst`, `Cybersecurity Analyst`). Outputs are **uncalibrated scores (`is_calibrated=False`)**, NOT career probabilities or university student outcomes. Realistic Cybersecurity test profile matched only `python` & `bash/shell (all shells)` because SO 2024 lacks security-tool checkboxes (`SIEM`, `Wireshark`, `Penetration Testing`, `Network Security`).
  - **Option A (`models/career_model.joblib`):** **BLOCKED** pending genuine consent-based anonymized university student/alumni data (`data/templates/student_survey_template.csv`).
  - **ONNX:** **PENDING / BLOCKED** (`onnxruntime 1.32.0` installed; `skl2onnx` / `onnx` / `onnxmltools` missing; `onnx_parity_verified=false`). Export script ready: `scripts/export_option_b_onnx.py`.
- **Privacy & Security Notes:** `.env`, `GEMINI_API_KEY`, `venv/`, `data/external/` (`159.5` MB raw CSV), and `models/option_b_proxy/career_model.joblib` (`136` MB artifact) are git-ignored. Uploaded CV text is delimited as untrusted data and API errors pass through secret redaction. HTML badges escape user input via `html.escape(..., quote=True)`.
- **Running Automated Tests:**
  ```powershell
  .\venv\Scripts\Activate.ps1
  python -m unittest discover -s tests -v
  python scripts\validate_phase2_datasets.py
  ```
- **Phase 6 Reports:** [phase6_initial_audit.md](documentation/phase6_initial_audit.md), [phase6_manual_browser_testing.md](documentation/phase6_manual_browser_testing.md), [phase6_remaining_work.md](documentation/phase6_remaining_work.md), and [phase6_final_report.md](documentation/phase6_final_report.md).
- **Manual Browser QA:** Pending human verification using `documentation/phase6_manual_browser_testing.md`. This project is ready for **university demonstration and manual browser testing** — it is **not** a production student-outcome predictor.


---

## Phase 7: Final Release Readiness & Verification Summary

- **CV Document Validation (`modules/cv_analyzer.py` + `pages/2_CV_Analysis.py`):** Conservative, content-based multi-indicator validator (`validate_cv_document()`) rejects academic reports, assignments, research papers, invoices, cover letters, and generic skill lists while accepting experienced CVs, student CVs without work experience, and unusually formatted CVs. Zero filename hardcoding, zero Gemini dependency; preserves prior valid CV session state after rejected uploads. (`tests/test_cv_validation.py`: `10/10 PASS` + `5/5` edge-case probes PASS.)
- **Live Verification Snapshot:** `Python 3.12.10`, `scikit-learn 1.10.0`, `streamlit 1.69.0`, `onnxruntime 1.32.0`. `onnx`/`skl2onnx`/`onnxmltools`, `playwright`/`selenium`/`pytest`, and the Windows Tesseract OCR binary are not installed locally.
- **Final Automated Results:** `python -m unittest discover -s tests -v` (**`78/78 PASS`** — includes live Tesseract OCR test), `validate_phase2_datasets.py` (**`17/17 PASS`**), bugfix suite (**`17/17 PASS`**), `AppTest` E2E (**`8/8 PASS`**), `py_compile` (**PASS**), secret scan across `81` non-ignored files (**`0` hits**), `git diff --check` (**`0` errors**).
- **Remaining Phase 7 Completion Pipeline Additions:**
  - **ONNX Export (`scripts/export_option_b_onnx.py`):** `skl2onnx 1.21.0`, `onnx 1.24.0`, and `onnxruntime 1.32.0` are installed in `venv`. Local export is **blocked by Windows Application Control** on `sklearn.cluster._hierarchical_fast.pyd` (`onnx_parity_verified=false`); export via **Google Colab** Cell 8 (`notebooks/phase4_ml_training.ipynb`). Joblib remains active and verified.
  - **OCR (`modules/cv_analyzer.py`):** **Tesseract OCR `5.4.0.20240606` installed & LIVE VERIFIED** at `C:\Program Files\Tesseract-OCR\tesseract.exe` (`4/4` real OCR tests PASS: scanned student CV PDF, PNG CV image, scanned non-CV report rejection, blank scan handling).
  - **Option A Pipeline (`modules/option_a_dataset_validator.py`, `scripts/train_option_a.py`, `documentation/phase7_option_a_data_collection_guide.md`):** Complete consent, PII/email scan, leakage, duplicate, class-balance validator and separate training CLI (`models/option_a/`). Training remains **BLOCKED** pending genuine consented student/alumni data.
- **Phase 7 Reports:** [phase7_initial_audit.md](documentation/phase7_initial_audit.md), [phase7_browser_test_results.md](documentation/phase7_browser_test_results.md), [phase7_onnx_report.md](documentation/phase7_onnx_report.md), [phase7_onnx_completion_report.md](documentation/phase7_onnx_completion_report.md), [phase7_ocr_completion_report.md](documentation/phase7_ocr_completion_report.md), [phase7_option_a_readiness.md](documentation/phase7_option_a_readiness.md), [phase7_option_a_data_collection_guide.md](documentation/phase7_option_a_data_collection_guide.md), [phase7_option_a_completion_report.md](documentation/phase7_option_a_completion_report.md), [phase7_cv_validation_report.md](documentation/phase7_cv_validation_report.md), [phase7_remaining_work.md](documentation/phase7_remaining_work.md), [phase7_final_pending_tasks.md](documentation/phase7_final_pending_tasks.md), and [phase7_final_report.md](documentation/phase7_final_report.md).
