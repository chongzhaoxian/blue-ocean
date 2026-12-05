import csv
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import duckdb

from config.constants import AS_OF_WEEK, NAIVE_WEEKS, SCAN_GAP_MIN


def load_sales(world: Path, *, store_master: Path | None = None) -> dict:
    """Read the reporting windows from a generated world without modifying it."""
    end = date.fromisoformat(f"{AS_OF_WEEK}-1")
    current_weeks = [end - timedelta(weeks=offset) for offset in reversed(range(NAIVE_WEEKS))]
    prior_weeks = [
        date.fromisocalendar(week.isocalendar().year - 1, week.isocalendar().week, 1)
        for week in current_weeks
    ]
    report_weeks = [*current_weeks, *prior_weeks]
    threshold = abs(Decimal(str(SCAN_GAP_MIN)))

    with duckdb.connect(str(world), read_only=True) as connection:
        columns = {column[0] for column in connection.execute("DESCRIBE syn_stores").fetchall()}
        metadata = ", ".join(
            field if field in columns else "NULL"
            for field in ("lat", "lon", "name", "size_band", "store_format", "opened")
        )
        stores = connection.execute(
            f"SELECT store_id, area_type, {metadata} FROM syn_stores ORDER BY store_id"
        ).fetchall()
        sales = connection.execute(
            """SELECT DISTINCT store_id, CAST(week_start AS DATE), category,
                               CAST(value_rm AS DECIMAL(18, 2))
               FROM syn_sales
               WHERE CAST(week_start AS DATE) IN (SELECT unnest(?::DATE[]))""",
            [report_weeks],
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

    roster = {}
    if store_master is not None and store_master.is_file():
        with store_master.open(encoding="utf-8-sig", newline="") as source:
            roster = {row["store_id"]: row for row in csv.DictReader(source)}

    rows = []
    totals_by_week = defaultdict(Decimal)
    for store_id, area, latitude, longitude, name, size_band, store_format, opened in stores:
        for week in report_weeks:
            if (store_id, week) not in weekly:
                iso_year, iso_week, _ = week.isocalendar()
                raise ValueError(f"{store_id} is missing sales for {iso_year}-W{iso_week:02d}.")
            totals_by_week[week] += weekly[store_id, week]
        current = sum(weekly[store_id, week] for week in current_weeks)
        prior = sum(weekly[store_id, week] for week in prior_weeks)
        if prior <= 0:
            raise ValueError(f"{store_id} needs positive prior-year sales for a percentage comparison.")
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
        rows.append({
            "id": store_id,
            "name": name or store_id,
            "size_band": size_band,
            "store_format": store_format,
            "opened": date.fromisoformat(str(opened)).isoformat() if opened else None,
            "area": area.capitalize() if area else "Unassigned",
            "current": float(current),
            "prior": float(prior),
            "change": float((current - prior) / prior * 100),
            "flagged": abs(current - prior) > prior * threshold,
            "lat": float(latitude) if latitude is not None and -90 <= latitude <= 90 else None,
            "lon": float(longitude) if longitude is not None and -180 <= longitude <= 180 else None,
            "weeks": [
                {
                    "week": current_week.isocalendar().week,
                    "current": float(weekly[store_id, current_week]),
                    "prior": float(weekly[store_id, prior_week]),
                }
                for current_week, prior_week in zip(current_weeks, prior_weeks, strict=True)
            ],
        })

    return {
        "kind": "generated",
        "source": f"{world.name} · syn_sales and syn_stores",
        "asOf": AS_OF_WEEK,
        "windowWeeks": NAIVE_WEEKS,
        "threshold": float(threshold * 100),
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
