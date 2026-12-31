# Phase 2 Final Validation Report — CareerLens AI

**Date (UTC):** `2026-12-31`  
**Validation Script:** `scripts/validate_phase2_datasets.py` (unmodified)  
**Machine-Readable Output:** `data/reference/validation_summary.json`  
**Overall Phase 2 Status:** **`PASS WITH WARNINGS`** *(all 17/17 critical integrity checks passed; minor non-blocking archival caveats remain documented)*

---

## 1. Corrections Applied (from `documentation/phase2_final_audit.md`)

| Audit Item | File Updated | Change Applied |
|---|---|---|
| O\*NET CC BY 4.0 attribution wording | `documentation/phase2_dataset_report.md` | Added full recommended attribution notice including `O*NET 31.1 Database`, `USDOL/ETA`, `https://creativecommons.org/licenses/by/4.0/`, `O*NET® is a trademark of USDOL/ETA.`, modification statement, and non-endorsement sentence. Clearly distinguished O\*NET dataset licence, ESCO dataset reuse conditions, and API/software component licences. |
| O\*NET `alternate_titles` truncation | `documentation/phase2_dataset_report.md` | Documented `[:40]` cap affecting 4 SOC codes (`15-1212.00`: `40/87`, `15-1252.00`: `40/94`, `15-1254.00`: `40/57`, `15-1255.00`: `40/47`); raw file not regenerated. |
| Raw dataset combined size typo | `documentation/phase2_dataset_report.md` | Replaced `~0.67 MB` with exact **`878,183` bytes (`0.84 MiB`)**. |
| Missing-value & filtering counts | `documentation/phase2_dataset_report.md` | Documented **257** blank O\*NET `LV` rows (with valid `IM`), **2** blank ESCO `reuse_level` entries (`ICT safety`, `digital data processing`), and exact excluded O\*NET counts (`52` suppressed, `236` not relevant across the 4 rated tables). |
| Abbreviated job title label | `data/reference/career_mapping.csv` (row 17) | Changed `'DevOps Developer'` to `'DevOps Developer (Development and Operations Developer)'` only; all IDs, mapping types, confidence values, and other columns preserved. |

---

## 2. Validation Results (`17 / 17 PASSED`)

| Check | Status | Detail |
|---|---|---|
| `file_and_schema:esco_occupations` | PASS | `rows=13, cols=7, missing_cols=[]` |
| `file_and_schema:esco_skills` | PASS | `rows=472, cols=7, missing_cols=[]` |
| `file_and_schema:esco_relations` | PASS | `rows=922, cols=4, missing_cols=[]` |
| `file_and_schema:onet_occupations` | PASS | `rows=8, cols=5, missing_cols=[]` |
| `file_and_schema:onet_skills` | PASS | `rows=802, cols=7, missing_cols=[]` |
| `file_and_schema:onet_relations` | PASS | `rows=2843, cols=12, missing_cols=[]` |
| `file_and_schema:career_mapping` | PASS | `rows=25, cols=10, missing_cols=[]` |
| `file_and_schema:occupation_skill_profiles` | PASS | `rows=4972, cols=20, missing_cols=[]` |
| `missing_occupation_ids` | PASS | `0` missing across all tables |
| `missing_skill_ids` | PASS | `0` missing across all tables |
| `duplicate_occupations` | PASS | `0` duplicates |
| `duplicate_skills` | PASS | `0` duplicates |
| `duplicate_relationships` | PASS | `0` duplicates (`esco`, `onet`, and unified profiles) |
| `foreign_key_integrity` | PASS | `0` broken references across all raw tables |
| `careerlens_categories` | PASS | `10 / 10` mapped (`0` invalid, `0` unmapped) |
| `mapping_metadata_validity` | PASS | `0` invalid `mapping_type`, `mapping_confidence`, or `manual_mapping` flags |
| `official_id_format` | PASS | `0` malformed ESCO occupation or skill URIs |

---

## 3. Verified Counts

- **Occupations:** `21` (`13` ESCO + `8` O\*NET)
- **Unique skills / elements:** `1,274` (`472` ESCO + `802` O\*NET)
- **Official relationships:** `3,765` (`922` ESCO [`380` essential, `542` optional] + `2,843` O\*NET)
- **Career mappings (`career_mapping.csv`):** `25` rows (`6` Direct match, `13` Close occupational equivalent, `6` Related occupation, `0` No reliable match; `16` High, `9` Medium confidence; `25/25` `manual_mapping=Yes`)
- **Unified profile rows (`occupation_skill_profiles.csv`):** `4,972` (`1,011` ESCO + `3,961` O\*NET)
- **Raw & processed datasets:** Unchanged from Phase 2 extraction.

---

## 4. Remaining Non-Blocking Warnings

1. ESCO API `selectedVersion=v1.2.1` was passed on all requests, though the JSON `self` link omits the version query parameter (archival snapshot comparison can be performed if desired).
2. Two ESCO skills (`ICT safety`, `digital data processing`) have blank `skill_type` and `reuse_level` because the API omitted those links; left blank rather than invented.
3. Four O\*NET occupations retain the first 40 unique alternate titles (`[:40]` cap documented).
4. `257` O\*NET rated rows retain valid `IM` values with blank `LV` because O\*NET flagged those `LV` ratings as suppressed/not relevant.
5. `1,861 / 4,972` profile rows come from `Related occupation` mappings (shared parent occupations); Phase 3 must display mapping types clearly and deduplicate by `(careerlens_category, source_system, skill_id)`.
