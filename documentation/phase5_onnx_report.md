# Phase 5 — ONNX Export & Parity Verification Report

**Project:** CareerLens AI – Intelligent Career Prediction & Guidance Platform  
**Date (UTC):** `2026-12-31`  
**ONNX Export Status:** **`BLOCKED / PENDING` (`skl2onnx`, `onnx`, and `onnxmltools` are NOT installed locally)**  
**`onnx_parity_verified`:** **`false`** *(never marked `true` without an executed sklearn-vs-ONNX parity test)*  
**Active Production Path:** **Verified Joblib pipeline** (`models/option_b_proxy/career_model.joblib`, untouched)

---

## 1. Local Environment Audit (Executed)

| Package / Component | Status | Exact Result |
|---|---|---|
| `onnxruntime` | **Installed** | `1.32.0` (`CPUExecutionProvider` ready) |
| `skl2onnx` | **Missing** | `MISSING` in `venv` |
| `onnx` | **Missing** | `MISSING` in `venv` |
| `onnxmltools` | **Missing** | `MISSING` in `venv` |
| `models/option_b_proxy/career_model.joblib` | **Preserved** | `136,047,928` bytes (`RandomForestClassifier`, `223` features, `4` classes) |
| `models/option_b_proxy/career_model.onnx` | **Not generated** | Export blocked pending `skl2onnx` |
| `modules/onnx_predictor.py` | **Tested** | `9/9` unit tests passed (`tests/test_phase4_option_ab_onnx.py`) |

---

## 2. Prepared Export & Parity Script

Added reproducible, non-destructive export script: **`scripts/export_option_b_onnx.py`**
- Loads the **exact existing** `models/option_b_proxy/career_model.joblib` (never overwrites or retrains it).
- Verifies all **`223` expected features** (`1` categorical `EdLevel` + `222` float32 multi-hot columns) and exact class order.
- Passes `options={id(clf_step): {"zipmap": False}}` to avoid ZipMap incompatibilities.
- Runs parity comparison against scikit-learn on 3 realistic profiles plus a `missing_and_unseen` edge case (`__UNSEEN_EDLEVEL__` + `NaN` numeric).
- Writes `onnx_parity_verified = True` into `model_metadata.json` **only if** `label_mismatches == 0` AND `max_score_diff <= 1e-4`.
- **Guard test executed:** Running `python scripts/export_option_b_onnx.py` locally cleanly prints `ONNX EXPORT SKIPPED` and exits with code `2`, leaving the working Joblib model and metadata completely untouched.

---

## 3. Exact Parity Results

- **ONNX parity test executed?** **No** *(no `.onnx` artifact exists because `skl2onnx` is not installed locally).*
- **Reported metadata flags (`models/option_b_proxy/model_metadata.json`):**
  - `"onnx_parity_verified": false`
  - `"onnx_export_status": "PENDING_SKL2ONNX_NOT_INSTALLED_LOCALLY"`
- **Fallback safety:** `predict_career_onnx()` refuses to serve unverified ONNX artifacts, and the Streamlit app continues serving verified **Joblib** predictions from `models/option_b_proxy/career_model.joblib`.

---

## 4. How to Complete ONNX Export Later (Optional)

Run either:
1. Locally inside the activated `venv` (after approving installation):
   ```powershell
   pip install skl2onnx
   python scripts/export_option_b_onnx.py
   ```
2. Or inside **Google Colab** using Cell 8 (`RUN_ONNX_EXPORT = True`) of `notebooks/phase4_ml_training.ipynb`.
