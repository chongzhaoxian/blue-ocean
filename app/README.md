# Blue Ocean dashboard

From the repository root, install the locked dependencies and start the local app.

```powershell
uv sync --locked --python 3.11
uv run --locked streamlit run app/main.py
```

Streamlit loads the dashboard from `index.html`, `styles.css`, and `dashboard.js`. Opening `index.html` directly runs the synthetic fixture.

## Generated dashboard data

Point Streamlit at the directory containing the generator exports:

```powershell
$env:BO_SALES_EXPORTS = 'C:\path\to\dashboard-data'
.\.venv\Scripts\python.exe -m streamlit run app/main.py
```

The app expects these paths relative to that directory:

| File | Dashboard use |
| --- | --- |
| `syn_sales_daily.csv` | Required. Weekly sales and year-over-year comparisons |
| `syn_stores.csv` | Required unless the repo's generator roster is present or `BO_STORE_MASTER` points to it. Areas, locations, and opening dates |
| `online/syn_online.csv`, `online/syn_delivery_cells.csv` | Weekly catchment online sales and cells |
| `competitors/syn_competitors.csv` | Nearby competitors, distances, and opening dates |
| `stock/syn_stock.csv` | Out-of-stock days by category |
| `reviews/syn_reviews.csv` | Five highest- and lowest-rated reviews across the selected stores, dates, and language |

The app aggregates daily in-store sales by week and credits online cells to the nearest eligible store within 5 km. The **Week ending** filter sets the sales totals and compares that week with the matching ISO week last year. The trend chart retains the recent weeks through the selected week. Use the multi-select filters for stores, formats, and areas to scope the overview. Stores without a full prior-year period still appear in current sales and are excluded from the year-over-year comparison. Open store details from the table to see the latest reporting period’s generated evidence.

### DuckDB worlds

When no export directory is specified, the app can read `$BO_DATA_DIR/worlds/world_1.duckdb` (or `~/blue-ocean-data/worlds/world_1.duckdb` by default). To choose a different world, set its path before starting Streamlit:

```powershell
$env:BO_SALES_DB = 'C:\path\to\world_1.duckdb'
```

The app opens the selected database read-only. It reads `syn_sales` and `syn_stores`, plus the evidence tables when present. With no default DuckDB, it checks the default world directory for CSV exports and then opens the labeled replay fixture if the exports are unavailable. Generated observations appear as store evidence. Investigation findings require reviewed run logs.

## Store location map

The overview keeps the same regional frame as you filter stores. For matching
synthetic store IDs and original coordinates, the map uses public mall
reference points from OpenStreetMap. The display pins are separate from the
store coordinates used for catchment and investigation calculations. Other
rosters use their supplied pins.

## Reviewed Store findings

Select a store to see its reviewed conclusion and saved agent summary. **Next action** pre-fills an editable email draft from a reviewed finding. Enter a recipient and open it in your email app to review and send. Reviewer decisions can be expanded for more detail. Without a run directory, Store 05 shows the labeled fixture replay as an example.

To show reviewed findings for a generated world, select that DuckDB in `BO_SALES_DB` and
point `BO_RUNS_DIR` at its saved JSONL runs. From the owner-started run workflow, record
the exact world used by a completed run once it has finished:

```sh
uv run python -m app.investigation_summary --run "/path/to/run.jsonl" --world "/path/to/world.duckdb"
```

This creates `<run_id>.provenance.json` beside the log with hashes for the run and its
world. Run the command only for the DuckDB that was actually used for that investigation.
The dashboard selects the newest completed run per store whose provenance matches the
selected world and unchanged log. The CSV-only view shows sales and the separately
labelled fixture example. A saved summary can be placed beside the log as
`<run_id>.summary.txt`.

The map and store list use the recorded holiday-aligned peer scan from a
completed investigation bound to the selected world. The week filter changes
the sales comparison while the recorded scan keeps its own window.
Datasets without a matching scan show the flag status as unavailable.

Expand **Reviewer decisions** to open the exact tool calls behind the finding and
the reviewer verdict. Selecting a store displays the saved result.

With the environment already installed, you can restart the app on Windows without `uv` on your PATH.

```powershell
.\.venv\Scripts\python.exe -m streamlit run app/main.py
```

## Weekly overview and follow-up questions

The first screen shows the latest weekly sales, recorded store findings, and
a dated public market snapshot. The follow-up box selects saved store
evidence or public web sources based on the question. Public web requests
carry only the public question and public chat history. Both chat paths use
GPT-6.2 Sol with Fast processing requested. Historical weeks and detailed
store, trend and map controls are in the **Sales, map & stores** tab.

For a synthetic rehearsal preview, set `BO_REHEARSAL_DIR` to the
directory containing its manifest, verification report, and
`deterministic-checks/` logs. Point `BO_SALES_DB` to the matching
DuckDB. The preview labels these results as recorded reviewer checks.
