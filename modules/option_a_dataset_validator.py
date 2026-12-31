"""Reusable validator for genuine Option A university student/alumni career-outcome datasets.

Strict governance rules:
- NEVER silently deletes records to make a dataset appear suitable.
- Rejects datasets containing direct PII columns or unredacted PII patterns.
- Rejects target-leakage columns (`preferred_careers`, `preferred_career_interests`).
- Verifies schema, consent, duplicates, valid CareerLens labels, skill formats, and class balance.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from modules.career_predictor import EXPECTED_TARGET_CATEGORIES, LEAKAGE_PRONE_FEATURES

REQUIRED_OPTION_A_COLUMNS: tuple[str, ...] = (
    "anonymous_record_id",
    "consent_given",
    "education_level",
    "field_of_study",
    "technical_skills",
    "programming_languages",
    "areas_of_interest",
    "problem_solving_rating",
    "communication_rating",
    "actual_career_outcome",
)

FORBIDDEN_PII_COLUMNS: frozenset[str] = frozenset(
    {
        "name",
        "full_name",
        "first_name",
        "last_name",
        "email",
        "email_address",
        "phone",
        "phone_number",
        "mobile",
        "student_id",
        "student_number",
        "registration_no",
        "reg_no",
        "nic",
        "national_id",
        "passport",
        "password",
        "address",
        "home_address",
    }
)

_EMAIL_RX = re.compile(r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}\b")


@dataclass
class OptionAValidationReport:
    """Structured audit report produced before any Option A training run."""

    is_valid_for_training: bool
    row_count: int = 0
    column_count: int = 0
    consented_rows: int = 0
    duplicate_respondent_ids: int = 0
    duplicate_rows: int = 0
    missing_values: dict[str, int] = field(default_factory=dict)
    invalid_career_labels: list[str] = field(default_factory=list)
    invalid_skill_cells: int = 0
    class_distribution: dict[str, int] = field(default_factory=dict)
    small_classes: list[str] = field(default_factory=list)
    pii_columns_detected: list[str] = field(default_factory=list)
    pii_pattern_hits: int = 0
    leakage_columns_detected: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "is_valid_for_training": self.is_valid_for_training,
            "row_count": self.row_count,
            "column_count": self.column_count,
            "consented_rows": self.consented_rows,
            "duplicate_respondent_ids": self.duplicate_respondent_ids,
            "duplicate_rows": self.duplicate_rows,
            "missing_values": self.missing_values,
            "invalid_career_labels": self.invalid_career_labels,
            "invalid_skill_cells": self.invalid_skill_cells,
            "class_distribution": self.class_distribution,
            "small_classes": self.small_classes,
            "pii_columns_detected": self.pii_columns_detected,
            "pii_pattern_hits": self.pii_pattern_hits,
            "leakage_columns_detected": self.leakage_columns_detected,
            "errors": self.errors,
            "warnings": self.warnings,
        }


def validate_option_a_dataset(
    df: pd.DataFrame,
    min_samples_per_class: int = 5,
    recommended_per_class: int = 30,
) -> OptionAValidationReport:
    """Validate an Option A student/alumni DataFrame without modifying or dropping rows."""
    errors: list[str] = []
    warnings: list[str] = []

    if df is None or not isinstance(df, pd.DataFrame) or df.empty:
        return OptionAValidationReport(
            is_valid_for_training=False,
            errors=["Dataset is empty or unreadable."],
        )

    cols_lower = {str(c).strip().lower(): str(c) for c in df.columns}
    missing_cols = [c for c in REQUIRED_OPTION_A_COLUMNS if c not in df.columns]
    if missing_cols:
        errors.append(f"Missing required column(s): {', '.join(missing_cols)}.")

    # PII column check
    pii_cols = sorted(cols_lower[k] for k in cols_lower if k in FORBIDDEN_PII_COLUMNS)
    if pii_cols:
        errors.append(f"Forbidden PII column(s) detected: {', '.join(pii_cols)}. Remove before training.")

    # PII email pattern scan across text cells (pandas 3 StringDtype + legacy object dtype)
    pii_hits = 0
    for col in df.columns:
        if pd.api.types.is_string_dtype(df[col]) or df[col].dtype == object:
            pii_hits += int(df[col].dropna().astype(str).apply(lambda s: bool(_EMAIL_RX.search(s))).sum())
    if pii_hits > 0:
        errors.append(f"Detected {pii_hits} cell(s) containing email-like PII patterns. Anonymize data first.")

    # Target leakage column check
    leakage_cols = sorted(c for c in df.columns if str(c).strip().lower() in LEAKAGE_PRONE_FEATURES)
    if leakage_cols:
        errors.append(
            f"Leakage-prone column(s) detected: {', '.join(leakage_cols)}. "
            "Exclude preferred career fields from training features."
        )

    missing_values = {str(c): int(df[c].isna().sum()) for c in df.columns if int(df[c].isna().sum()) > 0}
    dup_rows = int(df.duplicated().sum())
    dup_ids = (
        int(df["anonymous_record_id"].dropna().duplicated().sum())
        if "anonymous_record_id" in df.columns
        else 0
    )
    if dup_ids > 0:
        errors.append(f"Found {dup_ids} duplicate `anonymous_record_id` value(s) (respondent leakage risk).")
    if dup_rows > 0:
        warnings.append(f"Found {dup_rows} exact duplicate row(s). Review before training.")

    # Consent check
    consented = 0
    if "consent_given" in df.columns:
        consented = int((df["consent_given"].astype(str).str.strip().str.lower() == "yes").sum())
        if consented < len(df):
            warnings.append(f"{len(df) - consented} row(s) do not have `consent_given == 'Yes'` and must be excluded.")
        if consented == 0:
            errors.append("No rows contain explicit `consent_given == 'Yes'`.")

    # Target label validation
    class_dist: dict[str, int] = {}
    invalid_labels: list[str] = []
    small_classes: list[str] = []
    if "actual_career_outcome" in df.columns:
        allowed_set = set(EXPECTED_TARGET_CATEGORIES)
        target_vals = df["actual_career_outcome"].dropna().astype(str).str.strip()
        target_vals = target_vals[target_vals != ""]
        class_dist = {str(k): int(v) for k, v in target_vals.value_counts().items()}
        invalid_labels = sorted(lbl for lbl in class_dist if lbl not in allowed_set)
        if invalid_labels:
            errors.append(
                f"Invalid career outcome label(s) outside the 10 CareerLens categories: {', '.join(invalid_labels)}."
            )
        if len(class_dist) < 2:
            errors.append("At least 2 distinct valid career outcome classes are required for supervised training.")
        small_classes = sorted(lbl for lbl, cnt in class_dist.items() if cnt < min_samples_per_class)
        if small_classes:
            errors.append(
                f"Class(es) have fewer than {min_samples_per_class} samples: {', '.join(small_classes)}."
            )
        below_rec = sorted(lbl for lbl, cnt in class_dist.items() if cnt < recommended_per_class)
        if below_rec:
            warnings.append(
                f"Class(es) below recommended {recommended_per_class} samples per class: {', '.join(below_rec)}."
            )

    # Skill list format sanity check (reject JSON/dict blobs or numeric-only skill strings)
    invalid_skill_cells = 0
    for scol in ("technical_skills", "programming_languages"):
        if scol in df.columns:
            for val in df[scol].dropna().astype(str):
                stripped = val.strip()
                if stripped and (stripped.startswith("{") or stripped.startswith("[") or stripped.isdigit()):
                    invalid_skill_cells += 1
    if invalid_skill_cells > 0:
        warnings.append(
            f"Found {invalid_skill_cells} unusually formatted skill cell(s) (expected comma- or semicolon-separated text)."
        )

    return OptionAValidationReport(
        is_valid_for_training=len(errors) == 0,
        row_count=int(len(df)),
        column_count=int(df.shape[1]),
        consented_rows=consented,
        duplicate_respondent_ids=dup_ids,
        duplicate_rows=dup_rows,
        missing_values=missing_values,
        invalid_career_labels=invalid_labels,
        invalid_skill_cells=invalid_skill_cells,
        class_distribution=class_dist,
        small_classes=small_classes,
        pii_columns_detected=pii_cols,
        pii_pattern_hits=pii_hits,
        leakage_columns_detected=leakage_cols,
        errors=errors,
        warnings=warnings,
    )
