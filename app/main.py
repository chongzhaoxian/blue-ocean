import json
import os
from pathlib import Path

import duckdb
import streamlit as st

from app.calendar_events import dashboard_calendar
from app.sales_data import load_sales
from config.constants import DATA_DIR, SEEDS


APP_DIR = Path(__file__).resolve().parent


def dashboard_html(generated_sales: dict | None = None) -> str:
    """Inline the dashboard's local assets for Streamlit's iframe."""
    template = (APP_DIR / "index.html").read_text(encoding="utf-8")
    css = (APP_DIR / "styles.css").read_text(encoding="utf-8")
    if generated_sales is None:
        data_script = (APP_DIR.parent / "fixtures" / "ui-preview.js").read_text(encoding="utf-8")
    else:
        payload = json.dumps(generated_sales).replace("<", "\\u003c")
        data_script = f"const generatedSales = {payload};"
    dashboard = (APP_DIR / "dashboard.js").read_text(encoding="utf-8")

    template = template.replace('<link rel="stylesheet" href="styles.css">', f"<style>\n{css}\n</style>")
    for source in ("../fixtures/ui-preview.js", "dashboard.js"):
        template = template.replace(f'<script defer src="{source}"></script>', "")
    calendar = json.dumps(dashboard_calendar()).replace("<", "\\u003c")
    scripts = (
        f"<script>\n{data_script}\nconst calendarData = {calendar};\n</script>\n"
        f"<script>\n{dashboard}\n</script>"
    )
    return template.replace("</body>", f"{scripts}\n</body>")


if __name__ == "__main__":
    st.set_page_config(page_title="Blue Ocean | Store performance", layout="wide")
    override = os.environ.get("BO_SALES_DB")
    world = Path(override).expanduser() if override else DATA_DIR / "worlds" / f"world_{SEEDS['demo']}.duckdb"
    if not world.is_file() and override:
        st.error(f"Generated sales file not found: {world}")
    else:
        try:
            sales = load_sales(world, store_master=APP_DIR.parent / "generator" / "syn_stores.csv") if world.is_file() else None
        except (duckdb.Error, OSError, ValueError) as error:
            st.error(f"Could not load generated sales from {world.name}: {error}")
        else:
            st.iframe(dashboard_html(sales), height="content", alt="Blue Ocean store performance dashboard")
