"""Reusable machine learning pipeline for career prediction using scikit-learn.

Important:
- This module is strictly separate from Gemini-generated explanations.
- It never fabricates datasets, predictions, or evaluation metrics.
- If no trained model artifact exists, prediction functions return an explicit
  unavailable status with a user-friendly message.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import math
from pathlib import Path
from typing import Any, Optional

import joblib
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MODEL_PATH = PROJECT_ROOT / "models" / "career_model.joblib"
LEAKAGE_PRONE_FEATURES = {"preferred_career_interests", "preferred_careers"}


@dataclass
class DatasetValidationResult:
    """Validation outcome for a candidate training dataset."""

    is_valid: bool
    row_count: int = 0
    column_count: int = 0
    class_counts: dict[str, int] = field(default_factory=dict)
    missing_values: dict[str, int] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


@dataclass
class ModelEvaluation:
    """Actual evaluation metrics computed on the held-out test split."""

    model_name: str
    accuracy: float
    macro_f1: float
    train_size: int
    test_size: int
    labels: list[str]
    classification_report_dict: dict[str, Any]
    classification_report_text: str
    confusion_matrix: list[list[int]]


@dataclass
class PredictionResult:
    """Structured result from career prediction (or explicit unavailable status)."""

    available: bool
    predicted_career: Optional[str] = None
    top_recommendations: list[tuple[str, float]] = field(default_factory=list)
    model_name: Optional[str] = None
    dataset_source: Optional[str] = None
    is_synthetic: Optional[bool] = None
    message: str = ""
    warnings: list[str] = field(default_factory=list)


def load_dataset(csv_path: str | Path) -> pd.DataFrame:
    """Load a CSV dataset from disk after verifying it exists."""
    path = Path(csv_path)
    if not path.is_file():
        raise FileNotFoundError(f"Dataset file not found: {path}")
    df = pd.read_csv(path)
    if df.empty:
        raise ValueError(f"Dataset file is empty: {path}")
    return df


def validate_dataset(
    df: pd.DataFrame,
    target_column: str,
    feature_columns: Optional[list[str]] = None,
) -> DatasetValidationResult:
    """Validate structure, schema integrity, target distribution, and missingness of a dataset."""
    errors: list[str] = []
    warnings: list[str] = []

    if df is None or not isinstance(df, pd.DataFrame) or df.empty:
        return DatasetValidationResult(is_valid=False, errors=["Dataset must be a non-empty DataFrame."])

    if not isinstance(target_column, str) or not target_column.strip():
        return DatasetValidationResult(
            is_valid=False,
            row_count=len(df),
            column_count=len(df.columns),
            errors=["Target column name must be a non-empty string."],
        )

    if df.columns.duplicated().any():
        dup_cols = sorted(set(str(c) for c in df.columns[df.columns.duplicated()]))
        errors.append(f"Dataset contains duplicate column name(s): {', '.join(dup_cols)}.")
        return DatasetValidationResult(
            is_valid=False,
            row_count=len(df),
            column_count=len(df.columns),
            errors=errors,
        )

    if target_column not in df.columns:
        errors.append(f"Target column `{target_column}` is missing from the dataset.")
        return DatasetValidationResult(
            is_valid=False,
            row_count=len(df),
            column_count=len(df.columns),
            errors=errors,
        )

    if feature_columns is not None:
        if not feature_columns:
            errors.append("Provided `feature_columns` list is empty.")
            cols_to_check: list[str] = []
        else:
            if len(set(feature_columns)) != len(feature_columns):
                errors.append("`feature_columns` contains duplicate column names.")
            if target_column in feature_columns:
                errors.append(
                    f"Target column `{target_column}` must not be included in `feature_columns` (target leakage)."
                )
            cols_to_check = list(feature_columns)
    else:
        cols_to_check = [c for c in df.columns if c != target_column]

    missing_cols = [c for c in cols_to_check if c not in df.columns]
    if missing_cols:
        errors.append(f"Requested feature columns not found: {', '.join(missing_cols)}")

    leakage_cols = sorted(c for c in cols_to_check if str(c).strip().lower() in LEAKAGE_PRONE_FEATURES)
    if leakage_cols:
        errors.append(
            f"Potential target leakage column(s) found in features: {', '.join(leakage_cols)}. "
            "Exclude user preferred-career fields from ML training features and keep them only for contextual recommendations."
        )

    if not cols_to_check:
        errors.append("No feature columns are available for training.")

    present_feature_cols = [c for c in cols_to_check if c in df.columns and c != target_column]
    all_null_cols = [c for c in present_feature_cols if df[c].isna().all()]
    if all_null_cols:
        errors.append(f"Feature column(s) contain only missing values: {', '.join(all_null_cols)}.")

    target_series = df[target_column].dropna().astype(str).str.strip()
    target_series = target_series[target_series != ""]
    class_counts = target_series.value_counts().to_dict()
    if len(class_counts) < 2:
        errors.append("Target column must contain at least 2 distinct non-empty career classes.")

    if len(target_series) < 4:
        errors.append(
            f"Dataset has only {len(target_series)} labelled row(s); at least 4 labelled rows are required to split train and test sets."
        )

    small_classes = [cls for cls, count in class_counts.items() if count < 5]
    if small_classes:
        warnings.append(
            f"Some classes have fewer than 5 samples ({', '.join(small_classes[:5])}); "
            "stratified splitting or generalization may be limited."
        )

    null_targets = int(len(df) - len(target_series))
    if null_targets > 0:
        warnings.append(f"{null_targets} row(s) have missing or blank target labels and will be dropped.")

    missing_values = {
        col: int(df[col].isna().sum()) for col in present_feature_cols if df[col].isna().sum() > 0
    }
    if missing_values:
        warnings.append(
            f"Missing values detected in {len(missing_values)} feature column(s); "
            "median/most-frequent imputation will be applied inside the pipeline."
        )

    return DatasetValidationResult(
        is_valid=len(errors) == 0,
        row_count=len(df),
        column_count=len(df.columns),
        class_counts=class_counts,
        missing_values=missing_values,
        warnings=warnings,
        errors=errors,
    )


def resolve_split_strategy(y: pd.Series, test_size: float) -> tuple[bool, Optional[str]]:
    """Determine whether stratified train/test splitting is valid for `y` and `test_size`.

    Returns (use_stratify, warning_message_or_none). Raises ValueError for impossible splits.
    """
    if not (0.0 < test_size < 1.0):
        raise ValueError(f"`test_size` must be strictly between 0 and 1 (got {test_size}).")

    clean_y = y.dropna().astype(str)
    n_samples = len(clean_y)
    class_counts = clean_y.value_counts()
    n_classes = len(class_counts)

    if n_samples < 2:
        raise ValueError(f"Cannot split dataset with only {n_samples} sample(s).")
    if n_classes < 2:
        raise ValueError("Cannot split dataset with fewer than 2 target classes.")

    test_count = math.ceil(n_samples * test_size)
    train_count = n_samples - test_count
    if test_count < 1 or train_count < 1:
        raise ValueError(
            f"Invalid split for {n_samples} sample(s) with test_size={test_size}: "
            f"train={train_count}, test={test_count}."
        )

    min_class_count = int(class_counts.min())
    if min_class_count < 2:
        return (
            False,
            f"Stratified split disabled: smallest class has only {min_class_count} sample(s) (requires at least 2).",
        )
    if test_count < n_classes:
        return (
            False,
            f"Stratified split disabled: test set size ({test_count}) is smaller than the number of classes ({n_classes}).",
        )
    if train_count < n_classes:
        return (
            False,
            f"Stratified split disabled: train set size ({train_count}) is smaller than the number of classes ({n_classes}).",
        )

    return True, None


def select_feature_types(
    df: pd.DataFrame,
    feature_columns: list[str],
) -> tuple[list[str], list[str]]:
    """Split feature columns into numeric and categorical lists."""
    numeric_cols: list[str] = []
    categorical_cols: list[str] = []

    for col in feature_columns:
        if pd.api.types.is_numeric_dtype(df[col]):
            numeric_cols.append(col)
        else:
            categorical_cols.append(col)
    return numeric_cols, categorical_cols


def build_training_pipeline(
    numeric_columns: list[str],
    categorical_columns: list[str],
    model_type: str = "random_forest",
    random_state: int = 42,
) -> Any:
    """Create a scikit-learn preprocessing + classifier pipeline."""
    from sklearn.compose import ColumnTransformer
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.impute import SimpleImputer
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import OneHotEncoder, StandardScaler
    from sklearn.tree import DecisionTreeClassifier

    transformers = []

    if numeric_columns:
        numeric_pipe = Pipeline(
            steps=[
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
            ]
        )
        transformers.append(("num", numeric_pipe, numeric_columns))

    if categorical_columns:
        categorical_pipe = Pipeline(
            steps=[
                ("imputer", SimpleImputer(strategy="most_frequent")),
                ("encoder", OneHotEncoder(handle_unknown="ignore")),
            ]
        )
        transformers.append(("cat", categorical_pipe, categorical_columns))

    preprocessor = ColumnTransformer(transformers=transformers, remainder="drop")

    if model_type == "random_forest":
        classifier = RandomForestClassifier(
            n_estimators=200,
            random_state=random_state,
            class_weight="balanced_subsample",
        )
    elif model_type == "decision_tree":
        classifier = DecisionTreeClassifier(
            random_state=random_state,
            class_weight="balanced",
        )
    else:
        raise ValueError(f"Unsupported model_type `{model_type}`. Choose 'random_forest' or 'decision_tree'.")

    return Pipeline(steps=[("preprocessor", preprocessor), ("classifier", classifier)])


def _evaluate_pipeline(
    pipeline: Any,
    model_name: str,
    X_train: pd.DataFrame,
    X_test: pd.DataFrame,
    y_train: pd.Series,
    y_test: pd.Series,
) -> ModelEvaluation:
    """Fit a pipeline and return real evaluation metrics on the test split."""
    from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score

    pipeline.fit(X_train, y_train)
    y_pred = pipeline.predict(X_test)
    labels = sorted(list(set(y_test.astype(str)) | set(y_pred.astype(str))))

    return ModelEvaluation(
        model_name=model_name,
        accuracy=float(accuracy_score(y_test, y_pred)),
        macro_f1=float(f1_score(y_test, y_pred, average="macro", zero_division=0)),
        train_size=len(X_train),
        test_size=len(X_test),
        labels=labels,
        classification_report_dict=classification_report(y_test, y_pred, output_dict=True, zero_division=0),
        classification_report_text=classification_report(y_test, y_pred, zero_division=0),
        confusion_matrix=confusion_matrix(y_test, y_pred, labels=labels).tolist(),
    )


def train_and_evaluate(
    df: pd.DataFrame,
    target_column: str,
    feature_columns: Optional[list[str]] = None,
    test_size: float = 0.2,
    random_state: int = 42,
    compare_decision_tree: bool = True,
    dataset_source: str = "User-supplied dataset (verify documentation in data/README.md)",
    dataset_description: str = "",
    is_synthetic: bool = False,
) -> tuple[dict[str, Any], list[ModelEvaluation]]:
    """Train Random Forest (and optional Decision Tree comparison) on a validated dataset."""
    from sklearn.model_selection import train_test_split

    validation = validate_dataset(df, target_column, feature_columns)
    if not validation.is_valid:
        raise ValueError("Dataset validation failed: " + " | ".join(validation.errors))

    selected_features = feature_columns if feature_columns else [c for c in df.columns if c != target_column]
    clean_df = df.dropna(subset=[target_column]).copy()
    clean_df[target_column] = clean_df[target_column].astype(str).str.strip()
    clean_df = clean_df[clean_df[target_column] != ""]
    X = clean_df[selected_features]
    y = clean_df[target_column]

    use_stratify, split_warning = resolve_split_strategy(y, test_size=test_size)
    stratify = y if use_stratify else None
    all_warnings = list(validation.warnings)
    if split_warning:
        all_warnings.append(split_warning)

    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=test_size,
        random_state=random_state,
        stratify=stratify,
    )

    numeric_cols, categorical_cols = select_feature_types(X, selected_features)

    rf_pipeline = build_training_pipeline(
        numeric_columns=numeric_cols,
        categorical_columns=categorical_cols,
        model_type="random_forest",
        random_state=random_state,
    )
    rf_eval = _evaluate_pipeline(rf_pipeline, "RandomForestClassifier", X_train, X_test, y_train, y_test)
    evaluations = [rf_eval]

    if compare_decision_tree:
        dt_pipeline = build_training_pipeline(
            numeric_columns=numeric_cols,
            categorical_columns=categorical_cols,
            model_type="decision_tree",
            random_state=random_state,
        )
        dt_eval = _evaluate_pipeline(dt_pipeline, "DecisionTreeClassifier", X_train, X_test, y_train, y_test)
        evaluations.append(dt_eval)

    bundle: dict[str, Any] = {
        "pipeline": rf_pipeline,
        "model_name": "RandomForestClassifier",
        "feature_columns": selected_features,
        "numeric_columns": numeric_cols,
        "categorical_columns": categorical_cols,
        "target_column": target_column,
        "label_classes": sorted(y.unique().tolist()),
        "dataset_info": {
            "source": dataset_source,
            "description": dataset_description,
            "is_synthetic": is_synthetic,
            "total_rows_used": len(clean_df),
            "validation_warnings": all_warnings,
        },
        "metrics": {
            "accuracy": rf_eval.accuracy,
            "macro_f1": rf_eval.macro_f1,
            "train_size": rf_eval.train_size,
            "test_size": rf_eval.test_size,
            "labels": rf_eval.labels,
            "classification_report": rf_eval.classification_report_text,
            "confusion_matrix": rf_eval.confusion_matrix,
        },
        "comparison": [
            {
                "model_name": ev.model_name,
                "accuracy": ev.accuracy,
                "macro_f1": ev.macro_f1,
            }
            for ev in evaluations
        ],
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }
    return bundle, evaluations


def save_model(bundle: dict[str, Any], path: str | Path = DEFAULT_MODEL_PATH) -> Path:
    """Persist a trained model bundle with Joblib."""
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, out_path)
    return out_path


def load_model(path: str | Path = DEFAULT_MODEL_PATH) -> dict[str, Any]:
    """Load a previously saved Joblib model bundle."""
    model_path = Path(path)
    if not model_path.is_file():
        raise FileNotFoundError(
            f"No trained career prediction model found at `{model_path}`. "
            "Train a model on a documented dataset first."
        )
    bundle = joblib.load(model_path)
    if not isinstance(bundle, dict) or "pipeline" not in bundle:
        raise ValueError(f"Model file `{model_path}` does not contain a valid CareerLens AI model bundle.")
    return bundle


def get_model_status(path: str | Path = DEFAULT_MODEL_PATH) -> dict[str, Any]:
    """Check whether a trained model exists and return metadata without raising."""
    model_path = Path(path)
    if not model_path.is_file():
        return {
            "available": False,
            "path": str(model_path),
            "message": "No trained model artifact found yet in `models/career_model.joblib`.",
        }

    try:
        bundle = load_model(model_path)
        dataset_info = bundle.get("dataset_info", {})
        return {
            "available": True,
            "path": str(model_path),
            "model_name": bundle.get("model_name", "Unknown"),
            "feature_columns": bundle.get("feature_columns", []),
            "label_classes": bundle.get("label_classes", []),
            "dataset_source": dataset_info.get("source", "Unspecified"),
            "is_synthetic": dataset_info.get("is_synthetic", False),
            "trained_at": bundle.get("trained_at", "Unknown"),
            "message": f"Loaded {bundle.get('model_name', 'model')} from `{model_path.name}`.",
        }
    except Exception as exc:
        return {
            "available": False,
            "path": str(model_path),
            "message": f"Model file exists but could not be loaded: {exc}",
        }


def extract_preferred_careers(assessment: dict[str, Any]) -> list[str]:
    """Return user-selected preferred careers separately for contextual recommendations only.

    Kept separate from `prepare_assessment_features()` to prevent target leakage into ML models.
    """
    preferred = assessment.get("preferred_careers", []) or []
    return [str(c).strip() for c in preferred if str(c).strip()]


def prepare_assessment_features(assessment: dict[str, Any]) -> dict[str, Any]:
    """Convert Career Assessment form data into a clean feature dictionary ready for ML inference.

    Intentionally excludes `preferred_careers` / `preferred_career_interests` to avoid target
    leakage; use `extract_preferred_careers()` when passing preferences as recommendation context.
    """
    tech_skills = assessment.get("technical_skills", []) or []
    languages = assessment.get("programming_languages", []) or []
    interests = assessment.get("areas_of_interest", []) or []

    return {
        "education_level": assessment.get("education_level", ""),
        "field_of_study": assessment.get("field_of_study", ""),
        "technical_skills": ", ".join(tech_skills),
        "technical_skill_count": len(tech_skills),
        "programming_languages": ", ".join(languages),
        "programming_language_count": len(languages),
        "areas_of_interest": ", ".join(interests),
        "problem_solving_rating": int(assessment.get("problem_solving", 3)),
        "communication_rating": int(assessment.get("communication", 3)),
    }


def predict_career(
    user_features: dict[str, Any],
    model_path: str | Path = DEFAULT_MODEL_PATH,
    top_k: int = 3,
) -> PredictionResult:
    """Predict career path(s) using the trained Joblib model.

    Never returns fake predictions if the model file is missing or incompatible.
    """
    model_file = Path(model_path)
    if not model_file.is_file():
        return PredictionResult(
            available=False,
            message=(
                "No trained ML model is available yet (`models/career_model.joblib` was not found). "
                "Add a real, documented student career dataset to `data/` and train the model using "
                "`modules/career_predictor.py` before running predictions."
            ),
        )

    try:
        bundle = load_model(model_file)
    except Exception as exc:
        return PredictionResult(
            available=False,
            message=f"Could not load the trained model: {exc}",
        )

    pipeline: Any = bundle["pipeline"]
    expected_cols: list[str] = bundle.get("feature_columns", [])
    dataset_info = bundle.get("dataset_info", {})
    warnings: list[str] = []

    row_data: dict[str, Any] = {}
    missing_cols: list[str] = []
    for col in expected_cols:
        if col in user_features:
            row_data[col] = user_features[col]
        else:
            row_data[col] = np.nan
            missing_cols.append(col)

    if missing_cols:
        warnings.append(
            f"The trained model expects feature(s) not provided by the current form: "
            f"{', '.join(missing_cols)}. Pipeline imputation was used."
        )

    input_df = pd.DataFrame([row_data])

    try:
        predicted = str(pipeline.predict(input_df)[0])
        top_recs: list[tuple[str, float]] = []

        if hasattr(pipeline, "predict_proba"):
            probs = pipeline.predict_proba(input_df)[0]
            classes = [str(c) for c in pipeline.classes_]
            ranked = sorted(zip(classes, probs), key=lambda pair: pair[1], reverse=True)
            top_recs = [(label, round(float(prob) * 100.0, 2)) for label, prob in ranked[:top_k]]

        return PredictionResult(
            available=True,
            predicted_career=predicted,
            top_recommendations=top_recs,
            model_name=bundle.get("model_name", "Unknown"),
            dataset_source=dataset_info.get("source", "Unspecified"),
            is_synthetic=bool(dataset_info.get("is_synthetic", False)),
            message="Prediction generated from the loaded trained ML model.",
            warnings=warnings,
        )
    except Exception as exc:
        return PredictionResult(
            available=False,
            message=f"Prediction failed due to a feature mismatch or model error: {exc}",
            warnings=warnings,
        )
