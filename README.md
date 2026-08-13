# Student Data ETL Pipeline

End-to-end ETL workflow for student records with a Streamlit DataOps dashboard and SQLite persistence.

## Architecture

```text
CSV
 ↓
Pandas ETL
 ↓
Validation
 ↓
SQLite Database
 ↓
Streamlit Dashboard
 ↓
Charts + Reports + Download
```

## Project structure

- `data/raw/students_raw.csv` contains the raw student dataset
- `src/extract.py` reads the raw data
- `src/transform.py` cleans and standardizes the data
- `src/load.py` saves processed outputs and reports
- `src/database.py` manages SQLite persistence
- `src/pipeline.py` orchestrates the full ETL workflow
- `streamlit_app/app.py` DataOps dashboard interface
- `tests/test_pipeline.py` pipeline tests

## Installation

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Run tests

```bash
pytest -q
```

## Run the dashboard

```bash
streamlit run streamlit_app/app.py
```

## Run the CLI pipeline

```bash
python3 -m src.pipeline
```

This will:

1. Extract raw student data from the CSV file.
2. Clean and validate the records.
3. Save the processed dataset to `data/processed/students_cleaned.csv`.
4. Export quality and summary reports to `output/`.
5. Persist clean data and run history to `data/student_data.db`.

## Dashboard pages

- **Dashboard** - Pipeline overview and before/after comparison
- **Upload Data** - Ingest custom CSV datasets
- **Data Quality** - Inspect raw data issues
- **Transformations** - View ETL fixes applied
- **Run Pipeline** - Execute ETL with live logging
- **Analytics** - GPA, attendance, and demographic charts
- **Clean Dataset** - Browse and download processed data
- **Reports** - Download generated CSVs
- **Settings** - Paths and pipeline history

## Tech stack

- Python + Pandas + NumPy for ETL
- SQLite for persistence
- Streamlit + Plotly for the interface
