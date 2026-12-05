# Blue Ocean dashboard

From the repository root, install the locked dependencies and start the local app.

```powershell
uv sync --locked --python 3.11
uv run --locked streamlit run app/main.py
```

Streamlit loads the dashboard from `index.html`, `styles.css`, and `dashboard.js`. Opening `index.html` directly runs the synthetic fixture.

## Generated in-store sales

Run the generator on the branch that contains it. When its output is in `$BO_DATA_DIR/worlds/world_1.duckdb` (or `~/blue-ocean-data/worlds/world_1.duckdb` by default), the app loads that DuckDB automatically. To choose a different generated DuckDB, set its path before starting Streamlit:

```powershell
$env:BO_SALES_DB = 'C:\path\to\world_1.duckdb'
```

The app reads `syn_sales(store_id, week_start, category, value_rm)` and `syn_stores(store_id, area_type)` without modifying the file. It compares the reporting window with the same ISO weeks last year and shows weekly sales in flagged-store details. Generated sales mode requires reviewed run logs for findings and test proposals. When the default world is unavailable, Streamlit opens the labelled replay fixture.

## Calendar events

The Calendar events panel beside the store map reads `generator/calendar/calendar_events.csv` in Streamlit and can be filtered by year. If that file is absent, the app uses the snapshot of the generator team's CSV from commit `b59dfc5`.

With the environment already installed, you can restart the app on Windows without `uv` on your PATH.

```powershell
.\.venv\Scripts\python.exe -m streamlit run app/main.py
```
