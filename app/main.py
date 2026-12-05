import json
import os
from datetime import date
from pathlib import Path

import duckdb
import streamlit as st

from app.investigation_summary import file_sha256, load_investigations
from app.map_references import with_map_references
from app.rehearsal import load_rehearsal
from app.sales_data import load_exports, load_sales
from config.constants import DATA_DIR, SEEDS


APP_DIR = Path(__file__).resolve().parent


def dashboard_investigations(world_sha256: str | None) -> dict:
    rehearsal = os.environ.get("BO_REHEARSAL_DIR")
    if rehearsal:
        try:
            if world_sha256 is None:
                raise ValueError("Select the DuckDB world used by the rehearsal.")
            return load_rehearsal(Path(rehearsal).expanduser(), world_sha256)
        except (KeyError, OSError, TypeError, ValueError) as error:
            return {"stores": {}, "errors": [{"file": "", "reason": str(error)}], "rehearsal": True}
    runs = os.environ.get("BO_RUNS_DIR")
    if runs:
        directory = Path(runs).expanduser()
        if not directory.is_dir():
            investigations = {"stores": {}, "errors": [{"file": "", "reason": "The configured run directory was not found."}]}
        elif world_sha256 is None:
            investigations = {"stores": {}, "errors": [{"file": "", "reason": "Select the DuckDB world used by the reviewed run."}]}
        else:
            investigations = load_investigations(directory.glob("*.jsonl"), world_sha256=world_sha256)
    else:
        sample = APP_DIR.parent / "replay" / "s05-demo-seed-fixture.jsonl"
        investigations = load_investigations([sample], fixture=True)
    return investigations


def dashboard_html(
    generated_sales: dict | None = None, *,
    world_sha256: str | None = None, sales_week: str | None = None, embedded: bool = False,
) -> str:
    """Inline the dashboard's local assets for Streamlit's iframe."""
    template = (APP_DIR / "index.html").read_text(encoding="utf-8")
    css = (APP_DIR / "styles.css").read_text(encoding="utf-8")
    if embedded:
        template = template.replace("<body>", '<body class="embedded-dashboard">')
    if generated_sales is None:
        data_script = (APP_DIR.parent / "fixtures" / "ui-preview.js").read_text(encoding="utf-8")
    else:
        payload = json.dumps(with_map_references(generated_sales)).replace("<", "\\u003c")
        data_script = f"const generatedSales = {payload};"
    dashboard = (APP_DIR / "dashboard.js").read_text(encoding="utf-8")

    template = template.replace('<link rel="stylesheet" href="styles.css">', f"<style>\n{css}\n</style>")
    for source in ("../fixtures/ui-preview.js", "dashboard.js"):
        template = template.replace(f'<script defer src="{source}"></script>', "")
    investigations = dashboard_investigations(world_sha256)
    reviewed = json.dumps(investigations).replace("<", "\\u003c")
    scripts = (
        f"<script>\n{data_script}\n"
        f"const investigationData = {reviewed};\n"
        f"const selectedSalesWeek = {json.dumps(sales_week)};\n</script>\n"
        f"<script>\n{dashboard}\n</script>"
    )
    return template.replace("</body>", f"{scripts}\n</body>")


if __name__ == "__main__":
    st.set_page_config(page_title="Blue Ocean | Store performance", layout="wide")
    override = os.environ.get("BO_SALES_DB")
    export_path = os.environ.get("BO_SALES_EXPORTS")
    roster_path = os.environ.get("BO_STORE_MASTER")
    roster = Path(roster_path).expanduser() if roster_path else APP_DIR.parent / "generator" / "syn_stores.csv"
    default_directory = DATA_DIR / "worlds"
    world = Path(override).expanduser() if override else default_directory / f"world_{SEEDS['demo']}.duckdb"
    world_sha256 = None
    try:
        if export_path:
            directory = Path(export_path).expanduser()
            sales = load_exports(directory, store_master=roster)
        elif world.is_file():
            if os.environ.get("BO_RUNS_DIR") or os.environ.get("BO_REHEARSAL_DIR"):
                world_sha256 = file_sha256(world, ".duckdb")
            sales = load_sales(world, store_master=roster)
            if world_sha256 is not None and world_sha256 != file_sha256(world, ".duckdb"):
                raise ValueError("The selected world changed while loading sales.")
        elif override:
            raise ValueError(f"Generated sales file not found: {world}")
        elif (default_directory / "syn_sales_daily.csv").is_file():
            sales = load_exports(default_directory, store_master=roster)
        else:
            sales = None
    except (duckdb.Error, OSError, ValueError) as error:
        st.error(f"Could not load generated data: {error}")
    else:
        st.html(APP_DIR / "workspace.css")
        st.html(
            '<header class="blue-ocean-masthead"><strong>Blue Ocean</strong>'
            '<span>Regional retail intelligence</span><small>SYNTHETIC</small></header>'
        )
        from app.analyst_chat import present_analyst_chat
        from app.weekly_brief import iso_week, present_key_events, present_store_findings, present_weekly_brief

        investigations = dashboard_investigations(world_sha256)
        weeks = (sorted({day for period in sales["periods"] for day in period["recent"]}, reverse=True)
                 if sales is not None and sales.get("periods") else [])
        week = st.session_state.get("reporting_week")
        if week not in weeks:
            week = weeks[0] if weeks else None
            if week:
                st.session_state["reporting_week"] = week
        if investigations.get("rehearsal"):
            st.info("Synthetic rehearsal · Recorded reviewer checks")
            for error in investigations["errors"]:
                st.error(error["reason"])
        overview, details = st.tabs(["Weekly overview", "Sales, map & stores"])
        with overview:
            st.title("Weekly overview")
            weekly_fact = present_weekly_brief(sales, week, investigations) if week else None
            present_store_findings(investigations)
            present_key_events()
            with st.container(key="weekly_follow_up"):
                present_analyst_chat(sales, investigations, weekly_fact)

        with details:
            if week:
                st.selectbox("Reporting week", weeks, key="reporting_week",
                             format_func=lambda value: iso_week(date.fromisoformat(value)))
            st.iframe(
                dashboard_html(sales, world_sha256=world_sha256, sales_week=week, embedded=True),
                height="content", alt="Blue Ocean store performance dashboard",
            )
