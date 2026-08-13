from __future__ import annotations

from pathlib import Path

import pandas as pd


def extract_student_data(raw_path: str | Path) -> pd.DataFrame:
    """Read raw student CSV data and validate required columns."""
    path = Path(raw_path)
    if not path.exists():
        raise FileNotFoundError(f"Raw CSV not found: {path}")

    df = pd.read_csv(path)
    required_columns = {
        "student_id",
        "name",
        "age",
        "gender",
        "grade",
        "course",
        "gpa",
        "attendance",
        "state",
        "admission_date",
    }

    missing_columns = required_columns - set(df.columns)
    if missing_columns:
        missing = ", ".join(sorted(missing_columns))
        raise ValueError(f"Raw data is missing required columns: {missing}")

    return df
