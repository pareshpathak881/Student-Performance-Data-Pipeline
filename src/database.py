from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd


DB_PATH = Path("data/student_data.db")


@contextmanager
def _get_connection(db_path: str | Path = DB_PATH):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def _table_columns(conn: sqlite3.Connection, table: str) -> set[str]:
    try:
        rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
        return {row["name"] for row in rows}
    except sqlite3.OperationalError:
        return set()


def _ensure_column(conn: sqlite3.Connection, table: str, column: str, definition: str) -> None:
    cols = _table_columns(conn, table)
    if column not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def init_db(db_path: str | Path = DB_PATH) -> None:
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with _get_connection(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS datasets (
                dataset_id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                uploaded_at TEXT NOT NULL,
                rows INTEGER NOT NULL,
                columns INTEGER NOT NULL,
                file_size INTEGER,
                status TEXT NOT NULL DEFAULT 'active'
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS students (
                student_id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                age INTEGER NOT NULL,
                gender TEXT NOT NULL,
                grade TEXT NOT NULL,
                course TEXT NOT NULL,
                gpa REAL NOT NULL,
                attendance REAL NOT NULL,
                state TEXT NOT NULL,
                admission_date TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS pipeline_runs (
                run_id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_at TEXT NOT NULL,
                dataset_id INTEGER NOT NULL,
                started_at TEXT NOT NULL,
                completed_at TEXT NOT NULL,
                status TEXT NOT NULL,
                raw_rows INTEGER NOT NULL,
                processed_rows INTEGER NOT NULL,
                missing_handled INTEGER NOT NULL DEFAULT 0,
                duplicates_removed INTEGER NOT NULL DEFAULT 0,
                invalid_fixed INTEGER NOT NULL DEFAULT 0,
                processing_time REAL NOT NULL,
                FOREIGN KEY (dataset_id) REFERENCES datasets (dataset_id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS quality_checks (
                quality_id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id INTEGER NOT NULL,
                quality_score REAL NOT NULL,
                missing_values INTEGER NOT NULL,
                duplicates INTEGER NOT NULL,
                invalid_values INTEGER NOT NULL,
                schema_errors INTEGER NOT NULL DEFAULT 0,
                date_errors INTEGER NOT NULL DEFAULT 0,
                attendance_errors INTEGER NOT NULL DEFAULT 0,
                gpa_errors INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (run_id) REFERENCES pipeline_runs (run_id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS transformation_logs (
                log_id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id INTEGER NOT NULL,
                operation TEXT NOT NULL,
                records_affected INTEGER NOT NULL,
                description TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (run_id) REFERENCES pipeline_runs (run_id)
            )
            """
        )
        _ensure_column(conn, "pipeline_runs", "dataset_id", "INTEGER NOT NULL DEFAULT 0")
        _ensure_column(conn, "pipeline_runs", "started_at", "TEXT NOT NULL DEFAULT ''")
        _ensure_column(conn, "pipeline_runs", "completed_at", "TEXT NOT NULL DEFAULT ''")
        _ensure_column(conn, "pipeline_runs", "status", "TEXT NOT NULL DEFAULT 'success'")
        _ensure_column(conn, "pipeline_runs", "raw_rows", "INTEGER NOT NULL DEFAULT 0")
        _ensure_column(conn, "pipeline_runs", "processed_rows", "INTEGER NOT NULL DEFAULT 0")
        _ensure_column(conn, "pipeline_runs", "processing_time", "REAL NOT NULL DEFAULT 0.0")


def register_dataset(filename: str, rows: int, columns: int, file_size: int | None = None, db_path: str | Path = DB_PATH) -> int:
    with _get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO datasets (filename, uploaded_at, rows, columns, file_size, status)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (filename, datetime_utcnow().isoformat(), int(rows), int(columns), int(file_size) if file_size is not None else None, "active"),
        )
        return cursor.lastrowid


def get_latest_dataset(db_path: str | Path = DB_PATH) -> pd.DataFrame | None:
    with _get_connection(db_path) as conn:
        df = pd.read_sql_query("SELECT * FROM datasets ORDER BY dataset_id DESC LIMIT 1", conn)
        return df if not df.empty else None


def load_dataframe_to_db(df: pd.DataFrame, db_path: str | Path = DB_PATH) -> None:
    with _get_connection(db_path) as conn:
        df.to_sql("students", conn, if_exists="replace", index=False)


def append_pipeline_run(metrics: dict, db_path: str | Path = DB_PATH) -> int:
    with _get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO pipeline_runs
                (run_at, dataset_id, started_at, completed_at, status, raw_rows, processed_rows, missing_handled, duplicates_removed, invalid_fixed, processing_time)
            VALUES
                (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                metrics.get("started_at", datetime_utcnow().isoformat()),
                int(metrics.get("dataset_id", 0)),
                metrics.get("started_at", datetime_utcnow().isoformat()),
                metrics.get("completed_at", datetime_utcnow().isoformat()),
                metrics.get("status", "success"),
                int(metrics.get("raw_rows", 0)),
                int(metrics.get("processed_rows", 0)),
                int(metrics.get("missing_handled", 0)),
                int(metrics.get("duplicates_removed", 0)),
                int(metrics.get("invalid_fixed", 0)),
                float(metrics.get("processing_time", 0.0)),
            ),
        )
        return cursor.lastrowid


def append_quality_check(metrics: dict, db_path: str | Path = DB_PATH) -> None:
    with _get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO quality_checks
                (run_id, quality_score, missing_values, duplicates, invalid_values, schema_errors, date_errors, attendance_errors, gpa_errors)
            VALUES
                (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                int(metrics.get("run_id", 0)),
                float(metrics.get("quality_score", 0.0)),
                int(metrics.get("missing_values", 0)),
                int(metrics.get("duplicates", 0)),
                int(metrics.get("invalid_values", 0)),
                int(metrics.get("schema_errors", 0)),
                int(metrics.get("date_errors", 0)),
                int(metrics.get("attendance_errors", 0)),
                int(metrics.get("gpa_errors", 0)),
            ),
        )


def append_transformation_log(metrics: dict, db_path: str | Path = DB_PATH) -> None:
    logs = metrics.get("transformation_logs", [])
    if not logs:
        return
    with _get_connection(db_path) as conn:
        conn.executemany(
            """
            INSERT INTO transformation_logs
                (run_id, operation, records_affected, description, created_at)
            VALUES
                (?, ?, ?, ?, ?)
            """,
            [
                (
                    int(metrics.get("run_id", 0)),
                    str(log.get("operation", "")),
                    int(log.get("records_affected", 0)),
                    str(log.get("description", "")),
                    datetime_utcnow().isoformat(),
                )
                for log in logs
            ],
        )


def get_pipeline_history(db_path: str | Path = DB_PATH) -> pd.DataFrame:
    with _get_connection(db_path) as conn:
        return pd.read_sql_query("SELECT * FROM pipeline_runs ORDER BY run_id DESC", conn)


def get_quality_history(db_path: str | Path = DB_PATH) -> pd.DataFrame:
    with _get_connection(db_path) as conn:
        return pd.read_sql_query("SELECT * FROM quality_checks ORDER BY quality_id ASC", conn)


def get_transformation_logs(run_id: int, db_path: str | Path = DB_PATH) -> pd.DataFrame:
    with _get_connection(db_path) as conn:
        return pd.read_sql_query("SELECT * FROM transformation_logs WHERE run_id = ? ORDER BY log_id ASC", conn, params=(int(run_id),))


def datetime_utcnow() -> datetime:
    return datetime.now(timezone.utc)
