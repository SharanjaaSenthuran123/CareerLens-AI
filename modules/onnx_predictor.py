"""ONNX export, Runtime inference, and sklearn-vs-ONNX parity verification for CareerLens AI.

Important:
- `skl2onnx` is required ONLY at export time (typically inside Google Colab).
- Local inference uses `onnxruntime`, which is already installed in `venv`.
- Never writes fake `.onnx` files or claims parity unless verification actually passes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
from typing import Any, Optional

import numpy as np
import pandas as pd

from modules.career_predictor import (
    DEFAULT_METADATA_PATH,
    DEFAULT_ONNX_PATH,
    EXPECTED_TARGET_CATEGORIES,
    PredictionResult,
    _parse_multi_label_cell,
    map_assessment_to_proxy_features,
    validate_model_metadata,
)

try:
    import onnxruntime as ort

    ONNXRUNTIME_AVAILABLE = True
except ImportError:
    ort = None
    ONNXRUNTIME_AVAILABLE = False

try:
    import skl2onnx
    from skl2onnx.common.data_types import FloatTensorType, StringTensorType

    SKL2ONNX_AVAILABLE = True
except ImportError:
    skl2onnx = None
    FloatTensorType = None
    StringTensorType = None
    SKL2ONNX_AVAILABLE = False


@dataclass
class ONNXParityResult:
    """Actual parity check outcome comparing sklearn vs ONNX Runtime on identical inputs."""

    passed: bool
    samples_checked: int
    label_mismatches: int
    max_score_diff: float
    tolerance: float
    details: list[str] = field(default_factory=list)


def _normalize_cell_for_onnx(value: Any, col_kind: str) -> Any:
    """Convert missing / list / string values safely into ONNX-compatible scalar types."""
    if col_kind == "numeric":
        if value is None or (isinstance(value, float) and np.isnan(value)):
            return np.nan
        try:
            return float(value)
        except (TypeError, ValueError):
            return np.nan

    if value is None or (isinstance(value, float) and np.isnan(value)):
        return ""
    if col_kind == "multi_label":
        tokens = _parse_multi_label_cell(value)
        return ", ".join(tokens)
    return str(value).strip()


def build_onnx_initial_types(
    feature_columns: list[str],
    numeric_columns: list[str],
) -> list[tuple[str, Any]]:
    """Build `skl2onnx` input tensor type definitions preserving exact feature order."""
    if not SKL2ONNX_AVAILABLE or FloatTensorType is None or StringTensorType is None:
        raise RuntimeError(
            "`skl2onnx` is not installed. Run ONNX export in Google Colab or install `skl2onnx` "
            "in your training environment (`pip install skl2onnx`)."
        )

    num_set = set(numeric_columns)
    initial_types: list[tuple[str, Any]] = []
    for col in feature_columns:
        if col in num_set:
            initial_types.append((col, FloatTensorType([None, 1])))
        else:
            initial_types.append((col, StringTensorType([None, 1])))
    return initial_types


def dataframe_to_onnx_inputs(
    df: pd.DataFrame,
    feature_columns: list[str],
    numeric_columns: list[str],
    multi_label_columns: Optional[list[str]] = None,
) -> dict[str, np.ndarray]:
    """Convert a DataFrame to exact ordered ONNX Runtime input dict (handles missing & unseen values)."""
    num_set = set(numeric_columns)
    ml_set = set(multi_label_columns or [])
    feed: dict[str, np.ndarray] = {}

    for col in feature_columns:
        col_kind = "numeric" if col in num_set else ("multi_label" if col in ml_set else "categorical")
        raw_series = df[col].tolist() if col in df.columns else [None] * len(df)
        cleaned = [_normalize_cell_for_onnx(v, col_kind) for v in raw_series]
        if col_kind == "numeric":
            feed[col] = np.array(cleaned, dtype=np.float32).reshape(-1, 1)
        else:
            feed[col] = np.array(cleaned, dtype=object).reshape(-1, 1)
    return feed


def export_pipeline_to_onnx(
    bundle: dict[str, Any],
    output_onnx_path: str | Path = DEFAULT_ONNX_PATH,
    output_metadata_path: str | Path = DEFAULT_METADATA_PATH,
    target_opset: int = 17,
) -> tuple[Path, Path]:
    """Export a fitted CareerLens AI preprocessing+classifier pipeline bundle to ONNX.

    Note: Custom Python transformers (such as `MultiLabelListEncoder`) require either
    a registered `skl2onnx` shape/converter OR fitting the classifier on the pre-materialized
    numeric feature matrix while saving `multi_hot_vocabularies` inside `model_metadata.json`.
    This function checks compatibility explicitly and refuses to write an unverified artifact.
    """
    if not SKL2ONNX_AVAILABLE:
        raise RuntimeError(
            "`skl2onnx` is required to export pipelines to ONNX. "
            "Run export inside Google Colab (`pip install skl2onnx`)."
        )

    pipeline = bundle.get("pipeline")
    feature_columns: list[str] = list(bundle.get("feature_columns", []))
    numeric_columns: list[str] = list(bundle.get("numeric_columns", []))
    multi_label_columns: list[str] = list(bundle.get("multi_label_columns", []))
    if pipeline is None or not feature_columns:
        raise ValueError("Bundle must contain a fitted `pipeline` and non-empty `feature_columns`.")

    if multi_label_columns:
        raise NotImplementedError(
            "This pipeline includes custom Python `MultiLabelListEncoder` step(s) "
            f"({', '.join(multi_label_columns)}), which `skl2onnx` cannot convert natively without a "
            "custom converter. In Colab, export a standard sklearn-only numeric/OneHot pipeline "
            "(expanding multi-hot columns with saved vocabulary in `model_metadata.json`) before calling ONNX export."
        )

    initial_types = build_onnx_initial_types(feature_columns, numeric_columns)
    options = {id(pipeline): {"zipmap": False}}
    onnx_model = skl2onnx.convert_sklearn(
        pipeline,
        initial_types=initial_types,
        target_opset=target_opset,
        options=options,
    )

    out_onnx = Path(output_onnx_path)
    out_onnx.parent.mkdir(parents=True, exist_ok=True)
    out_onnx.write_bytes(onnx_model.SerializeToString())

    meta = {
        "model_name": bundle.get("model_name", ""),
        "dataset_source": bundle.get("dataset_info", {}).get("source", "Unspecified"),
        "dataset_description": bundle.get("dataset_info", {}).get("description", ""),
        "is_synthetic": bool(bundle.get("dataset_info", {}).get("is_synthetic", False)),
        "feature_columns": feature_columns,
        "numeric_columns": numeric_columns,
        "categorical_columns": list(bundle.get("categorical_columns", [])),
        "multi_label_columns": [],
        "target_column": bundle.get("target_column", ""),
        "label_classes": list(bundle.get("label_classes", [])),
        "is_calibrated": bool(bundle.get("is_calibrated", False)),
        "score_type": bundle.get("score_type", "model_score"),
        "metrics": bundle.get("metrics", {}),
        "comparison": bundle.get("comparison", []),
        "trained_at": bundle.get("trained_at", ""),
        "artifact_format": "onnx",
        "onnx_opset": target_opset,
        "onnx_parity_verified": False,
        "onnx_input_order": feature_columns,
    }
    out_meta = Path(output_metadata_path)
    out_meta.parent.mkdir(parents=True, exist_ok=True)
    out_meta.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return out_onnx, out_meta


def load_onnx_metadata(metadata_path: str | Path = DEFAULT_METADATA_PATH) -> tuple[bool, dict[str, Any], list[str]]:
    """Load and validate `model_metadata.json` for ONNX inference."""
    path = Path(metadata_path)
    if not path.is_file():
        return False, {}, [f"Metadata file not found: `{path.name}`."]
    try:
        meta = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return False, {}, [f"Could not parse metadata JSON: {exc}"]
    ok, errs = validate_model_metadata(meta)
    return ok, meta, errs


def verify_onnx_parity(
    sklearn_pipeline: Any,
    onnx_path: str | Path,
    test_df: pd.DataFrame,
    feature_columns: list[str],
    numeric_columns: list[str],
    label_classes: list[str],
    multi_label_columns: Optional[list[str]] = None,
    tolerance: float = 1e-4,
) -> ONNXParityResult:
    """Compare sklearn predictions/scores against ONNX Runtime on identical records."""
    if not ONNXRUNTIME_AVAILABLE or ort is None:
        return ONNXParityResult(
            passed=False,
            samples_checked=0,
            label_mismatches=0,
            max_score_diff=float("inf"),
            tolerance=tolerance,
            details=["`onnxruntime` is not installed."],
        )

    session = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
    feed = dataframe_to_onnx_inputs(test_df, feature_columns, numeric_columns, multi_label_columns)
    onnx_outputs = session.run(None, feed)
    onnx_labels = [str(v) for v in np.ravel(onnx_outputs[0]).tolist()]

    sk_df = test_df.reindex(columns=feature_columns)
    sk_labels = [str(v) for v in sklearn_pipeline.predict(sk_df)]

    mismatches = sum(1 for a, b in zip(sk_labels, onnx_labels) if a != b)
    details: list[str] = []
    if mismatches:
        details.append(f"{mismatches} predicted label mismatch(es) out of {len(sk_labels)} sample(s).")

    max_diff = 0.0
    if hasattr(sklearn_pipeline, "predict_proba") and len(onnx_outputs) >= 2:
        sk_probs = np.asarray(sklearn_pipeline.predict_proba(sk_df), dtype=np.float64)
        raw_onnx_scores = onnx_outputs[1]
        if isinstance(raw_onnx_scores, list) and raw_onnx_scores and isinstance(raw_onnx_scores[0], dict):
            onnx_probs = np.array(
                [[float(row.get(cls, 0.0)) for cls in label_classes] for row in raw_onnx_scores],
                dtype=np.float64,
            )
        else:
            onnx_probs = np.asarray(raw_onnx_scores, dtype=np.float64)

        if sk_probs.shape != onnx_probs.shape:
            details.append(f"Score tensor shape mismatch: sklearn={sk_probs.shape} vs onnx={onnx_probs.shape}.")
            max_diff = float("inf")
        else:
            max_diff = float(np.max(np.abs(sk_probs - onnx_probs))) if sk_probs.size else 0.0
            if max_diff > tolerance:
                details.append(f"Max score difference {max_diff:.6f} exceeds tolerance {tolerance:.6f}.")

    passed = (mismatches == 0) and (max_diff <= tolerance) and not details
    return ONNXParityResult(
        passed=passed,
        samples_checked=len(sk_labels),
        label_mismatches=mismatches,
        max_score_diff=max_diff,
        tolerance=tolerance,
        details=details,
    )


def predict_career_onnx(
    user_features: dict[str, Any],
    onnx_path: str | Path = DEFAULT_ONNX_PATH,
    metadata_path: str | Path = DEFAULT_METADATA_PATH,
    top_k: int = 3,
    require_parity_verified: bool = True,
) -> PredictionResult:
    """Run ONNX Runtime inference only when model + validated metadata (+ parity flag) exist."""
    if not ONNXRUNTIME_AVAILABLE or ort is None:
        return PredictionResult(
            available=False,
            message="`onnxruntime` is not installed in the active environment.",
        )

    model_file = Path(onnx_path)
    if not model_file.is_file():
        return PredictionResult(
            available=False,
            message=f"No ONNX model artifact found at `{model_file.name}`.",
        )

    meta_ok, meta, meta_errs = load_onnx_metadata(metadata_path)
    if not meta_ok:
        return PredictionResult(
            available=False,
            message="ONNX model metadata validation failed: " + " | ".join(meta_errs),
        )

    if require_parity_verified and not bool(meta.get("onnx_parity_verified", False)):
        return PredictionResult(
            available=False,
            message=(
                "ONNX model exists, but `onnx_parity_verified` is False in `model_metadata.json`. "
                "Complete sklearn-vs-ONNX parity testing before enabling inference."
            ),
        )

    feature_columns: list[str] = meta.get("feature_columns", [])
    numeric_columns: list[str] = meta.get("numeric_columns", [])
    multi_label_columns: list[str] = meta.get("multi_label_columns", [])
    label_classes: list[str] = [str(c) for c in meta.get("label_classes", [])]
    absent_categories = [c for c in EXPECTED_TARGET_CATEGORIES if c not in label_classes]
    is_proxy = bool(meta.get("is_proxy_model", False))
    warnings: list[str] = []
    matched_tokens: list[str] = []

    has_expanded_inputs = any(col in user_features for col in feature_columns if "__" in col)
    if meta.get("multi_hot_vocabs") and not has_expanded_inputs:
        mapped_features, matched_tokens, proxy_warnings = map_assessment_to_proxy_features(user_features, meta)
        warnings.extend(proxy_warnings)
        row_df = pd.DataFrame([{c: mapped_features.get(c, None) for c in feature_columns}])
    else:
        missing_cols = [c for c in feature_columns if c not in user_features or user_features[c] is None]
        if missing_cols:
            warnings.append(
                f"Missing input feature(s): {', '.join(missing_cols)}. Default empty/NaN values were passed to ONNX."
            )
        row_df = pd.DataFrame([{c: user_features.get(c, None) for c in feature_columns}])

    if absent_categories:
        warnings.append(
            f"This model was not trained on {len(absent_categories)} CareerLens category/categories: "
            f"{', '.join(absent_categories)}."
        )

    feed = dataframe_to_onnx_inputs(row_df, feature_columns, numeric_columns, multi_label_columns)

    try:
        session = ort.InferenceSession(str(model_file), providers=["CPUExecutionProvider"])
        outputs = session.run(None, feed)
        predicted = str(np.ravel(outputs[0])[0])

        top_recs: list[tuple[str, float]] = []
        if len(outputs) >= 2:
            raw_scores = outputs[1]
            if isinstance(raw_scores, list) and raw_scores and isinstance(raw_scores[0], dict):
                score_map = {str(k): float(v) for k, v in raw_scores[0].items()}
                ranked = sorted(score_map.items(), key=lambda pair: pair[1], reverse=True)
            else:
                arr = np.asarray(raw_scores, dtype=np.float64)[0]
                ranked = sorted(zip(label_classes, arr.tolist()), key=lambda pair: pair[1], reverse=True)
            top_recs = [(lbl, round(score * 100.0, 2)) for lbl, score in ranked[:top_k]]

        is_calibrated = bool(meta.get("is_calibrated", False))
        return PredictionResult(
            available=True,
            predicted_career=predicted,
            top_recommendations=top_recs,
            model_name=meta.get("model_name", "ONNXModel"),
            dataset_source=meta.get("dataset_source", "Unspecified"),
            is_synthetic=bool(meta.get("is_synthetic", False)),
            is_proxy_model=is_proxy,
            model_version=meta.get("model_version"),
            model_path=str(model_file.name),
            matched_feature_tokens=matched_tokens,
            score_type="calibrated_probability" if is_calibrated else "model_score",
            is_calibrated=is_calibrated,
            absent_categories=absent_categories,
            message="Prediction generated from the verified ONNX model via ONNX Runtime.",
            warnings=warnings,
        )
    except Exception as exc:
        return PredictionResult(
            available=False,
            message=f"ONNX Runtime inference failed: {exc}",
            warnings=warnings,
        )
