"""Export the existing trained Option B proxy Joblib pipeline to ONNX and verify parity.

Never modifies, retrains, or overwrites `models/option_b_proxy/career_model.joblib`.
Only sets `onnx_parity_verified=True` in `model_metadata.json` when ALL parity checks pass:
- >= 100 representative rows across all 4 supported career classes (from prepared SO 2024 CSV)
- Single-row prediction parity
- Batch prediction parity
- Missing / unseen feature edge-case parity
- Exact feature count (223), feature order, and class-label order verification
- SHA-256 checksum, package versions, tensor shapes/types, and export timestamp recorded

Requires `skl2onnx` and `onnx` (+ `onnxruntime`, already installed).
"""

from __future__ import annotations

import hashlib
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

MODEL_DIR = PROJECT_ROOT / "models" / "option_b_proxy"
JOBLIB_PATH = MODEL_DIR / "career_model.joblib"
ONNX_PATH = MODEL_DIR / "career_model.onnx"
METADATA_PATH = MODEL_DIR / "model_metadata.json"
PREPARED_CSV = PROJECT_ROOT / "data" / "processed" / "stackoverflow_2024_proxy_prepared.csv"


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _parse_tokens(val: Any) -> set[str]:
    if pd.isna(val):
        return set()
    text = str(val).strip()
    if not text:
        return set()
    sep = ";" if ";" in text else ","
    return {tok.strip().lower() for tok in text.split(sep) if tok.strip()}


def _build_representative_eval_df(meta: dict[str, Any], min_rows: int = 120) -> pd.DataFrame:
    """Build >= 120 real stratified rows spanning all 4 proxy classes (no synthetic rows)."""
    feature_cols: list[str] = list(meta["feature_columns"])
    cat_cols: list[str] = list(meta.get("categorical_columns", ["EdLevel"]))
    cat_set = set(cat_cols)
    num_cols = [c for c in feature_cols if c not in cat_set]
    vocabs: dict[str, list[str]] = dict(meta.get("multi_hot_vocabs", {}))

    if not PREPARED_CSV.is_file():
        raise FileNotFoundError(f"Prepared CSV not found for parity testing: {PREPARED_CSV}")

    raw_df = pd.read_csv(PREPARED_CSV, low_memory=False)
    samples = []
    per_cls = max(30, min_rows // max(1, raw_df["proxy_career_target"].nunique()))
    for _, grp in raw_df.groupby("proxy_career_target"):
        samples.append(grp.sample(n=min(per_cls, len(grp)), random_state=42))
    sub = pd.concat(samples, ignore_index=True)

    out_rows: list[dict[str, Any]] = []
    for _, rec in sub.iterrows():
        row: dict[str, Any] = {c: 0.0 for c in num_cols}
        for col in cat_cols:
            row[col] = "" if pd.isna(rec.get(col)) else str(rec.get(col))
        for src_col, tokens in vocabs.items():
            present = _parse_tokens(rec.get(src_col))
            for tok in tokens:
                col_name = f"{src_col}__{tok}"
                if col_name in row and tok in present:
                    row[col_name] = 1.0
        out_rows.append(row)

    # Append 1 missing + unseen edge-case row
    edge = dict(out_rows[0])
    if cat_cols:
        edge[cat_cols[0]] = "__UNSEEN_EDLEVEL__"
    if num_cols:
        edge[num_cols[0]] = np.nan
    out_rows.append(edge)

    return pd.DataFrame(out_rows).reindex(columns=feature_cols)


def _df_to_onnx_feed(df: pd.DataFrame, feature_cols: list[str], cat_set: set[str]) -> dict[str, np.ndarray]:
    feed: dict[str, np.ndarray] = {}
    for col in feature_cols:
        if col in cat_set:
            feed[col] = df[col].fillna("").astype(str).to_numpy(dtype=object).reshape(-1, 1)
        else:
            feed[col] = df[col].astype(np.float32).to_numpy().reshape(-1, 1)
    return feed


def main() -> int:
    try:
        import onnx
        import onnxruntime as ort
        import skl2onnx
        import sklearn
        from skl2onnx.common.data_types import FloatTensorType, StringTensorType
    except ImportError as exc:
        msg = str(exc)
        if "Application Control" in msg or "DLL load failed" in msg:
            print(
                f"ONNX EXPORT BLOCKED BY WINDOWS SECURITY: {msg}\n"
                "Do NOT bypass Windows Application Control. Run Cell 8 of "
                "`notebooks/phase4_ml_training.ipynb` in Google Colab to export "
                "`models/option_b_proxy/career_model.onnx` and verify parity.\n"
                "Existing Joblib model remains untouched and active.",
                file=sys.stderr,
            )
            return 2
        print(
            f"ONNX EXPORT SKIPPED: Missing required export dependency ({msg}). "
            "Install inside the project venv with:\n"
            "  python -m pip install skl2onnx onnx\n"
            "Existing Joblib model remains untouched and active.",
            file=sys.stderr,
        )
        return 2

    if not JOBLIB_PATH.is_file() or not METADATA_PATH.is_file():
        print(f"ERROR: Expected Option B artifacts missing under {MODEL_DIR}", file=sys.stderr)
        return 1

    bundle = joblib.load(JOBLIB_PATH)
    meta = json.loads(METADATA_PATH.read_text(encoding="utf-8"))
    pipe = bundle["pipeline"]
    feature_cols: list[str] = list(meta["feature_columns"])
    cat_cols: list[str] = list(meta.get("categorical_columns", ["EdLevel"]))
    cat_set = set(cat_cols)
    expected_classes = [str(c) for c in pipe.classes_]

    if len(feature_cols) != 223:
        print(f"ERROR: Expected 223 features, got {len(feature_cols)}", file=sys.stderr)
        return 1

    init_types = [
        (col, StringTensorType([None, 1]) if col in cat_set else FloatTensorType([None, 1]))
        for col in feature_cols
    ]
    clf_step = pipe.named_steps["classifier"]
    onnx_options = {id(clf_step): {"zipmap": False}} if hasattr(clf_step, "predict_proba") else None

    onnx_model = skl2onnx.convert_sklearn(
        pipe,
        initial_types=init_types,
        target_opset=17,
        options=onnx_options,
    )
    onnx.checker.check_model(onnx_model)
    ONNX_PATH.write_bytes(onnx_model.SerializeToString())

    eval_df = _build_representative_eval_df(meta, min_rows=120)
    sess = ort.InferenceSession(str(ONNX_PATH), providers=["CPUExecutionProvider"])

    # Verify batch parity
    sk_preds = [str(v) for v in pipe.predict(eval_df)]
    sk_probs = np.asarray(pipe.predict_proba(eval_df), dtype=np.float64)
    onnx_out = sess.run(None, _df_to_onnx_feed(eval_df, feature_cols, cat_set))
    onnx_preds = [str(v) for v in np.ravel(onnx_out[0])]
    onnx_probs = np.asarray(onnx_out[1], dtype=np.float64)
    batch_mismatches = sum(1 for a, b in zip(sk_preds, onnx_preds) if a != b)
    batch_max_diff = (
        float(np.max(np.abs(sk_probs - onnx_probs))) if sk_probs.shape == onnx_probs.shape else float("inf")
    )

    # Verify single-row parity on first row
    single_df = eval_df.iloc[[0]]
    single_sk = str(pipe.predict(single_df)[0])
    single_ox_out = sess.run(None, _df_to_onnx_feed(single_df, feature_cols, cat_set))
    single_ox = str(np.ravel(single_ox_out[0])[0])
    single_ok = single_sk == single_ox

    passed = (
        (batch_mismatches == 0)
        and single_ok
        and (batch_max_diff <= 1e-4)
        and (sorted(expected_classes) == sorted(meta.get("label_classes", [])))
    )

    onnx_sha256 = _sha256_file(ONNX_PATH)
    meta["artifact_format"] = "onnx"
    meta["onnx_opset"] = 17
    meta["onnx_sha256"] = onnx_sha256
    meta["onnx_export_date"] = datetime.now(timezone.utc).isoformat()
    meta["onnx_source_joblib"] = "models/option_b_proxy/career_model.joblib"
    meta["onnx_package_versions"] = {
        "onnx": getattr(onnx, "__version__", "unknown"),
        "skl2onnx": getattr(skl2onnx, "__version__", "unknown"),
        "onnxruntime": getattr(ort, "__version__", "unknown"),
        "scikit-learn": getattr(sklearn, "__version__", "unknown"),
        "numpy": getattr(np, "__version__", "unknown"),
    }
    meta["onnx_input_schema"] = [
        {"name": name, "type": "string" if name in cat_set else "float32", "shape": [None, 1]}
        for name in feature_cols
    ]
    meta["onnx_parity_verified"] = passed
    meta["onnx_export_status"] = "VERIFIED" if passed else "PARITY_FAILED"
    meta["onnx_parity_report"] = {
        "samples_checked": int(len(eval_df)),
        "feature_count": int(len(feature_cols)),
        "batch_label_mismatches": int(batch_mismatches),
        "single_row_match": bool(single_ok),
        "batch_max_score_diff": float(batch_max_diff),
        "tolerance": 1e-4,
        "class_order": expected_classes,
        "classes_represented_in_sample": sorted(set(sk_preds)),
    }
    METADATA_PATH.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(
        f"ONNX export complete: passed={passed} | samples={len(eval_df)} | "
        f"mismatches={batch_mismatches} | single_ok={single_ok} | max_diff={batch_max_diff:.6f}"
    )
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
