# Phase 4 Dataset Feasibility Report — CareerLens AI

**Date (UTC):** `2026-12-31`  
**Phase:** Phase 4, Part 2 — Dataset Feasibility & Research (Decision Gate)  
**Decision Gate Outcome:** **`BLOCKED`** *(for genuine student-outcome supervised ML classification; no verified, openly downloadable, real student-assessment-to-career-outcome dataset matching CareerLens AI's 10 categories is currently available locally)*

---

## 1. Distinction Between Two Different Tasks

| Property | Task A — Student Career Prediction (Supervised ML) | Task B — Occupational Skill Matching (Reference Data) |
|---|---|---|
| **Question answered** | Given a student's academic background, skills, and self-ratings, which career outcome did similar *real students* enter? | How closely does a student's current skill set overlap with official skills published for a target occupation? |
| **Required unit of observation** | One real individual student / graduate with verified career outcome | One official occupation + skill/element record |
| **Current CareerLens AI status** | **BLOCKED** — no verified student-outcome dataset in `data/` | **COMPLETE (Phase 2 & 3)** — official ESCO v1.2.1 & O\*NET 31.1 datasets integrated |
| **Permitted claims** | Genuine held-out accuracy/F1 *only* after training on real labelled records | Transparent matched/missing skill counts & gap analysis — **not** ML predictions or hiring probabilities |

---

## 2. Candidate Datasets Investigated

All candidates were evaluated against the 15 required criteria (source, owner, licence, record count, features, target labels, classes, missing/duplicates, feature alignment, label mapping reliability, real vs. synthetic, leakage risk, and academic evaluation suitability).

| # | Dataset & Owner | Official Source URL | Licence | Real vs. Synthetic | Records / Schema Highlights | Compatibility with CareerLens 10 Categories & Assessment | Suitability Decision |
|---|---|---|---|---|---|---|---|
| 1 | **ESCO v1.2.1** (European Commission) | https://esco.ec.europa.eu/en/use-esco/download | Commission Decision 2011/833/EU | Real **occupational taxonomy** (not student records) | `13` mapped occupations, `472` skills, `922` relations already in `data/raw/` | Describes occupations, **not** individual students; has no student ratings (`problem_solving_rating`, `communication_rating`) | **REJECT for ML training** *(already used properly for Task B)* |
| 2 | **O\*NET 31.1** (USDOL/ETA) | https://www.onetcenter.org/database.html | CC BY 4.0 | Real **occupational survey aggregates** (not student records) | `8` mapped SOC codes, `802` skills/elements, `2,843` relations already in `data/raw/` | Aggregate occupation ratings, **not** individual student outcomes; no individual rows for supervised student classification | **REJECT for ML training** *(already used properly for Task B)* |
| 3 | **Computer Science Students Career Prediction** (Kaggle community upload) | https://www.kaggle.com/ (community listing) | CC BY-NC-SA 4.0 | **Synthetic / fictional** (explicitly states fictional university) | GPA, major, interested domain, projects, Python/SQL/Java, career path | Resembles form fields, **but** explicitly fictional/synthetic data — invalid for claiming real student-outcome accuracy | **REJECT** *(violates real-data rule)* |
| 4 | **Student Career Success & Placement Prediction Dataset** (Kaggle) | https://www.kaggle.com/ (community listing) | CC BY-SA 4.0 | **Synthetic** (explicitly documented as non-real student data) | Multi-variable academic, skills, internship, placement columns | Explicitly synthetic; not real student observations | **REJECT** *(violates real-data rule)* |
| 5 | **Student Career Prediction using RIASEC Dataset** (Kaggle) | https://www.kaggle.com/ (community listing) | CC0 | **Synthetic / simulated** research data | Academics, skill proficiency, RIASEC traits, career label | Simulated/synthetic; RIASEC personality inputs do not match CareerLens assessment schema | **REJECT** *(violates real-data rule)* |
| 6 | **OpenResume** (Zenodo) | https://zenodo.org/ (search: *OpenResume career trajectory*) | CC BY 4.0 | Mixed: differentially private anonymized + **synthetic** resumes | Resume timelines mapped to ESCO titles/skills | Contains synthetic records, lacks CareerLens assessment ratings (`problem_solving_rating`, `communication_rating`), designed for trajectory/NLP tasks rather than student assessment classification | **NOT SUITABLE** *(for direct Phase 4 training)* |
| 7 | **UCI Student Performance Dataset** (UCI ML Repository) | https://archive.ics.uci.edu/ (Student Performance) | Open academic use | Real secondary-school student records | Demographics, study habits, school grades (`G1`, `G2`, `G3`) | Target is **academic grade**, not computing career outcome; no programming/technical skill features | **REJECT** *(wrong target label)* |
| 8 | **Zenodo / Harvard Dataverse Graduate Tracer Studies** | https://zenodo.org/ & https://dataverse.harvard.edu/ | Varies (mostly CC BY 4.0 / CC BY-NC 4.0 for papers) | Real institutional cohorts (mostly restricted) | Papers/PDFs/aggregate summaries; raw CSVs restricted for PII (FERPA/GDPR) | No openly downloadable raw individual CSV with CareerLens-compatible skills & 10 target labels found | **UNAVAILABLE** *(access restricted)* |
| 9 | **Stack Overflow Annual Developer Survey (2024 / 2025)** (Stack Overflow) | https://survey.stackoverflow.co/2025/ (ODbL notice verified HTTP 200) | **Open Database License (ODbL)** | **Real** self-reported human responses | `EdLevel`, `LanguageHaveWorkedWith`, `DatabaseHaveWorkedWith`, `PlatformHaveWorkedWith`, `WebframeHaveWorkedWith`, `ToolsTechHaveWorkedWith`, multi-select `DevType` | **Closest legitimate real proxy**, **but**: (a) direct automated ZIP URLs returned HTTP 404 (requires interactive portal / Kaggle login download); (b) surveys *practicing developers*, not pre-graduation university students; (c) lacks `problem_solving_rating`, `communication_rating`, `field_of_study`, `areas_of_interest`; (d) multi-select `DevType` does not separate `Computer Vision Engineer`, `AI / NLP Engineer`, or `Machine Learning Engineer` | **CONDITIONAL PROXY CANDIDATE** *(requires manual download, explicit domain-shift acknowledgment, and approved subset label mapping before training)* |

---

## 3. Detailed Feasibility Check Against All 15 Criteria (Best Real Candidate: Stack Overflow Survey)

1. **Original source & owner:** Stack Overflow (verified `https://survey.stackoverflow.co/` HTTP 200, 2025 portal HTTP 200).
2. **Licence:** Open Database License (**ODbL**) — verified present on both the main survey index and 2025 survey page.
3. **Download accessibility in this environment:** Both `https://survey.stackoverflow.co/datasets/stack-overflow-developer-survey-{2024,2025}.zip` and the older Sanity CDN link returned **HTTP 404** during live verification on `2026-12-31`. Portal/Kaggle interactive download is required.
4. **Target label compatibility:** `DevType` is **multi-select** (semicolon-delimited) and merges or omits several CareerLens categories (e.g., combines `Data scientist or machine learning specialist`; lacks standalone `Computer Vision Engineer` and `AI / NLP Engineer`).
5. **Missing / duplicate / class imbalance:** Cannot be quantified without downloading the verified raw archive (`survey_results_public.csv`) — **no numbers fabricated here**.
6. **Feature compatibility:** Shares `EdLevel` and multi-label technical tool/language selections (`LanguageHaveWorkedWith`, etc.), but lacks `field_of_study`, `areas_of_interest`, `problem_solving_rating`, and `communication_rating`.
7. **Target leakage risk:** High risk if job-specific post-employment fields (`YearsCodePro`, `ConvertedComp`, `OrgSize`, or `Employment`) are included when predicting student roles; only pre-role education & skill inputs could be used responsibly.
8. **Domain shift:** Practicing professionals ≠ undergraduate university students selecting a first career.

---

## 4. Local Windows ML Execution Check (Verified `2026-12-31`)

Even independent of dataset availability, fresh runtime checks in `CareerLens-AI\venv` (`Python 3.12.10`, `scikit-learn 1.10.0`) confirmed:
- **Blocked by Windows Application Control:** `sklearn.ensemble` and `sklearn.tree` fail with `ImportError: DLL load failed while importing _cdnmf_fast: An Application Control policy has blocked this file.`
- **Importable locally:** `sklearn.impute`, `sklearn.linear_model`, `sklearn.svm`, `sklearn.dummy`, `onnxruntime 1.32.0`.
- **Not installed:** `skl2onnx` (needed if exporting a Colab-trained `scikit-learn` pipeline to ONNX).

No Windows security policy was modified or bypassed.

---

## 5. Decision Gate Outcome

**`BLOCKED` for supervised student-outcome ML training.**

In strict compliance with CareerLens AI's data integrity rules:
- No synthetic student dataset was created.
- No ESCO/O\*NET reference rows were misused as fake student records.
- No fake classifier, accuracy score, or model artifact was created.

---

## 6. Recommended Path Forward (Two Legitimate Options)

### Option A — Consent-Based University Student Survey (True Task A)
1. Collect anonymized, consent-based records from university computing students/alumni matching the exact `pages/1_Career_Assessment.py` schema plus a verified post-graduation / internship role label (`actual_career_outcome`).
2. Store governance/consent documentation (no PII in Git), target ≥ 30–50+ real records per class for meaningful evaluation, and keep `preferred_careers` strictly **excluded** from model features.
3. Run `scripts/prepare_ml_dataset.py` → train in Google Colab (avoiding the local Windows DLL block) → evaluate on an untouched stratified/group-aware test set → export `.joblib` / `.onnx` with parity tests.

### Option B — Approved Practicing-Developer Proxy (Stack Overflow Survey, ODbL)
1. Manually download the official **Stack Overflow Developer Survey CSV** (`survey_results_public.csv` + `survey_results_schema.csv`) from https://survey.stackoverflow.co/ under ODbL and place it in `data/external/`.
2. Explicitly approve a subset mapping from single-label `DevType` entries to the supported CareerLens categories (excluding ambiguous multi-role rows and unrepresented categories like `Computer Vision Engineer` / `AI / NLP Engineer`).
3. Clearly label the trained model everywhere in the UI as a **practicing-developer survey proxy (ODbL)**—never as a university student career outcome model.
