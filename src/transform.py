from __future__ import annotations

import pandas as pd


def clean_student_data(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize student records, fix common data issues, and remove invalid rows."""
    cleaned = df.copy()

    cleaned.columns = [str(column).strip().lower().replace(" ", "_") for column in cleaned.columns]

    cleaned["student_id"] = pd.to_numeric(cleaned.get("student_id", pd.Series(dtype="float64")), errors="coerce")
    cleaned["age"] = pd.to_numeric(cleaned.get("age", pd.Series(dtype="float64")), errors="coerce")
    cleaned["gpa"] = pd.to_numeric(cleaned.get("gpa", pd.Series(dtype="float64")), errors="coerce")
    cleaned["attendance"] = pd.to_numeric(cleaned.get("attendance", pd.Series(dtype="float64")), errors="coerce")

    cleaned["name"] = cleaned.get("name", pd.Series(dtype="object")).astype(str).str.strip()
    cleaned["gender"] = cleaned.get("gender", pd.Series(dtype="object")).astype(str).str.strip().str.lower()
    cleaned["grade"] = cleaned.get("grade", pd.Series(dtype="object")).astype(str).str.strip().str.upper()
    cleaned["course"] = cleaned.get("course", pd.Series(dtype="object")).astype(str).str.strip()
    cleaned["state"] = cleaned.get("state", pd.Series(dtype="object")).astype(str).str.strip().str.title()

    gender_mapping = {
        "male": "Male",
        "m": "Male",
        "female": "Female",
        "f": "Female",
        "other": "Other",
        "nonbinary": "Other",
        "prefer not to say": "Other",
    }
    cleaned["gender"] = cleaned["gender"].map(gender_mapping).fillna(cleaned["gender"].str.title())

    cleaned["course"] = cleaned["course"].str.replace("  +", " ", regex=True)
    cleaned["name"] = cleaned["name"].replace("nan", pd.NA)
    cleaned["name"] = cleaned["name"].replace("", pd.NA)
    cleaned["admission_date"] = pd.to_datetime(cleaned.get("admission_date", pd.Series(dtype="object")), errors="coerce")

    raw_rows = len(cleaned)
    missing_counts = cleaned.isna().sum().to_dict()
    missing_total = int(sum(v for v in missing_counts.values() if v))

    duplicates_before = int(cleaned.duplicated(subset=["student_id"], keep="first").sum())

    cleaned = cleaned.drop_duplicates(subset=["student_id"], keep="first")
    cleaned = cleaned.dropna(subset=["student_id", "name", "age", "gender", "grade", "course", "state", "admission_date"])

    missing_after = int(cleaned.isna().sum().sum())
    missing_handled = max(0, missing_total - missing_after)

    cleaned["gpa"] = cleaned["gpa"].fillna(cleaned["gpa"].median())
    cleaned["attendance"] = cleaned["attendance"].fillna(cleaned["attendance"].median())
    cleaned["attendance"] = cleaned["attendance"].clip(lower=0, upper=100)

    invalid_attendance = int(df.get("attendance", pd.Series()).pipe(lambda s: pd.to_numeric(s, errors="coerce").gt(100).sum() if not s.empty else 0))
    invalid_dates = int(pd.to_datetime(df.get("admission_date", pd.Series()), errors="coerce").isna().sum() if "admission_date" in df.columns else 0)
    invalid_fixed = invalid_attendance + invalid_dates

    cleaned["student_id"] = cleaned["student_id"].astype(int)
    cleaned["age"] = cleaned["age"].astype(int)
    cleaned["gpa"] = cleaned["gpa"].round(2)
    cleaned["attendance"] = cleaned["attendance"].round(2)

    cleaned = cleaned.reset_index(drop=True)
    metrics = {
        "raw_rows": raw_rows,
        "processed_rows": int(len(cleaned)),
        "missing_handled": missing_handled,
        "duplicates_removed": duplicates_before,
        "invalid_fixed": invalid_fixed,
    }
    return cleaned, metrics
