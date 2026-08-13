from __future__ import annotations

import pandas as pd


def compute_quality_score(df: pd.DataFrame) -> dict:
    df = df.copy()
    df.columns = [str(c).strip().lower().replace(" ", "_") for c in df.columns]
    rows = max(int(len(df)), 1)

    missing_values = int(df.isna().sum().sum())
    duplicates = int(df.duplicated(subset=["student_id"], keep="first").sum()) if "student_id" in df.columns else 0

    invalid_values = 0
    date_errors = 0
    attendance_errors = 0
    gpa_errors = 0
    schema_errors = 0

    if "attendance" in df.columns:
        attendance_num = pd.to_numeric(df["attendance"], errors="coerce")
        attendance_errors = int(attendance_num.gt(100).sum())
    if "admission_date" in df.columns:
        dates = pd.to_datetime(df["admission_date"], errors="coerce")
        date_errors = int(dates.isna().sum())
    if "gpa" in df.columns:
        gpa_num = pd.to_numeric(df["gpa"], errors="coerce")
        gpa_errors = int(((gpa_num < 0) | (gpa_num > 4.0)).sum())
    if "student_id" in df.columns:
        schema_errors = int(pd.to_numeric(df["student_id"], errors="coerce").isna().sum())
    if "name" in df.columns:
        schema_errors += int(df["name"].astype(str).replace(["nan", ""], pd.NA).isna().sum())

    invalid_values = date_errors + attendance_errors + gpa_errors

    total_issues = missing_values + duplicates + invalid_values + schema_errors
    quality_score = round(max(0.0, 100.0 - (total_issues / rows) * 100.0), 1)

    return {
        "quality_score": quality_score,
        "missing_values": missing_values,
        "duplicates": duplicates,
        "invalid_values": invalid_values,
        "schema_errors": schema_errors,
        "date_errors": date_errors,
        "attendance_errors": attendance_errors,
        "gpa_errors": gpa_errors,
    }
