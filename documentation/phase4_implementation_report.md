# Phase 4 Implementation Report — ML Career Prediction Infrastructure

**Project:** CareerLens AI – Intelligent Career Prediction & Guidance Platform  
**Date (UTC):** `2026-12-31`  
**Phase 4 Overall Status:** **`PARTIALLY COMPLETE`** *(Production-minded ML infrastructure, dataset feasibility audit, reproducible prep CLI, UI fallback integration, and unit tests are complete; actual supervised training & evaluation are honestly `BLOCKED` by the absence of a verified real student-outcome dataset and Windows Application Control blocking `scikit-learn` C-extension DLLs.)*

---

## 1. Architecture & Separation of Concerns

CareerLens AI strictly separates three distinct capabilities:

1. **Supervised ML Career Prediction (`modules/career_predictor.py`):** Predicts career categories *only* from a verified trained model artifact (`models/career_model.joblib` / verified `.onnx` + `model_metadata.json`). Currently unavailable (`available=False`) with zero fabricated outputs.
2. **Official Occupational Skill Matching (`modules/occupational_data_loader.py`, `modules/skill_normalizer.py`, `modules/occupational_profiles.py`):** Phase 2 & 3 ESCO v1.2.1 and O\*NET 31.1 reference profiles (Task B — **not** ML predictions).
3. **Generative AI Explanations (`gemini/gemini_client.py`, `gemini/career_assistant.py`, `gemini/roadmap_ai.py`):** Explains verified outputs and builds learning plans; never replaces ML classification or invents official identifiers/probabilities.

---

## 2. Dataset Feasibility & Decision Gate

See full analysis in `documentation/phase4_dataset_feasibility.md`.

- **Decision Gate:** **`BLOCKED`** for Task A (student career outcome prediction).
- **Verified findings:**
  - ESCO v1.2.1 and O\*NET 31.1 are occupational reference datasets, not student records.
  - Public Kaggle student career prediction datasets checked are explicitly synthetic/fictional.
  - UCI Student Performance predicts academic grades, not careers.
  - Zenodo/Harvard Dataverse graduate tracer raw CSVs are restricted for PII.
  - **Stack Overflow Annual Developer Survey** (ODbL) is the closest real proxy, but automated ZIP endpoints returned HTTP 404 on `2026-12-31` and it surveys practicing developers rather than pre-graduation students.

---

## 3. Feature Schema & Preprocessing Design

Defined formally in `modules/career_predictor.py:ASSESSMENT_FEATURE_SCHEMA`:

| Feature | Type | Preprocessing | Leakage Status |
|---|---|---|---|
| `education_level` | Categorical | `SimpleImputer(most_frequent)` → `OneHotEncoder(handle_unknown="ignore")` | Safe |
| `field_of_study` | Categorical | `SimpleImputer(most_frequent)` → `OneHotEncoder(handle_unknown="ignore")` | Safe |
| `technical_skills` | Multi-label | `MultiLabelListEncoder(prefix="technical_skills")` (multi-hot, sorted vocab) | Safe |
| `technical_skill_count` | Numeric | `SimpleImputer(median)` → `StandardScaler()` | Safe |
| `programming_languages` | Multi-label | `MultiLabelListEncoder(prefix="programming_languages")` | Safe |
| `programming_language_count` | Numeric | `SimpleImputer(median)` → `StandardScaler()` | Safe |
| `areas_of_interest` | Multi-label | `MultiLabelListEncoder(prefix="areas_of_interest")` | Safe |
| `problem_solving_rating` | Numeric | `SimpleImputer(median)` → `StandardScaler()` | Safe |
| `communication_rating` | Numeric | `SimpleImputer(median)` → `StandardScaler()` | Safe |
| `preferred_careers` / `preferred_career_interests` | Context only | **Excluded from ML features** via `LEAKAGE_PRONE_FEATURES` & `validate_dataset()` | Prevented |

`MultiLabelListEncoder` handles Python lists, comma/semicolon-separated strings, `NaN`/empty cells, and unseen tokens deterministically, fitting strictly on training data.

---

## 4. Candidate Models & Persistence Infrastructure

Implemented in `modules/career_predictor.py`:
- `build_training_pipeline()` supports: `dummy` (`DummyClassifier`), `decision_tree` (`DecisionTreeClassifier`), `random_forest` (`RandomForestClassifier`), `logistic_regression` (`LogisticRegression`), and `svm` (`SVC(probability=True)`).
- `split_dataset_safely()` supports safe stratified splitting (`resolve_split_strategy()`) **and** group-aware splitting (`GroupShuffleSplit`) when a `group_column` is supplied.
- `_evaluate_pipeline()` computes accuracy, macro F1, weighted F1, macro precision/recall, top-3 accuracy, classification report, and confusion matrix on the untouched test split.
- `save_model()` / `load_model()` use `joblib` with `mtime`-keyed caching (`_MODEL_CACHE`), `save_model_metadata()` writes secret-free `model_metadata.json`, and `validate_model_metadata()` checks required metadata fields.
- `get_model_status()` checks `career_model.joblib` and validates `career_model.onnx` + `model_metadata.json` safely without claiming unverified ONNX artifacts are ready.
- `predict_career()` labels outputs honestly as uncalibrated **`model_score`** unless `is_calibrated=True`, lists any CareerLens categories absent from training data, imputes missing inputs with warnings, and never fabricates predictions when no model exists.

---

## 5. Windows Compatibility Status

Verified on `2026-12-31` in `CareerLens-AI\venv` (`Python 3.12.10`, `scikit-learn 1.10.0`):
- **Blocked by Windows Application Control:** `sklearn.ensemble`, `sklearn.tree`, and `sklearn.impute.SimpleImputer` (via `sklearn.impute._knn` → `sklearn.neighbors` → `sklearn.decomposition._cdnmf_fast`).
- **Importable locally:** `sklearn.linear_model`, `sklearn.svm`, `sklearn.dummy`, and `onnxruntime 1.32.0`.
- **Not installed:** `skl2onnx`.
- **Mitigation:** All `scikit-learn` imports inside `modules/career_predictor.py` remain lazy, keeping the Streamlit app fully functional. Real model training should run in **Google Colab** (or an allowed environment), optionally exporting the full pipeline to ONNX with parity tests before enabling local `onnxruntime` inference.

---

## 6. Files Created & Modified in Phase 4

### Created
- `documentation/phase4_dataset_feasibility.md`
- `documentation/phase4_model_evaluation.md`
- `documentation/phase4_implementation_report.md`
- `scripts/prepare_ml_dataset.py`
- `tests/test_phase4_ml.py`

### Modified
- `modules/career_predictor.py` — extended in place with `ASSESSMENT_FEATURE_SCHEMA`, `MultiLabelListEncoder`, `split_dataset_safely()` (group + stratified), 5 candidate classifiers, extended `ModelEvaluation` metrics (weighted F1, macro precision/recall, top-3 accuracy), `validate_model_metadata()`, `save_model_metadata()`, `mtime`-cached `load_model()`, ONNX metadata status awareness, and honest `score_type` / `is_calibrated` / `absent_categories` output fields.
- `pages/1_Career_Assessment.py` — added clearly labelled **Supporting Reference: Official Occupational Skill Matching (Not an ML Prediction)** using Phase 3 ESCO/O\*NET profiles when no ML model is available, updated probability wording to distinguish uncalibrated model scores from calibrated probabilities, and added navigation links to Skill Gap Analysis.
- `README.md` — added concise Phase 4 ML status & reproducible commands.

---

## 7. Verification & Test Results

| Check | Result |
|---|---|
| `tests/test_phase4_ml.py` | **9 passed, 1 skipped, 0 failed** (`test_train_evaluate_persist_predict_using_allowed_models` honestly skipped due to Windows Application Control blocking `_cdnmf_fast`) |
| `tests/test_phase3_integration.py` | **18 / 18 PASSED** |
| `scripts/validate_phase2_datasets.py` | **17 / 17 PASSED** |
| Bug-fix regression suite (`test_bugfixes.py`) | **17 / 17 PASSED** |
| `py_compile` (Phase 4 files) | **PASSED** (`PHASE4_PY_COMPILE_OK`) |
| Streamlit health check (`127.0.0.1:8513/_stcore/health`) | **`200 ok`** |
| `AppTest` navigation across all 4 pages + populated Assessment fallback | **`0` exceptions** (`ASSESSMENT_WITH_PROFILE`: 1 warning, 4 Phase 3 metrics rendered) |

---

## 8. Reproducible Instructions

```powershell
# 1. Activate environment
cd "c:\Users\shara\OneDrive\Desktop\CareerLens-AI\CareerLens-AI"
.\venv\Scripts\Activate.ps1

# 2. Run app (workaround for blocked streamlit.exe wrapper on Windows)
python -m streamlit run app.py

# 3. Validate Phase 2 datasets
python scripts\validate_phase2_datasets.py

# 4. Run Phase 3 & Phase 4 tests
python tests\test_phase3_integration.py
python tests\test_phase4_ml.py

# 5. Once a real, licensed CSV dataset is placed in data\external\:
python scripts\prepare_ml_dataset.py --input data\external\dataset.csv --target career_outcome --report data\reference\ml_prep_report.json
```

---

## 9. Known Limitations & Next Actions

1. No real student-outcome dataset is present in `data/` yet (`Dataset feasibility: BLOCKED`).
2. Local `scikit-learn` training for tree/ensemble/imputer pipelines is blocked by Windows Application Control on `_cdnmf_fast`.
3. ONNX export (`skl2onnx`) and sklearn-vs-ONNX parity tests remain pending until a real dataset is trained in Colab or another allowed environment.
4. No fabricated model artifact exists in `models/` — CareerLens AI remains honest and fully usable via Phase 3 ESCO/O\*NET skill-gap analysis and Gemini guidance.
