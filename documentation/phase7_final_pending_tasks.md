# Phase 7 — Final Pending Tasks & Manual Actions

**Project:** CareerLens AI – Intelligent Career Prediction & Guidance Platform  
**Date (UTC):** `2026-12-31`

| # | Item | Status | Exact Action Required |
|---:|---|---|---|
| 1 | **Tesseract OCR & Scanned CV Support** | **COMPLETED & LIVE VERIFIED** | Installed `5.4.0.20240606` (`4/4` real OCR tests PASS). No action needed! |
| 2 | **Option B ONNX Export & Parity** | **BLOCKED LOCALLY (OS Policy)** | `skl2onnx 1.21.0` & `onnx 1.24.0` installed in `venv`, but Windows App Control blocks `sklearn.cluster._hierarchical_fast.pyd`. Run Cell 8 in **Google Colab** (`notebooks/phase4_ml_training.ipynb`). Joblib remains active and verified. |
| 3 | **Option A Genuine Student Model Training** | **BLOCKED (Real Data Needed)** | Collect genuine consented student/alumni survey rows matching `data/templates/student_survey_template.csv` after ethics approval, then run `python scripts\train_option_a.py --input <csv> --source "<approval ref>"`. |
| 4 | **Live Interactive Browser Testing** | **PENDING (Human QA)** | Run `python -m streamlit run app.py` and complete `documentation/phase6_manual_browser_testing.md`. |
| 5 | **Git Commit & Push** | **PENDING (User Approval)** | Review `git status` and approve explicitly before committing/pushing. |
