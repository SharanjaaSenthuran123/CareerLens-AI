"""Reproducible Option B ML Training & Evaluation Script (Stack Overflow 2024 Proxy, ODbL).

Strictly separated from Option A (true student career outcomes):
- Reads `data/processed/stackoverflow_2024_proxy_prepared.csv` (20,233 rows, 4 approved proxy classes).
- Fits multi-hot vocabularies, imputers, scalers, and encoders strictly on `X_train` only.
- Selects the best model by Stratified CV Macro F1 on `X_train` (no test-set peeking).
- Evaluates all 5 algorithms on the untouched held-out test split:
  DummyClassifier, DecisionTreeClassifier, RandomForestClassifier, LogisticRegression, SVC.
- Saves verified artifacts to `models/option_b_proxy/` and plots to `documentation/figures/phase5_proxy/`.
- Never claims proxy metrics represent real university student career-outcome prediction.
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.calibration import CalibratedClassifierCV
from sklearn.svm import LinearSVC
from sklearn.tree import DecisionTreeClassifier

PROJECT_ROOT = Path(__file__).resolve().parent.parent
INPUT_CSV = PROJECT_ROOT / "data" / "processed" / "stackoverflow_2024_proxy_prepared.csv"
OUTPUT_DIR = PROJECT_ROOT / "models" / "option_b_proxy"
FIG_DIR = PROJECT_ROOT / "documentation" / "figures" / "phase5_proxy"

RANDOM_STATE = 42
TEST_SIZE = 0.2
MIN_TOKEN_FREQ = 5
TARGET_COL = "proxy_career_target"
CAT_COLS = ["EdLevel"]
MULTI_COLS = [
    "LanguageHaveWorkedWith",
    "DatabaseHaveWorkedWith",
    "PlatformHaveWorkedWith",
    "WebframeHaveWorkedWith",
    "MiscTechHaveWorkedWith",
    "ToolsTechHaveWorkedWith",
]
DATASET_SOURCE = (
    "Stack Overflow 2024 Developer Survey (ODbL, practicing-developer proxy — NOT student outcomes)"
)
MODEL_VERSION = "1.0.0-proxy"


def parse_multi_tokens(val: Any) -> list[str]:
    if pd.isna(val):
        return []
    text = str(val).strip()
    if not text:
        return []
    sep = ";" if ";" in text else ","
    return sorted({tok.strip().lower() for tok in text.split(sep) if tok.strip()})


def expand_multi_hot(
    df_in: pd.DataFrame,
    vocabs: dict[str, list[str]] | None = None,
    min_freq: int = MIN_TOKEN_FREQ,
) -> tuple[pd.DataFrame, dict[str, list[str]]]:
    out = df_in[CAT_COLS].copy()
    fit_mode = vocabs is None
    active_vocabs: dict[str, list[str]] = {} if fit_mode else vocabs
    new_cols: dict[str, pd.Series] = {}

    for col in MULTI_COLS:
        if col not in df_in.columns:
            continue
        parsed = df_in[col].apply(parse_multi_tokens)
        if fit_mode:
            counts: dict[str, int] = {}
            for toks in parsed:
                for t in toks:
                    counts[t] = counts.get(t, 0) + 1
            active_vocabs[col] = sorted(t for t, c in counts.items() if c >= min_freq)
        for tok in active_vocabs[col]:
            new_cols[f"{col}__{tok}"] = parsed.apply(
                lambda ts, t=tok: 1.0 if t in ts else 0.0
            ).astype(np.float32)

    if new_cols:
        out = pd.concat([out, pd.DataFrame(new_cols, index=df_in.index)], axis=1)
    return out, active_vocabs


def make_preprocessor(expanded_num_cols: list[str]) -> ColumnTransformer:
    transformers = []
    if expanded_num_cols:
        transformers.append(
            (
                "num",
                Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler())]),
                expanded_num_cols,
            )
        )
    if CAT_COLS:
        transformers.append(
            (
                "cat",
                Pipeline(
                    [
                        ("imp", SimpleImputer(strategy="most_frequent")),
                        ("ohe", OneHotEncoder(handle_unknown="ignore")),
                    ]
                ),
                CAT_COLS,
            )
        )
    return ColumnTransformer(transformers=transformers, remainder="drop")


def plot_figures(
    y: pd.Series,
    comp_df: pd.DataFrame,
    best_name: str,
    labels: list[str],
    cm: np.ndarray,
    report_dict: dict[str, Any],
) -> list[str]:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    saved: list[str] = []

    # 1. Class distribution
    counts = y.value_counts()
    fig, ax = plt.subplots(figsize=(8, 4.5))
    colors = ["#2563eb", "#7c3aed", "#0ea5e9", "#6366f1"][: len(counts)]
    bars = ax.barh(counts.index[::-1], counts.values[::-1], color=colors[::-1])
    for bar, val in zip(bars, counts.values[::-1]):
        ax.text(val + max(counts.values) * 0.01, bar.get_y() + bar.get_height() / 2, f"{val:,}", va="center", fontsize=9)
    ax.set_title("Stack Overflow 2024 Proxy Subset — Class Distribution (n=20,233)")
    ax.set_xlabel("Verified Proxy Records")
    ax.set_xlim(0, max(counts.values) * 1.15)
    plt.tight_layout()
    p1 = FIG_DIR / "class_distribution.png"
    fig.savefig(p1, dpi=150)
    plt.close(fig)
    saved.append(str(p1.relative_to(PROJECT_ROOT)))

    # 2. Model comparison (Macro F1 vs Weighted F1 vs Accuracy)
    fig, ax = plt.subplots(figsize=(9, 5))
    x = np.arange(len(comp_df))
    w = 0.25
    ax.bar(x - w, comp_df["test_accuracy"], w, label="Accuracy", color="#1e3a8a")
    ax.bar(x, comp_df["test_macro_f1"], w, label="Macro F1", color="#7c3aed")
    ax.bar(x + w, comp_df["test_weighted_f1"], w, label="Weighted F1", color="#0ea5e9")
    ax.set_xticks(x)
    ax.set_xticklabels(comp_df["model_name"], rotation=20, ha="right")
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("Score")
    ax.set_title("Option B Proxy Model Comparison (Untouched 20% Test Split)")
    ax.legend()
    plt.tight_layout()
    p2 = FIG_DIR / "model_comparison.png"
    fig.savefig(p2, dpi=150)
    plt.close(fig)
    saved.append(str(p2.relative_to(PROJECT_ROOT)))

    # 3. Confusion matrix for selected model
    fig, ax = plt.subplots(figsize=(7, 5.5))
    im = ax.imshow(cm, cmap="Blues")
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, rotation=30, ha="right", fontsize=8)
    ax.set_yticks(range(len(labels)))
    ax.set_yticklabels(labels, fontsize=8)
    thresh = cm.max() / 2.0 if cm.size else 0
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            ax.text(
                j,
                i,
                f"{cm[i, j]:,}",
                ha="center",
                va="center",
                color="white" if cm[i, j] > thresh else "black",
                fontsize=9,
            )
    ax.set_title(f"Confusion Matrix — {best_name} (Option B Proxy)")
    ax.set_xlabel("Predicted")
    ax.set_ylabel("Actual")
    plt.colorbar(im, ax=ax)
    plt.tight_layout()
    p3 = FIG_DIR / "confusion_matrix_best.png"
    fig.savefig(p3, dpi=150)
    plt.close(fig)
    saved.append(str(p3.relative_to(PROJECT_ROOT)))

    # 4. Per-class F1 for selected model
    cls_f1 = [float(report_dict.get(lbl, {}).get("f1-score", 0.0)) for lbl in labels]
    cls_sup = [int(report_dict.get(lbl, {}).get("support", 0)) for lbl in labels]
    fig, ax = plt.subplots(figsize=(8.5, 4.5))
    bars = ax.bar(labels, cls_f1, color="#4f46e5")
    for bar, f1v, sup in zip(bars, cls_f1, cls_sup):
        ax.text(bar.get_x() + bar.get_width() / 2, f1v + 0.02, f"{f1v:.3f}\n(n={sup:,})", ha="center", fontsize=8)
    ax.set_ylim(0, 1.15)
    ax.set_ylabel("F1-Score")
    ax.set_xticklabels(labels, rotation=15, ha="right")
    ax.set_title(f"Per-Class F1-Score — {best_name} (Held-Out Test Split)")
    plt.tight_layout()
    p4 = FIG_DIR / "per_class_f1_best.png"
    fig.savefig(p4, dpi=150)
    plt.close(fig)
    saved.append(str(p4.relative_to(PROJECT_ROOT)))

    return saved


def main() -> None:
    if not INPUT_CSV.is_file():
        raise FileNotFoundError(f"Prepared proxy CSV missing: {INPUT_CSV}")

    t_start = time.perf_counter()
    df = pd.read_csv(INPUT_CSV, low_memory=False)
    print(f"Loaded {len(df):,} rows x {df.shape[1]} cols from {INPUT_CSV.name}", flush=True)

    feature_cols = [c for c in CAT_COLS + MULTI_COLS if c in df.columns]
    X_raw = df[feature_cols].copy()
    y = df[TARGET_COL].astype(str).copy()

    # Stratified 80/20 split BEFORE fitting vocabularies or preprocessors
    X_train_raw, X_test_raw, y_train, y_test = train_test_split(
        X_raw,
        y,
        test_size=TEST_SIZE,
        random_state=RANDOM_STATE,
        stratify=y,
    )
    print(f"Split: train={len(X_train_raw):,}, test={len(X_test_raw):,} (stratified)", flush=True)

    X_train, multi_hot_vocabs = expand_multi_hot(X_train_raw, vocabs=None, min_freq=MIN_TOKEN_FREQ)
    X_test, _ = expand_multi_hot(X_test_raw, vocabs=multi_hot_vocabs, min_freq=MIN_TOKEN_FREQ)
    expanded_num_cols = [c for c in X_train.columns if c not in CAT_COLS]
    print(
        f"Expanded features: {X_train.shape[1]} total ({len(CAT_COLS)} categorical + {len(expanded_num_cols)} multi-hot numeric)",
        flush=True,
    )

    candidates = {
        "DummyClassifier": (DummyClassifier(strategy="most_frequent"), 5),
        "DecisionTreeClassifier": (
            DecisionTreeClassifier(random_state=RANDOM_STATE, class_weight="balanced"),
            5,
        ),
        "RandomForestClassifier": (
            RandomForestClassifier(
                n_estimators=200,
                random_state=RANDOM_STATE,
                class_weight="balanced_subsample",
                n_jobs=-1,
            ),
            5,
        ),
        "LogisticRegression": (
            LogisticRegression(max_iter=1000, random_state=RANDOM_STATE, class_weight="balanced"),
            5,
        ),
        "LinearSVC": (
            CalibratedClassifierCV(
                LinearSVC(class_weight="balanced", random_state=RANDOM_STATE, max_iter=5000),
                cv=3,
                ensemble=False,
            ),
            5,
        ),
    }

    results: list[dict[str, Any]] = []
    fitted_pipes: dict[str, Pipeline] = {}
    errors: dict[str, str] = {}

    for name, (clf, n_folds) in candidates.items():
        t0 = time.perf_counter()
        print(f"\nTraining {name} ({n_folds}-fold Stratified CV)...", flush=True)
        try:
            pipe = Pipeline([("preprocessor", make_preprocessor(expanded_num_cols)), ("classifier", clf)])
            skf = StratifiedKFold(n_splits=n_folds, shuffle=True, random_state=RANDOM_STATE)
            cv_scores = cross_val_score(pipe, X_train, y_train, cv=skf, scoring="f1_macro", n_jobs=1)
            cv_mean = float(np.mean(cv_scores))
            cv_std = float(np.std(cv_scores))

            pipe.fit(X_train, y_train)
            preds = pipe.predict(X_test)
            top3: float | None = None
            if hasattr(pipe, "predict_proba") and len(pipe.classes_) >= 3:
                probs = pipe.predict_proba(X_test)
                cls_list = [str(c) for c in pipe.classes_]
                top3 = float(
                    np.mean(
                        [t in {cls_list[i] for i in np.argsort(p)[::-1][:3]} for t, p in zip(y_test, probs)]
                    )
                )
            elapsed = round(time.perf_counter() - t0, 2)
            row = {
                "model_name": name,
                "cv_folds": n_folds,
                "cv_macro_f1_mean": round(cv_mean, 4),
                "cv_macro_f1_std": round(cv_std, 4),
                "test_accuracy": round(float(accuracy_score(y_test, preds)), 4),
                "test_precision_macro": round(float(precision_score(y_test, preds, average="macro", zero_division=0)), 4),
                "test_recall_macro": round(float(recall_score(y_test, preds, average="macro", zero_division=0)), 4),
                "test_macro_f1": round(float(f1_score(y_test, preds, average="macro", zero_division=0)), 4),
                "test_weighted_f1": round(float(f1_score(y_test, preds, average="weighted", zero_division=0)), 4),
                "test_top3_accuracy": round(top3, 4) if top3 is not None else None,
                "runtime_seconds": elapsed,
            }
            results.append(row)
            fitted_pipes[name] = pipe
            print(
                f"  DONE {name} in {elapsed}s | CV Macro F1={cv_mean:.4f}±{cv_std:.4f} | "
                f"Test Acc={row['test_accuracy']:.4f} | Test Macro F1={row['test_macro_f1']:.4f} | Top-3={top3}",
                flush=True,
            )
        except Exception as exc:
            err_msg = f"{type(exc).__name__}: {exc}"
            errors[name] = err_msg
            print(f"  FAILED {name}: {err_msg}", flush=True)

    if not results:
        raise RuntimeError(f"All models failed to train: {errors}")

    # Select best model strictly by CV Macro F1 (zero test-set peeking!)
    comp_df = pd.DataFrame(results).sort_values("cv_macro_f1_mean", ascending=False).reset_index(drop=True)
    best_name = str(comp_df.iloc[0]["model_name"])
    best_pipe = fitted_pipes[best_name]
    best_preds = best_pipe.predict(X_test)
    labels = sorted(list(set(y_test.astype(str)) | set(pd.Series(best_preds).astype(str))))
    cm = confusion_matrix(y_test, best_preds, labels=labels)
    report_dict = classification_report(y_test, best_preds, output_dict=True, zero_division=0)
    report_text = classification_report(y_test, best_preds, zero_division=0)

    print(f"\n=== SELECTED BEST MODEL (by CV Macro F1): {best_name} ===", flush=True)
    print(report_text, flush=True)

    fig_paths = plot_figures(y, comp_df, best_name, labels, cm, report_dict)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    trained_at = datetime.now(timezone.utc).isoformat()
    best_metrics = comp_df.iloc[0].to_dict()

    metadata = {
        "mode": "OPTION_B_PROXY",
        "model_version": MODEL_VERSION,
        "is_proxy_model": True,
        "is_synthetic": False,
        "model_name": best_name,
        "dataset_source": DATASET_SOURCE,
        "dataset_file": str(INPUT_CSV.relative_to(PROJECT_ROOT)),
        "total_rows_used": int(len(df)),
        "train_size": int(len(X_train)),
        "test_size": int(len(X_test)),
        "random_state": RANDOM_STATE,
        "min_token_frequency": MIN_TOKEN_FREQ,
        "feature_columns": list(X_train.columns),
        "numeric_columns": expanded_num_cols,
        "categorical_columns": CAT_COLS,
        "multi_label_columns": [],
        "multi_hot_vocabs": multi_hot_vocabs,
        "target_column": TARGET_COL,
        "label_classes": sorted(y.unique().tolist()),
        "supported_categories_count": int(y.nunique()),
        "total_careerlens_categories": 10,
        "is_calibrated": False,
        "score_type": "model_score",
        "selection_metric": "cv_macro_f1_mean",
        "metrics": {
            **best_metrics,
            "labels": labels,
            "confusion_matrix": cm.tolist(),
            "classification_report_dict": report_dict,
            "classification_report": report_text,
        },
        "comparison": results,
        "failed_models": errors,
        "figures": fig_paths,
        "trained_at": trained_at,
        "total_runtime_seconds": round(time.perf_counter() - t_start, 2),
        "onnx_parity_verified": False,
        "onnx_export_status": "PENDING_SKL2ONNX_NOT_INSTALLED_LOCALLY",
    }

    bundle = {
        "pipeline": best_pipe,
        "dataset_info": {
            "source": DATASET_SOURCE,
            "description": "4-class high/medium-confidence proxy subset from Stack Overflow 2024 Developer Survey (ODbL).",
            "is_synthetic": False,
            "total_rows_used": int(len(df)),
        },
        **metadata,
    }
    joblib.dump(bundle, OUTPUT_DIR / "career_model.joblib")
    (OUTPUT_DIR / "model_metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    (OUTPUT_DIR / "training_summary.json").write_text(
        json.dumps(
            {
                "selected_model": best_name,
                "comparison": results,
                "failed_models": errors,
                "figures": fig_paths,
                "trained_at": trained_at,
                "total_runtime_seconds": metadata["total_runtime_seconds"],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Saved model & metadata to {OUTPUT_DIR}", flush=True)
    print(f"Saved {len(fig_paths)} figures to {FIG_DIR}", flush=True)


if __name__ == "__main__":
    main()
