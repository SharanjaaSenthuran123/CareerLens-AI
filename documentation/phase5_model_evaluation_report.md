# Phase 5 — Model Evaluation Report (Option B Proxy)

**Project:** CareerLens AI – Intelligent Career Prediction & Guidance Platform  
**Date (UTC):** `2026-12-31`  
**Evaluated Dataset:** Stack Overflow 2024 Developer Survey Proxy (`n = 20,233`; untouched 20% test split `n = 4,047`)  
**Source of Truth:** `models/option_b_proxy/model_metadata.json` and `models/option_b_proxy/training_summary.json`

> All numbers below are **real held-out metrics** produced by executing `scripts/train_option_b_proxy.py`. None are fabricated or projected onto university student outcomes.

---

## 1. Five-Model Comparison Table

| Model | CV Macro F1 (5-fold) | Test Accuracy | Test Precision (Macro) | Test Recall (Macro) | Test Macro F1 | Test Weighted F1 | Test Top-3 Acc | Runtime (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **RandomForestClassifier** *(Selected)* | **0.4734 ± 0.0092** | 0.9054 | **0.6920** | 0.4168 | **0.4764** | 0.8818 | 0.9916 | 9.84 |
| LinearSVC (Calibrated, cv=3) | 0.4323 ± 0.0241 | **0.9128** | 0.6456 | 0.4211 | 0.4756 | **0.8930** | **0.9933** | 89.69 |
| LogisticRegression | 0.4328 ± 0.0124 | 0.7289 | 0.4112 | **0.6560** | 0.4437 | 0.7879 | 0.9787 | 22.40 |
| DecisionTreeClassifier | 0.4347 ± 0.0110 | 0.8433 | 0.4268 | 0.4397 | 0.4325 | 0.8469 | 0.9476 | 3.42 |
| DummyClassifier *(Baseline)* | 0.2338 ± 0.0000 | 0.8779 | 0.2195 | 0.2500 | 0.2338 | 0.8209 | 0.9202 | 1.81 |

### Key Analytical Observations
- **Baseline trap exposed:** `DummyClassifier` achieves **`87.79%` accuracy** simply by always predicting `Full-Stack Web Developer`, yet scores only **`0.2338` Macro F1**. Accuracy alone is misleading under extreme class imbalance (`87.80%` majority share).
- **All four learned classifiers outperform the baseline** substantially on Macro F1 (`0.4325`–`0.4764` vs. `0.2338`).
- **`RandomForestClassifier`** achieved the highest **5-fold CV Macro F1 (`0.4734`)** with low variance (`±0.0092`) and was therefore selected without peeking at the test set.
- **`LogisticRegression`** attained the highest **Macro Recall (`0.6560`)** because `class_weight="balanced"` strongly promotes minority predictions at the cost of majority precision (`Test Accuracy = 0.7289`).

---

## 2. Per-Class Test Report — Selected `RandomForestClassifier` (`n = 4,047`)

| Class | Precision | Recall | F1-Score | Support |
|---|---:|---:|---:|---:|
| Cloud / DevOps Engineer | `0.79` (`0.7881`) | `0.29` (`0.2879`) | `0.42` (`0.4218`) | `323` |
| Cybersecurity Analyst | `0.33` (`0.3333`) | `0.03` (`0.0286`) | `0.05` (`0.0526`) | `70` |
| Data Analyst | `0.73` (`0.7347`) | `0.36` (`0.3564`) | `0.48` (`0.4800`) | `101` |
| Full-Stack Web Developer | `0.91` (`0.9120`) | `0.99` (`0.9944`) | `0.95` (`0.9514`) | `3,553` |
| **Macro Avg** | `0.69` (`0.6920`) | `0.42` (`0.4168`) | `0.48` (`0.4764`) | `4,047` |
| **Weighted Avg** | `0.89` (`0.8877`) | `0.91` (`0.9054`) | `0.88` (`0.8818`) | `4,047` |

### Confusion Matrix (Rows = Actual, Columns = Predicted)

| Actual \ Predicted | Cloud / DevOps | Cybersecurity | Data Analyst | Full-Stack Web |
|---|---:|---:|---:|---:|
| **Cloud / DevOps Engineer** | **93** | 0 | 3 | 227 |
| **Cybersecurity Analyst** | 12 | **2** | 3 | 53 |
| **Data Analyst** | 3 | 1 | **36** | 61 |
| **Full-Stack Web Developer** | 10 | 3 | 7 | **3,533** |

---

## 3. Honest Weak-Class Analysis

- **`Cybersecurity Analyst` (`F1 = 0.05`, `support = 70`):** Tech-stack checkboxes (`Language`, `Database`, `Webframe`, etc.) strongly overlap with general web/cloud engineering and rarely isolate security analysts without security-specific tool/coursework features. Only `2 / 70` test instances were recalled.
- **`Cloud / DevOps Engineer` (`F1 = 0.42`, `precision = 0.79`, `recall = 0.29`):** When predicted, precision is high (`79%`), but `227 / 323` instances were pulled toward the dominant `Full-Stack Web Developer` class.
- **`Data Analyst` (`F1 = 0.48`, `precision = 0.73`, `recall = 0.36`):** Moderate precision (`73%`), moderate-low recall (`36%`).
- **Interpretation Warning:** `RandomForestClassifier` outputs are **uncalibrated model scores (`is_calibrated = false`)**, **not** calibrated job-suitability probabilities.

---

## 4. Generated Evaluation Figures

- `documentation/figures/phase5_proxy/class_distribution.png`
- `documentation/figures/phase5_proxy/model_comparison.png`
- `documentation/figures/phase5_proxy/confusion_matrix_best.png`
- `documentation/figures/phase5_proxy/per_class_f1_best.png`
