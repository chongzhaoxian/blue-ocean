import json
import os
from pathlib import Path

import duckdb
import streamlit as st

from app.calendar_events import dashboard_calendar
from app.investigation_summary import file_sha256, load_investigations
from app.map_references import with_map_references
from app.sales_data import load_exports, load_sales
from config.constants import DATA_DIR, SEEDS


APP_DIR = Path(__file__).resolve().parent


def dashboard_html(
    generated_sales: dict | None = None, calendar_file: Path | None = None, *, world_sha256: str | None = None,
) -> str:
    """Inline the dashboard's local assets for Streamlit's iframe."""
    template = (APP_DIR / "index.html").read_text(encoding="utf-8")
    css = (APP_DIR / "styles.css").read_text(encoding="utf-8")
    if generated_sales is None:
        data_script = (APP_DIR.parent / "fixtures" / "ui-preview.js").read_text(encoding="utf-8")
    else:
        payload = json.dumps(with_map_references(generated_sales)).replace("<", "\\u003c")
        data_script = f"const generatedSales = {payload};"
    dashboard = (APP_DIR / "dashboard.js").read_text(encoding="utf-8")

    template = template.replace('<link rel="stylesheet" href="styles.css">', f"<style>\n{css}\n</style>")
    for source in ("../fixtures/ui-preview.js", "dashboard.js"):
        template = template.replace(f'<script defer src="{source}"></script>', "")
    calendar = json.dumps(dashboard_calendar(calendar_file)).replace("<", "\\u003c")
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
    reviewed = json.dumps(investigations).replace("<", "\\u003c")
    scripts = (
        f"<script>\n{data_script}\nconst calendarData = {calendar};\n"
        f"const investigationData = {reviewed};\n</script>\n"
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
    calendar_file = None
    world_sha256 = None
    try:
        if export_path:
            directory = Path(export_path).expanduser()
            sales = load_exports(directory, store_master=roster)
            calendar_file = directory / "calendar_events.csv"
        elif world.is_file():
            if os.environ.get("BO_RUNS_DIR"):
                world_sha256 = file_sha256(world, ".duckdb")
            sales = load_sales(world, store_master=roster)
            if world_sha256 is not None and world_sha256 != file_sha256(world, ".duckdb"):
                raise ValueError("The selected world changed while loading sales.")
        elif override:
            raise ValueError(f"Generated sales file not found: {world}")
        elif (default_directory / "syn_sales_daily.csv").is_file():
            sales = load_exports(default_directory, store_master=roster)
            calendar_file = default_directory / "calendar_events.csv"
        else:
            sales = None
    except (duckdb.Error, OSError, ValueError) as error:
        st.error(f"Could not load generated data: {error}")
    else:
        st.iframe(
            dashboard_html(sales, calendar_file, world_sha256=world_sha256),
            height="content", alt="Blue Ocean store performance dashboard",
        )
