from __future__ import annotations

import time
from pathlib import Path
from datetime import datetime, timezone

import pandas as pd

from src.database import init_db, load_dataframe_to_db, register_dataset, append_pipeline_run, append_quality_check, append_transformation_log
from src.extract import extract_student_data
from src.load import save_processed_data, write_quality_report, write_summary_statistics
from src.quality import compute_quality_score
from src.transform import clean_student_data


def run_pipeline(
    raw_path: str | Path = "data/raw/students_raw.csv",
    processed_path: str | Path = "data/processed/students_cleaned.csv",
    quality_report_path: str | Path = "output/data_quality_report.csv",
    summary_path: str | Path = "output/summary_statistics.csv",
    db_path: str | Path = "data/student_data.db",
    persist_to_db: bool = True,
) -> tuple[pd.DataFrame, dict]:
    started_at = datetime.now(timezone.utc).isoformat()
    start = time.perf_counter()
    raw_df = extract_student_data(raw_path)
    cleaned_df, transform_metrics = clean_student_data(raw_df)
    elapsed = round(time.perf_counter() - start, 2)
    completed_at = datetime.now(timezone.utc).isoformat()

    save_processed_data(cleaned_df, processed_path)
    write_quality_report(cleaned_df, quality_report_path)
    write_summary_statistics(cleaned_df, summary_path)

    raw_quality = compute_quality_score(raw_df)
    clean_quality = compute_quality_score(cleaned_df)

    transformation_logs = [
        {
            "operation": "Missing Value Imputation",
            "records_affected": transform_metrics.get("missing_handled", 0),
            "description": "Imputed missing numeric values with median",
        },
        {
            "operation": "Duplicate Removal",
            "records_affected": transform_metrics.get("duplicates_removed", 0),
            "description": "Removed duplicate student_id records",
        },
        {
            "operation": "Invalid Attendance Correction",
            "records_affected": transform_metrics.get("invalid_fixed", 0),
            "description": "Clipped attendance values to valid range [0, 100]",
        },
        {
            "operation": "Invalid Date Removal",
            "records_affected": transform_metrics.get("date_errors", 0),
            "description": "Removed records with unparseable admission dates",
        },
        {
            "operation": "Type Standardization",
            "records_affected": 0,
            "description": "Standardized numeric and date column types",
        },
        {
            "operation": "Category Standardization",
            "records_affected": 0,
            "description": "Standardized gender, course, and state categories",
        },
    ]

    dataset_id = 0
    run_id = 0
    if persist_to_db:
        init_db(db_path)
        dataset_id = register_dataset(
            filename=Path(raw_path).name,
            rows=int(len(raw_df)),
            columns=int(len(raw_df.columns)),
            file_size=Path(raw_path).exists() and Path(raw_path).stat().st_size or None,
            db_path=db_path,
        )
        run_id = append_pipeline_run(
            {
                "dataset_id": dataset_id,
                "started_at": started_at,
                "completed_at": completed_at,
                "status": "success",
                "raw_rows": int(len(raw_df)),
                "processed_rows": int(len(cleaned_df)),
                "processing_time": elapsed,
            },
            db_path=db_path,
        )
        append_quality_check(
            {
                "run_id": run_id,
                "quality_score": raw_quality["quality_score"],
                "missing_values": raw_quality["missing_values"],
                "duplicates": raw_quality["duplicates"],
                "invalid_values": raw_quality["invalid_values"],
                "schema_errors": raw_quality["schema_errors"],
                "date_errors": raw_quality["date_errors"],
                "attendance_errors": raw_quality["attendance_errors"],
                "gpa_errors": raw_quality["gpa_errors"],
            },
            db_path=db_path,
        )
        append_transformation_log(
            {
                "run_id": run_id,
                "transformation_logs": transformation_logs,
            },
            db_path=db_path,
        )
        load_dataframe_to_db(cleaned_df, db_path)

    metrics = {
        "dataset_id": dataset_id,
        "run_id": run_id,
        "started_at": started_at,
        "completed_at": completed_at,
        "status": "success",
        "raw_rows": int(len(raw_df)),
        "processed_rows": int(len(cleaned_df)),
        "missing_handled": transform_metrics.get("missing_handled", 0),
        "duplicates_removed": transform_metrics.get("duplicates_removed", 0),
        "invalid_fixed": transform_metrics.get("invalid_fixed", 0),
        "processing_time": elapsed,
        "quality_score": raw_quality["quality_score"],
        "missing_values": raw_quality["missing_values"],
        "duplicates": raw_quality["duplicates"],
        "invalid_values": raw_quality["invalid_values"],
        "schema_errors": raw_quality["schema_errors"],
        "date_errors": raw_quality["date_errors"],
        "attendance_errors": raw_quality["attendance_errors"],
        "gpa_errors": raw_quality["gpa_errors"],
        "transformation_logs": transformation_logs,
    }

    return cleaned_df, metrics


if __name__ == "__main__":
    run_pipeline()
