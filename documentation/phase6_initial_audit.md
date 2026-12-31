# Phase 6 — Initial Complete Repository Audit

**Project:** CareerLens AI – Intelligent Career Prediction & Guidance Platform  
**Date (UTC):** `2026-12-31`  
**Audit Mode:** Read-only inspection prior to Phase 6 fixes

---

## 1. Repository Inventory

| Area | Files Verified | Status |
|---|---|---|
| Core Entry & Style | `app.py`, `assets/styles.css`, `requirements.txt`, `.env.example`, `.gitignore`, `README.md` | Present & clean |
| Streamlit Pages (`4`) | `pages/1_Career_Assessment.py`, `pages/2_CV_Analysis.py`, `pages/3_Skill_Gap_Analysis.py`, `pages/4_Career_Roadmap.py` | Present & working |
| Domain & ML Modules (`7`) | `modules/career_predictor.py`, `modules/cv_analyzer.py`, `modules/skill_matcher.py`, `modules/occupational_data_loader.py`, `modules/skill_normalizer.py`, `modules/occupational_profiles.py`, `modules/onnx_predictor.py` | Present & working |
| Gemini AI (`3`) | `gemini/gemini_client.py`, `gemini/career_assistant.py`, `gemini/roadmap_ai.py` | Present; minor prompt/label fixes identified below |
| Scripts (`7`) | `scripts/prepare_phase2_datasets.py`, `scripts/validate_phase2_datasets.py`, `scripts/prepare_ml_dataset.py`, `scripts/inspect_stackoverflow_survey.py`, `scripts/prepare_stackoverflow_proxy.py`, `scripts/train_option_b_proxy.py`, `scripts/export_option_b_onnx.py` | Present & reproducible |
| Notebook (`1`) | `notebooks/phase4_ml_training.ipynb` | Valid JSON, 8 AST-checked code cells |
| Datasets | `data/raw/` (6 official ESCO/O*NET CSVs), `data/processed/` (`occupation_skill_profiles.csv`, `stackoverflow_2024_proxy_prepared.csv`), `data/reference/` (mappings/manifests/reports), `data/templates/student_survey_template.csv` (header-only), `data/external/stackoverflow_2024/` (git-ignored) | Preserved intact |
| Model Artifacts | `models/option_b_proxy/{career_model.joblib (136 MB, git-ignored), model_metadata.json, training_summary.json}`; Option A slot `models/career_model.joblib` empty | Strictly separated |
| Automated Tests (`4` repo files) | `tests/test_phase3_integration.py`, `tests/test_phase4_ml.py`, `tests/test_phase4_option_ab_onnx.py`, `tests/test_phase5_integration.py` (all stdlib `unittest`; `pytest` not installed locally) | Present & passing |
| Documentation (`15` Phase 2–5 docs + `4` figures) | Historical Phase 2–5 reports & `documentation/figures/phase5_proxy/*.png` | Preserved untouched |

---

## 2. Concrete Defects & Improvements Discovered

| ID | File / Function | Severity | Finding | Planned Phase 6 Fix |
|---|---|---|---|---|
| **P6-D1** | `gemini/career_assistant.py` → `explain_career_prediction()` | **Medium** | Hardcodes `"Model probability breakdown:"` even when `is_calibrated=False`, and lacks `is_proxy_model` / `is_calibrated` parameters — risking Gemini framing uncalibrated practicing-developer proxy scores as student career probabilities. | Add `is_proxy_model` and `is_calibrated` params; label uncalibrated scores honestly and inject proxy disclaimer into the prompt. |
| **P6-D2** | `pages/1_Career_Assessment.py` → line 382 | **Medium** | Does not pass `is_proxy_model` / `is_calibrated` to `explain_career_prediction()`. | Pass both flags from `prediction`. |
| **P6-D3** | `gemini/roadmap_ai.py` → `generate_personalized_roadmap()` & `gemini/career_assistant.py` → `answer_career_question()` | **Medium (Security)** | Untrusted `cv_excerpt` (uploaded document text) and user text are embedded without explicit delimiter tags or a prompt-injection guard instructing Gemini to ignore instructions inside uploaded CV text. | Wrap `cv_excerpt` inside `<untrusted_cv_data>...</untrusted_cv_data>` and add explicit prompt-injection defense in both system instructions. |
| **P6-D4** | `pages/4_Career_Roadmap.py` → line 204 | **Low** | `pred_summary` sent to Gemini Assistant mentions `synthetic=...` but omits `is_proxy_model` and `is_calibrated=False`. | Include proxy and uncalibrated status in `pred_summary`. |
| **P6-D5** | `app.py` → Capability Card 1 (line 260) | **Low** | Outdated phrasing (*"No fake predictions are shown before a real model is trained."*). | Clarify Option A vs. Option B separation and uncalibrated proxy status. |

---

## 3. Items Honestly Verified as Pending / Blocked / Optional

- **Option A (True Student Career-Outcome Model):** **BLOCKED** — requires genuine consent-based anonymized university student/alumni survey data (`data/templates/student_survey_template.csv`).
- **ONNX Export & Parity:** **PENDING / BLOCKED** — `onnxruntime 1.32.0` is installed, but `skl2onnx`, `onnx`, and `onnxmltools` are **MISSING** locally. Do not install silently.
- **`pytest` Test Runner:** **Not installed locally** — existing suites use stdlib `unittest` (`python -m unittest discover -s tests`).
- **Tesseract OCR (Windows):** **Not installed** (optional; text-selectable PDFs work via PyMuPDF).
- **Live Manual Browser Click-Through:** **PENDING** — automated `AppTest` checks are not a substitute for human browser verification.

---

## 4. Security & Privacy Audit Highlights

- `.env` is ignored by Git (`.gitignore` line 153); zero hardcoded API keys found in inspected source files.
- `gemini/gemini_client.py` includes `_redact_secret()` removing `GEMINI_API_KEY` from error strings.
- `data/external/` (159.5 MB CSV) and `models/option_b_proxy/career_model.joblib` (136 MB) are git-ignored.
- HTML rendering uses `html.escape(..., quote=True)` on user/skill badges across `app.py`, `pages/2_CV_Analysis.py`, and `pages/3_Skill_Gap_Analysis.py`.
- CV uploads enforce allow-listed extensions (`.pdf`, `.jpg`, `.jpeg`, `.png`), non-empty payloads, and a 10 MB cap.
- Zero duplicate or competing ML prediction modules exist.

---

## 5. Recommended Phase 6 Execution Plan

1. Fix **P6-D1 through P6-D5** cleanly without modifying existing Phase 1–5 workflows or model artifacts.
2. Verify all 4 supported Option B career profiles (`Full-Stack Web Developer`, `Data Analyst`, `Cloud / DevOps Engineer`, `Cybersecurity Analyst`), edge cases (empty profile, unknown skills, missing model path), and ONNX dependency check without installing packages silently.
3. Add `tests/test_phase6_qa.py` covering prompt-injection delimiters, uncalibrated/proxy Gemini prompt framing, all 4 realistic profiles, empty/unknown skills, Gemini/roadmap fallbacks, and secret hygiene.
4. Run full `unittest` discovery, Phase 2 validation, bugfix suite, `py_compile`, and `AppTest` checks.
5. Produce `documentation/phase6_manual_browser_testing.md`, `documentation/phase6_remaining_work.md`, `documentation/phase6_final_report.md`, and finalize `README.md`.
6. Complete read-only Git delivery check (`git status`, `git diff --stat`, `git diff --check`, `.gitignore`).
