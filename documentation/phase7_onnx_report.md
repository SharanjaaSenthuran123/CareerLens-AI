# Phase 7 — ONNX Export & Joblib Parity Report

**Project:** CareerLens AI – Intelligent Career Prediction & Guidance Platform  
**Date (UTC):** `2026-12-31`  
**Status:** **`PENDING / BLOCKED` (Missing Export Dependencies — Joblib Remains Active)**

---

## 1. Live Environment Check

| Component | Version / Status |
|---|---|
| Python | `3.12.10` |
| `scikit-learn` | `1.10.0` |
| `onnxruntime` | `1.32.0` (Installed) |
| `onnx` | **MISSING** |
| `skl2onnx` | **MISSING** |
| `onnxmltools` | **MISSING** |
| Active Model Artifact | `models/option_b_proxy/career_model.joblib` (`136,047,928` bytes, `223` features, `4` classes) |
| `onnx_parity_verified` | **`false`** |

---

## 2. Installation Proposal (No Silent Install Performed)

To enable optional ONNX export and real parity verification locally inside the activated `venv`:

```powershell
.\venv\Scripts\Activate.ps1
pip install skl2onnx onnx
python scripts\export_option_b_onnx.py
```

*Notes:*
- `skl2onnx` pulls `onnx` and `onnxconverter-common` as dependencies.
- `scripts/export_option_b_onnx.py` preserves `models/option_b_proxy/career_model.joblib` untouched, sets `options={id(clf_step): {"zipmap": False}}`, verifies all `223` features and class order across realistic profiles + a `missing_and_unseen` edge case, and flips `onnx_parity_verified=True` **only** if `label_mismatches == 0` AND `max_score_diff <= 1e-4`.
- Alternatively, run Cell 8 (`RUN_ONNX_EXPORT = True`) inside Google Colab via `notebooks/phase4_ml_training.ipynb`.

---

## 3. Parity Verification Status

- **Parity test executed?** **No** *(cannot execute without an exported `.onnx` model).*
- **Fallback behaviour:** `predict_career_onnx()` refuses to serve unverified ONNX artifacts, and the Streamlit application continues using the verified **Joblib** pipeline.
