"""Reproducible schema & quality inspector for a manually downloaded Stack Overflow Developer Survey CSV.

Does NOT download data, fabricate records, invent missing features, or train models.
Run after placing `survey_results_public.csv` in `data/external/stackoverflow/`:

    python scripts/inspect_stackoverflow_survey.py \
        --input data/external/stackoverflow/survey_results_public.csv \
        --output data/reference/stackoverflow_inspection_report.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd

EXPECTED_MAPPABLE_COLUMNS = [
    "EdLevel",
    "LanguageHaveWorkedWith",
    "DatabaseHaveWorkedWith",
    "PlatformHaveWorkedWith",
    "WebframeHaveWorkedWith",
    "MiscTechHaveWorkedWith",
    "ToolsTechHaveWorkedWith",
    "DevType",
]

UNAVAILABLE_ASSESSMENT_FEATURES = [
    "field_of_study",
    "areas_of_interest",
    "problem_solving_rating",
    "communication_rating",
]


def inspect_stackoverflow_csv(csv_path: Path) -> dict[str, Any]:
    """Inspect an actual downloaded `survey_results_public.csv` without mutating it."""
    if not csv_path.is_file():
        raise FileNotFoundError(
            f"Stack Overflow survey CSV not found: {csv_path}. "
            "Download `survey_results_public.csv` manually from https://survey.stackoverflow.co/ "
            "and place it in `data/external/stackoverflow/`."
        )

    df = pd.read_csv(csv_path, low_memory=False)
    if df.empty:
        raise ValueError(f"Survey CSV is empty: {csv_path}")

    present_cols = [c for c in EXPECTED_MAPPABLE_COLUMNS if c in df.columns]
    missing_cols = [c for c in EXPECTED_MAPPABLE_COLUMNS if c not in df.columns]

    missingness = {c: int(df[c].isna().sum()) for c in present_cols}
    missingness_pct = {c: round(float(df[c].isna().mean() * 100.0), 2) for c in present_cols}

    devtype_info: dict[str, Any] = {}
    if "DevType" in df.columns:
        non_null = df["DevType"].dropna().astype(str).str.strip()
        non_null = non_null[non_null != ""]
        is_multi = non_null.str.contains(";", regex=False)
        single_label = non_null[~is_multi]
        exploded = non_null.str.split(";").explode().str.strip()
        devtype_info = {
            "non_null_responses": int(len(non_null)),
            "single_label_responses": int(len(single_label)),
            "multi_label_responses": int(is_multi.sum()),
            "single_label_value_counts": {str(k): int(v) for k, v in single_label.value_counts().items()},
            "exploded_label_counts": {str(k): int(v) for k, v in exploded.value_counts().items()},
        }

    edlevel_counts = (
        {str(k): int(v) for k, v in df["EdLevel"].dropna().astype(str).value_counts().items()}
        if "EdLevel" in df.columns
        else {}
    )

    return {
        "source_file": str(csv_path),
        "dataset_type": "PRACTICING_DEVELOPER_SURVEY_PROXY_ODBL",
        "row_count": int(len(df)),
        "column_count": int(len(df.columns)),
        "duplicate_rows": int(df.duplicated().sum()),
        "present_mappable_columns": present_cols,
        "missing_expected_columns": missing_cols,
        "unavailable_assessment_features_do_not_fabricate": UNAVAILABLE_ASSESSMENT_FEATURES,
        "missing_values_count": missingness,
        "missing_values_pct": missingness_pct,
        "devtype_summary": devtype_info,
        "edlevel_value_counts": edlevel_counts,
        "next_step": (
            "Review exact DevType labels against `data/reference/stackoverflow_devtype_mapping.csv`, "
            "approve mappings, then train separately under `MODE = 'OPTION_B_PROXY'` in "
            "`notebooks/phase4_ml_training.ipynb`."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Inspect a manually downloaded Stack Overflow Developer Survey CSV.")
    parser.add_argument("--input", type=Path, required=True, help="Path to survey_results_public.csv")
    parser.add_argument("--output", type=Path, default=None, help="Optional JSON report output path")
    args = parser.parse_args()

    try:
        report = inspect_stackoverflow_csv(args.input)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)

    rendered = json.dumps(report, indent=2)
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
