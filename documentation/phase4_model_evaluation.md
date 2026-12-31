# Phase 4 Model Evaluation Report — CareerLens AI

**Date (UTC):** `2026-12-31`  
**Evaluation Status:** **`BLOCKED`** — No supervised model was trained or evaluated on a real dataset.

---

## 1. Why No Metrics Are Reported

Two verified blockers prevented genuine supervised ML training and evaluation in this phase:

1. **Dataset Decision Gate (`BLOCKED`):** As documented in `documentation/phase4_dataset_feasibility.md`, no verified, openly downloadable, real student-assessment-to-career-outcome dataset matching CareerLens AI's 10 categories is available locally.
   - Public Kaggle student career datasets inspected were explicitly synthetic/fictional.
   - Official ESCO v1.2.1 and O\*NET 31.1 datasets describe occupations, not individual student records.
   - The closest real open proxy (**Stack Overflow Annual Developer Survey**, ODbL) returned HTTP 404 on direct ZIP endpoints and requires manual portal download plus explicit approval for domain-shift caveats and `DevType` subset mapping.
2. **Local Windows Execution Block (`sklearn` C-extensions):** Inside `CareerLens-AI\venv` (`Python 3.12.10`, `scikit-learn 1.10.0`), Windows Application Control blocked:
   - `sklearn.ensemble` / `sklearn.tree` / `sklearn.impute.SimpleImputer` (via `sklearn.impute._knn` → `sklearn.neighbors` → `sklearn.decomposition._cdnmf_fast`):
     `ImportError: DLL load failed while importing _cdnmf_fast: An Application Control policy has blocked this file.`
   - No Windows security policy was modified or bypassed.

---

## 2. Models Prepared (Not Yet Trained on Real Data)

The following candidate pipelines are implemented inside `modules/career_predictor.py:build_training_pipeline()` and `train_and_evaluate()` ready for execution once an approved real dataset is supplied in an unrestricted training environment (e.g., Google Colab):

| Candidate Algorithm | `model_type` Key | Role |
|---|---|---|
| `DummyClassifier(strategy="most_frequent")` | `dummy` | Baseline benchmark |
| `DecisionTreeClassifier(class_weight="balanced")` | `decision_tree` | Interpretable comparison model |
| `RandomForestClassifier(n_estimators=200, class_weight="balanced_subsample")` | `random_forest` | Primary ensemble classifier |
| `LogisticRegression(max_iter=1000, class_weight="balanced")` | `logistic_regression` | Linear comparison model |
| `SVC(probability=True, class_weight="balanced")` | `svm` | Margin-based comparison model |

---

## 3. Metrics Computed Automatically When Training Runs

`_evaluate_pipeline()` in `modules/career_predictor.py` computes and saves real held-out test metrics:

- Accuracy
- Macro F1-score & Weighted F1-score
- Macro Precision & Macro Recall
- Top-3 Accuracy (when `predict_proba` is available and ≥ 3 classes exist)
- Full per-class `classification_report` (text and dict)
- Confusion matrix
- Train/test sample counts and model comparison table

**Actual Test Metrics Reported Today:** *None — intentionally omitted because no real dataset passed the Phase 4 feasibility gate.*

---

## 4. Saved Model Artifacts

- `models/career_model.joblib`: **Not created** (no real trained model).
- `models/career_model.onnx`: **Not created** (awaiting real Colab-trained model + `skl2onnx` export + parity verification).
- `models/model_metadata.json`: **Not created**.

The application safely detects this state and displays an honest unavailability notice plus supporting Phase 3 ESCO/O\*NET reference matching (clearly labelled **not** an ML prediction).

---

## 5. Required Steps to Produce Genuine Evaluation Results

1. Supply a verified real dataset in `data/external/` (Option A: consent-based university student outcome survey; Option B: manually downloaded Stack Overflow Developer Survey CSV under ODbL with explicit proxy label mapping).
2. Run `python scripts/prepare_ml_dataset.py --input <csv> --target <col> --report data/reference/ml_prep_report.json`.
3. Train in Google Colab (or an environment where `scikit-learn` DLLs are permitted) using `modules/career_predictor.py:train_and_evaluate()`.
4. Record the actual held-out metrics, confusion matrix, class distribution, and plots here.
5. If deploying locally on this Windows machine, export to ONNX with `skl2onnx`, run full sklearn-vs-ONNX parity tests (including missing values, unseen categories, and skill lists), and only then enable local inference via `onnxruntime`.
