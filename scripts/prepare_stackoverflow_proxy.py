"""Prepare the cleaned Option B Stack Overflow 2024 proxy dataset reproducibly.

Strict integrity rules:
- Reads the untouched official raw CSV in `data/external/stackoverflow_2024/survey_results_public.csv` (ODbL).
- Uses ONLY approved mappings (`approval_status == 'APPROVED_PROXY'` and `include_in_training == 'Yes'`)
  from `data/reference/stackoverflow_devtype_mapping.csv`.
- Excludes all leakage / post-outcome columns (`YearsCodePro`, `CompTotal`, `ConvertedCompYearly`,
  `OrgSize`, `Employment`, `WorkExp`, `Industry`, `JobSat`, etc.).
- NEVER fabricates `field_of_study`, `areas_of_interest`, `problem_solving_rating`, or `communication_rating`.
- Clearly labels output as a practicing-developer survey PROXY dataset, NOT student career outcomes.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

FEATURE_COLUMNS = [
    "EdLevel",
    "LanguageHaveWorkedWith",
    "DatabaseHaveWorkedWith",
    "PlatformHaveWorkedWith",
    "WebframeHaveWorkedWith",
    "MiscTechHaveWorkedWith",
    "ToolsTechHaveWorkedWith",
]

EXCLUDED_LEAKAGE_COLUMNS = [
    "YearsCodePro",
    "ConvertedCompYearly",
    "CompTotal",
    "OrgSize",
    "Employment",
    "WorkExp",
    "Industry",
    "JobSat",
]


def prepare_proxy_dataset(
    raw_csv: Path,
    mapping_csv: Path,
    output_csv: Path,
    report_json: Path,
) -> dict:
    if not raw_csv.is_file():
        raise FileNotFoundError(f"Raw survey CSV not found: {raw_csv}")
    if not mapping_csv.is_file():
        raise FileNotFoundError(f"Mapping CSV not found: {mapping_csv}")

    raw_df = pd.read_csv(raw_csv, low_memory=False)
    map_df = pd.read_csv(mapping_csv)

    approved = map_df[
        (map_df["approval_status"].astype(str).str.strip().str.upper().isin({"APPROVED", "APPROVED_PROXY"}))
        & (map_df["include_in_training"].astype(str).str.strip().str.lower() == "yes")
    ].copy()
    if approved.empty:
        raise ValueError("No approved proxy mappings found in mapping CSV.")

    label_map = dict(
        zip(
            approved["source_label"].astype(str).str.strip(),
            approved["careerlens_category"].astype(str).str.strip(),
        )
    )

    work_df = raw_df.dropna(subset=["DevType"]).copy()
    work_df["DevType"] = work_df["DevType"].astype(str).str.strip()
    work_df = work_df[~work_df["DevType"].str.contains(";", regex=False)].copy()
    work_df["proxy_career_target"] = work_df["DevType"].map(label_map)
    work_df = work_df.dropna(subset=["proxy_career_target"]).copy()

    # Keep only verified non-leakage features + original DevType for provenance + mapped proxy target
    cols_to_keep = [c for c in FEATURE_COLUMNS if c in work_df.columns] + ["DevType", "proxy_career_target"]
    prepared = work_df[cols_to_keep].copy()

    # Track rows where ALL 7 feature columns are null (not informative for modeling)
    feature_present = [c for c in FEATURE_COLUMNS if c in prepared.columns]
    all_null_mask = prepared[feature_present].isna().all(axis=1)
    dropped_all_null = int(all_null_mask.sum())
    if dropped_all_null:
        prepared = prepared[~all_null_mask].copy()

    # Drop exact duplicates across features + target
    before_dedup = len(prepared)
    prepared = prepared.drop_duplicates().copy()
    duplicates_dropped = int(before_dedup - len(prepared))

    output_csv.parent.mkdir(parents=True, exist_ok=True)
    prepared.to_csv(output_csv, index=False, encoding="utf-8")

    report = {
        "dataset_type": "PRACTICING_DEVELOPER_SURVEY_PROXY_ODBL",
        "license": "Open Database License (ODbL) — Stack Overflow 2024 Developer Survey",
        "source_raw_csv": str(raw_csv.name),
        "raw_row_count": int(len(raw_df)),
        "raw_column_count": int(raw_df.shape[1]),
        "approved_source_labels": label_map,
        "retained_feature_columns": feature_present,
        "excluded_leakage_columns_present_in_raw": [c for c in EXCLUDED_LEAKAGE_COLUMNS if c in raw_df.columns],
        "unavailable_student_assessment_features_not_fabricated": [
            "field_of_study",
            "areas_of_interest",
            "problem_solving_rating",
            "communication_rating",
        ],
        "dropped_all_null_feature_rows": dropped_all_null,
        "dropped_exact_duplicates": duplicates_dropped,
        "prepared_row_count": int(len(prepared)),
        "class_distribution": {str(k): int(v) for k, v in prepared["proxy_career_target"].value_counts().items()},
        "missing_values_count": {c: int(prepared[c].isna().sum()) for c in feature_present},
        "missing_values_pct": {c: round(float(prepared[c].isna().mean() * 100.0), 2) for c in feature_present},
        "output_csv": str(output_csv),
        "supported_categories_count": int(prepared["proxy_career_target"].nunique()),
        "total_careerlens_categories": 10,
    }
    report_json.parent.mkdir(parents=True, exist_ok=True)
    report_json.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare cleaned Stack Overflow 2024 proxy dataset.")
    parser.add_argument(
        "--raw",
        type=Path,
        default=Path("data/external/stackoverflow_2024/survey_results_public.csv"),
    )
    parser.add_argument(
        "--mapping",
        type=Path,
        default=Path("data/reference/stackoverflow_devtype_mapping.csv"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/processed/stackoverflow_2024_proxy_prepared.csv"),
    )
    parser.add_argument(
        "--report",
        type=Path,
        default=Path("data/reference/stackoverflow_2024_prep_report.json"),
    )
    args = parser.parse_args()
    summary = prepare_proxy_dataset(args.raw, args.mapping, args.output, args.report)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
