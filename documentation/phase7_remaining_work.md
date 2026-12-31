# Phase 7 — Remaining Work & Git Delivery Checklist

**Project:** CareerLens AI – Intelligent Career Prediction & Guidance Platform  
**Date (UTC):** `2026-12-31`

---

## 1. Remaining Work Register

| Item | Status | Requirement / Next Action |
|---|---|---|
| Live interactive browser click-through (`BR-01`–`BR-13`) | **PENDING** | Start `python -m streamlit run app.py` and complete `documentation/phase6_manual_browser_testing.md`. |
| ONNX export & Joblib parity verification | **PENDING / BLOCKED** | Approve `pip install skl2onnx onnx`, then run `python scripts/export_option_b_onnx.py` (or Colab Cell 8). Joblib remains active. |
| Option A true student career-outcome model | **BLOCKED** | Collect genuine consent-based anonymized student/alumni responses via `data/templates/student_survey_template.csv`. |
| Tesseract OCR binary (Windows) | **OPTIONAL** | Run `winget install --id UB-Mannheim.TesseractOCR` and restart Streamlit for scanned PDFs/images. |
| `playwright` / `selenium` / `pytest` | **OPTIONAL** | Not required; stdlib `unittest` (`64/64`) and Streamlit `AppTest` (`8/8`) cover automated testing. |
| Git commit & push | **PENDING USER APPROVAL** | Review checklist below and approve explicitly before running `git add` / `git commit` / `git push`. |

---

## 2. Safe Git Delivery Checklist (Read-Only Review Completed)

- **Files to include:** All tracked modifications (`16` files) plus new `scripts/{prepare_stackoverflow_proxy,train_option_b_proxy,export_option_b_onnx}.py`, `tests/{test_phase5_integration,test_phase6_qa,test_cv_validation}.py`, `data/processed/stackoverflow_2024_proxy_prepared.csv` (`6.0` MB), `data/reference/stackoverflow_2024_*.json`, `models/option_b_proxy/{model_metadata.json,training_summary.json}`, `documentation/figures/phase5_proxy/*.png`, and Phase 4–7 markdown reports.
- **Files confirmed excluded by `.gitignore`:**
  - `.env` (line 153)
  - `venv/` (line 157)
  - `data/external/` (`159.5` MB raw Stack Overflow CSV, line 226)
  - `models/option_b_proxy/career_model.joblib` (`136.0` MB Joblib bundle, line 228)
- **Large files over 50 MB in staging candidate list:** `0`
- **Secret scan hits (`81` files scanned):** `0`
- **`git diff --check` whitespace errors:** `0`
- **Recommended commit message (when approved):**
  `feat: complete Phase 4-7 Option B proxy ML, CV validation, QA hardening, and docs`
