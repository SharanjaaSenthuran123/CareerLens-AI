"""Reusable machine learning pipeline for career prediction using scikit-learn.

Important:
- This module is strictly separate from Gemini-generated explanations and Phase 3
  occupational skill matching.
- It never fabricates datasets, predictions, or evaluation metrics.
- If no trained model artifact exists, prediction functions return an explicit
  unavailable status with a user-friendly message.
- Lazy scikit-learn imports keep the Streamlit application runnable even when
  Windows Application Control blocks specific sklearn C-extension DLLs.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import re
from typing import Any, Optional

import joblib
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MODEL_PATH = PROJECT_ROOT / "models" / "career_model.joblib"
DEFAULT_OPTION_A_MODEL_PATH = PROJECT_ROOT / "models" / "option_a" / "career_model.joblib"
DEFAULT_OPTION_B_PROXY_MODEL_PATH = PROJECT_ROOT / "models" / "option_b_proxy" / "career_model.joblib"
DEFAULT_ONNX_PATH = PROJECT_ROOT / "models" / "career_model.onnx"
DEFAULT_METADATA_PATH = PROJECT_ROOT / "models" / "model_metadata.json"

# Exact Stack Overflow 2024 EdLevel mappings (verified against survey_results_public.csv).
ASSESSMENT_TO_SO_EDLEVEL: dict[str, str] = {
    "High School / A-Level": "Secondary school (e.g. American high school, German Realschule or Gymnasium, etc.)",
    "Diploma / Associate Degree": "Associate degree (A.A., A.S., etc.)",
    "Undergraduate (Year 1–2)": "Some college/university study without earning a degree",
    "Undergraduate (Year 3–4)": "Some college/university study without earning a degree",
    "Bachelor's Degree (Completed)": "Bachelor\u2019s degree (B.A., B.S., B.Eng., etc.)",
    "Postgraduate / Master's Student": "Bachelor\u2019s degree (B.A., B.S., B.Eng., etc.)",
    "Master's Degree or Higher": "Master\u2019s degree (M.A., M.S., M.Eng., MBA, etc.)",
}

# Explicit aliases from CareerLens assessment skill names to exact SO 2024 multi-hot tokens.
SKILL_TO_SO_PROXY_ALIASES: dict[str, tuple[str, ...]] = {
    "bash": ("bash/shell (all shells)",),
    "shell": ("bash/shell (all shells)",),
    "html": ("html/css",),
    "css": ("html/css",),
    "aws": ("amazon web services (aws)",),
    "amazon web services": ("amazon web services (aws)",),
    "azure": ("microsoft azure",),
    "gcp": ("google cloud",),
    "google cloud platform": ("google cloud",),
    "pytorch": ("torch/pytorch",),
    "torch": ("torch/pytorch",),
    "scikit-learn": ("scikit-learn",),
    "sklearn": ("scikit-learn",),
    "spark": ("apache spark",),
    "kafka": ("apache kafka",),
    "hugging face": ("hugging face transformers",),
    "transformers": ("hugging face transformers",),
    "sql server": ("microsoft sql server",),
    "mssql": ("microsoft sql server",),
    "postgres": ("postgresql",),
    "node": ("node.js",),
    "nodejs": ("node.js",),
    "vue": ("vue.js",),
    "vuejs": ("vue.js",),
    "next": ("next.js",),
    "nextjs": ("next.js",),
    "nuxt": ("nuxt.js",),
    "spring": ("spring boot",),
    "digitalocean": ("digital ocean",),
    "k8s": ("kubernetes",),
    "vb.net": ("visual basic (.net)",),
    "dotnet": (".net (5+)",),
    ".net": (".net (5+)",),
    "unity": ("unity 3d",),
    "unreal": ("unreal engine",),
    "maven": ("maven (build tool)",),
    "oci": ("oracle cloud infrastructure (oci)",),
    "firestore": ("cloud firestore",),
}

LEAKAGE_PRONE_FEATURES: frozenset[str] = frozenset(
    {"preferred_career_interests", "preferred_careers"}
)

EXPECTED_TARGET_CATEGORIES: tuple[str, ...] = (
    "Data Scientist",
    "Machine Learning Engineer",
    "Computer Vision Engineer",
    "Data Analyst",
    "Software Engineer",
    "Full-Stack Web Developer",
    "Cloud / DevOps Engineer",
    "Cybersecurity Analyst",
    "UI/UX Designer",
    "AI / NLP Engineer",
)

# Formal reproducible assessment feature schema (excludes preferred_careers to prevent leakage).
ASSESSMENT_FEATURE_SCHEMA: dict[str, str] = {
    "education_level": "categorical",
    "field_of_study": "categorical",
    "technical_skills": "multi_label",
    "technical_skill_count": "numeric",
    "programming_languages": "multi_label",
    "programming_language_count": "numeric",
    "areas_of_interest": "multi_label",
    "problem_solving_rating": "numeric",
    "communication_rating": "numeric",
}

NUMERIC_FEATURES: tuple[str, ...] = tuple(
    k for k, v in ASSESSMENT_FEATURE_SCHEMA.items() if v == "numeric"
)
CATEGORICAL_FEATURES: tuple[str, ...] = tuple(
    k for k, v in ASSESSMENT_FEATURE_SCHEMA.items() if v == "categorical"
)
MULTI_LABEL_FEATURES: tuple[str, ...] = tuple(
    k for k, v in ASSESSMENT_FEATURE_SCHEMA.items() if v == "multi_label"
)

REQUIRED_METADATA_FIELDS: tuple[str, ...] = (
    "model_name",
    "dataset_source",
    "feature_columns",
    "label_classes",
    "trained_at",
)

# In-process mtime-keyed cache to avoid reloading model bundles on every Streamlit rerun.
_MODEL_CACHE: dict[tuple[str, float], dict[str, Any]] = {}


def _parse_multi_label_cell(value: Any) -> list[str]:
    """Parse a list, comma-separated, or semicolon-separated multi-label cell safely."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return []
    if isinstance(value, (list, tuple, set)):
        raw_items = [str(v) for v in value]
    else:
        text = str(value).strip()
        if not text:
            return []
        sep = ";" if ";" in text else ","
        raw_items = text.split(sep)

    cleaned: list[str] = []
    seen: set[str] = set()
    for item in raw_items:
        norm = re.sub(r"\s+", " ", item.strip()).lower()
        if norm and norm not in seen:
            seen.add(norm)
            cleaned.append(norm)
    return cleaned


class MultiLabelListEncoder:
    """Reproducible sklearn-compatible multi-hot encoder for skill/language/interest lists.

    - Fits strictly on training data (never leaks test labels or unseen test vocab).
    - Handles list inputs, comma/semicolon-separated strings, missing values, and unseen items.
    - Preserves deterministic sorted feature names and column order.
    """

    def __init__(self, prefix: str = "ml", min_frequency: int = 1) -> None:
        self.prefix = prefix
        self.min_frequency = min_frequency
        self.vocabulary_: list[str] = []

    def get_params(self, deep: bool = True) -> dict[str, Any]:
        return {"prefix": self.prefix, "min_frequency": self.min_frequency}

    def set_params(self, **params: Any) -> "MultiLabelListEncoder":
        for k, v in params.items():
            setattr(self, k, v)
        return self

    def _to_iterable(self, X: Any) -> list[Any]:
        if isinstance(X, pd.DataFrame):
            if X.shape[1] != 1:
                raise ValueError(f"MultiLabelListEncoder expects 1 column, got {X.shape[1]}.")
            return X.iloc[:, 0].tolist()
        if isinstance(X, pd.Series):
            return X.tolist()
        if isinstance(X, np.ndarray):
            return X.ravel().tolist()
        return list(X)

    def fit(self, X: Any, y: Any = None) -> "MultiLabelListEncoder":
        counts: dict[str, int] = {}
        for cell in self._to_iterable(X):
            for token in _parse_multi_label_cell(cell):
                counts[token] = counts.get(token, 0) + 1
        self.vocabulary_ = sorted(
            tok for tok, cnt in counts.items() if cnt >= max(1, self.min_frequency)
        )
        return self

    def transform(self, X: Any) -> np.ndarray:
        rows = self._to_iterable(X)
        index = {tok: i for i, tok in enumerate(self.vocabulary_)}
        out = np.zeros((len(rows), len(self.vocabulary_)), dtype=np.float32)
        for r_idx, cell in enumerate(rows):
            for token in _parse_multi_label_cell(cell):
                col_idx = index.get(token)
                if col_idx is not None:
                    out[r_idx, col_idx] = 1.0
        return out

    def fit_transform(self, X: Any, y: Any = None) -> np.ndarray:
        return self.fit(X, y).transform(X)

    def get_feature_names_out(self, input_features: Any = None) -> np.ndarray:
        return np.array([f"{self.prefix}__{tok}" for tok in self.vocabulary_], dtype=object)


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
    weighted_f1: float = 0.0
    precision_macro: float = 0.0
    recall_macro: float = 0.0
    top_3_accuracy: Optional[float] = None


@dataclass
class PredictionResult:
    """Structured result from career prediction (or explicit unavailable status)."""

    available: bool
    predicted_career: Optional[str] = None
    top_recommendations: list[tuple[str, float]] = field(default_factory=list)
    model_name: Optional[str] = None
    dataset_source: Optional[str] = None
    is_synthetic: Optional[bool] = None
    score_type: str = "model_score"
    is_calibrated: bool = False
    is_proxy_model: bool = False
    model_version: Optional[str] = None
    model_path: Optional[str] = None
    matched_feature_tokens: list[str] = field(default_factory=list)
    absent_categories: list[str] = field(default_factory=list)
    message: str = ""
    warnings: list[str] = field(default_factory=list)


def clear_model_cache() -> None:
    """Clear the in-process model cache (useful in tests)."""
    _MODEL_CACHE.clear()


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


def split_dataset_safely(
    X: pd.DataFrame,
    y: pd.Series,
    test_size: float = 0.2,
    random_state: int = 42,
    groups: Optional[pd.Series] = None,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series, Optional[str]]:
    """Split X/y into train and test sets using group-aware or safe stratified splitting."""
    from sklearn.model_selection import GroupShuffleSplit, train_test_split

    if groups is not None:
        unique_groups = int(groups.nunique(dropna=True))
        if unique_groups < 2:
            raise ValueError("Group-aware splitting requires at least 2 distinct groups.")
        gss = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=random_state)
        train_idx, test_idx = next(gss.split(X, y, groups=groups))
        return (
            X.iloc[train_idx],
            X.iloc[test_idx],
            y.iloc[train_idx],
            y.iloc[test_idx],
            "Used GroupShuffleSplit to prevent leakage across repeated individuals/groups.",
        )

    use_stratify, split_warning = resolve_split_strategy(y, test_size=test_size)
    stratify = y if use_stratify else None
    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=test_size,
        random_state=random_state,
        stratify=stratify,
    )
    return X_train, X_test, y_train, y_test, split_warning


def select_feature_types(
    df: pd.DataFrame,
    feature_columns: list[str],
    multi_label_columns: Optional[list[str]] = None,
) -> tuple[list[str], list[str], list[str]]:
    """Split feature columns into numeric, categorical, and multi-label lists."""
    ml_set = set(multi_label_columns or [])
    numeric_cols: list[str] = []
    categorical_cols: list[str] = []
    ml_cols: list[str] = []

    for col in feature_columns:
        if col in ml_set:
            ml_cols.append(col)
        elif pd.api.types.is_numeric_dtype(df[col]):
            numeric_cols.append(col)
        else:
            categorical_cols.append(col)
    return numeric_cols, categorical_cols, ml_cols


def build_training_pipeline(
    numeric_columns: list[str],
    categorical_columns: list[str],
    model_type: str = "random_forest",
    random_state: int = 42,
    multi_label_columns: Optional[list[str]] = None,
    use_scaler: bool = True,
) -> Any:
    """Create a scikit-learn preprocessing + classifier pipeline.

    Supported `model_type` values:
    - 'dummy' (DummyClassifier baseline)
    - 'decision_tree' (DecisionTreeClassifier)
    - 'random_forest' (RandomForestClassifier)
    - 'logistic_regression' (LogisticRegression)
    - 'svm' (SVC with probability=True)
    """
    from sklearn.compose import ColumnTransformer
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import OneHotEncoder, StandardScaler

    transformers = []

    if numeric_columns:
        from sklearn.impute import SimpleImputer

        num_steps: list[tuple[str, Any]] = [("imputer", SimpleImputer(strategy="median"))]
        if use_scaler:
            num_steps.append(("scaler", StandardScaler()))
        transformers.append(("num", Pipeline(steps=num_steps), numeric_columns))

    if categorical_columns:
        from sklearn.impute import SimpleImputer

        cat_pipe = Pipeline(
            steps=[
                ("imputer", SimpleImputer(strategy="most_frequent")),
                ("encoder", OneHotEncoder(handle_unknown="ignore")),
            ]
        )
        transformers.append(("cat", cat_pipe, categorical_columns))

    for col in (multi_label_columns or []):
        transformers.append((f"ml_{col}", MultiLabelListEncoder(prefix=col), [col]))

    preprocessor = ColumnTransformer(transformers=transformers, remainder="drop")

    if model_type == "dummy":
        from sklearn.dummy import DummyClassifier

        classifier = DummyClassifier(strategy="most_frequent")
    elif model_type == "random_forest":
        from sklearn.ensemble import RandomForestClassifier

        classifier = RandomForestClassifier(
            n_estimators=200,
            random_state=random_state,
            class_weight="balanced_subsample",
        )
    elif model_type == "decision_tree":
        from sklearn.tree import DecisionTreeClassifier

        classifier = DecisionTreeClassifier(
            random_state=random_state,
            class_weight="balanced",
        )
    elif model_type == "logistic_regression":
        from sklearn.linear_model import LogisticRegression

        classifier = LogisticRegression(
            max_iter=1000,
            random_state=random_state,
            class_weight="balanced",
        )
    elif model_type == "svm":
        from sklearn.svm import SVC

        classifier = SVC(
            probability=True,
            random_state=random_state,
            class_weight="balanced",
        )
    else:
        raise ValueError(
            f"Unsupported model_type `{model_type}`. "
            "Choose 'dummy', 'decision_tree', 'random_forest', 'logistic_regression', or 'svm'."
        )

    return Pipeline(steps=[("preprocessor", preprocessor), ("classifier", classifier)])


def _evaluate_pipeline(
    pipeline: Any,
    model_name: str,
    X_train: pd.DataFrame,
    X_test: pd.DataFrame,
    y_train: pd.Series,
    y_test: pd.Series,
) -> ModelEvaluation:
    """Fit a pipeline and return genuine evaluation metrics on the untouched test split."""
    from sklearn.metrics import (
        accuracy_score,
        classification_report,
        confusion_matrix,
        f1_score,
        precision_score,
        recall_score,
    )

    pipeline.fit(X_train, y_train)
    y_pred = pipeline.predict(X_test)
    labels = sorted(list(set(y_test.astype(str)) | set(y_pred.astype(str))))

    top3_acc: Optional[float] = None
    if hasattr(pipeline, "predict_proba") and len(getattr(pipeline, "classes_", [])) >= 3:
        probs = pipeline.predict_proba(X_test)
        classes = [str(c) for c in pipeline.classes_]
        hits = 0
        for true_label, row_probs in zip(y_test.astype(str), probs):
            top3_idx = np.argsort(row_probs)[::-1][:3]
            if true_label in {classes[i] for i in top3_idx}:
                hits += 1
        top3_acc = float(hits / len(y_test)) if len(y_test) else None

    return ModelEvaluation(
        model_name=model_name,
        accuracy=float(accuracy_score(y_test, y_pred)),
        macro_f1=float(f1_score(y_test, y_pred, average="macro", zero_division=0)),
        weighted_f1=float(f1_score(y_test, y_pred, average="weighted", zero_division=0)),
        precision_macro=float(precision_score(y_test, y_pred, average="macro", zero_division=0)),
        recall_macro=float(recall_score(y_test, y_pred, average="macro", zero_division=0)),
        top_3_accuracy=top3_acc,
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
    candidate_models: Optional[list[str]] = None,
    multi_label_columns: Optional[list[str]] = None,
    group_column: Optional[str] = None,
    dataset_source: str = "User-supplied dataset (verify documentation in data/README.md)",
    dataset_description: str = "",
    is_synthetic: bool = False,
) -> tuple[dict[str, Any], list[ModelEvaluation]]:
    """Train and compare classifiers on a validated dataset using a shared untouched test split."""
    validation = validate_dataset(df, target_column, feature_columns)
    if not validation.is_valid:
        raise ValueError("Dataset validation failed: " + " | ".join(validation.errors))

    selected_features = feature_columns if feature_columns else [c for c in df.columns if c != target_column]
    clean_df = df.dropna(subset=[target_column]).copy()
    clean_df[target_column] = clean_df[target_column].astype(str).str.strip()
    clean_df = clean_df[clean_df[target_column] != ""]
    X = clean_df[selected_features]
    y = clean_df[target_column]
    groups = clean_df[group_column] if group_column and group_column in clean_df.columns else None

    X_train, X_test, y_train, y_test, split_warning = split_dataset_safely(
        X, y, test_size=test_size, random_state=random_state, groups=groups
    )
    all_warnings = list(validation.warnings)
    if split_warning:
        all_warnings.append(split_warning)

    numeric_cols, categorical_cols, ml_cols = select_feature_types(
        X, selected_features, multi_label_columns=multi_label_columns
    )

    if candidate_models is not None:
        model_list = list(candidate_models)
    else:
        model_list = ["random_forest"]
        if compare_decision_tree:
            model_list.append("decision_tree")

    name_map = {
        "dummy": "DummyClassifier",
        "decision_tree": "DecisionTreeClassifier",
        "random_forest": "RandomForestClassifier",
        "logistic_regression": "LogisticRegression",
        "svm": "SVC",
    }

    trained_pipelines: dict[str, Any] = {}
    evaluations: list[ModelEvaluation] = []
    for m_type in model_list:
        pipe = build_training_pipeline(
            numeric_columns=numeric_cols,
            categorical_columns=categorical_cols,
            multi_label_columns=ml_cols,
            model_type=m_type,
            random_state=random_state,
        )
        ev = _evaluate_pipeline(pipe, name_map.get(m_type, m_type), X_train, X_test, y_train, y_test)
        trained_pipelines[m_type] = pipe
        evaluations.append(ev)

    primary_type = "random_forest" if "random_forest" in trained_pipelines else model_list[0]
    primary_pipeline = trained_pipelines[primary_type]
    primary_eval = next(e for e in evaluations if e.model_name == name_map.get(primary_type, primary_type))

    bundle: dict[str, Any] = {
        "pipeline": primary_pipeline,
        "model_name": primary_eval.model_name,
        "feature_columns": selected_features,
        "numeric_columns": numeric_cols,
        "categorical_columns": categorical_cols,
        "multi_label_columns": ml_cols,
        "target_column": target_column,
        "label_classes": sorted(y.unique().tolist()),
        "is_calibrated": False,
        "score_type": "model_score",
        "dataset_info": {
            "source": dataset_source,
            "description": dataset_description,
            "is_synthetic": is_synthetic,
            "total_rows_used": len(clean_df),
            "validation_warnings": all_warnings,
        },
        "metrics": {
            "accuracy": primary_eval.accuracy,
            "macro_f1": primary_eval.macro_f1,
            "weighted_f1": primary_eval.weighted_f1,
            "precision_macro": primary_eval.precision_macro,
            "recall_macro": primary_eval.recall_macro,
            "top_3_accuracy": primary_eval.top_3_accuracy,
            "train_size": primary_eval.train_size,
            "test_size": primary_eval.test_size,
            "labels": primary_eval.labels,
            "classification_report": primary_eval.classification_report_text,
            "confusion_matrix": primary_eval.confusion_matrix,
        },
        "comparison": [
            {
                "model_name": ev.model_name,
                "accuracy": ev.accuracy,
                "macro_f1": ev.macro_f1,
                "weighted_f1": ev.weighted_f1,
                "top_3_accuracy": ev.top_3_accuracy,
            }
            for ev in evaluations
        ],
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }
    return bundle, evaluations


def validate_model_metadata(metadata: Any) -> tuple[bool, list[str]]:
    """Validate required fields and types inside model metadata JSON or bundle dict."""
    errors: list[str] = []
    if not isinstance(metadata, dict):
        return False, ["Model metadata must be a dictionary."]

    missing = [k for k in REQUIRED_METADATA_FIELDS if k not in metadata or metadata[k] in (None, "", [])]
    if missing:
        errors.append(f"Model metadata missing required field(s): {', '.join(missing)}.")

    if "feature_columns" in metadata and not isinstance(metadata["feature_columns"], list):
        errors.append("`feature_columns` must be a list.")
    if "label_classes" in metadata and (
        not isinstance(metadata["label_classes"], list) or len(metadata["label_classes"]) < 2
    ):
        errors.append("`label_classes` must be a list with at least 2 classes.")

    return len(errors) == 0, errors


def save_model_metadata(
    bundle: dict[str, Any],
    metadata_path: str | Path = DEFAULT_METADATA_PATH,
) -> Path:
    """Save secret-free model metadata JSON beside persisted model artifacts."""
    dataset_info = bundle.get("dataset_info", {})
    meta = {
        "model_name": bundle.get("model_name", ""),
        "dataset_source": dataset_info.get("source", "Unspecified"),
        "dataset_description": dataset_info.get("description", ""),
        "is_synthetic": bool(dataset_info.get("is_synthetic", False)),
        "feature_columns": bundle.get("feature_columns", []),
        "numeric_columns": bundle.get("numeric_columns", []),
        "categorical_columns": bundle.get("categorical_columns", []),
        "multi_label_columns": bundle.get("multi_label_columns", []),
        "target_column": bundle.get("target_column", ""),
        "label_classes": bundle.get("label_classes", []),
        "is_calibrated": bool(bundle.get("is_calibrated", False)),
        "score_type": bundle.get("score_type", "model_score"),
        "metrics": bundle.get("metrics", {}),
        "comparison": bundle.get("comparison", []),
        "trained_at": bundle.get("trained_at", ""),
    }
    out_path = Path(metadata_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return out_path


def save_model(
    bundle: dict[str, Any],
    path: str | Path = DEFAULT_MODEL_PATH,
    save_metadata: bool = True,
) -> Path:
    """Persist a trained model bundle with Joblib (and optional metadata JSON)."""
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, out_path)
    clear_model_cache()
    if save_metadata:
        save_model_metadata(bundle, out_path.parent / "model_metadata.json")
    return out_path


def load_model(path: str | Path = DEFAULT_MODEL_PATH, use_cache: bool = True) -> dict[str, Any]:
    """Load and validate a previously saved Joblib model bundle (with mtime caching)."""
    model_path = Path(path)
    if not model_path.is_file():
        raise FileNotFoundError(
            f"No trained career prediction model found at `{model_path.name}`. "
            "Train a model on a verified real dataset first."
        )

    mtime = model_path.stat().st_mtime
    cache_key = (str(model_path.resolve()), mtime)
    if use_cache and cache_key in _MODEL_CACHE:
        return _MODEL_CACHE[cache_key]

    bundle = joblib.load(model_path)
    if not isinstance(bundle, dict) or "pipeline" not in bundle:
        raise ValueError(f"Model file `{model_path.name}` does not contain a valid CareerLens AI model bundle.")

    meta_ok, meta_errors = validate_model_metadata(
        {
            "model_name": bundle.get("model_name"),
            "dataset_source": bundle.get("dataset_info", {}).get("source", bundle.get("dataset_source")),
            "feature_columns": bundle.get("feature_columns"),
            "label_classes": bundle.get("label_classes"),
            "trained_at": bundle.get("trained_at"),
        }
    )
    if not meta_ok:
        raise ValueError("Incompatible model metadata: " + " | ".join(meta_errors))

    if use_cache:
        _MODEL_CACHE[cache_key] = bundle
    return bundle


def _display_model_path(model_path: Path) -> str:
    """Return a clean repo-relative POSIX path when inside PROJECT_ROOT, else filename."""
    try:
        return model_path.resolve().relative_to(PROJECT_ROOT.resolve()).as_posix()
    except ValueError:
        return str(model_path.name)


def resolve_active_model_path() -> tuple[Optional[Path], str]:
    """Discover the active trained model artifact while keeping Option A and Option B separate.

    Priority:
    1. Option A default slot: `models/career_model.joblib`
    2. Option A explicit directory: `models/option_a/career_model.joblib`
    3. Option B proxy model: `models/option_b_proxy/career_model.joblib`
    """
    if DEFAULT_MODEL_PATH.is_file():
        return DEFAULT_MODEL_PATH, "OPTION_A_DEFAULT"
    if DEFAULT_OPTION_A_MODEL_PATH.is_file():
        return DEFAULT_OPTION_A_MODEL_PATH, "OPTION_A_STUDENT"
    if DEFAULT_OPTION_B_PROXY_MODEL_PATH.is_file():
        return DEFAULT_OPTION_B_PROXY_MODEL_PATH, "OPTION_B_PROXY"
    return None, "NONE"


def map_assessment_to_proxy_features(
    user_features: dict[str, Any],
    bundle: dict[str, Any],
) -> tuple[dict[str, Any], list[str], list[str]]:
    """Map Career Assessment inputs into the Option B SO 2024 expanded multi-hot feature dict.

    Strict integrity rules:
    - Excludes `preferred_careers` / `preferred_career_interests`.
    - Never fabricates missing student fields (`field_of_study`, `areas_of_interest`,
      `problem_solving_rating`, `communication_rating`).
    - Activates only exact tokens verified in `bundle['multi_hot_vocabs']`.
    """
    expected_cols: list[str] = list(bundle.get("feature_columns", []))
    multi_hot_vocabs: dict[str, list[str]] = bundle.get("multi_hot_vocabs", {}) or {}
    row_data: dict[str, Any] = {col: 0.0 for col in expected_cols}

    raw_edu = str(user_features.get("education_level") or user_features.get("EdLevel") or "").strip()
    if "EdLevel" in expected_cols:
        if raw_edu in ASSESSMENT_TO_SO_EDLEVEL:
            row_data["EdLevel"] = ASSESSMENT_TO_SO_EDLEVEL[raw_edu]
        elif raw_edu in set(ASSESSMENT_TO_SO_EDLEVEL.values()):
            row_data["EdLevel"] = raw_edu
        else:
            row_data["EdLevel"] = np.nan

    # Build lookup from exact lowercase SO token -> list of feature column names
    token_to_cols: dict[str, list[str]] = {}
    for src_col, tokens in multi_hot_vocabs.items():
        for tok in tokens:
            tok_l = str(tok).strip().lower()
            col_name = f"{src_col}__{tok_l}"
            if col_name in row_data:
                token_to_cols.setdefault(tok_l, []).append(col_name)

    student_tokens = _parse_multi_label_cell(user_features.get("technical_skills", [])) + _parse_multi_label_cell(
        user_features.get("programming_languages", [])
    )

    matched_tokens: list[str] = []
    seen_matched: set[str] = set()
    for raw_tok in student_tokens:
        candidates = [raw_tok] + list(SKILL_TO_SO_PROXY_ALIASES.get(raw_tok, ()))
        for cand in candidates:
            if cand in token_to_cols:
                for col_name in token_to_cols[cand]:
                    row_data[col_name] = 1.0
                if cand not in seen_matched:
                    seen_matched.add(cand)
                    matched_tokens.append(cand)

    warnings: list[str] = [
        "Option B proxy mode uses education level plus matching technology skills only. "
        "`field_of_study`, `areas_of_interest`, `problem_solving_rating`, and `communication_rating` "
        "are NOT used by this model (and are never fabricated)."
    ]
    if not matched_tokens:
        warnings.append(
            "None of your selected skills matched the Stack Overflow 2024 technology vocabulary; "
            "the prediction reflects education level and class priors only."
        )
    return row_data, matched_tokens, warnings


def get_model_status(
    path: Optional[str | Path] = None,
    onnx_path: str | Path = DEFAULT_ONNX_PATH,
    metadata_path: str | Path = DEFAULT_METADATA_PATH,
    allow_proxy_fallback: bool = True,
) -> dict[str, Any]:
    """Check whether a verified trained model artifact exists without raising.

    - If `path` is explicitly provided, ONLY that path is inspected (strict isolation for tests).
    - If `path` is None, checks Option A slots first and then Option B proxy (`allow_proxy_fallback=True`).
    """
    explicit_path = path is not None
    if explicit_path:
        model_path = Path(path)
        resolved_slot = "EXPLICIT"
    elif allow_proxy_fallback:
        found, resolved_slot = resolve_active_model_path()
        model_path = found if found is not None else DEFAULT_MODEL_PATH
    else:
        if DEFAULT_MODEL_PATH.is_file():
            model_path, resolved_slot = DEFAULT_MODEL_PATH, "OPTION_A_DEFAULT"
        elif DEFAULT_OPTION_A_MODEL_PATH.is_file():
            model_path, resolved_slot = DEFAULT_OPTION_A_MODEL_PATH, "OPTION_A_STUDENT"
        else:
            model_path, resolved_slot = DEFAULT_MODEL_PATH, "NONE"

    if model_path.is_file():
        display_path = _display_model_path(model_path)
        try:
            bundle = load_model(model_path)
            dataset_info = bundle.get("dataset_info", {})
            is_proxy = bool(bundle.get("is_proxy_model", False)) or resolved_slot == "OPTION_B_PROXY"
            mode = bundle.get("mode") or ("OPTION_B_PROXY" if is_proxy else "OPTION_A_STUDENT")
            model_name = bundle.get("model_name", "Unknown")
            model_ver = bundle.get("model_version")
            label_classes = [str(c) for c in bundle.get("label_classes", [])]
            return {
                "available": True,
                "format": "joblib",
                "path": display_path,
                "model_name": model_name,
                "feature_columns": bundle.get("feature_columns", []),
                "feature_count": len(bundle.get("feature_columns", [])),
                "label_classes": label_classes,
                "dataset_source": dataset_info.get("source", bundle.get("dataset_source", "Unspecified")),
                "is_synthetic": bool(dataset_info.get("is_synthetic", False)),
                "is_proxy_model": is_proxy,
                "model_version": model_ver,
                "mode": mode,
                "is_calibrated": bool(bundle.get("is_calibrated", False)),
                "score_type": bundle.get("score_type", "model_score"),
                "trained_at": bundle.get("trained_at", "Unknown"),
                "message": (
                    f"Loaded {'Option B proxy' if is_proxy else 'Option A'} {model_name}"
                    f"{f' (v{model_ver})' if model_ver else ''} from `{display_path}` "
                    f"({len(label_classes)} supported classes)."
                ),
            }
        except Exception as exc:
            # If Joblib fails (e.g., Windows Application Control blocks a scikit-learn DLL),
            # safely check for a parity-verified ONNX artifact in the same directory.
            sibling_onnx = model_path.parent / "career_model.onnx"
            sibling_meta = model_path.parent / "model_metadata.json"
            if sibling_onnx.is_file() and sibling_meta.is_file():
                try:
                    meta = json.loads(sibling_meta.read_text(encoding="utf-8"))
                    ok, _ = validate_model_metadata(meta)
                    if ok and meta.get("onnx_parity_verified") is True:
                        is_proxy = bool(meta.get("is_proxy_model", False)) or resolved_slot == "OPTION_B_PROXY"
                        label_classes = [str(c) for c in meta.get("label_classes", [])]
                        return {
                            "available": True,
                            "format": "onnx",
                            "path": _display_model_path(sibling_onnx),
                            "model_name": meta.get("model_name", "ONNX Model"),
                            "feature_columns": list(meta.get("feature_columns", [])),
                            "feature_count": len(meta.get("feature_columns", [])),
                            "label_classes": label_classes,
                            "dataset_source": meta.get("dataset_source", "Unspecified"),
                            "is_synthetic": bool(meta.get("is_synthetic", False)),
                            "is_proxy_model": is_proxy,
                            "model_version": meta.get("model_version"),
                            "mode": meta.get("mode") or ("OPTION_B_PROXY" if is_proxy else "OPTION_A_STUDENT"),
                            "is_calibrated": bool(meta.get("is_calibrated", False)),
                            "score_type": meta.get("score_type", "model_score"),
                            "trained_at": meta.get("trained_at", "Unknown"),
                            "message": f"Loaded verified ONNX artifact `{_display_model_path(sibling_onnx)}`.",
                        }
                except Exception:
                    pass
            return {
                "available": False,
                "path": display_path,
                "message": f"Model file exists at `{display_path}` but could not be loaded: {exc}",
            }

    onnx_file = Path(onnx_path)
    meta_file = Path(metadata_path)
    if onnx_file.is_file():
        if not meta_file.is_file():
            return {
                "available": False,
                "path": str(onnx_file.name),
                "message": f"ONNX file `{onnx_file.name}` found, but required `model_metadata.json` is missing.",
            }
        try:
            meta = json.loads(meta_file.read_text(encoding="utf-8"))
            ok, errs = validate_model_metadata(meta)
            if not ok:
                return {
                    "available": False,
                    "path": str(onnx_file.name),
                    "message": "ONNX metadata validation failed: " + " | ".join(errs),
                }
            return {
                "available": False,
                "path": str(onnx_file.name),
                "message": (
                    f"ONNX artifact `{onnx_file.name}` detected with valid metadata; "
                    "run parity verification before enabling ONNX inference."
                ),
            }
        except Exception as exc:
            return {
                "available": False,
                "path": str(onnx_file.name),
                "message": f"Could not read ONNX metadata: {exc}",
            }

    return {
        "available": False,
        "path": _display_model_path(model_path),
        "message": (
            f"No trained model artifact found at `{_display_model_path(model_path)}`."
        ),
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
    model_path: Optional[str | Path] = None,
    top_k: int = 3,
    allow_proxy_fallback: bool = True,
) -> PredictionResult:
    """Predict career path(s) using a verified trained Joblib model.

    Never returns fake predictions if the model file is missing, invalid, or incompatible.
    Automatically adapts Career Assessment features when running the Option B proxy model.
    """
    if model_path is not None:
        model_file = Path(model_path)
        resolved_slot = "EXPLICIT"
    elif allow_proxy_fallback:
        found, resolved_slot = resolve_active_model_path()
        model_file = found if found is not None else DEFAULT_MODEL_PATH
    else:
        if DEFAULT_MODEL_PATH.is_file():
            model_file, resolved_slot = DEFAULT_MODEL_PATH, "OPTION_A_DEFAULT"
        elif DEFAULT_OPTION_A_MODEL_PATH.is_file():
            model_file, resolved_slot = DEFAULT_OPTION_A_MODEL_PATH, "OPTION_A_STUDENT"
        else:
            model_file, resolved_slot = DEFAULT_MODEL_PATH, "NONE"

    display_path = _display_model_path(model_file)
    if not model_file.is_file():
        return PredictionResult(
            available=False,
            model_path=display_path,
            message=(
                f"No trained ML model is available yet (`{display_path}` was not found). "
                "Add a verified, real labelled dataset and train the model before running ML predictions."
            ),
        )

    try:
        bundle = load_model(model_file)
    except Exception as exc:
        # Safe verified-ONNX fallback when Joblib cannot load (e.g., blocked sklearn DLL).
        sibling_onnx = model_file.parent / "career_model.onnx"
        sibling_meta = model_file.parent / "model_metadata.json"
        if sibling_onnx.is_file() and sibling_meta.is_file():
            try:
                from modules.onnx_predictor import predict_career_onnx

                onnx_res = predict_career_onnx(
                    user_features,
                    onnx_path=sibling_onnx,
                    metadata_path=sibling_meta,
                    top_k=top_k,
                )
                if onnx_res.available:
                    return onnx_res
            except Exception:
                pass
        return PredictionResult(
            available=False,
            model_path=display_path,
            message=f"Could not load the trained model from `{display_path}`: {exc}",
        )

    pipeline: Any = bundle["pipeline"]
    expected_cols: list[str] = list(bundle.get("feature_columns", []))
    dataset_info = bundle.get("dataset_info", {})
    is_calibrated = bool(bundle.get("is_calibrated", False))
    is_proxy = bool(bundle.get("is_proxy_model", False)) or resolved_slot == "OPTION_B_PROXY"
    score_type = "calibrated_probability" if is_calibrated else "model_score"
    trained_classes = [str(c) for c in bundle.get("label_classes", [])]
    absent_categories = [c for c in EXPECTED_TARGET_CATEGORIES if c not in trained_classes]
    warnings: list[str] = []
    matched_tokens: list[str] = []

    has_expanded_inputs = any(col in user_features for col in expected_cols if "__" in col)
    if bundle.get("multi_hot_vocabs") and not has_expanded_inputs:
        row_data, matched_tokens, proxy_warnings = map_assessment_to_proxy_features(user_features, bundle)
        warnings.extend(proxy_warnings)
    else:
        row_data = {}
        missing_cols: list[str] = []
        for col in expected_cols:
            if col in user_features and user_features[col] is not None:
                row_data[col] = user_features[col]
            else:
                row_data[col] = np.nan
                missing_cols.append(col)
        if missing_cols:
            warnings.append(
                f"The trained model expects feature(s) not provided by the current form: "
                f"{', '.join(missing_cols)}. Pipeline imputation was used."
            )

    if absent_categories:
        warnings.append(
            f"This model was not trained on {len(absent_categories)} CareerLens category/categories: "
            f"{', '.join(absent_categories)}."
        )

    input_df = pd.DataFrame([row_data]).reindex(columns=expected_cols)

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
            dataset_source=dataset_info.get("source", bundle.get("dataset_source", "Unspecified")),
            is_synthetic=bool(dataset_info.get("is_synthetic", False)),
            is_proxy_model=is_proxy,
            model_version=bundle.get("model_version"),
            model_path=display_path,
            matched_feature_tokens=matched_tokens,
            score_type=score_type,
            is_calibrated=is_calibrated,
            absent_categories=absent_categories,
            message=(
                f"Prediction generated from the verified Option B proxy model (`{display_path}`)."
                if is_proxy
                else f"Prediction generated from the loaded trained ML model (`{display_path}`)."
            ),
            warnings=warnings,
        )
    except Exception as exc:
        return PredictionResult(
            available=False,
            model_path=display_path,
            message=f"Prediction failed due to a feature mismatch or model error: {exc}",
            warnings=warnings,
        )
