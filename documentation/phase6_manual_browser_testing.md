# Phase 6 — Manual Browser Testing Checklist

**Project:** CareerLens AI – Intelligent Career Prediction & Guidance Platform  
**Status:** **`PENDING HUMAN VERIFICATION`** *(Automated `AppTest` checks passed; interactive browser click-through has NOT been executed by the agent.)*

> Start the application locally using:
> ```powershell
> cd "c:\Users\shara\OneDrive\Desktop\CareerLens-AI\CareerLens-AI"
> .\venv\Scripts\Activate.ps1
> python -m streamlit run app.py
> ```

| # | Test Area | Steps | Expected Result | Actual Result | Pass / Fail |
|---:|---|---|---|---|---|
| 1 | **Start Application** | Run `python -m streamlit run app.py` and open the printed local URL in a browser. | App loads cleanly with navy/royal blue/purple theme and zero tracebacks. | _Pending_ | `[ ]` |
| 2 | **Open Home Dashboard** | Inspect hero banner, 4 live status cards, sidebar readiness, and 4 capability links. | Sidebar shows `ML Model: Ready (Option B Proxy)`. Home card shows `RandomForestClassifier · 4 of 10 classes` and purple `Option B Proxy (JOBLIB v1.0.0-proxy)` badge. | _Pending_ | `[ ]` |
| 3 | **Verify Model Status Banner** | Read the info banner under the status row on Home. | Clearly states Stack Overflow 2024 ODbL **practicing developers** (not student outcomes), 4 supported classes, and `is_calibrated=False`. | _Pending_ | `[ ]` |
| 4 | **Submit Career Assessment** | Open **Career Assessment**, fill required fields (e.g., Bachelor's, CS, `React`, `Node.js`, `PostgreSQL`, `HTML`, `CSS`, `JavaScript`, `TypeScript`), select a *different* preferred career (`Cybersecurity Analyst`), click **Save Assessment & Check ML Prediction**. | Prediction succeeds without `"No Trained ML Model Available Yet"`; shows `Option B Proxy ML Predicted Career`, uncalibrated score labels, matched tech tokens, proxy disclaimer, and Phase 3 ESCO/O*NET overlap reference. | _Pending_ | `[ ]` |
| 5 | **Test Different Career Profiles** | Repeat with (a) Data Analyst (`Pandas`, `BigQuery`, `Snowflake`, `SQL`, `Python`, `R`), (b) Cloud/DevOps (`Docker`, `Kubernetes`, `Terraform`, `AWS`, `Ansible`, `Bash`, `Python`, `Go`), (c) Cybersecurity (`SIEM`, `Wireshark`, `Penetration Testing`, `Network Security`, `Python`, `Bash`). | Model predicts honestly without forcing results. Observe that Cybersecurity matches only `python` & `bash/shell (all shells)` and may predict Cloud/DevOps or Full-Stack (known limitation). | _Pending_ | `[ ]` |
| 6 | **Upload a Valid CV** | Open **CV Analysis**, upload a text-selectable PDF (<10 MB). | Text extracted via PyMuPDF, cleaned preview editable, editing updates detected skills live, keyword-match disclaimer visible, `.txt` download works, and Assessment offers opt-in CV skill import checkbox. | _Pending_ | `[ ]` |
| 7 | **Upload an Invalid / Oversized / Non-CV PDF** | Upload (a) a corrupted `.pdf`, (b) a file >10 MB, and (c) an academic mini-report / research paper / invoice (with a valid CV already loaded). | Corrupted/oversized files show clear errors; non-CV documents show exact warning `"This document does not appear to be a CV or Resume. Please upload a valid CV."` with validation details and NO skill badges. Previous valid CV remains preserved in session, and retrying with another file works. | _Pending_ | `[ ]` |
| 8 | **Check Skill Gap Analysis** | Open **Skill Gap Analysis** and test both **Official ESCO & O*NET Profiles** and **Curated Checklist View** tabs. | ESCO (`essential`/`optional`) and O*NET (`IM`/`LV`/`Hot Tech`) remain separate, blank `LV` shows `—`, attribution notices appear, charts render cleanly, and manual skill additions update counts. | _Pending_ | `[ ]` |
| 9 | **Generate Career Roadmap** | Open **Career Roadmap**, confirm 4 session context cards (including `Proxy ML: ...`), pick timeframe/hours, click **Generate Personalised Roadmap**, and test **Download Roadmap (.md)**. | Structured 7-section Markdown roadmap renders (when Gemini is configured) and downloads cleanly as `.md`. | _Pending_ | `[ ]` |
| 10 | **Test Gemini Unavailable Behaviour** | Temporarily rename/clear `.env` (or test with unset key) and revisit Home, Assessment, Skill Gap, and Roadmap. | App starts and runs with zero crashes; clear setup message appears; rule-based ESCO/O*NET gaps and Option B proxy predictions still work. Restore `.env` afterward. | _Pending_ | `[ ]` |
| 11 | **Check Navigation** | Click all sidebar links and in-page `page_link` buttons across all 5 views. | Every link navigates cleanly with no broken paths or lost session state. | _Pending_ | `[ ]` |
| 12 | **Check Downloads** | Download extracted CV `.txt` (Page 2) and generated roadmap `.md` (Page 4). | Downloaded files open cleanly with expected content and safe filenames. | _Pending_ | `[ ]` |
| 13 | **Check Error Messages & Validation** | Submit blank Career Assessment form or blank AI Assistant question. | Friendly inline validation messages appear with zero tracebacks or exposed secrets. | _Pending_ | `[ ]` |

### Sign-Off
- **Tester Name:** _______________________  
- **Date:** _______________________  
- **Browser / OS:** _______________________  
- **Overall Result:** `[ ] PASS`  `[ ] PASS WITH MINOR ISSUES`  `[ ] FAIL`
