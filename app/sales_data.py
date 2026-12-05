import csv
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import duckdb

from app.store_evidence import add_store_evidence
from config.constants import AS_OF_WEEK, NAIVE_WEEKS, SCAN_GAP_MIN


def load_sales(world: Path, *, store_master: Path | None = None) -> dict:
    """Read the reporting windows from a generated world without modifying it."""
    with duckdb.connect(str(world), read_only=True) as connection:
        return dashboard_data(connection, f"{world.name} · generated DuckDB", store_master)


def load_exports(directory: Path, *, store_master: Path | None = None) -> dict:
    """Read the generator's CSV directory into a temporary in-memory database."""
    roster = directory / "syn_stores.csv"
    if not roster.is_file() and store_master is not None:
        roster = store_master
    daily = directory / "syn_sales_daily.csv"
    for required in (roster, daily):
        if not required.is_file():
            raise ValueError(f"Missing generator input: {required}")

    files = {
        "syn_delivery_cells": "online/syn_delivery_cells.csv",
        "syn_online": "online/syn_online.csv",
        "syn_competitors": "competitors/syn_competitors.csv",
        "syn_stock": "stock/syn_stock.csv",
        "syn_reviews": "reviews/syn_reviews.csv",
    }
    with duckdb.connect() as connection:
        connection.execute("CREATE TABLE syn_stores AS FROM read_csv(?)", [str(roster)])
        connection.execute(
            """CREATE TABLE syn_sales AS
               SELECT store_id, date_trunc('week', date::DATE)::DATE AS week_start, category,
                      sum(value_rm::DECIMAL(18, 2)) AS value_rm
               FROM read_csv(?) GROUP BY ALL""",
            [str(daily)],
        )
        for table, relative in files.items():
            path = directory / relative
            if path.is_file():
                connection.execute(f"CREATE TABLE {table} AS FROM read_csv(?)", [str(path)])
        return dashboard_data(connection, f"{directory.name} · generator CSV exports", None)


def dashboard_data(connection, source: str, store_master: Path | None) -> dict:
    end = date.fromisoformat(f"{AS_OF_WEEK}-1")
    current_weeks = [end - timedelta(weeks=offset) for offset in reversed(range(NAIVE_WEEKS))]
    prior_weeks = [
        date.fromisocalendar(week.isocalendar().year - 1, week.isocalendar().week, 1)
        for week in current_weeks
    ]
    report_weeks = [*current_weeks, *prior_weeks]
    threshold = abs(Decimal(str(SCAN_GAP_MIN)))

    columns = {column[0] for column in connection.execute("DESCRIBE syn_stores").fetchall()}
    metadata = ", ".join(
        field if field in columns else "NULL"
        for field in ("lat", "lon", "name", "size_band", "store_format", "opened", "area_name")
    )
    stores = connection.execute(
        f"SELECT store_id, area_type, {metadata} FROM syn_stores ORDER BY store_id"
    ).fetchall()
    sales = connection.execute(
        """SELECT DISTINCT store_id, CAST(week_start AS DATE), category,
                           CAST(value_rm AS DECIMAL(18, 2))
           FROM syn_sales
           WHERE CAST(week_start AS DATE) <= ?""",
        [end],
    ).fetchall()

    store_ids = {store_id for store_id, *_ in stores}
    if not stores or len(store_ids) != len(stores):
        raise ValueError("syn_stores must contain unique store IDs.")

    weekly = defaultdict(Decimal)
    seen = set()
    for store_id, week, category, amount in sales:
        key = store_id, week, category
        if store_id not in store_ids or category is None or amount is None:
            raise ValueError(f"Invalid sales row for {store_id} on {week}.")
        if key in seen:
            raise ValueError(f"Conflicting sales rows for {store_id}, {week}, category {category}.")
        seen.add(key)
        weekly[store_id, week] += amount
    history = defaultdict(dict)
    for (store_id, week), amount in weekly.items():
        history[store_id][week.isoformat()] = int(amount * 100)
    weeks_in_export = {week for _, week in weekly}
    periods = []
    for last in sorted(weeks_in_export, reverse=True):
        recent = [last - timedelta(weeks=i) for i in reversed(range(NAIVE_WEEKS))]
        if not all(week in weeks_in_export for week in recent):
            continue
        prior = []
        for week in recent:
            year, number, _ = week.isocalendar()
            try:
                prior.append(date.fromisocalendar(year - 1, number, 1).isoformat())
            except ValueError:
                prior.append(None)
        periods.append({
            "ending": (last + timedelta(days=6)).isoformat(),
            "recent": [week.isoformat() for week in recent],
            "prior": prior,
        })

    roster = {}
    if store_master is not None and store_master.is_file():
        with store_master.open(encoding="utf-8-sig", newline="") as roster_file:
            roster = {row["store_id"]: row for row in csv.DictReader(roster_file)}

    rows = []
    totals_by_week = defaultdict(Decimal)
    for store_id, area, latitude, longitude, name, size_band, store_format, opened, area_name in stores:
        comparison = roster.get(store_id)
        if comparison and latitude is not None and longitude is not None:
            same_location = (
                abs(latitude - float(comparison["lat"])) < 0.000001
                and abs(longitude - float(comparison["lon"])) < 0.000001
            )
            if same_location:
                name = name or comparison.get("name")
                size_band = size_band or comparison.get("size_band")
                store_format = store_format or comparison.get("store_format")
                opened = opened or comparison.get("opened")
                area_name = area_name or comparison.get("area_name")
        opened = date.fromisoformat(str(opened)) if opened else None
        for week in report_weeks:
            if (store_id, week) not in weekly and (opened is None or opened <= week + timedelta(days=6)):
                iso_year, iso_week, _ = week.isocalendar()
                raise ValueError(f"{store_id} is missing sales for {iso_year}-W{iso_week:02d}.")
            totals_by_week[week] += weekly[store_id, week]
        current = sum(weekly[store_id, week] for week in current_weeks)
        prior = sum(weekly[store_id, week] for week in prior_weeks)
        comparable = prior > 0 and (opened is None or opened <= prior_weeks[0])
        rows.append({
            "id": store_id,
            "name": name or store_id,
            "size_band": size_band,
            "store_format": store_format,
            "history": history[store_id],
            "opened": opened.isoformat() if opened else None,
            "area_name": area_name,
            "area": area.capitalize() if area else "Unassigned",
            "current": float(current),
            "prior": float(prior) if comparable else None,
            "change": float((current - prior) / prior * 100) if comparable else None,
            "flagged": abs(current - prior) > prior * threshold if comparable else None,
            "lat": float(latitude) if latitude is not None and -90 <= latitude <= 90 else None,
            "lon": float(longitude) if longitude is not None and -180 <= longitude <= 180 else None,
            "weeks": [
                {
                    "week": current_week.isocalendar().week,
                    "current": float(weekly[store_id, current_week]),
                    "prior": float(weekly[store_id, prior_week]) if comparable else None,
                }
                for current_week, prior_week in zip(current_weeks, prior_weeks, strict=True)
            ],
        })

    add_store_evidence(connection, rows, current_weeks, prior_weeks)
    return {
        "kind": "generated",
        "source": source,
        "asOf": AS_OF_WEEK,
        "windowWeeks": NAIVE_WEEKS,
        "threshold": float(threshold * 100),
        "periods": periods,
        "stores": rows,
        "weeks": [
            {
                "week": current_week.isocalendar().week,
                "current": float(totals_by_week[current_week]),
                "prior": float(totals_by_week[prior_week]),
            }
            for current_week, prior_week in zip(current_weeks, prior_weeks, strict=True)
        ],
    }
