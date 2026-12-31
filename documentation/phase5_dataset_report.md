# Phase 5 — Dataset Acquisition & Preparation Report

**Project:** CareerLens AI – Intelligent Career Prediction & Guidance Platform  
**Date (UTC):** `2026-12-31`  
**Selected Phase 5 Training Source (Proxy Research):** Official **Stack Overflow 2024 Developer Survey** (ODbL)

> **CRITICAL DISTINCTION:** This dataset represents **practicing developers** surveyed in 2024 — it is a **legitimate proxy dataset (Option B)**, **NOT** a verified university student career-outcome dataset (Option A). Phase 2 ESCO v1.2.1 and O*NET 31.1 datasets remain strictly occupational reference datasets and were **never** converted into synthetic training rows.

---

## 1. Official Source & Licence Provenance

| Attribute | Value |
|---|---|
| Official Source | Stack Overflow 2024 Developer Survey (via official repository `https://github.com/StackExchange/Survey`, linked from `https://survey.stackoverflow.co/`) |
| License | **Open Database License (ODbL)** *(survey data)*; repository code is Apache 2.0 |
| Raw Data File (git-ignored) | `data/external/stackoverflow_2024/survey_results_public.csv` |
| Raw Schema File (git-ignored) | `data/external/stackoverflow_2024/survey_results_schema.csv` |
| Raw Data Size | `159,525,875` bytes |
| Raw Data SHA-256 (Verified) | `7f2c2dbf6989d00b80a7351de4bb3af4b52b21cc52d5c947891bbc4f4e5cbe49` |
| Schema File Size | `12,503` bytes |
| Schema File SHA-256 | `d9c03fd43949dd9b0fea4847894c4011a6fe3c4390d5d8c48e078a8bfe623833` |
| Why 2024 Over 2025/2026 | 2024 includes `EdLevel`, single-choice `DevType` (*"Please select only one"*), `Language`, `Database`, `Platform`, `Webframe`, **`MiscTech`**, and **`ToolsTech`**. |

### Manual Download / Reproduction Instructions
If re-acquiring the raw dataset on another machine or Google Colab:
1. Download `packages/archive/2024/results.csv` and `packages/archive/2024/schema.csv` from `https://github.com/StackExchange/Survey`.
2. Save them as `data/external/stackoverflow_2024/survey_results_public.csv` and `data/external/stackoverflow_2024/survey_results_schema.csv`.
3. Run:
   - `python scripts/inspect_stackoverflow_survey.py --input data/external/stackoverflow_2024/survey_results_public.csv --output data/reference/stackoverflow_2024_inspection_report.json`
   - `python scripts/prepare_stackoverflow_proxy.py`

*(Note: `data/external/` is listed in `.gitignore` because the raw CSV is 159.5 MB, exceeding GitHub's 100 MB file limit.)*

---

## 2. Raw Dataset Quality Summary

From `data/reference/stackoverflow_2024_inspection_report.json`:
- **Rows:** `65,437`
- **Columns:** `114`
- **Exact Duplicate Rows:** `0`
- **`DevType` non-null responses:** `59,445` (`5,992` missing / `9.16%`)
- **`DevType` multi-label responses:** `0` (all single-label)
- **Mappable Feature Missingness (raw `65,437` rows):**
  - `EdLevel`: `4,653` (`7.11%`)
  - `LanguageHaveWorkedWith`: `5,692` (`8.70%`)
  - `DatabaseHaveWorkedWith`: `15,183` (`23.20%`)
  - `PlatformHaveWorkedWith`: `23,071` (`35.26%`)
  - `WebframeHaveWorkedWith`: `20,276` (`30.99%`)
  - `MiscTechHaveWorkedWith`: `25,994` (`39.72%`)
  - `ToolsTechHaveWorkedWith`: `12,955` (`19.80%`)

---

## 3. Category Mapping & Coverage (10 CareerLens Categories)

From `data/reference/stackoverflow_devtype_mapping.csv`:

| CareerLens AI Category | Mapped SO 2024 `DevType` Label(s) | Raw Count | Status | Included? |
|---|---|---:|---|---|
| Full-Stack Web Developer | `Developer, full-stack` | `18,260` | `APPROVED_PROXY` (Direct) | **Yes** |
| Cloud / DevOps Engineer | `DevOps specialist` (`1,019`) + `Cloud infrastructure engineer` (`634`) | `1,653` | `APPROVED_PROXY` (Close) | **Yes** |
| Data Analyst | `Data or business analyst` | `523` | `APPROVED_PROXY` (Close) | **Yes** |
| Cybersecurity Analyst | `Security professional` | `356` | `APPROVED_PROXY` (Close) | **Yes** |
| Data Scientist | `Data scientist or machine learning specialist` | `1,024` | `EXCLUDED_AMBIGUOUS` (merges DS & ML) | No |
| Machine Learning Engineer | *(no standalone option; merged above)* | `0` | `UNSUPPORTED` | No |
| Software Engineer | `Developer, back-end` (`9,928`), `Developer, desktop or enterprise applications` (`2,493`) | `12,421` | `PENDING_REVIEW` (partial overlap) | No |
| UI/UX Designer | `Designer` | `182` | `EXCLUDED_AMBIGUOUS` (too broad) | No |
| AI / NLP Engineer | `Developer, AI` (`543` — broader than NLP) | `543` | `EXCLUDED_AMBIGUOUS` / `UNSUPPORTED` | No |
| Computer Vision Engineer | *(no standalone option)* | `0` | `UNSUPPORTED` | No |

**Supported Proxy Classes:** **`4` of `10`** CareerLens AI categories.

---

## 4. Prepared Proxy Dataset Summary

Output: `data/processed/stackoverflow_2024_proxy_prepared.csv` (`6,008,451` bytes)  
Prep report: `data/reference/stackoverflow_2024_prep_report.json`

- **Retained Rows:** `20,233` (`0` all-null rows dropped; `559` exact duplicate feature+target rows dropped)
- **Columns Retained (`9`):** `EdLevel`, `LanguageHaveWorkedWith`, `DatabaseHaveWorkedWith`, `PlatformHaveWorkedWith`, `WebframeHaveWorkedWith`, `MiscTechHaveWorkedWith`, `ToolsTechHaveWorkedWith`, `DevType` (provenance), `proxy_career_target` (target)
- **Excluded Leakage / Post-Outcome Columns (present in raw CSV):** `YearsCodePro`, `ConvertedCompYearly`, `CompTotal`, `OrgSize`, `Employment`, `WorkExp`, `Industry`, `JobSat`
- **Unavailable Student Assessment Features (NOT fabricated):** `field_of_study`, `areas_of_interest`, `problem_solving_rating`, `communication_rating`

### Prepared Class Distribution (`n = 20,233`)
| Proxy Career Target | Count | Share |
|---|---:|---:|
| Full-Stack Web Developer | `17,764` | `87.80%` |
| Cloud / DevOps Engineer | `1,616` | `7.99%` |
| Data Analyst | `503` | `2.49%` |
| Cybersecurity Analyst | `350` | `1.73%` |

### Missing Values in Prepared Dataset
| Column | Missing Count | Missing % |
|---|---:|---:|
| `EdLevel` | `0` | `0.00%` |
| `LanguageHaveWorkedWith` | `74` | `0.37%` |
| `DatabaseHaveWorkedWith` | `1,017` | `5.03%` |
| `PlatformHaveWorkedWith` | `4,016` | `19.85%` |
| `WebframeHaveWorkedWith` | `1,777` | `8.78%` |
| `MiscTechHaveWorkedWith` | `6,590` | `32.57%` |
| `ToolsTechHaveWorkedWith` | `1,447` | `7.15%` |

---

## 5. Key Limitations

1. **Severe Class Imbalance:** `Full-Stack Web Developer` accounts for `87.80%` of the 4-class proxy subset, while `Cybersecurity Analyst` is only `1.73%`.
2. **Population Shift:** Practicing professionals' historical tech stacks do not equal undergraduate students' pre-graduation profiles.
3. **Missing Assessment Dimensions:** Four core CareerLens assessment fields are absent and intentionally left out rather than fabricated.
4. **Partial Category Coverage:** Six of ten CareerLens AI categories are unsupported or conservatively excluded.
