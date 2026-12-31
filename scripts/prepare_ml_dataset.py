"""Reproducible dataset inspection, cleaning, label-mapping, and schema validation CLI for Phase 4.

Usage (once an approved, real, documented CSV dataset is placed in `data/external/`):
    python scripts/prepare_ml_dataset.py --input data/external/my_dataset.csv --target role_column

Strict guarantees:
- NEVER generates synthetic student records or random labels.
- NEVER silently maps unknown/ambiguous external labels to CareerLens categories.
- NEVER modifies raw Phase 2 ESCO/O*NET datasets.
- Produces a transparent JSON audit report alongside any cleaned dataset output.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Optional

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from modules.career_predictor import (
    ASSESSMENT_FEATURE_SCHEMA,
    LEAKAGE_PRONE_FEATURES,
    EXPECTED_TARGET_CATEGORIES,
    load_dataset,
    validate_dataset,
)


def inspect_dataframe(df: pd.DataFrame, target_column: str, feature_columns: Optional[list[str]] = None) -> dict[str, Any]:
    """Produce a factual quality report (missingness, duplicates, class distribution, validation)."""
    validation = validate_dataset(df, target_column=target_column, feature_columns=feature_columns)
    duplicate_rows = int(df.duplicated().sum())
    missing_by_col = {col: int(cnt) for col, cnt in df.isna().sum().items() if cnt > 0}
    return {
        "row_count": int(len(df)),
        "column_count": int(len(df.columns)),
        "columns": list(df.columns),
        "duplicate_rows": duplicate_rows,
        "missing_by_column": missing_by_col,
        "validation_is_valid": validation.is_valid,
        "validation_errors": validation.errors,
        "validation_warnings": validation.warnings,
        "class_distribution": validation.class_counts,
        "leakage_columns_present": sorted(
            c for c in df.columns if c.strip().lower() in LEAKAGE_PRONE_FEATURES
        ),
        "expected_assessment_features": list(ASSESSMENT_FEATURE_SCHEMA.keys()),
    }


def apply_explicit_label_mapping(
    df: pd.DataFrame,
    source_target_col: str,
    mapping_csv: Path,
    mapped_target_col: str = "careerlens_target",
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Map external target labels using an explicit reviewed CSV mapping table.

    Expected mapping CSV columns: `source_label`, `careerlens_category`, `mapping_confidence`, `include_in_training`.
    Rows with unmapped labels or `include_in_training != 'Yes'` are excluded transparently.
    """
    if not mapping_csv.is_file():
        raise FileNotFoundError(f"Label mapping CSV not found: {mapping_csv}")

    map_df = pd.read_csv(mapping_csv)
    req_cols = {"source_label", "careerlens_category", "mapping_confidence", "include_in_training"}
    missing = req_cols - set(map_df.columns)
    if missing:
        raise ValueError(f"Mapping CSV missing required columns: {sorted(missing)}")

    allowed_map: dict[str, str] = {}
    for _, row in map_df.iterrows():
        include = str(row["include_in_training"]).strip().lower() == "yes"
        target = str(row["careerlens_category"]).strip()
        src = str(row["source_label"]).strip()
        if include and target in EXPECTED_TARGET_CATEGORIES and src:
            allowed_map[src] = target

    working = df.copy()
    raw_labels = working[source_target_col].astype(str).str.strip()
    working["original_source_label"] = raw_labels
    working[mapped_target_col] = raw_labels.map(allowed_map)

    excluded_mask = working[mapped_target_col].isna()
    excluded_counts = raw_labels[excluded_mask].value_counts().to_dict()
    cleaned = working.loc[~excluded_mask].copy()

    summary = {
        "rows_before_mapping": int(len(df)),
        "rows_retained_after_mapping": int(len(cleaned)),
        "rows_excluded_unmapped_or_ambiguous": int(excluded_mask.sum()),
        "excluded_source_labels": {str(k): int(v) for k, v in excluded_counts.items()},
        "retained_classes": sorted(cleaned[mapped_target_col].unique().tolist()),
    }
    return cleaned, summary


def clean_dataset(
    df: pd.DataFrame,
    target_column: str,
    drop_duplicates: bool = True,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Remove exact duplicate rows, leakage-prone columns, and blank target labels."""
    before = len(df)
    cleaned = df.copy()

    dropped_missing_target = int(cleaned[target_column].isna().sum())
    cleaned = cleaned.dropna(subset=[target_column])
    cleaned[target_column] = cleaned[target_column].astype(str).str.strip()
    blank_target = int((cleaned[target_column] == "").sum())
    cleaned = cleaned[cleaned[target_column] != ""]

    dropped_dups = 0
    if drop_duplicates:
        dup_before = len(cleaned)
        cleaned = cleaned.drop_duplicates()
        dropped_dups = dup_before - len(cleaned)

    dropped_leakage = [c for c in cleaned.columns if c.strip().lower() in LEAKAGE_PRONE_FEATURES and c != target_column]
    if dropped_leakage:
        cleaned = cleaned.drop(columns=dropped_leakage)

    return cleaned, {
        "rows_input": int(before),
        "rows_dropped_missing_target": dropped_missing_target,
        "rows_dropped_blank_target": blank_target,
        "rows_dropped_duplicates": int(dropped_dups),
        "leakage_columns_dropped": dropped_leakage,
        "rows_output": int(len(cleaned)),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Inspect and prepare a verified real CSV dataset for CareerLens AI ML training.")
    parser.add_argument("--input", type=Path, required=True, help="Path to a real, licensed input CSV dataset.")
    parser.add_argument("--target", type=str, required=True, help="Name of the target label column.")
    parser.add_argument("--label-map", type=Path, default=None, help="Optional explicit external-to-CareerLens label mapping CSV.")
    parser.add_argument("--output", type=Path, default=None, help="Optional output path for cleaned CSV.")
    parser.add_argument("--report", type=Path, default=None, help="Optional JSON report output path.")
    args = parser.parse_args()

    df = load_dataset(args.input)
    report: dict[str, Any] = {"input_path": str(args.input), "initial_inspection": inspect_dataframe(df, args.target)}

    cleaned, clean_stats = clean_dataset(df, args.target)
    report["cleaning"] = clean_stats

    target_col = args.target
    if args.label_map is not None:
        cleaned, map_stats = apply_explicit_label_mapping(cleaned, args.target, args.label_map)
        report["label_mapping"] = map_stats
        target_col = "careerlens_target"

    report["final_inspection"] = inspect_dataframe(cleaned, target_col)

    if args.output is not None and report["final_inspection"]["validation_is_valid"]:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        cleaned.to_csv(args.output, index=False)
        report["output_csv"] = str(args.output)
    elif args.output is not None:
        report["output_csv"] = None
        report["note"] = "Output CSV was NOT written because validation failed."

    output_json = json.dumps(report, indent=2)
    if args.report is not None:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(output_json, encoding="utf-8")
    print(output_json)


if __name__ == "__main__":
    main()
