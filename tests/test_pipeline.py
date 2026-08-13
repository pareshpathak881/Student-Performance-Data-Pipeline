from __future__ import annotations

import pandas as pd

from src.pipeline import run_pipeline


def test_pipeline_creates_clean_data_and_reports(tmp_path):
    raw_file = tmp_path / "students_raw.csv"
    raw_file.write_text(
        """student_id,name,age,gender,grade,course,gpa,attendance,state,admission_date
1,Alice Johnson,20,Female,A,Data Science,3.8,94,California,2024-01-15
2,Bob Smith,22,male,B,Computer Science,3.5,88,Texas,2024-02-09
3,,19,Female,C,Math,3.2,91,Florida,2024-03-02
2,Bob Smith,22,male,B,Computer Science,3.5,88,Texas,2024-02-09
4,Charlie Brown,25,Other,C++,Psychology,3.9,85,New York,invalid-date
5,David Lee,17,Male,B,Physics,,92,Washington,2023-12-21
6,Jane Doe,18,Female,A,Statistics,3.7,85,California,2024-01-02
"""
    )

    processed_file = tmp_path / "processed" / "students_cleaned.csv"
    quality_report = tmp_path / "output" / "data_quality_report.csv"
    summary_report = tmp_path / "output" / "summary_statistics.csv"

    result, metrics = run_pipeline(raw_file, processed_file, quality_report, summary_report)
    assert isinstance(result, pd.DataFrame)
    assert isinstance(metrics, dict)
    assert len(result) == 4
    assert {"student_id", "name", "age", "gender", "grade", "course", "gpa", "attendance", "state", "admission_date"}.issubset(result.columns)
    assert processed_file.exists()
    assert quality_report.exists()
    assert summary_report.exists()
    assert result["gpa"].notna().all()
    assert result["attendance"].between(0, 100).all()
