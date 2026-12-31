# Phase 5 — Machine Learning Training Report (Option B Proxy)

**Project:** CareerLens AI – Intelligent Career Prediction & Guidance Platform  
**Date (UTC):** `2026-12-31`  
**Training Script:** `scripts/train_option_b_proxy.py`  
**Colab Equivalent:** `notebooks/phase4_ml_training.ipynb` (`MODE = 'OPTION_B_PROXY'`)  
**Mode:** **`OPTION_B_PROXY`** *(practicing-developer proxy, ODbL — strictly separate from Option A student outcomes)*

---

## 1. Execution Environment Discovery

During Phase 5 execution, the local signed `Python 3.12.10` virtual environment successfully loaded all required `scikit-learn` modules (`dummy`, `linear_model`, `svm`, `tree`, `ensemble`, `impute`, `preprocessing`, `compose`, `pipeline`, `model_selection`, `metrics`) without Windows Application Control blocking them on this run.  
`skl2onnx` is **not** installed locally, so ONNX export remains pending (see `documentation/phase5_onnx_report.md`).

No Windows security policy was modified or bypassed.

---

## 2. Dataset Split & Feature Engineering

- **Input:** `data/processed/stackoverflow_2024_proxy_prepared.csv` (`20,233` rows, `4` proxy classes)
- **Split Strategy:** Stratified `80/20` split (`random_state=42`) performed **before** fitting vocabularies, imputers, scalers, or encoders:
  - **Training Split:** `16,186` rows
  - **Untouched Held-Out Test Split:** `4,047` rows
- **Multi-Hot Token Expansion (fit on `X_train` only, `min_token_frequency=5`):**
  - Source multi-label columns: `LanguageHaveWorkedWith`, `DatabaseHaveWorkedWith`, `PlatformHaveWorkedWith`, `WebframeHaveWorkedWith`, `MiscTechHaveWorkedWith`, `ToolsTechHaveWorkedWith`
  - **Expanded numeric multi-hot columns:** `222`
  - **Categorical columns:** `1` (`EdLevel`, handled via `SimpleImputer(strategy='most_frequent')` + `OneHotEncoder(handle_unknown='ignore')`)
  - **Total model input features:** **`223`**
- **Numeric Preprocessing:** `SimpleImputer(strategy='median')` → `StandardScaler()` inside `ColumnTransformer`
- **Leakage Prevention:** Target column (`proxy_career_target`), original `DevType`, and all post-outcome/career-stage columns (`YearsCodePro`, `ConvertedCompYearly`, `CompTotal`, `OrgSize`, `Employment`, `WorkExp`, `Industry`, `JobSat`) were excluded.

---

## 3. Candidate Algorithms Trained (All 5 Completed)

All 5 algorithms used **5-fold Stratified Cross-Validation** on `X_train` (`16,186` rows) and identical preprocessing pipelines:

1. `DummyClassifier(strategy="most_frequent")` — majority baseline
2. `DecisionTreeClassifier(random_state=42, class_weight="balanced")`
3. `RandomForestClassifier(n_estimators=200, random_state=42, class_weight="balanced_subsample", n_jobs=-1)`
4. `LogisticRegression(max_iter=1000, random_state=42, class_weight="balanced")`
5. `CalibratedClassifierCV(LinearSVC(class_weight="balanced", random_state=42, max_iter=5000), cv=3, ensemble=False)` *(replaces slow RBF `SVC(probability=True)` which timed out at >300s on `16,186 × 223` and avoids sklearn 1.9 deprecation warning)*

**Total Pipeline Runtime:** `130.43` seconds  
**Failed Models:** `0`

---

## 4. Model Selection Rule

To prevent test-set selection bias, the winning model was chosen strictly by **5-fold Stratified CV Macro F1** on `X_train`:
- **Selected Model:** **`RandomForestClassifier`** (`cv_macro_f1_mean = 0.4734 ± 0.0092`)
- **Model Version:** `1.0.0-proxy`

---

## 5. Saved Artifacts & Git Hygiene

| File | Size | Git Status | Purpose |
|---|---:|---|---|
| `models/option_b_proxy/career_model.joblib` | `136,047,928` bytes (`~130 MiB`) | Ignored (`.gitignore` — exceeds GitHub 100 MB limit) | Full sklearn preprocessing + `RandomForestClassifier` bundle |
| `models/option_b_proxy/model_metadata.json` | `28,713` bytes | Trackable | Secret-free schema, `multi_hot_vocabs`, metrics, `is_proxy_model=true` |
| `models/option_b_proxy/training_summary.json` | `2,427` bytes | Trackable | Model comparison table, runtimes, and figure paths |
| `documentation/figures/phase5_proxy/*.png` | 4 PNGs | Trackable | Class distribution, model comparison, confusion matrix, per-class F1 |

> **Separation Guarantee:** `models/career_model.joblib` (the Option A student-outcome slot) remains **empty**. The Option B proxy artifact is stored strictly under `models/option_b_proxy/`.
