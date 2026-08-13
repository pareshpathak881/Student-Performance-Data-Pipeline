from __future__ import annotations

import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.database import get_pipeline_history
from src.extract import extract_student_data
from src.pipeline import run_pipeline

st.set_page_config(
    page_title="Student DataOps",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="collapsed",
)

DATA_DIR = Path("data")
RAW_PATH = DATA_DIR / "raw" / "students_raw.csv"
PROCESSED_PATH = DATA_DIR / "processed" / "students_cleaned.csv"
DB_PATH = DATA_DIR / "student_data.db"
REPORT_DIR = Path("output")

NAV_PAGES = ["Overview", "Data Input", "Pipeline", "Analytics", "Data Explorer", "Reports"]

# ── Session state ─────────────────────────────────────────────────────────────
_DEFAULTS = {
    "raw_df": None,
    "cleaned_df": None,
    "metrics": None,
    "pipeline_ran": False,
    "current_page": "Overview",
    "upload_path": None,
    "pipeline_running": False,
    "pipeline_error": None,
    "dataset_loaded_at": None,
    "use_db": True,
}
for _k, _v in _DEFAULTS.items():
    if _k not in st.session_state:
        st.session_state[_k] = _v

# ── Design tokens ─────────────────────────────────────────────────────────────
PRIMARY = "#3b82f6"
SUCCESS = "#22c55e"
WARNING = "#f59e0b"
ERROR = "#ef4444"
BG = "#0b1120"
SURFACE = "#151f32"
SURFACE2 = "#1a2744"
BORDER = "#2a3a52"
TEXT = "#e2e8f0"
MUTED = "#94a3b8"

CSS = f"""
<style>
[data-testid="stSidebar"], [data-testid="collapsedControl"] {{
    display: none !important;
}}
[data-testid="stAppViewContainer"], [data-testid="stMain"], .main {{
    background-color: {BG};
    color: {TEXT};
}}
[data-testid="stAppViewContainer"] > .main {{
    max-width: 1400px;
    margin: 0 auto;
    padding: 0 1.5rem 2rem;
}}
.block-container {{
    padding-top: 1rem !important;
    max-width: 1400px !important;
}}
[data-testid="stMarkdown"] {{ color: {TEXT}; }}

/* Header */
.app-header {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 0.75rem 0 0.5rem;
    border-bottom: 1px solid {BORDER};
    margin-bottom: 0.5rem;
}}
.app-brand {{ display: flex; flex-direction: column; gap: 0.1rem; }}
.app-title {{ font-size: 1.25rem; font-weight: 700; color: {TEXT}; }}
.app-subtitle {{ font-size: 0.8rem; color: {MUTED}; }}
.header-actions {{ display: flex; align-items: center; gap: 1rem; }}
.status-dot {{
    display: inline-flex; align-items: center; gap: 0.4rem;
    font-size: 0.8rem; color: {MUTED};
}}
.status-dot::before {{
    content: ''; width: 8px; height: 8px; border-radius: 50%;
    background: {SUCCESS}; box-shadow: 0 0 6px {SUCCESS};
}}

/* Nav pills */
.nav-bar {{
    display: flex; gap: 0.35rem; flex-wrap: wrap;
    padding: 0.75rem 0 1rem;
    border-bottom: 1px solid {BORDER};
    margin-bottom: 1.25rem;
}}

/* Cards */
.card {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 0.75rem;
    padding: 1.25rem;
    margin-bottom: 1rem;
}}
.card-lg {{
    background: linear-gradient(145deg, {SURFACE2}, {SURFACE});
    border: 1px solid {BORDER};
    border-radius: 0.875rem;
    padding: 1.5rem;
    margin-bottom: 1rem;
}}
.card-title {{
    font-size: 0.75rem; font-weight: 600; text-transform: uppercase;
    letter-spacing: 0.08em; color: {MUTED}; margin-bottom: 0.75rem;
}}
.card-heading {{ font-size: 1.1rem; font-weight: 700; color: {TEXT}; margin-bottom: 0.25rem; }}

/* KPI */
.kpi-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 1rem; margin-bottom: 1rem; }}
@media (max-width: 900px) {{ .kpi-grid {{ grid-template-columns: repeat(2, 1fr); }} }}
.kpi-card {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 0.75rem;
    padding: 1.25rem 1rem;
    position: relative;
    overflow: hidden;
}}
.kpi-card::before {{
    content: ''; position: absolute; top: 0; left: 0; right: 0; height: 3px;
    background: {PRIMARY};
}}
.kpi-card.success::before {{ background: {SUCCESS}; }}
.kpi-card.warning::before {{ background: {WARNING}; }}
.kpi-label {{
    font-size: 0.7rem; font-weight: 600; text-transform: uppercase;
    letter-spacing: 0.08em; color: {MUTED}; margin-bottom: 0.5rem;
}}
.kpi-value {{ font-size: 2.25rem; font-weight: 800; color: {TEXT}; line-height: 1; }}
.kpi-sub {{ font-size: 0.75rem; color: {MUTED}; margin-top: 0.35rem; }}

/* Pipeline */
.pipeline-wrap {{ margin: 1rem 0; }}
.pipeline-title {{
    text-align: center; font-size: 0.75rem; font-weight: 700;
    text-transform: uppercase; letter-spacing: 0.12em; color: {MUTED};
    margin-bottom: 1rem;
}}
.pipeline-row {{
    display: grid; grid-template-columns: 1fr auto 1fr auto 1fr auto 1fr;
    align-items: center; gap: 0.25rem;
}}
@media (max-width: 768px) {{
    .pipeline-row {{ grid-template-columns: 1fr; gap: 0.5rem; }}
    .pipeline-connector {{ display: none; }}
}}
.pipeline-connector {{ color: {BORDER}; font-size: 1.25rem; text-align: center; }}
.pipeline-stage {{
    background: {SURFACE};
    border: 2px solid {BORDER};
    border-radius: 0.75rem;
    padding: 1rem 0.75rem;
    text-align: center;
    transition: all 0.25s ease;
}}
.pipeline-stage.running {{ border-color: {PRIMARY}; box-shadow: 0 0 20px rgba(59,130,246,0.25); }}
.pipeline-stage.completed {{ border-color: {SUCCESS}; background: rgba(34,197,94,0.08); }}
.pipeline-stage.failed {{ border-color: {ERROR}; background: rgba(239,68,68,0.08); }}
.stage-icon {{ font-size: 1.5rem; }}
.stage-name {{
    font-size: 0.7rem; font-weight: 700; text-transform: uppercase;
    letter-spacing: 0.06em; color: {TEXT}; margin-top: 0.4rem;
}}
.stage-stat {{ font-size: 0.8rem; color: {MUTED}; margin-top: 0.2rem; }}
.stage-status {{
    display: inline-block; margin-top: 0.4rem;
    font-size: 0.65rem; font-weight: 600; text-transform: uppercase;
    letter-spacing: 0.05em; padding: 0.15rem 0.5rem; border-radius: 999px;
}}
.stage-status.ready {{ background: rgba(59,130,246,0.15); color: {PRIMARY}; }}
.stage-status.running {{ background: rgba(59,130,246,0.25); color: {PRIMARY}; }}
.stage-status.completed {{ background: rgba(34,197,94,0.15); color: {SUCCESS}; }}
.stage-status.failed {{ background: rgba(239,68,68,0.15); color: {ERROR}; }}

/* Badges */
.badge {{
    display: inline-block; padding: 0.2rem 0.65rem; border-radius: 999px;
    font-size: 0.7rem; font-weight: 600; text-transform: uppercase; letter-spacing: 0.04em;
}}
.badge-ready {{ background: rgba(59,130,246,0.15); color: {PRIMARY}; }}
.badge-success {{ background: rgba(34,197,94,0.15); color: {SUCCESS}; }}
.badge-warning {{ background: rgba(245,158,11,0.15); color: {WARNING}; }}
.badge-error {{ background: rgba(239,68,68,0.15); color: {ERROR}; }}

/* Quality bar */
.quality-bar-wrap {{
    background: {BORDER}; border-radius: 999px; height: 8px;
    overflow: hidden; margin: 0.75rem 0;
}}
.quality-bar-fill {{ height: 100%; border-radius: 999px; background: {PRIMARY}; }}
.quality-bar-fill.good {{ background: {SUCCESS}; }}
.quality-bar-fill.warn {{ background: {WARNING}; }}

/* Issue rows */
.issue-row {{
    display: flex; justify-content: space-between; align-items: center;
    padding: 0.45rem 0; border-bottom: 1px solid {BORDER};
    font-size: 0.875rem;
}}
.issue-row:last-child {{ border-bottom: none; }}

/* Activity */
.activity-item {{
    display: flex; gap: 0.75rem; padding: 0.75rem 0;
    border-bottom: 1px solid {BORDER};
}}
.activity-item:last-child {{ border-bottom: none; }}
.activity-icon {{ font-size: 1rem; flex-shrink: 0; }}
.activity-body {{ flex: 1; }}
.activity-title {{ font-weight: 600; font-size: 0.875rem; color: {TEXT}; }}
.activity-detail {{ font-size: 0.8rem; color: {MUTED}; margin-top: 0.15rem; }}
.activity-time {{ font-size: 0.75rem; color: {MUTED}; white-space: nowrap; }}

/* Upload zone */
.upload-zone {{
    border: 2px dashed {BORDER}; border-radius: 1rem;
    padding: 3rem 2rem; text-align: center;
    background: {SURFACE}; transition: border-color 0.2s;
}}
.upload-zone:hover {{ border-color: {PRIMARY}; }}

/* Report cards */
.report-card {{
    background: {SURFACE}; border: 1px solid {BORDER};
    border-radius: 0.75rem; padding: 1.25rem;
    display: flex; flex-direction: column; gap: 0.5rem; height: 100%;
}}
.report-icon {{ font-size: 1.5rem; }}
.report-name {{ font-weight: 700; font-size: 1rem; }}
.report-meta {{ font-size: 0.8rem; color: {MUTED}; }}

/* Section headers */
.page-title {{ font-size: 1.75rem; font-weight: 800; color: {TEXT}; margin: 0 0 0.25rem; }}
.page-subtitle {{ font-size: 0.95rem; color: {MUTED}; margin: 0 0 1.5rem; }}

/* Streamlit overrides */
.stButton > button {{
    border-radius: 0.5rem !important;
    font-weight: 600 !important;
    transition: all 0.2s ease !important;
    border: 1px solid {BORDER} !important;
}}
.stButton > button:hover {{
    transform: translateY(-1px);
    box-shadow: 0 4px 12px rgba(0,0,0,0.3);
}}
div[data-testid="stDownloadButton"] > button {{
    border-radius: 0.5rem !important;
    font-weight: 600 !important;
}}
[data-testid="stMetric"] {{
    background: {SURFACE}; border: 1px solid {BORDER};
    border-radius: 0.75rem; padding: 1rem;
}}
[data-testid="stMetricValue"] {{ color: {TEXT} !important; font-weight: 700 !important; }}
[data-testid="stMetricLabel"] {{ color: {MUTED} !important; text-transform: uppercase !important; font-size: 0.75rem !important; }}
hr {{ border-color: {BORDER} !important; }}
[data-testid="stSegmentedControl"] {{
    background: {SURFACE} !important;
    border: 1px solid {BORDER} !important;
    border-radius: 0.5rem !important;
}}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


# ── Helpers ───────────────────────────────────────────────────────────────────
def navigate(page: str) -> None:
    st.session_state.current_page = page
    st.rerun()


def render_back_button(target: str = "Overview") -> None:
    if st.button("← Back", key=f"back_{st.session_state.current_page}"):
        navigate(target)


def load_default_raw() -> pd.DataFrame | None:
    if RAW_PATH.exists():
        try:
            return extract_student_data(RAW_PATH)
        except Exception:
            return None
    return None


def get_raw_df() -> pd.DataFrame | None:
    if st.session_state.raw_df is not None:
        return st.session_state.raw_df
    df = load_default_raw()
    if df is not None:
        st.session_state.raw_df = df
        if st.session_state.upload_path is None:
            st.session_state.upload_path = RAW_PATH
        if st.session_state.dataset_loaded_at is None:
            st.session_state.dataset_loaded_at = datetime.now(timezone.utc)
    return df


def run_etl(raw_path: Path | None, use_db: bool) -> tuple[pd.DataFrame, dict]:
    path = raw_path if raw_path else RAW_PATH
    return run_pipeline(
        raw_path=path,
        processed_path=PROCESSED_PATH,
        quality_report_path=REPORT_DIR / "data_quality_report.csv",
        summary_path=REPORT_DIR / "summary_statistics.csv",
        db_path=DB_PATH,
        persist_to_db=use_db,
    )


def compute_raw_quality(df: pd.DataFrame) -> dict:
    work = df.copy()
    work.columns = [str(c).strip().lower().replace(" ", "_") for c in work.columns]
    missing = work.isna().sum().to_dict()
    duplicates = int(work.duplicated(subset=["student_id"], keep="first").sum()) if "student_id" in work.columns else 0
    invalid: dict[str, int] = {}
    if "attendance" in work.columns:
        invalid["attendance_out_of_range"] = int(pd.to_numeric(work["attendance"], errors="coerce").gt(100).sum())
    if "admission_date" in work.columns:
        invalid["invalid_dates"] = int(pd.to_datetime(work["admission_date"], errors="coerce").isna().sum())
    if "age" in work.columns:
        age_num = pd.to_numeric(work["age"], errors="coerce")
        invalid["invalid_age"] = int(((age_num < 16) | (age_num > 30)).sum())
    total_issues = sum(missing.values()) + duplicates + sum(invalid.values())
    rows = int(len(work))
    score = max(0, 100 - int((total_issues / max(rows, 1)) * 100))
    return {
        "missing": missing,
        "duplicates": duplicates,
        "invalid": invalid,
        "total_issues": total_issues,
        "rows": rows,
        "columns": int(len(work.columns)),
        "score": score,
    }


def infer_column_type(series: pd.Series) -> str:
    if pd.api.types.is_integer_dtype(series):
        return "Integer"
    if pd.api.types.is_float_dtype(series):
        return "Float"
    if pd.api.types.is_datetime64_any_dtype(series):
        return "DateTime"
    return "String"


def build_column_quality_table(df: pd.DataFrame) -> pd.DataFrame:
    work = df.copy()
    work.columns = [str(c).strip().lower().replace(" ", "_") for c in work.columns]
    rows = []
    for col in work.columns:
        missing = int(work[col].isna().sum())
        invalid = 0
        if col == "attendance":
            invalid = int(pd.to_numeric(work[col], errors="coerce").gt(100).sum())
        elif col == "admission_date":
            invalid = int(pd.to_datetime(work[col], errors="coerce").isna().sum())
        elif col == "age":
            age_num = pd.to_numeric(work[col], errors="coerce")
            invalid = int(((age_num < 16) | (age_num > 30)).sum())
        status = "✓" if missing == 0 and invalid == 0 else "⚠"
        rows.append({
            "Column": col,
            "Type": infer_column_type(work[col]),
            "Missing": missing,
            "Invalid": invalid,
            "Status": status,
        })
    return pd.DataFrame(rows)


def time_ago(ts: datetime | None) -> str:
    if ts is None:
        return ""
    now = datetime.now(timezone.utc)
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    delta = now - ts
    secs = int(delta.total_seconds())
    if secs < 60:
        return "just now"
    if secs < 3600:
        return f"{secs // 60} min ago"
    if secs < 86400:
        return f"{secs // 3600} hr ago"
    return f"{secs // 86400} day ago"


def parse_run_at(run_at: str) -> datetime | None:
    if not run_at:
        return None
    try:
        return datetime.fromisoformat(run_at.replace("Z", "+00:00"))
    except ValueError:
        return None


def get_pipeline_stage_states() -> dict[str, str]:
    if st.session_state.get("pipeline_running"):
        return {k: "running" for k in ["extract", "validate", "transform", "load"]}
    if st.session_state.get("pipeline_error"):
        return {k: "failed" for k in ["extract", "validate", "transform", "load"]}
    if st.session_state.get("pipeline_ran"):
        return {k: "completed" for k in ["extract", "validate", "transform", "load"]}
    return {k: "ready" for k in ["extract", "validate", "transform", "load"]}


def get_stage_stats(raw: pd.DataFrame | None, quality: dict | None) -> dict[str, str]:
    m = st.session_state.metrics or {}
    stats = {
        "extract": f"{len(raw)} rows" if raw is not None else "—",
        "validate": f"{quality['total_issues']} issues" if quality else "—",
        "transform": "—",
        "load": "—",
    }
    if st.session_state.pipeline_ran and m:
        fixed = m.get("missing_handled", 0) + m.get("duplicates_removed", 0) + m.get("invalid_fixed", 0)
        stats["transform"] = f"{fixed} fixed"
        stats["load"] = "SQLite" if st.session_state.use_db else "CSV"
    return stats


def apply_plotly_theme(fig, height: int = 260):
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font_color=TEXT,
        margin=dict(l=10, r=10, t=35, b=10),
        height=height,
        xaxis=dict(gridcolor=BORDER, zerolinecolor=BORDER),
        yaxis=dict(gridcolor=BORDER, zerolinecolor=BORDER),
    )
    return fig


def build_activity_items(raw: pd.DataFrame | None, quality: dict | None) -> list[dict]:
    items: list[dict] = []

    if st.session_state.pipeline_ran and st.session_state.metrics:
        m = st.session_state.metrics
        ts = parse_run_at(m.get("run_at", "")) or datetime.now(timezone.utc)
        detail_parts = []
        if m.get("missing_handled"):
            detail_parts.append(f"{m['missing_handled']} missing values handled")
        if m.get("duplicates_removed"):
            detail_parts.append(f"{m['duplicates_removed']} duplicate removed")
        if m.get("invalid_fixed"):
            detail_parts.append(f"{m['invalid_fixed']} invalid values fixed")
        items.append({
            "icon": "✓",
            "title": "ETL pipeline completed",
            "detail": " · ".join(detail_parts) if detail_parts else f"{m.get('processed_rows', 0)} records cleaned",
            "time": time_ago(ts),
            "sort": ts,
        })

    if raw is not None:
        path = st.session_state.upload_path or RAW_PATH
        name = path.name if path.exists() else "Uploaded CSV"
        ts = st.session_state.dataset_loaded_at or datetime.now(timezone.utc)
        items.append({
            "icon": "✓",
            "title": "Dataset loaded",
            "detail": name,
            "time": time_ago(ts),
            "sort": ts,
        })

    if raw is not None and quality:
        ts = st.session_state.dataset_loaded_at or datetime.now(timezone.utc)
        items.append({
            "icon": "✓",
            "title": "Data quality scan completed",
            "detail": f"{quality['total_issues']} issues detected",
            "time": time_ago(ts),
            "sort": ts,
        })

    if DB_PATH.exists():
        hist = get_pipeline_history(DB_PATH)
        for _, row in hist.head(5).iterrows():
            if st.session_state.pipeline_ran and st.session_state.metrics:
                current_run = st.session_state.metrics.get("run_at", "")
                if row.get("run_at") == current_run:
                    continue
            ts = parse_run_at(str(row.get("run_at", ""))) or datetime.now(timezone.utc)
            items.append({
                "icon": "✓",
                "title": "Pipeline run recorded",
                "detail": f"{row.get('raw_rows', 0)} → {row.get('processed_rows', 0)} records",
                "time": time_ago(ts),
                "sort": ts,
            })

    items.sort(key=lambda x: x["sort"], reverse=True)
    return items[:8]


def execute_pipeline_if_requested() -> None:
    if not st.session_state.get("pipeline_running"):
        return
    with st.spinner("Running ETL pipeline…"):
        try:
            cleaned_df, metrics = run_etl(st.session_state.get("upload_path"), st.session_state.use_db)
            st.session_state.cleaned_df = cleaned_df
            st.session_state.metrics = metrics
            st.session_state.pipeline_ran = True
            st.session_state.pipeline_running = False
            st.session_state.pipeline_error = None
            st.rerun()
        except Exception as e:
            st.session_state.pipeline_error = str(e)
            st.session_state.pipeline_running = False
            st.rerun()


# ── UI components ─────────────────────────────────────────────────────────────
def render_header() -> None:
    st.markdown(
        f"""
        <div class="app-header">
            <div class="app-brand">
                <div class="app-title">🎓 Student DataOps</div>
                <div class="app-subtitle">Student Data Quality &amp; ETL Platform</div>
            </div>
            <div class="header-actions">
                <span class="status-dot">System Online</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    hcol1, hcol2 = st.columns([6, 1])
    with hcol2:
        if st.button("⚙ Settings", key="header_settings", use_container_width=True):
            navigate("Settings")


def render_nav() -> None:
    current = st.session_state.current_page
    if current in ("Settings", "Data Quality"):
        return
    selected = st.segmented_control(
        "Navigation",
        NAV_PAGES,
        default=current if current in NAV_PAGES else "Overview",
        label_visibility="collapsed",
        key="main_nav",
    )
    if selected and selected != st.session_state.current_page:
        st.session_state.current_page = selected
        st.rerun()


def render_kpi_row(raw: pd.DataFrame | None, cleaned: pd.DataFrame | None, quality: dict | None) -> None:
    raw_n = len(raw) if raw is not None else 0
    clean_n = len(cleaned) if cleaned is not None else 0
    issues = quality["total_issues"] if quality else 0
    score = quality["score"] if quality else 0
    score_cls = "good" if score >= 80 else "warn" if score >= 60 else ""
    st.markdown(
        f"""
        <div class="kpi-grid">
            <div class="kpi-card">
                <div class="kpi-label">📥 Raw Records</div>
                <div class="kpi-value">{raw_n}</div>
                <div class="kpi-sub">Input dataset rows</div>
            </div>
            <div class="kpi-card success">
                <div class="kpi-label">💾 Clean Records</div>
                <div class="kpi-value">{clean_n}</div>
                <div class="kpi-sub">After ETL processing</div>
            </div>
            <div class="kpi-card warning">
                <div class="kpi-label">⚠ Data Issues</div>
                <div class="kpi-value">{issues}</div>
                <div class="kpi-sub">Missing, dupes &amp; invalid</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">📊 Quality Score</div>
                <div class="kpi-value">{score}%</div>
                <div class="kpi-sub">Overall data health</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_pipeline_visual(raw: pd.DataFrame | None, quality: dict | None) -> None:
    states = get_pipeline_stage_states()
    stats = get_stage_stats(raw, quality)
    stages = [
        ("📥", "Extract", "extract"),
        ("🔍", "Validate", "validate"),
        ("🧹", "Transform", "transform"),
        ("💾", "Load", "load"),
    ]
    parts = ['<div class="pipeline-wrap"><div class="pipeline-title">ETL Pipeline</div><div class="pipeline-row">']
    for i, (icon, name, key) in enumerate(stages):
        state = states[key]
        parts.append(f"""
            <div class="pipeline-stage {state}">
                <div class="stage-icon">{icon}</div>
                <div class="stage-name">{name}</div>
                <div class="stage-stat">{stats[key]}</div>
                <span class="stage-status {state}">{state}</span>
            </div>
        """)
        if i < len(stages) - 1:
            parts.append('<div class="pipeline-connector">──►</div>')
    parts.append("</div></div>")
    st.markdown("".join(parts), unsafe_allow_html=True)


def render_current_dataset_card(raw: pd.DataFrame | None, compact: bool = False) -> None:
    if raw is None:
        st.markdown(
            f"""
            <div class="card-lg" style="text-align:center; padding: 2.5rem;">
                <div style="font-size: 2.5rem; margin-bottom: 0.75rem;">📁</div>
                <div class="card-heading">No dataset loaded</div>
                <div style="color: {MUTED}; margin: 0.5rem 0 1rem;">Upload a CSV dataset to begin your ETL workflow.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("📥 Upload Dataset", type="primary", use_container_width=True, key="empty_upload"):
            navigate("Data Input")
        return

    path = st.session_state.upload_path or RAW_PATH
    file_name = path.name if path.exists() else "Uploaded CSV"
    rows, cols = len(raw), len(raw.columns)
    loaded = time_ago(st.session_state.dataset_loaded_at)
    loaded_text = f" · Uploaded {loaded}" if loaded else ""

    st.markdown(
        f"""
        <div class="card-lg">
            <div class="card-title">📁 Current Dataset</div>
            <div class="card-heading">{file_name}</div>
            <div style="color: {MUTED}; font-size: 0.875rem; margin-bottom: 1rem;">Student dataset</div>
            <div style="display: flex; gap: 1.5rem; flex-wrap: wrap; align-items: center; margin-bottom: 0.5rem;">
                <span><strong>{rows}</strong> <span style="color:{MUTED}">records</span></span>
                <span><strong>{cols}</strong> <span style="color:{MUTED}">columns</span></span>
                <span><span style="color:{MUTED}">CSV</span></span>
                <span class="badge badge-ready">● Ready</span>
                <span style="color:{MUTED}; font-size:0.8rem;">{loaded_text.strip(' ·')}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if not compact:
        c1, c2 = st.columns(2)
        with c1:
            if st.button("View Dataset", use_container_width=True, key="view_dataset"):
                navigate("Data Explorer" if st.session_state.cleaned_df is not None else "Data Input")
        with c2:
            if st.button("Replace Dataset", use_container_width=True, key="replace_dataset"):
                navigate("Data Input")


def render_quality_preview(quality: dict) -> None:
    score = quality["score"]
    bar_cls = "good" if score >= 80 else "warn" if score >= 60 else ""
    missing_n = sum(quality["missing"].values())
    invalid_n = sum(quality["invalid"].values())
    st.markdown(
        f"""
        <div class="card" style="height: 100%;">
            <div class="card-title">📊 Data Quality</div>
            <div style="font-size: 2rem; font-weight: 800;">{score}%</div>
            <div style="color: {MUTED}; font-size: 0.8rem; margin-bottom: 0.5rem;">Overall Quality Score</div>
            <div class="quality-bar-wrap"><div class="quality-bar-fill {bar_cls}" style="width: {score}%;"></div></div>
            <div class="issue-row"><span>⚠ Missing values</span><strong>{missing_n}</strong></div>
            <div class="issue-row"><span>⚠ Duplicate records</span><strong>{quality['duplicates']}</strong></div>
            <div class="issue-row"><span>⚠ Invalid values</span><strong>{invalid_n}</strong></div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.button("Inspect Data Quality →", key="goto_quality", use_container_width=True):
        navigate("Data Quality")


def render_analytics_preview(cleaned: pd.DataFrame | None) -> None:
    st.markdown(
        f'<div class="card" style="height: 100%;"><div class="card-title">📈 Student Analytics</div>',
        unsafe_allow_html=True,
    )
    if cleaned is not None and "gpa" in cleaned.columns and len(cleaned) > 0:
        fig = px.histogram(cleaned, x="gpa", nbins=12, title="GPA Distribution")
        apply_plotly_theme(fig, height=180)
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        avg_gpa = round(cleaned["gpa"].mean(), 2)
        avg_att = f"{round(cleaned['attendance'].mean(), 1)}%" if "attendance" in cleaned.columns else "N/A"
        st.markdown(
            f"""
            <div style="display:flex; gap:2rem; margin: 0.5rem 0;">
                <div><span style="color:{MUTED}; font-size:0.75rem;">AVG GPA</span><br><strong>{avg_gpa}</strong></div>
                <div><span style="color:{MUTED}; font-size:0.75rem;">AVG ATTENDANCE</span><br><strong>{avg_att}</strong></div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            f'<div style="color:{MUTED}; padding: 2rem 0; text-align:center;">Run the pipeline to see analytics preview</div>',
            unsafe_allow_html=True,
        )
    st.markdown("</div>", unsafe_allow_html=True)
    if st.button("Open Analytics →", key="goto_analytics", use_container_width=True):
        navigate("Analytics")


def render_activity_feed(items: list[dict]) -> None:
    st.markdown('<div class="card-title" style="margin-bottom:0.5rem;">Recent Activity</div>', unsafe_allow_html=True)
    if not items:
        st.markdown(f'<div style="color:{MUTED}; font-size:0.875rem;">No activity yet. Upload a dataset to get started.</div>', unsafe_allow_html=True)
        return
    html = "".join(
        f"""
        <div class="activity-item">
            <div class="activity-icon">{it['icon']}</div>
            <div class="activity-body">
                <div class="activity-title">{it['title']}</div>
                <div class="activity-detail">{it['detail']}</div>
            </div>
            <div class="activity-time">{it['time']}</div>
        </div>
        """
        for it in items
    )
    st.markdown(f'<div class="card">{html}</div>', unsafe_allow_html=True)


def render_pipeline_result_card() -> None:
    m = st.session_state.metrics
    if not m or not st.session_state.pipeline_ran or st.session_state.pipeline_error:
        return
    st.markdown(
        f"""
        <div class="card-lg" style="border-color: {SUCCESS};">
            <div class="card-title" style="color: {SUCCESS};">✅ Pipeline Completed</div>
            <div style="color: {MUTED}; margin-bottom: 1rem;">Your student dataset has been successfully processed.</div>
            <div style="font-size: 1.25rem; font-weight: 700; margin-bottom: 1rem;">
                {m.get('raw_rows', 0)} records → {m.get('processed_rows', 0)} clean records
            </div>
            <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 0.5rem; margin-bottom: 1rem;">
                <div class="issue-row"><span>Missing values handled</span><strong>{m.get('missing_handled', 0)}</strong></div>
                <div class="issue-row"><span>Duplicates removed</span><strong>{m.get('duplicates_removed', 0)}</strong></div>
                <div class="issue-row"><span>Invalid values fixed</span><strong>{m.get('invalid_fixed', 0)}</strong></div>
                <div class="issue-row"><span>Processing time</span><strong>{m.get('processing_time', 0)}s</strong></div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    c1, c2 = st.columns(2)
    with c1:
        if st.button("📋 View Clean Dataset", use_container_width=True, key="result_explorer"):
            navigate("Data Explorer")
    with c2:
        df = st.session_state.cleaned_df
        if df is not None and not df.empty:
            csv = df.to_csv(index=False).encode("utf-8")
            st.download_button("⬇ Download CSV", csv, PROCESSED_PATH.name, "text/csv", use_container_width=True)
        elif PROCESSED_PATH.exists():
            with open(PROCESSED_PATH, "rb") as f:
                st.download_button("⬇ Download CSV", f.read(), PROCESSED_PATH.name, "text/csv", use_container_width=True)


def render_primary_action(raw: pd.DataFrame | None) -> None:
    if raw is None:
        if st.button("📥 UPLOAD DATASET", type="primary", use_container_width=True, key="primary_upload"):
            navigate("Data Input")
        return

    label = "🔄 RUN PIPELINE AGAIN" if st.session_state.pipeline_ran else "🚀 RUN ETL PIPELINE"
    disabled = st.session_state.get("pipeline_running", False)
    if st.button(label, type="primary", use_container_width=True, disabled=disabled, key="primary_run"):
        st.session_state.pipeline_running = True
        st.session_state.pipeline_error = None
        st.rerun()


# ── Page renderers ────────────────────────────────────────────────────────────
def page_overview() -> None:
    st.markdown(
        '<div class="page-title">Student DataOps</div>'
        '<div class="page-subtitle">Clean, validate and analyze student datasets through an automated ETL pipeline.</div>',
        unsafe_allow_html=True,
    )
    raw = get_raw_df()
    cleaned = st.session_state.cleaned_df
    quality = compute_raw_quality(raw) if raw is not None else None

    render_current_dataset_card(raw)
    render_kpi_row(raw, cleaned, quality)
    render_pipeline_visual(raw, quality)
    render_primary_action(raw)
    execute_pipeline_if_requested()

    if st.session_state.pipeline_error:
        st.error(f"Pipeline failed: {st.session_state.pipeline_error}")

    col1, col2 = st.columns(2)
    with col1:
        if quality:
            render_quality_preview(quality)
    with col2:
        render_analytics_preview(cleaned)

    items = build_activity_items(raw, quality)
    render_activity_feed(items)
    render_pipeline_result_card()


def page_data_input() -> None:
    st.markdown(
        '<div class="page-title">Data Input</div>'
        '<div class="page-subtitle">Upload a student CSV dataset to begin the ETL workflow.</div>',
        unsafe_allow_html=True,
    )
    render_back_button("Overview")
    st.markdown(
        """
        <div class="upload-zone">
            <div style="font-size: 2.5rem; margin-bottom: 0.75rem;">📁</div>
            <div style="font-size: 1.15rem; font-weight: 700; margin-bottom: 0.35rem;">Upload Student Dataset</div>
            <div style="color: #94a3b8;">Drag &amp; drop your CSV file here</div>
            <div style="color: #64748b; margin: 0.5rem 0;">or browse files below</div>
            <div style="color: #64748b; font-size: 0.8rem;">CSV files · Maximum 50 MB</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    uploaded = st.file_uploader("Upload CSV", type=["csv"], label_visibility="collapsed", key="csv_upload")
    st.markdown("<div style='text-align:center; color:#64748b; margin:1rem 0;'>— OR —</div>", unsafe_allow_html=True)
    if st.button("Use Sample Dataset", use_container_width=True, key="sample_btn"):
        df = load_default_raw()
        if df is not None:
            st.session_state.raw_df = df
            st.session_state.upload_path = RAW_PATH
            st.session_state.dataset_loaded_at = datetime.now(timezone.utc)
            st.success(f"Loaded sample dataset: {len(df)} rows")
            st.rerun()
        else:
            st.error("Sample dataset not found.")

    if uploaded is not None:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".csv") as tmp:
            tmp.write(uploaded.read())
            tmp_path = Path(tmp.name)
        st.session_state.upload_path = tmp_path
        try:
            df = extract_student_data(tmp_path)
            st.session_state.raw_df = df
            st.session_state.dataset_loaded_at = datetime.now(timezone.utc)
            st.session_state.pipeline_ran = False
            st.session_state.cleaned_df = None
            st.session_state.metrics = None
            quality = compute_raw_quality(df)
            size_kb = uploaded.size / 1024
            st.markdown(
                f"""
                <div class="card-lg">
                    <div class="card-title">✓ Dataset Loaded</div>
                    <div class="card-heading">{uploaded.name}</div>
                    <div style="display:flex; gap:1.5rem; flex-wrap:wrap; color:{MUTED}; font-size:0.875rem; margin:0.75rem 0;">
                        <span><strong style="color:{TEXT}">{len(df)}</strong> rows</span>
                        <span><strong style="color:{TEXT}">{len(df.columns)}</strong> columns</span>
                        <span><strong style="color:{TEXT}">{size_kb:.1f}</strong> KB</span>
                        <span class="badge badge-warning">{quality['total_issues']} issues detected</span>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            st.dataframe(df.head(10), use_container_width=True, hide_index=True)
            c1, c2 = st.columns(2)
            with c1:
                if st.button("Inspect Data Quality →", type="primary", use_container_width=True):
                    navigate("Data Quality")
            with c2:
                if st.button("Run Pipeline →", use_container_width=True):
                    navigate("Pipeline")
        except Exception as e:
            st.error(f"Failed to load: {e}")

    elif st.session_state.raw_df is not None:
        raw = st.session_state.raw_df
        path = st.session_state.upload_path or RAW_PATH
        quality = compute_raw_quality(raw)
        st.markdown(
            f"""
            <div class="card">
                <div class="card-heading">{path.name if path.exists() else 'Current Dataset'}</div>
                <div style="color:{MUTED};">{len(raw)} rows · {len(raw.columns)} columns · {quality['total_issues']} issues</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.dataframe(raw.head(10), use_container_width=True, hide_index=True)


def page_data_quality() -> None:
    raw = get_raw_df()
    if raw is None:
        st.warning("Upload a dataset first.")
        if st.button("Go to Data Input", type="primary"):
            navigate("Data Input")
        st.stop()

    quality = compute_raw_quality(raw)
    score = quality["score"]
    bar_cls = "good" if score >= 80 else "warn" if score >= 60 else ""
    missing_n = sum(quality["missing"].values())
    invalid_n = sum(quality["invalid"].values())

    st.markdown(
        '<div class="page-title">Data Quality</div>'
        '<div class="page-subtitle">Identify missing, duplicate and invalid data before transformation.</div>',
        unsafe_allow_html=True,
    )
    render_back_button("Overview")
    st.markdown(
        f"""
        <div class="card-lg">
            <div class="card-title">Data Quality Score</div>
            <div style="font-size: 3rem; font-weight: 800;">{score}%</div>
            <div class="quality-bar-wrap"><div class="quality-bar-fill {bar_cls}" style="width: {score}%;"></div></div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    c1, c2, c3, c4 = st.columns(4)
    for col, label, val in zip(
        [c1, c2, c3, c4],
        ["Missing Values", "Duplicates", "Invalid Values", "Columns Checked"],
        [missing_n, quality["duplicates"], invalid_n, quality["columns"]],
    ):
        with col:
            st.markdown(
                f"""
                <div class="kpi-card">
                    <div class="kpi-label">{label}</div>
                    <div class="kpi-value" style="font-size:1.75rem;">{val}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown('<div class="card-title" style="margin:1rem 0 0.5rem;">Column Quality</div>', unsafe_allow_html=True)
    col_table = build_column_quality_table(raw)
    st.dataframe(col_table, use_container_width=True, hide_index=True)

    if quality["invalid"]:
        st.markdown("**Invalid Values Detected**")
        for col, count in quality["invalid"].items():
            st.write(f"- **{col}**: {count} issue(s)")


def page_pipeline() -> None:
    st.markdown(
        '<div class="page-title">ETL Pipeline</div>'
        '<div class="page-subtitle">Extract → Validate → Transform → Load</div>',
        unsafe_allow_html=True,
    )
    render_back_button("Overview")
    raw = get_raw_df()
    quality = compute_raw_quality(raw) if raw is not None else None
    can_run = raw is not None and len(raw) > 0

    if not can_run:
        st.warning("No dataset loaded. Upload a CSV before running the pipeline.")
        if st.button("Upload Dataset", type="primary"):
            navigate("Data Input")

    render_current_dataset_card(raw, compact=True)
    render_pipeline_visual(raw, quality)

    st.session_state.use_db = st.checkbox("Persist to SQLite database", value=st.session_state.use_db)

    disabled = not can_run or st.session_state.get("pipeline_running", False)
    if st.button("🚀 Run ETL Pipeline", type="primary", disabled=disabled, use_container_width=True, key="pipeline_run"):
        st.session_state.pipeline_running = True
        st.session_state.pipeline_error = None
        st.rerun()

    execute_pipeline_if_requested()

    if st.session_state.pipeline_error:
        st.error("Pipeline Failed")
        with st.expander("Technical details"):
            st.code(st.session_state.pipeline_error)

    if st.session_state.pipeline_ran and st.session_state.metrics and not st.session_state.pipeline_error:
        render_pipeline_result_card()
        m = st.session_state.metrics
        st.markdown("**Before vs After**")
        comp = pd.DataFrame({
            "Metric": ["Records", "Missing Handled", "Duplicates Removed", "Invalid Fixed"],
            "Before": [m.get("raw_rows", 0), m.get("missing_handled", 0), m.get("duplicates_removed", 0), m.get("invalid_fixed", 0)],
            "After": [m.get("processed_rows", 0), 0, 0, 0],
        })
        st.dataframe(comp, use_container_width=True, hide_index=True)

        if st.session_state.cleaned_df is not None:
            st.markdown("**Processed Dataset Preview**")
            st.dataframe(st.session_state.cleaned_df, use_container_width=True, hide_index=True)

        st.markdown("**Pipeline History**")
        if DB_PATH.exists():
            hist = get_pipeline_history(DB_PATH)
            if not hist.empty:
                st.dataframe(hist.head(10), use_container_width=True, hide_index=True)
            else:
                st.write("No previous runs.")
        else:
            st.write("Database not created yet.")


def page_analytics() -> None:
    df = st.session_state.cleaned_df
    if df is None:
        st.warning("Run the pipeline first to generate analytics.")
        if st.button("Go to Pipeline", type="primary"):
            navigate("Pipeline")
        st.stop()

    st.markdown(
        '<div class="page-title">Analytics</div>'
        '<div class="page-subtitle">Explore patterns in the cleaned student dataset.</div>',
        unsafe_allow_html=True,
    )
    render_back_button("Overview")

    c1, c2, c3, c4 = st.columns(4)
    kpis = [
        ("Average GPA", round(df["gpa"].mean(), 2) if "gpa" in df.columns else "N/A"),
        ("Average Attendance", f"{round(df['attendance'].mean(), 1)}%" if "attendance" in df.columns else "N/A"),
        ("Highest GPA", round(df["gpa"].max(), 2) if "gpa" in df.columns else "N/A"),
        ("Students Processed", len(df)),
    ]
    for col, (label, val) in zip([c1, c2, c3, c4], kpis):
        with col:
            st.markdown(
                f'<div class="kpi-card"><div class="kpi-label">{label}</div><div class="kpi-value" style="font-size:1.75rem;">{val}</div></div>',
                unsafe_allow_html=True,
            )

    r1c1, r1c2 = st.columns(2)
    with r1c1:
        if "gpa" in df.columns:
            fig = px.histogram(df, x="gpa", nbins=20, title="GPA Distribution", color_discrete_sequence=[PRIMARY])
            apply_plotly_theme(fig, 300)
            st.plotly_chart(fig, use_container_width=True)
    with r1c2:
        if "attendance" in df.columns:
            fig = px.histogram(df, x="attendance", nbins=20, title="Attendance Distribution", color_discrete_sequence=[PRIMARY])
            apply_plotly_theme(fig, 300)
            st.plotly_chart(fig, use_container_width=True)

    r2c1, r2c2 = st.columns(2)
    with r2c1:
        if "grade" in df.columns:
            grade_counts = df["grade"].value_counts().reset_index()
            grade_counts.columns = ["grade", "count"]
            fig = px.bar(grade_counts, x="grade", y="count", title="Grade Distribution", color_discrete_sequence=[PRIMARY])
            apply_plotly_theme(fig, 300)
            st.plotly_chart(fig, use_container_width=True)
    with r2c2:
        if "gender" in df.columns:
            fig = px.pie(df, names="gender", title="Gender Distribution", color_discrete_sequence=[PRIMARY, SUCCESS, WARNING])
            apply_plotly_theme(fig, 300)
            st.plotly_chart(fig, use_container_width=True)

    r3c1, r3c2 = st.columns(2)
    with r3c1:
        if "course" in df.columns:
            course_counts = df["course"].value_counts().reset_index().head(10)
            course_counts.columns = ["course", "count"]
            fig = px.bar(course_counts, x="course", y="count", title="Course Distribution", color_discrete_sequence=[PRIMARY])
            apply_plotly_theme(fig, 300)
            st.plotly_chart(fig, use_container_width=True)
    with r3c2:
        if "gpa" in df.columns and "attendance" in df.columns:
            fig = px.scatter(
                df, x="attendance", y="gpa",
                color="gender" if "gender" in df.columns else None,
                title="Attendance vs GPA",
                color_discrete_sequence=[PRIMARY, SUCCESS, WARNING],
            )
            apply_plotly_theme(fig, 300)
            st.plotly_chart(fig, use_container_width=True)


def page_data_explorer() -> None:
    df = st.session_state.cleaned_df
    if df is None:
        st.warning("Run the pipeline first to explore cleaned data.")
        if st.button("Go to Pipeline", type="primary"):
            navigate("Pipeline")
        st.stop()

    st.markdown(
        '<div class="page-title">Data Explorer</div>'
        '<div class="page-subtitle">Search, filter and export student records.</div>',
        unsafe_allow_html=True,
    )
    render_back_button("Overview")

    search = st.text_input("Search by name or ID", placeholder="Search students…", key="explorer_search")
    f1, f2, f3, f4, f5 = st.columns(5)
    with f1:
        gender_filter = st.multiselect("Gender", sorted(df["gender"].dropna().unique()) if "gender" in df.columns else [])
    with f2:
        course_filter = st.multiselect("Course", sorted(df["course"].dropna().unique()) if "course" in df.columns else [])
    with f3:
        grade_filter = st.multiselect("Grade", sorted(df["grade"].dropna().unique()) if "grade" in df.columns else [])
    with f4:
        min_gpa = st.number_input("Min GPA", value=float(df["gpa"].min()) if "gpa" in df.columns else 0.0, step=0.1)
    with f5:
        min_att = st.number_input("Min Attendance", value=float(df["attendance"].min()) if "attendance" in df.columns else 0.0, step=1.0)

    filtered = df.copy()
    if search:
        mask = filtered.astype(str).apply(lambda row: row.str.contains(search, case=False, na=False)).any(axis=1)
        filtered = filtered[mask]
    if gender_filter and "gender" in filtered.columns:
        filtered = filtered[filtered["gender"].isin(gender_filter)]
    if course_filter and "course" in filtered.columns:
        filtered = filtered[filtered["course"].isin(course_filter)]
    if grade_filter and "grade" in filtered.columns:
        filtered = filtered[filtered["grade"].isin(grade_filter)]
    if "gpa" in filtered.columns:
        filtered = filtered[filtered["gpa"] >= min_gpa]
    if "attendance" in filtered.columns:
        filtered = filtered[filtered["attendance"] >= min_att]

    st.markdown(f"**Showing {len(filtered)} of {len(df)} students**")
    st.dataframe(filtered, use_container_width=True, hide_index=True)

    c1, c2 = st.columns(2)
    with c1:
        if st.button("Reset Filters", use_container_width=True):
            st.session_state.pop("explorer_search", None)
            st.rerun()
    with c2:
        csv = filtered.to_csv(index=False).encode("utf-8")
        st.download_button("Download Filtered Data", csv, "filtered_students.csv", "text/csv", use_container_width=True)


def page_reports() -> None:
    st.markdown(
        '<div class="page-title">Reports</div>'
        '<div class="page-subtitle">Download generated pipeline outputs and exports.</div>',
        unsafe_allow_html=True,
    )
    render_back_button("Overview")
    reports = [
        ("📋", "Data Quality Report", "CSV · Generated after pipeline", REPORT_DIR / "data_quality_report.csv"),
        ("📊", "Summary Statistics", "CSV · Generated after pipeline", REPORT_DIR / "summary_statistics.csv"),
        ("💾", "Clean Dataset", "CSV · Processed student data", PROCESSED_PATH),
    ]
    cols = st.columns(3)
    for col, (icon, name, meta, path) in zip(cols, reports):
        with col:
            available = path.exists()
            badge = f'<span class="badge badge-success">Available</span>' if available else f'<span class="badge badge-warning">Not ready</span>'
            st.markdown(
                f"""
                <div class="report-card">
                    <div class="report-icon">{icon}</div>
                    <div class="report-name">{name}</div>
                    <div class="report-meta">{meta}</div>
                    {badge}
                </div>
                """,
                unsafe_allow_html=True,
            )
            if available:
                with open(path, "rb") as f:
                    st.download_button("Download", f.read(), path.name, "text/csv", use_container_width=True, key=f"dl_{path.name}")
            else:
                st.button("Download", disabled=True, use_container_width=True, key=f"na_{path.name}")


def page_settings() -> None:
    st.markdown(
        '<div class="page-title">Settings</div>'
        '<div class="page-subtitle">System configuration and storage paths.</div>',
        unsafe_allow_html=True,
    )
    if st.button("← Back to Overview"):
        navigate("Overview")

    st.markdown(
        f"""
        <div class="card-lg">
            <div class="card-title">Storage</div>
            <div class="issue-row"><span>Raw Data</span><code>{RAW_PATH}</code></div>
            <div class="issue-row"><span>Processed Data</span><code>{PROCESSED_PATH}</code></div>
            <div class="issue-row"><span>Reports</span><code>{REPORT_DIR}</code></div>
        </div>
        <div class="card-lg">
            <div class="card-title">Database</div>
            <div class="issue-row"><span>SQLite Path</span><code>{DB_PATH}</code></div>
        </div>
        <div class="card-lg">
            <div class="card-title">Pipeline Configuration</div>
            <div class="issue-row"><span>Persist to DB</span><strong>{'Yes' if st.session_state.use_db else 'No'}</strong></div>
            <div class="issue-row"><span>Pipeline Status</span><strong>{'Completed' if st.session_state.pipeline_ran else 'Not run'}</strong></div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if DB_PATH.exists():
        hist = get_pipeline_history(DB_PATH)
        if not hist.empty:
            st.markdown("**Recent Pipeline Runs**")
            st.dataframe(hist.head(10), use_container_width=True, hide_index=True)


# ── App shell ─────────────────────────────────────────────────────────────────
render_header()
render_nav()

page = st.session_state.current_page
if page == "Overview":
    page_overview()
elif page == "Data Input":
    page_data_input()
elif page == "Data Quality":
    page_data_quality()
elif page == "Pipeline":
    page_pipeline()
elif page == "Analytics":
    page_analytics()
elif page == "Data Explorer":
    page_data_explorer()
elif page == "Reports":
    page_reports()
elif page == "Settings":
    page_settings()
else:
    st.session_state.current_page = "Overview"
    page_overview()
