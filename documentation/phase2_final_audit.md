# Phase 2 Final Independent Audit Report — CareerLens AI

**Audit Target:** Phase 2 Official Occupational Reference Dataset (`ESCO v1.2.1` + `O*NET 31.1`)  
**Audit Date (UTC):** `2026-12-31`  
**Audit Mode:** Strictly Read-Only (no existing files modified, no datasets regenerated, no application code touched, no Git commits/pushes)

**Files Audited:**
- `documentation/phase2_dataset_report.md`
- `data/reference/career_mapping.csv`
- `data/reference/source_manifest.json`
- `data/reference/validation_summary.json`
- `data/processed/occupation_skill_profiles.csv`
- Cross-checked directly against all 6 files in `data/raw/` and the downloaded official `db_31_1_csv.zip` archive.

---

## Executive Summary

All core data integrity, foreign-key, official identifier, row-reconciliation, and non-fabrication checks passed independently. Every count reported in `phase2_dataset_report.md`, `source_manifest.json`, and `validation_summary.json` matches the actual CSV files exactly, with **zero** fabricated records, **zero** duplicate keys, and **zero** broken foreign keys.

A small set of **minor documentation, attribution-wording, and data-truncation warnings** were identified and are documented below. None compromise the validity of the raw or processed occupational reference data.

| # | Audit Task | Status | Summary |
|---|---|---|---|
| 1 | CareerLens category mappings vs. official labels & IDs | **PASS** | 25/25 mappings match raw official IDs and exact titles; 1 minor truncated citation of an O\*NET alternate title. |
| 2 | Distinction between `Direct match`, `Close occupational equivalent`, and `Related occupation` | **PASS** | Clearly distinguished in both `career_mapping.csv` and `occupation_skill_profiles.csv`, with explicit limitation notes. |
| 3 | All 10 categories mapped in both ESCO and O\*NET | **PASS** | Independently confirmed: 10/10 categories have ≥ 1 ESCO and ≥ 1 O\*NET mapping (using broader `Related occupation` parents where no standalone SOC code exists). |
| 4 | Reconciliation of `3,765` raw relations vs. `4,972` unified profile rows | **PASS** | Exactly reconciled: `3,765` raw relations + `1,207` shared-occupation category expansions = `4,972` rows. |
| 5 | Foreign-key integrity against raw CSV files | **PASS** | 0 broken occupation or skill references across all raw and processed CSVs. |
| 6 | Duplicate or incorrectly assigned occupation–skill relationships | **PASS** | 0 duplicates at `(occ, skill)` raw level and `(cat, src, occ, skill)` profile level; 0 misassigned rows. *(See `WARNING` on within-category multi-occupation skill overlap for Phase 3.)* |
| 7 | ESCO & O\*NET licence and attribution verification | **WARNING** | Legal bases are accurate, but `phase2_dataset_report.md` omits 3 recommended O\*NET CC BY 4.0 wording elements (license URL, trademark notice, USDOL/ETA non-endorsement). |
| 8 | Preservation of source-specific relationship semantics & O\*NET `IM`/`LV` | **PASS** | 100% verbatim match to raw files; `relationship_strength` intentionally left empty; ESCO and O\*NET fields never conflated. *(Minor documentation gap on 257 blank `LV` rows.)* |
| 9 | Unsupported assumptions, misleading claims, or incomplete documentation | **WARNING** | 5 minor documentation omissions/inaccuracies found (alt-title truncation at 40, raw CSV total byte size wording, 257 blank `LV` rows / suppressed counts, 1 abbreviated job title citation, ESCO API version-pinning caveat, 2 blank `reuse_level`). |
| 10 | Report counts vs. actual CSV files | **PASS** | Every dataset, mapping, skill-type, relationship, and category count in the report matches the actual CSVs verbatim. |

---

## Detailed Audit Findings

### Task 1 — Verify Every CareerLens Category Mapping Against Official Labels & IDs
**Status:** `PASS` *(with 1 minor citation note in Task 9)*

- Verified all **25** rows in `data/reference/career_mapping.csv` against `data/raw/esco_occupations.csv` (**13** unique ESCO URIs) and `data/raw/onet_occupations.csv` (**8** unique O\*NET-SOC codes).
- **ID & Label Mismatches:** `0` (`Mismatches: []`). Every `source_occupation_id` exists in its raw occupation table, and every `source_occupation_label` matches the raw `preferred_label` (ESCO) or `title` (O\*NET) character-for-character.
- Verified referenced O\*NET `job_titles.csv` evidence directly against `db_31_1_csv.zip`:
  - `15-1221.00`: `Machine Learning Engineer`, `Machine Learning Software Engineer`, `Computer Vision Scientist`, `AI Engineer (Artificial Intelligence Engineer)`, `NLP Engineer (Natural Language Processing Engineer)` — all `True`.
  - `15-1252.00`: `Computer Software Engineer`, `Computer Systems Software Engineer`, `DevOps Engineer (Development Operations Engineer)`, `DevOps Architect (Development and Operations Architect)` — all `True`. `DevOps Developer` is recorded in `job_titles.csv` with the full string `DevOps Developer (Development and Operations Developer)` (abbreviated in `career_mapping.csv` row 17 — noted under Task 9).
  - `15-1254.00`: `Full Stack Web Developer`, `Full Stack Developer` — all `True`.
  - `15-1255.00`: `UX Designer (User Experience Designer)`, `UI Architect (User Interface Architect)`, `UX Architect (User Experience Architect)` — all `True`.
  - `15-1299.08`: `Cloud Engineer` — `True`.
- **Archive integrity check:** `db_31_1_csv.zip` actual size (`16,239,249` bytes) and SHA-256 (`34cc83255d3b112094f404470b2b122dee955261c56fed4a5fc7271ec3edb9cf`) match `source_manifest.json` exactly.

---

### Task 2 — Distinction of `Related occupation` vs. `Direct match` & `Close occupational equivalent`
**Status:** `PASS`

- `mapping_type` values in `career_mapping.csv` (and propagated accurately to `occupation_skill_profiles.csv`):
  - `Direct match`: **6** mappings (**818** profile rows)
  - `Close occupational equivalent`: **13** mappings (**2,293** profile rows)
  - `Related occupation`: **6** mappings (**1,861** profile rows)
  - `No reliable match`: **0** mappings
- All **6** `Related occupation` mappings are honestly tagged `Medium` confidence and carry explicit parent-occupation dilution limitations (e.g., O\*NET `15-1221.00` for ML, CV, and AI/NLP; O\*NET `15-1299.08` and `15-1252.00` for Cloud / DevOps; ESCO `cybersecurity risk manager` for Cybersecurity Analyst).
- **Important analytical note:** `1,861 / 4,972` (**37.4%**) of rows in `occupation_skill_profiles.csv` come from `Related occupation` mappings—especially `Cloud / DevOps Engineer` (`937 / 1,012` rows from O\*NET `Related occupation` parents). Consumers in Phase 3 should filter or visibly badge `mapping_type` rather than treating all rows as equal direct matches.

---

### Task 3 — Why All 10 Categories Are Reported as Mapped in Both ESCO and O\*NET
**Status:** `PASS`

Independently confirmed all **10 / 10** categories contain at least one ESCO mapping and at least one O\*NET mapping:

| CareerLens Category | ESCO Mapped | O\*NET Mapped | Mapping Precision Note |
|---|---|---|---|
| Data Scientist | 1 (Direct) | 1 (Direct) | Exact match in both sources |
| Machine Learning Engineer | 1 (Close) | 1 (Related) | Broad parent SOC `15-1221.00` in O\*NET |
| Computer Vision Engineer | 1 (Direct) | 1 (Related) | Broad parent SOC `15-1221.00` in O\*NET |
| Data Analyst | 1 (Direct) | 1 (Close) | O\*NET uses BI Analysts (`15-2051.01`) |
| Software Engineer | 1 (Close) | 1 (Close) | Mapped to `software developer` / `Software Developers` |
| Full-Stack Web Developer | 1 (Close) | 1 (Close) | Mapped to general `web developer` / `Web Developers` |
| Cloud / DevOps Engineer | 1 (Direct) + 1 (Close) | 2 (Related) | O\*NET splits across `15-1299.08` and `15-1252.00` |
| Cybersecurity Analyst | 1 (Close) + 1 (Related) | 1 (Direct) | Exact match in O\*NET (`15-1212.00`) |
| UI/UX Designer | 2 (Close) | 1 (Close) | ESCO splits UI designer + UX analyst |
| AI / NLP Engineer | 2 (Close) | 1 (Related) | Shared AI engineer in ESCO; broad `15-1221.00` in O\*NET |

Because the mapping taxonomy explicitly permits `Related occupation` mappings (supported by official `job_titles.csv` / `alternativeLabel` entries), reporting `10 / 10` mapped categories is factually accurate—**provided** readers understand that 4 O\*NET categories rely on broader `Related occupation` parent codes rather than standalone direct occupations.

---

### Task 4 — Reconciliation of `3,765` Source Relations vs. `4,972` Unified Profile Rows
**Status:** `PASS`

**Confirmed:** Category-level expansion from **3 shared occupations** accounts for 100% of the `+1,207` row difference. No unexpected row inflation or fabricated records exist.

| Source | Shared Occupation ID & Label | Categories Mapped | Raw Relations | Extra Rows Added |
|---|---|---|---:|---:|
| ESCO | `.../occupation/35553663-deab-4d9a-bf22-15c1625d28e8` (`artificial intelligence engineer`) | `Machine Learning Engineer`, `AI / NLP Engineer` (2) | 89 | `1 × 89 = 89` |
| O\*NET | `15-1221.00` (`Computer and Information Research Scientists`) | `Machine Learning Engineer`, `Computer Vision Engineer`, `AI / NLP Engineer` (3) | 284 | `2 × 284 = 568` |
| O\*NET | `15-1252.00` (`Software Developers`) | `Software Engineer`, `Cloud / DevOps Engineer` (2) | 550 | `1 × 550 = 550` |
| **Total Expansion** | | | | **1,207** |

Exact reconciliation:
- **ESCO:** `922` raw relations + `89` expanded = **`1,011`** profile rows
- **O\*NET:** `2,843` raw relations + `1,118` (`568 + 550`) expanded = **`3,961`** profile rows
- **Combined:** `3,765` raw relations + `1,207` expanded = **`4,972`** profile rows
- Distinct `(source_system, occupation_id, skill_id)` triples in `occupation_skill_profiles.csv`: **`3,765`** (exact match to raw combined total).
- Distinct `(careerlens_category, source_system, occupation_id, skill_id)` quadruples: **`4,972`** (exact match to profile row count).
- Unused raw occupations: `0` ESCO, `0` O\*NET.

---

### Task 5 — Independent Foreign-Key Verification Against Raw CSVs
**Status:** `PASS`

All 8 independent foreign-key checks returned **`0` invalid references**:
- `esco_relations.occupation_uri` → `esco_occupations.occupation_uri`: `0` missing
- `esco_relations.skill_uri` → `esco_skills.skill_uri`: `0` missing
- `onet_relations.onet_soc_code` → `onet_occupations.onet_soc_code`: `0` missing
- `onet_relations.skill_id` → `onet_skills.skill_id`: `0` missing
- `occupation_skill_profiles` ESCO `occupation_id` & `skill_id` → raw ESCO tables: `0` missing
- `occupation_skill_profiles` O\*NET `occupation_id` & `skill_id` → raw O\*NET tables: `0` missing
- Cross-source `skill_id` collisions (`ESCO` vs. `O*NET`): `0`.

---

### Task 6 — Duplicate & Incorrect Assignment Checks
**Status:** `PASS` *(with Phase 3 aggregation caution)*

- Duplicate `(occupation_uri, skill_uri)` in `esco_occupation_skill_relations.csv`: **`0`**
- Duplicate `(onet_soc_code, skill_id)` in `onet_occupation_skill_relations.csv`: **`0`**
- Misassigned `(careerlens_category, source_system, occupation_id, skill_id)` rows in `occupation_skill_profiles.csv`: **`0`**
- Mismatched `relationship_type` vs. raw tables: **`0`**
- Mismatched `importance`, `level`, `hot_technology`, or `in_demand` vs. raw tables: **`0`**
- **Phase 3 caution (within-category same-source overlap — NOT a bug):** When a category maps to **2** occupations from the same source, the same `skill_id` naturally appears once per occupation:
  - `AI / NLP Engineer` (`ESCO`): 133 rows, 126 unique `skill_id`s (7 overlap)
  - `Cloud / DevOps Engineer` (`ESCO`): 75 rows, 60 unique `skill_id`s (15 overlap)
  - `Cloud / DevOps Engineer` (`O*NET`): 937 rows, 602 unique `skill_id`s (335 overlap)
  - `Cybersecurity Analyst` (`ESCO`): 147 rows, 116 unique `skill_id`s (31 overlap)
  - `UI/UX Designer` (`ESCO`): 140 rows, 124 unique `skill_id`s (16 overlap)
  
  Phase 3 loaders must deduplicate by `(careerlens_category, source_system, skill_id)` or aggregate per occupation rather than naively counting duplicate skill rows.

---

### Task 7 — ESCO & O\*NET Licence and Attribution Verification
**Status:** `WARNING`

| Source | Audit Check | Result |
|---|---|---|
| **ESCO** | Legal basis (`Commission Decision 2011/833/EU`, OJ L 330, 14.12.2011, p. 39) & exact required strings (*"This service uses the ESCO classification of the European Commission."* / *"This publication uses the ESCO classification of the European Commission."*) | **PASS** — accurately cited and matches official ESCO reuse guidance; modification notice mentioned. |
| **O\*NET 31.1** | Licence identity (**CC BY 4.0**) and URL (`https://www.onetcenter.org/license_db.html`) | **PASS** — matches official O\*NET licence page. |
| **O\*NET 31.1** | Official recommended attribution completeness | **WARNING** — `phase2_dataset_report.md` omits 3 elements from O\*NET's official recommended statement for modified data: (1) direct link to `https://creativecommons.org/licenses/by/4.0/`, (2) trademark notice `O*NET® is a trademark of USDOL/ETA.`, and (3) non-endorsement notice (*"USDOL/ETA has not approved, endorsed, or tested these modifications."*). |

*Recommended exact O\*NET attribution addition for future report/UI updates:*
> *"This project includes information from the O\*NET 31.1 Database by the U.S. Department of Labor, Employment and Training Administration (USDOL/ETA). Used under the CC BY 4.0 license (https://creativecommons.org/licenses/by/4.0/). O\*NET® is a trademark of USDOL/ETA. CareerLens AI has modified all or some of this information. USDOL/ETA has not approved, endorsed, or tested these modifications."*

---

### Task 8 — Preservation of Source-Specific Relationship Meanings & O\*NET `IM`/`LV`
**Status:** `PASS`

- ESCO profile rows (`1,011`): `relationship_type` is strictly `essential` or `optional`; `importance`, `level`, `hot_technology`, and `in_demand` are **100% blank**.
- O\*NET profile rows (`3,961`):
  - `ability`: `572` rows (`has_IM=572`, `has_LV=378`)
  - `essential_skill`: `110` rows (`has_IM=110`, `has_LV=106`)
  - `knowledge`: `363` rows (`has_IM=363`, `has_LV=263`)
  - `transferable_skill`: `275` rows (`has_IM=275`, `has_LV=225`)
  - `software_skill`: `2,641` rows (`has_IM=0`, `has_LV=0`, `has_hot_tech=2,641`)
- O\*NET numeric ranges verified valid: `importance` in `[1.0, 4.91]` (scale `1–5`), `level` in `[0.38, 6.32]` (scale `0–7`).
- O\*NET `software_skills` binary flags verified: `hot_technology` (`Y`: `844`, `N`: `1,039` in raw relations), `in_demand` (`Y`: `177`, `N`: `1,706` in raw relations).
- `relationship_strength` column: **`0` non-empty rows** (intentionally left empty — no fabricated cross-source score).
- Spot-check of blank `LV` rows confirmed proper source-flag filtering: e.g., `15-1212.00` / `1.A.1.f.1` in raw `abilities.csv` has `IM=1.00 (Not Relevant="")` and `LV=0.00 (Not Relevant="Y")`.
- O\*NET `software_skills` composite key pattern (`<Element ID>::<Workplace Example>`) cleanly covers all `682` unique software items across `82` distinct `source_element_id` values while preserving the official `Element ID`.

---

### Task 9 — Unsupported Assumptions, Misleading Claims & Incomplete Documentation
**Status:** `WARNING` (minor items only; no fabricated data)

1. **`WARNING` — Undocumented `alternate_titles` truncation (`data/raw/onet_occupations.csv`):**  
   `scripts/prepare_phase2_datasets.py` caps `alternate_titles` at `[:40]` entries, silently truncating 4 of 8 O\*NET occupations (`15-1212.00`: `40/87`, `15-1252.00`: `40/94`, `15-1254.00`: `40/57`, `15-1255.00`: `40/47`). `phase2_dataset_report.md` does not disclose this cap.
2. **`WARNING` — Minor file-size typo in `phase2_dataset_report.md` (Section 18, item 4):**  
   Report states `data/raw/*.csv` is `~0.67 MB`; actual total across the 6 raw CSV files is **`878,183` bytes** (`0.84 MiB` / `0.88 MB`).
3. **`WARNING` — Undocumented filtering counts and `257` blank `LV` rows:**  
   Report notes that suppressed and non-relevant O\*NET rows were excluded, but omits exact counts filtered across mapped SOC codes (`essential_skills`: 3 suppressed; `transferable_skills`: 13 suppressed, 25 not relevant; `knowledge`: 35 suppressed, 72 not relevant; `abilities`: 1 suppressed, 139 not relevant) and does not note that `257` rated rows retain `IM` with blank `LV`.
4. **`WARNING` — Abbreviated O\*NET job title in `career_mapping.csv` (row 17):**  
   Justification cites `'DevOps Developer'`; the exact string in O\*NET 31.1 `job_titles.csv` is `'DevOps Developer (Development and Operations Developer)'`.
5. **`WARNING` — ESCO API version confirmation & 2 blank `reuse_level` fields:**  
   Already noted as a caveat for `selectedVersion=v1.2.1` (returned `self` URL omits version parameter). Additionally, the same 2 ESCO records with blank `skill_type` (`ICT safety`, `digital data processing`) also have blank `reuse_level`, which the report didn't explicitly state.
6. **`WARNING` — Minor wording in `career_mapping.csv` row 10 (`Software Engineer` / ESCO):**  
   `mapping_method` includes `"and search ranking"`, which is weaker wording than description-based review alone (though the occupation description genuinely supports the mapping).

---

### Task 10 — Verification of Report Counts Against Actual CSV Files
**Status:** `PASS`

All quantitative claims in `documentation/phase2_dataset_report.md`, `data/reference/source_manifest.json`, and `data/reference/validation_summary.json` were cross-checked directly against disk CSVs:

| Metric | Report | Actual CSV | Match |
|---|---:|---:|---|
| ESCO occupations | 13 | 13 | **PASS** |
| ESCO unique skills | 472 | 472 | **PASS** |
| ESCO relations (`essential` / `optional`) | 922 (`380` / `542`) | 922 (`380` / `542`) | **PASS** |
| ESCO `skill_type` (`knowledge` / `skill` / blank) | 252 / 218 / 2 | 252 / 218 / 2 | **PASS** |
| O\*NET occupations | 8 | 8 | **PASS** |
| O\*NET unique skills/elements | 802 | 802 | **PASS** |
| O\*NET `skill_type` (`software_skill` / `ability` / `knowledge` / `transferable_skill` / `essential_skill`) | 682 / 52 / 33 / 25 / 10 | 682 / 52 / 33 / 25 / 10 | **PASS** |
| O\*NET relations | 2,843 | 2,843 | **PASS** |
| Total occupations / skills / raw relations | 21 / 1,274 / 3,765 | 21 / 1,274 / 3,765 | **PASS** |
| `career_mapping.csv` rows (`Direct` / `Close` / `Related` / `No match`) | 25 (`6` / `13` / `6` / `0`) | 25 (`6` / `13` / `6` / `0`) | **PASS** |
| `occupation_skill_profiles.csv` rows (`ESCO` / `O*NET`) | 4,972 (`1,011` / `3,961`) | 4,972 (`1,011` / `3,961`) | **PASS** |
| All 10 per-category profile row counts | 1,012 … 304 | Exact match | **PASS** |
| Validation checks passed | 17 / 17 | 17 / 17 | **PASS** |
| Raw CSV total size *(minor typo noted above)* | `~0.67 MB` | `0.84 MiB` (`878,183` bytes) | **WARNING** |

---

## Overall Recommendation

**APPROVE WITH MINOR CORRECTIONS**

The Phase 2 occupational reference dataset is structurally sound, fully traceable to official **ESCO v1.2.1** and **O\*NET 31.1** sources, free of duplicates and foreign-key errors, and strictly honest about the distinction between occupational reference data and student-labelled ML training data.

Before integrating into the Streamlit app in Phase 3 (or publishing externally), apply these minor documentation updates:
1. Add the full recommended **O\*NET CC BY 4.0** attribution notice (with licence link, `O*NET®` trademark, and USDOL/ETA non-endorsement sentence) to `phase2_dataset_report.md` and future UI footers.
2. Document the `[:40]` `alternate_titles` cap on `data/raw/onet_occupations.csv` (or remove the cap in a future refresh).
3. Correct the raw CSV combined size note from `~0.67 MB` to `~0.84 MiB` (`878,183` bytes), note the `257` blank `LV` rows and exact filtered-row counts, note the `2` blank ESCO `reuse_level` values, and expand `'DevOps Developer'` to `'DevOps Developer (Development and Operations Developer)'` in `career_mapping.csv`.
4. Ensure Phase 3 code handles **both** shared-occupation `Related occupation` badges **and** within-category multi-occupation `skill_id` deduplication.
