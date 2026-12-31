# Phase 2 Dataset Report — Official Occupational Reference Dataset

**Project:** CareerLens AI – Intelligent Career Prediction & Guidance Platform  
**Phase:** Phase 2 (Dataset Research, Collection, Mapping & Validation Only — **Not Yet Integrated into the Application**)  
**Preparation Date (UTC):** `2026-12-31`  
**Reproducible Scripts:** `scripts/prepare_phase2_datasets.py`, `scripts/validate_phase2_datasets.py`

> **Mandatory Attribution Notices**
> - **ESCO:** *"This publication uses the ESCO classification of the European Commission."* (For application/service integration in later phases: *"This service uses the ESCO classification of the European Commission."*)
> - **O\*NET 31.1:** This report includes information from the **O\*NET 31.1 Database** (December 2026 Release) by the **U.S. Department of Labor, Employment and Training Administration (USDOL/ETA)**. Used under the **Creative Commons Attribution 4.0 International License (CC BY 4.0)** (https://creativecommons.org/licenses/by/4.0/). **O\*NET® is a trademark of USDOL/ETA.** CareerLens AI has modified all or some of this information (subset extraction, `IM`/`LV` pivoting, filtering of suppressed/non-relevant rows, and manual mapping to CareerLens AI categories). USDOL/ETA has not approved, endorsed, or tested these modifications.

---

## 1. Project Overview

CareerLens AI is a modular Python and Streamlit university career guidance platform. The existing codebase contains 10 curated educational career categories inside `modules/skill_matcher.py` (`CAREER_SKILL_PROFILES`) that are currently used for transparent, rule-based skill-gap analysis. Those 10 categories are **not** verified supervised machine-learning target labels, and the repository does not contain student career outcome records.

Phase 2 researches, collects, validates, and documents **official occupational reference data** from the European Commission (**ESCO**) and the U.S. Department of Labor (**O\*NET**). No Streamlit application files (`app.py`, `pages/`, `modules/`, `gemini/`) were modified during this phase.

---

## 2. Purpose of the Occupational Reference Dataset

The prepared dataset provides an auditable, official-source baseline describing:
- Standardized computing and design **occupations** (official IDs, labels, descriptions, alternate titles).
- Associated **technical skills, knowledge, abilities, software technologies, and transferable skills**.
- Official **occupation–skill relationships** (ESCO `essential`/`optional`; O\*NET Importance `IM`, Level `LV`, `Hot Technology`, and `In Demand`).

This reference dataset is intended for **evidence-based skill-gap comparison and curriculum/roadmap grounding** in a later integration phase—**not** for claiming student career prediction accuracy.

---

## 3. Official Data Sources

| Source | Official Website | Download / API Endpoint | Release / Version Used |
|---|---|---|---|
| **ESCO** (European Skills, Competences, Qualifications and Occupations) | https://esco.ec.europa.eu/ | REST API: `https://ec.europa.eu/esco/api` (Portal: https://esco.ec.europa.eu/en/use-esco/download) | `v1.2.1` (`selectedVersion=v1.2.1` requested via official API) |
| **O\*NET Database** | https://www.onetonline.org/ | Archive: https://www.onetcenter.org/dl_files/database/db_31_1_csv.zip (Portal: https://www.onetcenter.org/database.html) | `O*NET 31.1` — **December 2026 Release** |

*O\*NET archive integrity:* `db_31_1_csv.zip` (`16,239,249` bytes), SHA-256: `34cc83255d3b112094f404470b2b122dee955261c56fed4a5fc7271ec3edb9cf` (recorded in `data/reference/source_manifest.json`).

---

## 4. ESCO Dataset Structure

Extracted via the official European Commission ESCO REST API (`language=en`, `selectedVersion=v1.2.1`):

- **`data/raw/esco_occupations.csv`** (`13` rows, `10,056` bytes)  
  Columns: `occupation_uri`, `preferred_label`, `isco_code`, `status`, `description`, `alternative_labels`, `source_version`
- **`data/raw/esco_skills.csv`** (`472` rows, `183,575` bytes)  
  Columns: `skill_uri`, `preferred_label`, `description`, `skill_type`, `skill_type_uri`, `reuse_level`, `source_version`
  - Actual `skill_type` distribution: `knowledge`: **252**, `skill`: **218**, blank (`""`): **2** (`ICT safety` and `digital data processing` — API omitted `hasSkillType`; left blank rather than invented).
  - Missing `reuse_level`: **2** blank entries (the same two concepts: `ICT safety` and `digital data processing`; preserved blank rather than invented).
- **`data/raw/esco_occupation_skill_relations.csv`** (`922` rows, `159,945` bytes)  
  Columns: `occupation_uri`, `skill_uri`, `relationship_type`, `source_version`
  - Actual `relationship_type` distribution: `essential`: **380**, `optional`: **542**.

Note: The ESCO portal download page (`https://esco.ec.europa.eu/en/use-esco/download`) uses an interactive confirmation form with no direct static ZIP URL in HTML, so data was collected reproducibly via the official European Commission ESCO REST API (`https://ec.europa.eu/esco/api/resource/occupation` and `/resource/skill`).

---

## 5. O\*NET Dataset Structure

O\*NET **31.1 (December 2026 Release)** uses an updated CSV schema documented at https://www.onetcenter.org/dictionary/31.1/csv/. Rather than legacy `Skills.csv` and `Technology Skills.csv`, the archive contains `essential_skills.csv`, `transferable_skills.csv`, and `software_skills.csv`.

Source files inspected and used from `db_31_1_csv.zip` (49 archive entries total):
- `occupation_data.csv` (`1,016` occupations total; **8** unique SOC codes mapped to CareerLens AI)
- `content_model_reference.csv` (`3,006` elements — used for official descriptions)
- `job_titles.csv` (`54,295` rows — used for alternate titles and modern role mapping evidence)
- `essential_skills.csv` (`18,200` rows — `IM` Importance & `LV` Level ratings)
- `transferable_skills.csv` (`45,500` rows — `IM` Importance & `LV` Level ratings)
- `knowledge.csv` (`60,060` rows — `IM` Importance & `LV` Level ratings)
- `abilities.csv` (`94,640` rows — `IM` Importance & `LV` Level ratings)
- `software_skills.csv` (`31,821` rows — workplace technology examples with `Hot Technology` and `In Demand` flags)

Standardized raw extracts generated:
- **`data/raw/onet_occupations.csv`** (`8` rows, `12,002` bytes)  
  Columns: `onet_soc_code`, `title`, `description`, `alternate_titles`, `source_version`
  - *Alternate titles truncation limitation:* `scripts/prepare_phase2_datasets.py` retains at most **40** unique alternate titles (`[:40]`) per O\*NET occupation. This affects 4 of the 8 mapped occupations: `15-1212.00` (**40 / 87** retained), `15-1252.00` (**40 / 94** retained), `15-1254.00` (**40 / 57** retained), and `15-1255.00` (**40 / 47** retained). The remaining 4 occupations retained all titles (`15-1221.00`: `31/31`, `15-1299.08`: `37/37`, `15-2051.00`: `29/29`, `15-2051.01`: `27/27`). This truncation limits display breadth only and does not invalidate the occupational records.
- **`data/raw/onet_skills.csv`** (`802` rows, `185,907` bytes)  
  Columns: `skill_id`, `source_element_id`, `element_name`, `description`, `skill_type`, `workplace_example`, `source_version`
  - Actual `skill_type` distribution: `software_skill`: **682**, `ability`: **52**, `knowledge`: **33**, `transferable_skill`: **25**, `essential_skill`: **10**.
- **`data/raw/onet_occupation_skill_relations.csv`** (`2,843` rows, `326,698` bytes)  
  Columns: `onet_soc_code`, `skill_id`, `source_element_id`, `skill_type`, `relationship_type`, `importance`, `level`, `hot_technology`, `in_demand`, `date`, `domain_source`, `source_version`
  - Exact excluded row counts across the 8 mapped SOC codes (`Recommend Suppress = Y` / `Not Relevant = Y`):
    - `essential_skills.csv` (`160` mapped rows): **3** suppressed, **0** not relevant.
    - `transferable_skills.csv` (`400` mapped rows): **13** suppressed, **25** not relevant.
    - `knowledge.csv` (`528` mapped rows): **35** suppressed, **72** not relevant.
    - `abilities.csv` (`832` mapped rows): **1** suppressed, **139** not relevant.
    - **Total excluded:** **52** suppressed, **236** not relevant.
  - Missing `level` (`LV`) values: **257** rated rows retain a valid `importance` (`IM`) value while `level` (`LV`) is blank (because the `LV` row was suppressed or marked `Not Relevant = Y` by O\*NET, while `IM` remained valid). Missing `LV` values are left blank and never filled artificially.

*Identifier handling note:* Rated O\*NET elements (`essential_skill`, `transferable_skill`, `knowledge`, `ability`) keep their official Content Model `Element ID` (e.g., `2.A.1.a`) directly as `skill_id`. Because `software_skills.csv` lists multiple concrete tools (e.g., `Python`, `Docker`) under one parent category `Element ID` (e.g., `2.E.7.e`), each software tool is keyed cleanly as `<Element ID>::<Workplace Example>` while storing the verbatim official `Element ID` in `source_element_id`.

---

## 6. Source Versions and Download Dates

| Source | Version | Release Date | Download Date (UTC) | Original File / Endpoint |
|---|---|---|---|---|
| ESCO | `v1.2.1` (requested via API) | Current portal version listed `v1.2.1` | `2026-12-31` | `https://ec.europa.eu/esco/api/resource/{occupation,skill}` |
| O\*NET | `O*NET 31.1` | December 2026 Release (HTTP `Last-Modified: Tue, 15 Dec 2026 05:13:43 GMT`) | `2026-12-31` | `db_31_1_csv.zip` |

*Note on ESCO API version verification:* The ESCO REST API accepted `selectedVersion=v1.2.1` and returned HTTP 200, though the `self` link in returned JSON omits the version query parameter; exact bulk CSV snapshot verification against a signed portal download is noted as a minor caveat.

---

## 7. Licence and Attribution Details

| Source | Licence / Legal Basis | Official URL | Commercial / Non-Commercial Reuse | Required Attribution & Modification Notice |
|---|---|---|---|---|
| **ESCO dataset** | **Commission Decision 2011/833/EU** on the reuse of Commission documents (OJ L 330, 14.12.2011, p. 39) | https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32011D0833 and https://commission.europa.eu/legal-notice_en | Permitted free of charge for commercial and non-commercial purposes (excluding third-party rights/logos). | Services/tools: *"This service uses the ESCO classification of the European Commission."* Publications: *"This publication uses the ESCO classification of the European Commission."* Indicate clearly when data is filtered, adapted, or transformed. |
| **O\*NET 31.1 dataset** | **Creative Commons Attribution 4.0 International (CC BY 4.0)** | https://www.onetcenter.org/license_db.html and https://creativecommons.org/licenses/by/4.0/ | Permitted to share and adapt for any purpose, provided attribution is given. | Identify **O\*NET 31.1 Database** and **U.S. Department of Labor, Employment and Training Administration (USDOL/ETA)**, link to CC BY 4.0, include **O\*NET® is a trademark of USDOL/ETA**, indicate changes made, and note that USDOL/ETA has not approved, endorsed, or tested the modifications. |
| **ESCO API / software components** | Service/API terms separate from the underlying ESCO classification dataset | https://esco.ec.europa.eu/en/use-esco/use-esco-services-api | API access is subject to European Commission service availability and rate/usage conditions; software tooling licences (e.g., Python libraries such as `requests`) apply strictly to the software, **not** to the occupational datasets. | Do not conflate API/software licences with ESCO or O\*NET dataset licences. |

*Recommended O\*NET 31.1 attribution statement (for documentation & UI):*
> *"This project includes information from the O\*NET 31.1 Database by the U.S. Department of Labor, Employment and Training Administration (USDOL/ETA). Used under the CC BY 4.0 license (https://creativecommons.org/licenses/by/4.0/). O\*NET® is a trademark of USDOL/ETA. CareerLens AI has modified all or some of this information. USDOL/ETA has not approved, endorsed, or tested these modifications."*

*Note:* ESCO and O\*NET operate under **different** legal instruments (Commission Decision 2011/833/EU vs. CC BY 4.0). Both permit reuse with attribution and modification notices; redistribution of third-party-mapped subcomponents outside official EU ownership should be reviewed before external publication.

---

## 8. The 10 CareerLens Category Mappings

Full mapping table with justifications and limitations is stored in **`data/reference/career_mapping.csv`** (`25` total rows; all `25` are manually reviewed and flagged `manual_mapping=Yes`).

| CareerLens Category | Source | Official ID | Official Label | Mapping Type | Confidence |
|---|---|---|---|---|---|
| Data Scientist | ESCO | `.../occupation/258e46f9-0075-4a2e-adae-1ff0477e0f30` | `data scientist` | Direct match | High |
| Data Scientist | O\*NET | `15-2051.00` | `Data Scientists` | Direct match | High |
| Machine Learning Engineer | ESCO | `.../occupation/35553663-deab-4d9a-bf22-15c1625d28e8` | `artificial intelligence engineer` | Close occupational equivalent | High |
| Machine Learning Engineer | O\*NET | `15-1221.00` | `Computer and Information Research Scientists` | Related occupation | Medium |
| Computer Vision Engineer | ESCO | `.../occupation/1c5a45b9-440e-4726-b565-16a952abd341` | `computer vision engineer` | Direct match | High |
| Computer Vision Engineer | O\*NET | `15-1221.00` | `Computer and Information Research Scientists` | Related occupation | Medium |
| Data Analyst | ESCO | `.../occupation/d3edb8f8-3a06-47a0-8fb9-9b212c006aa2` | `data analyst` | Direct match | High |
| Data Analyst | O\*NET | `15-2051.01` | `Business Intelligence Analysts` | Close occupational equivalent | Medium |
| Software Engineer | ESCO | `.../occupation/f2b15a0e-e65a-438a-affb-29b9d50b77d1` | `software developer` | Close occupational equivalent | High |
| Software Engineer | O\*NET | `15-1252.00` | `Software Developers` | Close occupational equivalent | High |
| Full-Stack Web Developer | ESCO | `.../occupation/c40a2919-48a9-40ea-b506-1f34f693496d` | `web developer` | Close occupational equivalent | High |
| Full-Stack Web Developer | O\*NET | `15-1254.00` | `Web Developers` | Close occupational equivalent | High |
| Cloud / DevOps Engineer | ESCO | `.../occupation/cc867bee-ab5c-427f-9244-f7a204d9574b` | `cloud DevOps engineer` | Direct match | High |
| Cloud / DevOps Engineer | ESCO | `.../occupation/349ee6f6-c295-4c38-9b98-48765b55280e` | `cloud engineer` | Close occupational equivalent | High |
| Cloud / DevOps Engineer | O\*NET | `15-1299.08` | `Computer Systems Engineers/Architects` | Related occupation | Medium |
| Cloud / DevOps Engineer | O\*NET | `15-1252.00` | `Software Developers` | Related occupation | Medium |
| Cybersecurity Analyst | ESCO | `.../occupation/0ce5a9f4-e00a-4bbe-b255-3c63407167a4` | `cyber incident responder` | Close occupational equivalent | High |
| Cybersecurity Analyst | ESCO | `.../occupation/7754d570-9519-48c2-b1c9-8e165f8bca0f` | `cybersecurity risk manager` | Related occupation | Medium |
| Cybersecurity Analyst | O\*NET | `15-1212.00` | `Information Security Analysts` | Direct match | High |
| UI/UX Designer | ESCO | `.../occupation/96e20037-0a25-4bf6-a25e-808d1605d890` | `user interface designer` | Close occupational equivalent | High |
| UI/UX Designer | ESCO | `.../occupation/faed411a-f920-4100-86a8-b877928b429c` | `user experience analyst` | Close occupational equivalent | Medium |
| UI/UX Designer | O\*NET | `15-1255.00` | `Web and Digital Interface Designers` | Close occupational equivalent | High |
| AI / NLP Engineer | ESCO | `.../occupation/35553663-deab-4d9a-bf22-15c1625d28e8` | `artificial intelligence engineer` | Close occupational equivalent | High |
| AI / NLP Engineer | ESCO | `.../occupation/4874fa37-0cd1-4a68-aed8-a838851f242d` | `language engineer` | Close occupational equivalent | Medium |
| AI / NLP Engineer | O\*NET | `15-1221.00` | `Computer and Information Research Scientists` | Related occupation | Medium |

*(Full ESCO URIs use prefix `http://data.europa.eu/esco/`.)*

---

## 9. Technical Skills Identified (Official Records Only)

Examples verified directly inside the generated CSVs (without auto-merging ESCO and O\*NET labels):

- **ESCO (`esco_skills.csv`, `skill_uri` preserved):**
  - `Python (computer programming)` (`knowledge`), `Java (computer programming)` (`knowledge`), `JavaScript` (`knowledge`), `SQL` (`knowledge`), `NoSQL` (`knowledge`)
  - `machine learning` (`knowledge`), `utilise machine learning` (`skill`), `deep learning` (`knowledge`), `computer vision` (`knowledge`), `develop computer vision system` (`skill`), `digital image processing` (`knowledge`), `natural language processing` (`knowledge`)
  - `perform data analysis` (`skill`), `perform online data analysis` (`skill`), `design cloud architecture` (`skill`), `plan migration to cloud` (`skill`), `DevOps` (`knowledge`), `levels of software testing` (`knowledge`), `web programming` (`knowledge`), `web analytics` (`knowledge`)
  - `handle cybersecurity incidents` (`skill`), `implement ICT security policies` (`skill`), `manage system security` (`skill`), `cloud security and compliance` (`knowledge`), `design user interface` (`skill`), `create prototype of user experience solutions` (`skill`)
- **O\*NET 31.1 (`onet_skills.csv`, `software_skill` category linked to official `Element ID`):**
  - `Python` (`2.E.7.e`), `R` (`2.E.7.e`), `C++` (`2.E.7.e`), `JavaScript` (`2.E.7.h`), `React` (`2.E.7.h`), `Node.js` (`2.E.7.h`)
  - `PyTorch` (`2.E.6.f`), `TensorFlow` (`2.E.9.d`), `Scikit-learn` (`2.E.7.b`), `Microsoft Power BI` (`2.E.6.m`), `Tableau` (`2.E.6.m`)
  - `Docker` (`2.E.10.a`), `Git` (`2.E.5.c`), `GitHub` (`2.E.10.a`), `Kubernetes` (`2.E.10.a`), `Linux` (`2.E.13.c`), `Figma` (`2.E.7.d`), `Wireshark` (`2.E.11.a`)

Cross-source labels (e.g., ESCO `Python (computer programming)` vs. O\*NET `Python`, or ESCO `develop computer vision system` vs. O\*NET parent knowledge) are **not automatically merged**; any future equivalence table should be maintained separately.

---

## 10. Transferable Skills Identified (Official Records Only)

- **ESCO cross-sector / transferable skills (`esco_skills.csv`):**
  - Examples verified in output: `communicate with stakeholders`, `troubleshoot`, `solve ICT system problems`, `develop creative ideas`, `conduct quantitative research`, `conduct research interview`, `research design`, `evaluate research activities`, `visual presentation techniques`, `operational research`, `decision support systems`, `apply research ethics and scientific integrity principles in research activities`.
- **O\*NET 31.1 `essential_skills` (`10` elements):**
  - `Reading Comprehension` (`2.A.1.a`), `Active Listening` (`2.A.1.b`), `Writing` (`2.A.1.c`), `Speaking` (`2.A.1.d`), `Mathematics` (`2.A.1.e`), `Science` (`2.A.1.f`), `Critical Thinking` (`2.A.2.a`), `Active Learning` (`2.A.2.b`), `Learning Strategies` (`2.A.2.c`), `Monitoring` (`2.A.2.d`).
- **O\*NET 31.1 `transferable_skills` (`25` elements):**
  - Includes `Complex Problem Solving` (`2.B.2.i`), `Systems Analysis` (`2.B.4.g`), `Systems Evaluation` (`2.B.4.h`), `Judgment and Decision Making` (`2.B.4.e`), `Troubleshooting` (`2.B.3.k`), `Quality Control Analysis` (`2.B.3.m`), `Operations Analysis` (`2.B.3.a`), `Programming` (`2.B.3.e`), `Technology Design` (`2.B.3.b`), `Time Management` (`2.B.5.a`), `Coordination` (`2.B.1.b`), `Social Perceptiveness` (`2.B.1.a`), `Persuasion` (`2.B.1.c`), `Negotiation` (`2.B.1.d`), `Instructing` (`2.B.1.e`), `Service Orientation` (`2.B.1.f`).

---

## 11. Occupation–Skill Relationship Methodology

- **ESCO:** Extracted exclusively from each occupation's official `_links.hasEssentialSkill` (`relationship_type = "essential"`) and `_links.hasOptionalSkill` (`relationship_type = "optional"`) arrays returned by the ESCO API. No skills were linked by name matching.
- **O\*NET 31.1:** Extracted exclusively from the official `essential_skills.csv`, `transferable_skills.csv`, `knowledge.csv`, `abilities.csv`, and `software_skills.csv` tables joined on `O*NET-SOC Code` and `Element ID`. For rated domains, `IM` (Importance, 1–5 scale) and `LV` (Level, 0–7 scale) rows were pivoted into separate `importance` and `level` columns. Suppressed (`Recommend Suppress = Y`) and non-relevant (`Not Relevant = Y`) rows were excluded.
- **Cross-source distinction:** ESCO's categorical `essential`/`optional` tag and O\*NET's numeric `importance`/`level` ratings measure **different constructs** and are never converted into a synthetic shared score.

---

## 12. Unified Schema Explanation (`data/processed/occupation_skill_profiles.csv`)

Total rows: **`4,972`** (`3,859,595` bytes) — **ESCO:** `1,011` rows | **O\*NET:** `3,961` rows.

| Column | Purpose | Source Semantics |
|---|---|---|
| `careerlens_category` | One of the 10 CareerLens AI categories | Mapping key |
| `source_system` | `ESCO` or `O*NET` | Distinguishes provenance |
| `source_version` | `ESCO v1.2.1 (API)` or `O*NET 31.1` | Version traceability |
| `occupation_id` | Official ESCO URI or O\*NET-SOC code | Original source ID |
| `occupation_label` | Official occupation title | Original source label |
| `occupation_description` | Official description text | Verbatim source text |
| `skill_id` | Official ESCO skill URI or O\*NET Element ID (`Element ID::Example` for software) | Original source ID |
| `skill_label` | Official skill/element/tool name | Original source label |
| `skill_description` | Official description (O\*NET software includes category description) | Source text |
| `skill_type` | ESCO (`skill`/`knowledge`/blank) or O\*NET (`essential_skill`/`transferable_skill`/`knowledge`/`ability`/`software_skill`) | Source-specific |
| `relationship_type` | ESCO (`essential`/`optional`) or O\*NET (`onet_*`) | Source-specific |
| `relationship_strength` | Left empty (no cross-source fabricated score) | Reserved / empty |
| `importance` | O\*NET `IM` Data Value (blank for ESCO & software) | 1–5 scale |
| `level` | O\*NET `LV` Data Value (blank for ESCO & software) | 0–7 scale |
| `hot_technology` | O\*NET `software_skills.csv` flag (`Y`/`N`, blank otherwise) | O\*NET-only |
| `in_demand` | O\*NET `software_skills.csv` flag (`Y`/`N`, blank otherwise) | O\*NET-only |
| `mapping_type` | `Direct match` / `Close occupational equivalent` / `Related occupation` | From `career_mapping.csv` |
| `mapping_confidence` | `High` / `Medium` | From `career_mapping.csv` |
| `manual_mapping` | `Yes` (all 25 rows manually reviewed) | Transparency flag |
| `evidence_source` | Exact API endpoint or O\*NET CSV table origin | Auditability |

Rows per CareerLens category in `occupation_skill_profiles.csv`:

| CareerLens Category | Total Profile Rows |
|---|---:|
| Cloud / DevOps Engineer | 1,012 |
| Software Engineer | 658 |
| Cybersecurity Analyst | 512 |
| UI/UX Designer | 496 |
| Full-Stack Web Developer | 474 |
| AI / NLP Engineer | 417 |
| Data Analyst | 390 |
| Machine Learning Engineer | 373 |
| Computer Vision Engineer | 336 |
| Data Scientist | 304 |

*(Categories with multiple mapped occupations in `career_mapping.csv`—such as Cloud / DevOps Engineer with 2 ESCO + 2 O\*NET occupations—naturally have higher row counts. No duplicate `(careerlens_category, source_system, occupation_id, skill_id)` keys exist.)*

---

## 13. Manual Mappings and Assumptions

- All `25` rows in `career_mapping.csv` were created via manual review of official occupation labels, descriptions, ESCO `alternativeLabel` lists, and O\*NET 31.1 `job_titles.csv` entries.
- Shared parent occupations are intentionally documented rather than hidden:
  - O\*NET `15-1221.00` (*Computer and Information Research Scientists*) serves as a **Related occupation** parent for `Machine Learning Engineer`, `Computer Vision Engineer`, and `AI / NLP Engineer`.
  - O\*NET `15-1252.00` (*Software Developers*) serves both `Software Engineer` (**Close occupational equivalent**) and `Cloud / DevOps Engineer` (**Related occupation**).
  - ESCO `artificial intelligence engineer` (`.../35553663-deab-4d9a-bf22-15c1625d28e8`) serves both `Machine Learning Engineer` and `AI / NLP Engineer`.
- No assumptions were made equating ESCO `essential` with a specific numeric O\*NET `IM` threshold.

---

## 14. Occupations with No Reliable Mapping

All `10` CareerLens AI categories have at least one mapped official occupation in **both** ESCO and O\*NET (`0` completely unmapped categories). However, the following **source-specific granularity gaps** exist where no standalone **direct** official occupation exists:

- **O\*NET 31.1:** No standalone SOC code exists for **Machine Learning Engineer**, **Computer Vision Engineer**, **AI / NLP Engineer** (all mapped as `Related occupation` to `15-1221.00`), or **Cloud / DevOps Engineer** (mapped as `Related occupation` to `15-1299.08` and `15-1252.00`).
- **O\*NET 31.1:** **Data Analyst** has no standalone generic SOC code (`15-2051.01` *Business Intelligence Analysts* is used as a `Close occupational equivalent`).
- **ESCO `v1.2.1`:** No separate **Full-Stack Web Developer** vs. front-end/back-end split (`web developer` covers all); **UI/UX Designer** is split across `user interface designer` and `user experience analyst`; **AI / NLP Engineer** shares `artificial intelligence engineer` with ML Engineer alongside translation-leaning `language engineer`.

---

## 15. Data Quality Validation Results

Executed via `scripts/validate_phase2_datasets.py` — output saved in `data/reference/validation_summary.json`.

**Overall Status:** `ALL CHECKS PASSED` (`17/17` validation checks passed)

| Validation Metric | Verified Count |
|---|---:|
| Total occupations (`ESCO` + `O*NET`) | **21** (`13` ESCO + `8` O\*NET) |
| Total unique skills/elements (`ESCO` + `O*NET`) | **1,274** (`472` ESCO + `802` O\*NET) |
| Total official occupation–skill relationships | **3,765** (`922` ESCO + `2,843` O\*NET) |
| Total unified profile rows (`occupation_skill_profiles.csv`) | **4,972** (`1,011` ESCO + `3,961` O\*NET) |
| Mapped CareerLens categories | **10 / 10** |
| Unmapped CareerLens categories | **0** |
| Direct match mappings | **6** |
| Close occupational equivalent mappings | **13** |
| Related occupation mappings | **6** |
| No reliable match mappings | **0** |
| Mapping confidence counts | `High`: **16**, `Medium`: **9** |
| Manual mapping rows flagged (`manual_mapping=Yes`) | **25 / 25** |
| Duplicate occupations / skills / relationships | **0** |
| Invalid foreign-key references | **0** |
| Missing occupation IDs / skill IDs | **0** |
| ESCO skills with empty `description` | **0** |
| ESCO skills with empty `skill_type` | **2** (`ICT safety`, `digital data processing` — omitted by API) |
| ESCO skills with empty `reuse_level` | **2** (`ICT safety`, `digital data processing` — omitted by API) |
| O\*NET rated profile rows with blank `LV` (valid `IM` retained) | **257** (excluded `LV` rows marked suppressed/not relevant by O\*NET) |
| O\*NET skills/elements with empty `description` | **0** |

---

## 16. Dataset Limitations

1. **Parent occupation dilution:** Shared O\*NET parent codes (`15-1221.00`, `15-1252.00`) represent broader worker populations; their `IM`/`LV` ratings are not exclusive to ML, CV, NLP, or DevOps engineers.
2. **Geographic scope:** ESCO reflects the European labour market; O\*NET reflects the U.S. labour market. Entry-level graduate expectations in other regions (e.g., Sri Lanka / South Asia) may differ.
3. **Unmerged cross-source vocabulary:** ESCO and O\*NET use distinct naming conventions and ID schemes; no automatic string merging was performed.
4. **Software skill ratings:** O\*NET `software_skills.csv` provides `Hot Technology` and `In Demand` binary flags rather than numeric `IM`/`LV` scores.
5. **Two blank ESCO `skill_type` and `reuse_level` values:** Preserved honestly as blank (`ICT safety`, `digital data processing`) because the ESCO API omitted `hasSkillType` and `hasReuseLevel`.
6. **O\*NET `alternate_titles` truncation (`[:40]`):** Four mapped occupations retain only 40 of their official alternate titles (`15-1212.00`: 40/87; `15-1252.00`: 40/94; `15-1254.00`: 40/57; `15-1255.00`: 40/47). Occupational IDs, descriptions, and skill links are unaffected.
7. **257 blank O\*NET `LV` rows:** Rated rows retain valid `IM` values while `LV` is blank because O\*NET flagged those `LV` ratings as suppressed or not relevant.
8. **ESCO bulk archive note:** Data came from the official ESCO REST API rather than an interactive portal ZIP snapshot; a bulk CSV comparison can be run if needed for archival verification.
9. **Not yet integrated (in Phase 2):** Integration is handled separately in Phase 3.

---

## 17. Difference Between Occupational Reference Data and Student-Labelled Training Data

| Property | Occupational Reference Data (This Phase) | Student-Labelled ML Training Data (Needed for Supervised ML) |
|---|---|---|
| **Unit of observation** | An official occupation + skill/element | An individual student / graduate record |
| **Inputs (X)** | N/A — describes roles, not students | Student academics, skills, languages, projects, ratings |
| **Target (y)** | N/A — CareerLens categories are manual mapping labels | Verified actual career outcome / role entered |
| **Suitable use** | Skill-gap checklists, reference transparency, RAG/Gemini grounding, UI exploration | Training/evaluating `RandomForestClassifier` with genuine accuracy/F1 |
| **Misuse warning** | **Never** treat `occupation_skill_profiles.csv` rows as student records or report fabricated classifier accuracy from them. | — |

---

## 18. Recommendations for Phase 3

1. **Skill-Gap Integration (Safe & Immediate):** Build a read-only loader in `modules/` that supplements `CAREER_SKILL_PROFILES` with verifiable ESCO `essential` skills and O\*NET high-importance (`IM >= 3.5`) / `Hot Technology` items—keeping source attribution and official IDs visible in the UI, and displaying the required ESCO & O\*NET attribution notices.
2. **Separate Cross-Source Skill Equivalence Table:** Curate a small, reviewed `data/reference/skill_crosswalk.csv` linking ESCO URIs, O\*NET Element IDs/tools, and `SKILL_CATALOG` canonical names without mutating raw files.
3. **Genuine ML Career Prediction Path:** To train a real supervised classifier (`RandomForestClassifier` / `DecisionTreeClassifier`), separately acquire and document a **real student/graduate career outcome dataset** (and resolve the Windows Application Control `scikit-learn` DLL block, e.g., by training in Google Colab and exporting to ONNX for `onnxruntime`).
4. **Repository Hygiene:** Before committing `data/processed/occupation_skill_profiles.csv` (`3,859,595` bytes / `~3.68 MiB`) and `data/raw/*.csv` (`878,183` bytes / `~0.84 MiB`), verify whether the full processed table should be committed directly or regenerated via `scripts/prepare_phase2_datasets.py`.
