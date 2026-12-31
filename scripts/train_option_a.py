"""Separate Option A training CLI for genuine, consent-based student/alumni datasets.

Safety rules:
- NEVER generates synthetic/fake records or substitutes Option B proxy data.
- Validates schema, PII, consent, duplicates, leakage, and class counts before training.
- Saves artifacts strictly under `models/option_a/` (never overwrites `models/option_b_proxy/`).
- Exits cleanly with non-zero code if dataset is missing or invalid.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from modules.career_predictor import (
    MultiLabelListEncoder,
    split_dataset_safely,
)
from modules.option_a_dataset_validator import validate_option_a_dataset

FEATURE_NUMERIC = ["technical_skill_count", "programming_language_count", "problem_solving_rating", "communication_rating"]
FEATURE_CAT = ["education_level", "field_of_study"]
FEATURE_MULTI = ["technical_skills", "programming_languages", "areas_of_interest"]
TARGET_COL = "actual_career_outcome"


def train_option_a_from_csv(
    input_csv: Path,
    output_dir: Path,
    dataset_source: str,
    model_version: str = "1.0.0-student",
    random_state: int = 42,
    test_size: float = 0.2,
    min_samples_per_class: int = 5,
) -> dict[str, Any]:
    """Validate and train Option A baseline candidates strictly on a genuine CSV."""
    option_b_dir = (PROJECT_ROOT / "models" / "option_b_proxy").resolve()
    if output_dir.resolve() == option_b_dir or option_b_dir in output_dir.resolve().parents:
        raise ValueError(
            "Refusing to write Option A artifacts inside `models/option_b_proxy/`. "
            "Keep Option A and Option B models strictly separate."
        )
    if not input_csv.is_file():
        raise FileNotFoundError(
            f"Option A dataset not found at `{input_csv}`. "
            "Supply a genuine, consent-based anonymized student/alumni CSV matching "
            "`data/templates/student_survey_template.csv`."
        )

    df = pd.read_csv(input_csv)
    report = validate_option_a_dataset(df, min_samples_per_class=min_samples_per_class)
    if not report.is_valid_for_training:
        raise ValueError(
            "Option A dataset failed validation: " + " | ".join(report.errors)
        )

    # Filter strictly to consented records after validation passed (never silently mutate raw CSV)
    work_df = df[df["consent_given"].astype(str).str.strip().str.lower() == "yes"].copy()
    work_df = work_df.dropna(subset=[TARGET_COL]).drop_duplicates().copy()
    work_df[TARGET_COL] = work_df[TARGET_COL].astype(str).str.strip()

    # Fill missing count columns safely from list lengths only when count cols are absent
    for list_col, cnt_col in (
        ("technical_skills", "technical_skill_count"),
        ("programming_languages", "programming_language_count"),
    ):
        if cnt_col not in work_df.columns:
            work_df[cnt_col] = work_df[list_col].fillna("").astype(str).apply(
                lambda s: len([t for t in s.replace(";", ",").split(",") if t.strip()])
            )

    feature_cols = [c for c in FEATURE_NUMERIC + FEATURE_CAT + FEATURE_MULTI if c in work_df.columns]
    X = work_df[feature_cols].copy()
    y = work_df[TARGET_COL].copy()
    groups = work_df["cohort_id"] if ("cohort_id" in work_df.columns and work_df["cohort_id"].nunique() >= 2) else None

    X_train, X_test, y_train, y_test, split_note = split_dataset_safely(
        X, y, test_size=test_size, random_state=random_state, groups=groups
    )

    from sklearn.compose import ColumnTransformer
    from sklearn.dummy import DummyClassifier
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.impute import SimpleImputer
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import accuracy_score, classification_report, f1_score
    from sklearn.model_selection import StratifiedKFold, cross_val_score
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import OneHotEncoder, StandardScaler
    from sklearn.tree import DecisionTreeClassifier

    num_cols = [c for c in FEATURE_NUMERIC if c in feature_cols]
    cat_cols = [c for c in FEATURE_CAT if c in feature_cols]
    multi_cols = [c for c in FEATURE_MULTI if c in feature_cols]

    def make_pipe(clf):
        transformers = []
        if num_cols:
            transformers.append(("num", Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler())]), num_cols))
        if cat_cols:
            transformers.append(("cat", Pipeline([("imp", SimpleImputer(strategy="most_frequent")), ("ohe", OneHotEncoder(handle_unknown="ignore"))]), cat_cols))
        for col in multi_cols:
            transformers.append((f"ml_{col}", MultiLabelListEncoder(prefix=col), [col]))
        return Pipeline([("preprocessor", ColumnTransformer(transformers=transformers, remainder="drop")), ("classifier", clf)])

    candidates = {
        "DummyClassifier": DummyClassifier(strategy="most_frequent"),
        "DecisionTreeClassifier": DecisionTreeClassifier(random_state=random_state, class_weight="balanced"),
        "RandomForestClassifier": RandomForestClassifier(n_estimators=200, random_state=random_state, class_weight="balanced_subsample"),
        "LogisticRegression": LogisticRegression(max_iter=1000, random_state=random_state, class_weight="balanced"),
    }

    min_train_cls = int(y_train.value_counts().min())
    n_splits = min(5, min_train_cls) if min_train_cls >= 2 else 0

    comparison = []
    fitted: dict[str, Any] = {}
    for name, clf in candidates.items():
        pipe = make_pipe(clf)
        cv_macro_f1 = None
        if n_splits >= 2:
            skf = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=random_state)
            cv_macro_f1 = float(np.mean(cross_val_score(pipe, X_train, y_train, cv=skf, scoring="f1_macro")))
        pipe.fit(X_train, y_train)
        preds = pipe.predict(X_test)
        comparison.append(
            {
                "model_name": name,
                "cv_macro_f1": round(cv_macro_f1, 4) if cv_macro_f1 is not None else None,
                "test_accuracy": round(float(accuracy_score(y_test, preds)), 4),
                "test_macro_f1": round(float(f1_score(y_test, preds, average="macro", zero_division=0)), 4),
                "test_weighted_f1": round(float(f1_score(y_test, preds, average="weighted", zero_division=0)), 4),
                "classification_report": classification_report(y_test, preds, output_dict=True, zero_division=0),
            }
        )
        fitted[name] = pipe

    key_metric = "cv_macro_f1" if any(c["cv_macro_f1"] is not None for c in comparison) else "test_macro_f1"
    best = sorted(comparison, key=lambda r: r[key_metric] if r[key_metric] is not None else -1.0, reverse=True)[0]
    best_name = best["model_name"]
    best_pipe = fitted[best_name]

    # Identify severe class imbalance
    dist = y.value_counts()
    imbalance_ratio = float(dist.max() / max(1, dist.min()))
    imbalance_warning = (
        f"Severe class imbalance detected (ratio {imbalance_ratio:.1f}:1)."
        if imbalance_ratio >= 4.0
        else None
    )

    output_dir.mkdir(parents=True, exist_ok=True)
    metadata = {
        "mode": "OPTION_A_STUDENT",
        "model_version": model_version,
        "is_proxy_model": False,
        "is_synthetic": False,
        "is_calibrated": False,
        "score_type": "model_score",
        "model_name": best_name,
        "dataset_source": dataset_source,
        "feature_columns": feature_cols,
        "numeric_columns": num_cols,
        "categorical_columns": cat_cols,
        "multi_label_columns": multi_cols,
        "target_column": TARGET_COL,
        "label_classes": sorted(y.unique().tolist()),
        "split_note": split_note,
        "imbalance_ratio": round(imbalance_ratio, 2),
        "imbalance_warning": imbalance_warning,
        "metrics": best,
        "comparison": comparison,
        "validation_report": report.to_dict(),
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }
    bundle = {"pipeline": best_pipe, "dataset_info": {"source": dataset_source, "is_synthetic": False}, **metadata}
    joblib.dump(bundle, output_dir / "career_model.joblib")
    (output_dir / "model_metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return metadata


def main() -> int:
    parser = argparse.ArgumentParser(description="Train Option A genuine student/alumni career model.")
    parser.add_argument("--input", type=Path, required=True, help="Path to genuine consented student/alumni CSV")
    parser.add_argument("--output-dir", type=Path, default=PROJECT_ROOT / "models" / "option_a")
    parser.add_argument("--source", type=str, required=True, help="Verified dataset source & ethics approval reference")
    parser.add_argument("--min-per-class", type=int, default=5)
    args = parser.parse_args()

    try:
        meta = train_option_a_from_csv(
            input_csv=args.input,
            output_dir=args.output_dir,
            dataset_source=args.source,
            min_samples_per_class=args.min_per_class,
        )
        print(f"Option A training complete. Best model: {meta['model_name']} saved to {args.output_dir}")
        return 0
    except Exception as exc:
        print(f"OPTION A TRAINING BLOCKED: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
