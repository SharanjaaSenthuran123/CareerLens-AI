# Final Manual Browser Testing Report

**Project:** CareerLens AI – Intelligent Career Prediction & Guidance Platform  
**Date (UTC):** `2026-12-31`  
**Live Interactive Browser Status:** **`PENDING HUMAN VERIFICATION`**  
**Automated `AppTest` E2E Status:** **`8 / 8 PASS`** (`verify_phase7_e2e.py`)

> **Honest Distinction:** `playwright` and `selenium` are not installed, and the agent sandbox isolates localhost servers from external browsers. Automated `AppTest` checks are **NOT** claimed as interactive browser testing.

---

## 1. Automated Verification Summary (Actually Executed)

| Area | Check Executed | Result |
|---|---|---|
| Home (`app.py`) | Option B Proxy status, `RandomForestClassifier`, `4 of 10` classes, `is_calibrated=False` | **PASS (`AppTest`)** |
| Career Assessment (`pages/1_Career_Assessment.py`) | 4 independent profiles (`Full-Stack Web`, `Data Analyst`, `Cloud/DevOps`, `Cybersecurity`), `preferred_careers` excluded, proxy/uncalibrated disclaimers | **PASS (`AppTest`)** |
| CV Analysis (`pages/2_CV_Analysis.py`) | Valid text PDF, **real Tesseract OCR `5.4.0.20240606`** on scanned student CV PDF + PNG + scanned non-CV mini-report + blank scan, 10 MB limit, session preservation | **PASS (`unittest` + real OCR)** |
| Skill Gap Analysis (`pages/3_Skill_Gap_Analysis.py`) | Dual-tab ESCO/O*NET + curated checklist rendering, clean session integration | **PASS (`AppTest`)** |
| Career Roadmap (`pages/4_Career_Roadmap.py`) | Gemini unavailable fallback warning, `Proxy ML` context card | **PASS (`AppTest`)** |

---

## 2. Manual Browser Testing Checklist (Execute Locally)

Start the app inside the activated virtual environment:

```powershell
cd "c:\Users\shara\OneDrive\Desktop\CareerLens-AI\CareerLens-AI"
.\venv\Scripts\Activate.ps1
python -m streamlit run app.py
```

| # | Page / Test | Expected Result | Actual Result | Pass/Fail |
|---:|---|---|---|---|
| 1 | **Home** — Status cards & sidebar | Sidebar shows `ML Model: Ready (Option B Proxy)` & `Tesseract OCR: Available`; Home card shows `RandomForestClassifier · 4 of 10 classes` and `v5.4.0.20240606`. | _Pending_ | `[ ]` |
| 2 | **Career Assessment** — Full-Stack Web profile | Predicts `Full-Stack Web Developer`, shows `is_calibrated=False` & proxy disclaimer. | _Pending_ | `[ ]` |
| 3 | **Career Assessment** — Data Analyst profile | Predicts `Data Analyst`, shows matched tokens & ESCO/O*NET reference. | _Pending_ | `[ ]` |
| 4 | **Career Assessment** — Cloud / DevOps profile | Predicts `Cloud / DevOps Engineer`, excludes `preferred_careers`. | _Pending_ | `[ ]` |
| 5 | **Career Assessment** — Cybersecurity profile | Predicts honestly (`Cloud / DevOps Engineer` on 2 matched tokens — known limitation). | _Pending_ | `[ ]` |
| 6 | **CV Analysis** — Valid student & professional PDFs | Accepted; skills displayed; `.txt` download works. | _Pending_ | `[ ]` |
| 7 | **CV Analysis** — Scanned student CV PDF / PNG | Uses Tesseract OCR (`OCR via pytesseract`), accepts valid CV, extracts skills. | _Pending_ | `[ ]` |
| 8 | **CV Analysis** — Academic mini-report / corrupted PDF | Shows exact `INVALID_CV_WARNING` or safe error; NO skill badges; preserves prior valid CV. | _Pending_ | `[ ]` |
| 9 | **Skill Gap Analysis** — Both tabs | ESCO & O*NET counts separate, blank `LV` shows `—`, Plotly charts render cleanly. | _Pending_ | `[ ]` |
| 10 | **Career Roadmap** — Generate + Download `.md` | Grounded 7-section roadmap generated (or clean fallback without `.env`), `.md` download works, AI Assistant answers concisely. | _Pending_ | `[ ]` |
