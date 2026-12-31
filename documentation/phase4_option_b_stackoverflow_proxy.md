# Phase 4 — Option B: Stack Overflow Developer Survey Proxy Guide

**Date (UTC):** `2026-12-31`  
**Option B Status:** **`PENDING`** *(Official `survey_results_public.csv` is not yet downloaded locally; draft mapping and inspection CLI are ready. No model has been trained.)*

> **Critical Proxy Disclaimer**  
> The Stack Overflow Annual Developer Survey records **self-reported practicing developers**, **not** pre-graduation university students. Any model trained on Option B MUST be labelled everywhere as a **Practicing-Developer Survey Proxy (ODbL)** and **never** presented as genuine student career-outcome prediction.

---

## 1. Official Source & Licence

- **Official portal:** https://survey.stackoverflow.co/ (archives for 2024 and 2025)
- **Licence:** **Open Database License (ODbL)** — verified present on both the portal index and the 2025 survey page during live inspection on `2026-12-31`.
- **ODbL obligations:** Attribution required; share-alike applies to derivative adapted databases made publicly available. Review full licence terms on the Stack Overflow download page before redistributing derived datasets.

---

## 2. Manual Download Instructions (Automated ZIP Links Returned HTTP 404)

Because automated HTTP requests to `survey.stackoverflow.co/datasets/*.zip` and the older Sanity CDN URL returned **HTTP 404** on `2026-12-31`, download manually in a browser:

1. Open **https://survey.stackoverflow.co/** and select the **2025** (or **2024**) Developer Survey.
2. Locate the **Download Full Data Set (CSV)** link and accept the ODbL notice (or download the official archive from Stack Overflow's Kaggle mirror).
3. Extract these two files into:
   ```text
   data/external/stackoverflow/survey_results_public.csv
   data/external/stackoverflow/survey_results_schema.csv
   ```
   *(Do **not** commit large raw CSVs to Git without checking repository size and ODbL notice requirements.)*
4. Run the inspection script **before** enabling any mapping or training:
   ```powershell
   python scripts\inspect_stackoverflow_survey.py --input data\external\stackoverflow\survey_results_public.csv --output data\reference\stackoverflow_inspection_report.json
   ```

---

## 3. Feature Compatibility Matrix (No Fabricated Columns)

| CareerLens Assessment Feature | Stack Overflow Survey Column | Status | Notes |
|---|---|---|---|
| `education_level` | `EdLevel` | **Mappable** | Single-choice categorical (requires explicit category review) |
| `programming_languages` | `LanguageHaveWorkedWith` | **Mappable** | Semicolon-delimited multi-label |
| `programming_language_count` | Derived from `LanguageHaveWorkedWith` | **Mappable** | Count of non-empty selected languages |
| `technical_skills` | `DatabaseHaveWorkedWith` + `PlatformHaveWorkedWith` + `WebframeHaveWorkedWith` + `ToolsTechHaveWorkedWith` | **Partially mappable** | Verify exact column names in downloaded year's `survey_results_schema.csv` |
| `technical_skill_count` | Derived from non-empty tool selections | **Partially mappable** | Must match exact columns present |
| `field_of_study` | *None* | **MISSING — DO NOT FABRICATE** | Survey does not collect university major in 2024/2025 |
| `areas_of_interest` | *None* | **MISSING — DO NOT FABRICATE** | Use `*WantToWorkWith`? Only with explicit separate documentation — not equivalent to general `areas_of_interest` |
| `problem_solving_rating` | *None* | **MISSING — DO NOT FABRICATE** | Self-rating `1–5` does not exist in survey |
| `communication_rating` | *None* | **MISSING — DO NOT FABRICATE** | Self-rating `1–5` does not exist in survey |

### Columns to Strictly Exclude (Leakage / Post-Outcome / Bias)
- `YearsCodePro`, `ConvertedCompYearly`, `CompTotal`, `OrgSize`, `Employment`, `WorkExp`, `Industry`, `AISelect`, `JobSat`, `SurveyLength`, `SurveyEase`.

---

## 4. `DevType` Mapping Review (`data/reference/stackoverflow_devtype_mapping.csv`)

Draft mapping status is **`PENDING_CSV_INSPECTION`**:
- Exact `DevType` option labels can change slightly between the 2024 and 2025 surveys; **always verify exact strings against the downloaded CSV** before setting `approval_status=APPROVED`.
- Multi-select `DevType` rows (containing `;`) are **ambiguous** for single-label classification and should be excluded or analysed separately as multi-label.
- **Unsupported CareerLens categories in Option B:**
  - `Computer Vision Engineer` — no standalone `DevType` option.
  - `AI / NLP Engineer` — no standalone `DevType` option.
  - `Machine Learning Engineer` — merged with `Data scientist or machine learning specialist` (cannot train separate DS vs. MLE classes).
  - `UI/UX Designer` — `Designer` is too broad and excluded by default (`Low` confidence).

At most **4–5** categories (`Data Analyst`, `Full-Stack Web Developer`, `Cloud / DevOps Engineer`, `Cybersecurity Analyst`, and optionally `Data Scientist` *or* merged `Software Engineer`) are realistically supportable from single-label Option B rows—**not all 10**.

---

## 5. Actual Record Quality Check (Pending Download)

Missing values, duplicate rows, exact `DevType` counts, and class imbalance **cannot** be reported until `survey_results_public.csv` is downloaded locally and inspected with `scripts/inspect_stackoverflow_survey.py`. No counts are fabricated here.
