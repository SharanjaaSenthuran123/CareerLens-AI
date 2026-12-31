# Phase 7 — Task 1: Option B ONNX Export & Parity Completion Report

**Project:** CareerLens AI – Intelligent Career Prediction & Guidance Platform  
**Date (UTC):** `2026-12-31`  
**Status:** **`BLOCKED LOCALLY BY WINDOWS APPLICATION CONTROL` (Packages Installed; Use Google Colab Cell 8; Joblib Remains Active)**

---

## 1. Environment & Dependency Status (Updated After Install)

| Package / Artifact | Status | Exact Version / Detail |
|---|---|---|
| Python (`venv`) | Installed | `3.12.10` (64-bit Windows) |
| `scikit-learn` | Installed | `1.10.0` |
| `numpy` | Installed | `2.6.0` |
| `onnxruntime` | Installed | `1.32.0` (`OK` — imports cleanly) |
| `onnx` | **Installed** | `1.24.0` (`OK` — imports cleanly) |
| `ml_dtypes` | **Installed** | `0.7.0` |
| `skl2onnx` | **Installed** | `1.21.0` (**Blocked on import** by Windows App Control) |
| `models/option_b_proxy/career_model.joblib` | **Preserved** | `136,047,928` bytes (`RandomForestClassifier`, `223` features, `4` classes) |
| `models/option_b_proxy/career_model.onnx` | **Not generated** | Export blocked locally by OS policy |
| `onnx_parity_verified` | **`false`** | Never set `true` without executed parity check |

---

## 2. Exact Local Blocker Encountered

After installing `skl2onnx-1.21.0`, `onnx-1.24.0`, and `ml_dtypes-0.7.0` cleanly inside `venv`, running `python scripts/export_option_b_onnx.py` returned:

```text
ImportError: DLL load failed while importing _hierarchical_fast:
An Application Control policy has blocked this file.
```

Diagnosis:
- `onnx` imports cleanly (`OK`).
- `onnxruntime` imports cleanly (`OK`).
- `skl2onnx` eagerly imports `sklearn.cluster` during converter registration, which loads `_hierarchical_fast.pyd` — blocked by **Windows Application Control**.
- **Security rule strictly followed:** Windows Application Control was **NOT** bypassed or weakened.

---

## 3. Safe Resolution Path (Google Colab)

Run Cell 8 (`RUN_ONNX_EXPORT = True`) inside **Google Colab** (Linux, no Windows App Control) using `notebooks/phase4_ml_training.ipynb` to generate `models/option_b_proxy/career_model.onnx` and execute full parity verification, then place the verified `.onnx` + updated `model_metadata.json` into `models/option_b_proxy/`.

*(The active Streamlit application continues running verified **Joblib** predictions with zero disruption.)*
