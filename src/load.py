from __future__ import annotations

from pathlib import Path

import pandas as pd


def ensure_parent_directory(path: str | Path) -> Path:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    return output_path


def save_processed_data(df: pd.DataFrame, processed_path: str | Path) -> Path:
    destination = ensure_parent_directory(processed_path)
    df.to_csv(destination, index=False)
    return destination


def write_quality_report(df: pd.DataFrame, report_path: str | Path) -> pd.DataFrame:
    report = pd.DataFrame(
        {
            "column": df.columns,
            "missing_values": df.isna().sum().values,
            "missing_pct": (df.isna().mean() * 100).round(2).values,
        }
    )
    destination = ensure_parent_directory(report_path)
    report.to_csv(destination, index=False)
    return report


def write_summary_statistics(df: pd.DataFrame, summary_path: str | Path) -> pd.DataFrame:
    summary = pd.DataFrame(
        {
            "metric": [
                "total_students",
                "average_age",
                "average_gpa",
                "average_attendance",
                "female_count",
                "male_count",
                "other_count",
            ],
            "value": [
                int(len(df)),
                round(float(df["age"].mean()), 2) if not df.empty else 0.0,
                round(float(df["gpa"].mean()), 2) if not df.empty else 0.0,
                round(float(df["attendance"].mean()), 2) if not df.empty else 0.0,
                int((df["gender"] == "Female").sum()),
                int((df["gender"] == "Male").sum()),
                int((df["gender"] == "Other").sum()),
            ],
        }
    )
    destination = ensure_parent_directory(summary_path)
    summary.to_csv(destination, index=False)
    return summary
