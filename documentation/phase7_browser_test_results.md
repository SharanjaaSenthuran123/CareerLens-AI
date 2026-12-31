# Phase 7 — Verification & Browser Test Results

**Project:** CareerLens AI – Intelligent Career Prediction & Guidance Platform  
**Date (UTC):** `2026-12-31`  
**Important:** `playwright` and `selenium` are **NOT installed**, and the Windows sandbox isolates localhost servers from external browsers. Therefore **automated `AppTest` verification** is reported honestly below separately from **interactive live browser testing (`NOT TESTED / PENDING`)**.

---

## 1. Automated `AppTest` End-to-End Results (Executed)

| Test ID | Area / Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|
| `P7-HOME` | Launch `app.py` via Streamlit `AppTest` | Option B Proxy status card, `RandomForestClassifier`, `4 of 10` classes, `is_calibrated=False`, no tracebacks | All assertions passed (`0` exceptions) | **PASS** |
| `P7-ASSESS-FS` | Career Assessment — Full-Stack Web profile (`preferred_careers=["Cybersecurity Analyst"]`) | Proxy prediction, `preferred_careers` excluded, `is_calibrated=False` | Predicted `Full-Stack Web Developer` (`matched=6` tokens) | **PASS** |
| `P7-ASSESS-DA` | Career Assessment — Data Analyst profile (`preferred_careers=["Full-Stack Web Developer"]`) | Proxy prediction, `preferred_careers` excluded, `is_calibrated=False` | Predicted `Data Analyst` (`matched=6` tokens) | **PASS** |
| `P7-ASSESS-CD` | Career Assessment — Cloud/DevOps profile (`preferred_careers=["Full-Stack Web Developer"]`) | Proxy prediction, `preferred_careers` excluded, `is_calibrated=False` | Predicted `Cloud / DevOps Engineer` (`matched=8` tokens) | **PASS** |
| `P7-ASSESS-CY` | Career Assessment — Cybersecurity profile (`preferred_careers=["Data Analyst"]`) | Honest unforced prediction reflecting 2-token overlap | Predicted `Cloud / DevOps Engineer` (`matched=2` tokens) | **PASS** |
| `P7-CV` | CV Analysis page load + 10 MB size limit + non-CV rejection check | Page loads cleanly; >10 MB rejected; mini-report flagged with exact `INVALID_CV_WARNING` | All assertions passed (`0` exceptions) | **PASS** |
| `P7-SKILLGAP` | Skill Gap Analysis page load with active session context | Both tabs render cleanly without exceptions | Rendered cleanly (`0` exceptions) | **PASS** |
| `P7-ROADMAP-FB` | Career Roadmap page with Gemini mocked unavailable | Clear `"Not Configured"` warning; no crash | Rendered fallback warning (`0` exceptions) | **PASS** |

---

## 2. Live Interactive Browser Tests (Human Execution Pending)

| Test ID | Steps | Expected | Actual | Status |
|---|---|---|---|---|
| `BR-01`–`BR-13` | Visual CSS theme, Plotly tooltips, real browser file uploads (valid CV, MIS mini-report, research paper, invoice, >10 MB), `.txt`/`.md` downloads, live Gemini generation | All 13 checks in `documentation/phase6_manual_browser_testing.md` pass | Not executed in a live browser by the agent | **NOT TESTED** |

> Run locally with `python -m streamlit run app.py` and record results in `documentation/phase6_manual_browser_testing.md`.
