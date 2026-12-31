# Phase 6 — Remaining Work & Blockers Register

**Project:** CareerLens AI – Intelligent Career Prediction & Guidance Platform  
**Date (UTC):** `2026-12-31`

| Item | Status | Reason / Dependency | Recommended Action |
|---|---|---|---|
| **Live Manual Browser Click-Through** | **PENDING** | Automated `AppTest` cannot replace visual interactive browser checks (CSS layout, Plotly tooltips, real file uploads, downloads). | Run `python -m streamlit run app.py` and complete `documentation/phase6_manual_browser_testing.md`. |
| **ONNX Export & Parity Verification** | **PENDING / BLOCKED** | `onnxruntime 1.32.0` is installed, but **`skl2onnx`**, **`onnx`**, and **`onnxmltools`** are not installed in `venv`. Not installed silently. | Approve `pip install skl2onnx` and run `python scripts/export_option_b_onnx.py` (or run Cell 8 in Google Colab via `notebooks/phase4_ml_training.ipynb`). |
| **Option A — True Student Career-Outcome Model** | **BLOCKED** | No openly downloadable, real, anonymized, consent-based university student/alumni career-outcome CSV matching the 10 categories exists. | Collect anonymized cohort data using `data/templates/student_survey_template.csv` and `documentation/phase4_option_a_student_data_guide.md`, then train separately into `models/option_a/`. |
| **Option B — Cybersecurity / Minority Class Recall** | **KNOWN LIMITATION** | Stack Overflow 2024 lacks security-specific tool checkboxes (`SIEM`, `Wireshark`, `Penetration Testing`, `Network Security`), so the Cybersecurity test profile matched only `python` and `bash/shell (all shells)`. Dataset is `87.80%` `Full-Stack Web Developer`. | Do not manipulate metrics. Future experimental models (stored separately) could add domain-specific features or collect true Option A student/cybersecurity data. |
| **Tesseract OCR on Windows** | **OPTIONAL / NOT INSTALLED** | `pytesseract` requires the separate Windows binary to process image CVs and scanned PDFs. Text-selectable PDFs work immediately via PyMuPDF. | Run `winget install --id UB-Mannheim.TesseractOCR` and restart Streamlit. |
| **`pytest` Test Runner** | **OPTIONAL / NOT INSTALLED** | Repository test suites use Python stdlib `unittest` (`python -m unittest discover -s tests`). | Optional only; stdlib `unittest` runs all 54 tests cleanly with zero extra dependencies. |
| **Git Commit & Push** | **PENDING USER APPROVAL** | Explicitly withheld per safety rules. | Review `git status` and approve commit/push when ready (`data/external/` and `models/option_b_proxy/career_model.joblib` remain ignored). |
