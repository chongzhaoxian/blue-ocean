from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from math import asin, cos, radians, sin, sqrt

from config.constants import RADIUS_KM


EARTH_RADIUS_KM = 6371.0088


def relative_location(store, latitude, longitude):
    lat, from_lat = radians(latitude), radians(store["lat"])
    dy, dx = lat - from_lat, radians(longitude - store["lon"])
    haversine = sin(dy / 2) ** 2 + cos(lat) * cos(from_lat) * sin(dx / 2) ** 2
    return {
        "distance_km": 2 * EARTH_RADIUS_KM * asin(sqrt(min(1, haversine))),
        "east": dx * cos((lat + from_lat) / 2) * EARTH_RADIUS_KM,
        "north": dy * EARTH_RADIUS_KM,
    }


def add_store_evidence(connection, stores, current_weeks, prior_weeks):
    """Attach observations from optional world tables without assigning a cause."""
    by_id = {store["id"]: store for store in stores}
    located = [store for store in stores if store["lat"] is not None and store["lon"] is not None]
    tables = {row[0] for row in connection.execute("SHOW TABLES").fetchall()}
    last_day = current_weeks[-1] + timedelta(days=6)
    current = set(current_weeks)
    all_weeks = [*current_weeks, *prior_weeks]

    cell_table = "syn_delivery_cells" if "syn_delivery_cells" in tables else "pub_cells"
    if "syn_online" in tables and cell_table in tables:
        attach_online(connection, located, cell_table, current, all_weeks)

    if "syn_stock" in tables:
        stock = connection.execute(
            """SELECT store_id, category,
                      coalesce(sum(out_of_stock_days) FILTER (WHERE week_start::DATE IN (SELECT unnest(?::DATE[]))), 0),
                      coalesce(sum(out_of_stock_days) FILTER (WHERE week_start::DATE IN (SELECT unnest(?::DATE[]))), 0)
               FROM syn_stock WHERE week_start::DATE IN (SELECT unnest(?::DATE[]))
               GROUP BY store_id, category ORDER BY category""",
            [current_weeks, prior_weeks, all_weeks],
        ).fetchall()
        for store_id, category, recent, prior in stock:
            if store_id in by_id:
                by_id[store_id].setdefault("stockouts", []).append({
                    "category": category, "current": float(recent), "prior": float(prior),
                })

    if "syn_competitors" in tables:
        columns = {column[0] for column in connection.execute("DESCRIBE syn_competitors").fetchall()}
        opening = "opening_date::DATE" if "opening_date" in columns else "strptime(open_week || '-1', '%G-W%V-%u')::DATE"
        category = "category" if "category" in columns else "NULL"
        competitors = connection.execute(
            f"""SELECT competitor_id, name, lat, lon, {opening} AS opened, {category}
                FROM syn_competitors WHERE {opening} <= ? ORDER BY opened DESC, competitor_id""",
            [last_day],
        ).fetchall()
        for store in located:
            store["radius_km"] = RADIUS_KM
            store["competitors"] = []
            for competitor_id, name, lat, lon, opened, category in competitors:
                location = relative_location(store, lat, lon)
                if location["distance_km"] <= RADIUS_KM:
                    iso_year, iso_week, _ = opened.isocalendar()
                    store["competitors"].append({
                        "id": competitor_id, "name": name,
                        "opened": opened.isoformat() if "opening_date" in columns else None,
                        "open_week": f"{iso_year}-W{iso_week:02d}", "category": category, **location,
                    })

    if "syn_reviews" in tables:
        reviews = connection.execute(
            """SELECT store_id, review_date::DATE, rating, language, text
               FROM syn_reviews WHERE review_date::DATE <= ?
               ORDER BY store_id, review_date::DATE DESC, review_id""",
            [last_day],
        ).fetchall()
        for store in stores:
            store["reviews"] = []
        for store_id, day, rating, language, text in reviews:
            if store_id in by_id:
                by_id[store_id]["reviews"].append({
                    "date": day.isoformat(), "rating": int(rating), "language": language, "text": text,
                })


def attach_online(connection, stores, cell_table, current_weeks, all_weeks):
    sales = connection.execute(
        f"""SELECT cells.cell_id, cells.lat, cells.lon, orders.week_start::DATE,
                   orders.orders, orders.value_rm::DECIMAL(18, 2)
            FROM syn_online AS orders JOIN {cell_table} AS cells USING (cell_id)
            WHERE orders.week_start::DATE IN (SELECT unnest(?::DATE[]))
            ORDER BY cells.cell_id, orders.week_start::DATE""",
        [all_weeks],
    ).fetchall()
    opening_dates = {
        store["id"]: date.fromisoformat(store["opened"]) if store["opened"] else date.min
        for store in stores
    }
    nearby = {}
    current_cells = defaultdict(dict)
    values = defaultdict(Decimal)
    order_counts = defaultdict(int)
    for cell, lat, lon, week, orders, value in sales:
        if cell not in nearby:
            matches = [(relative_location(store, lat, lon), store["id"]) for store in stores]
            nearby[cell] = sorted(
                (match for match in matches if match[0]["distance_km"] <= RADIUS_KM),
                key=lambda match: (match[0]["distance_km"], match[1]),
            )
        cutoff = week + timedelta(days=6)
        assignment = next((pair for pair in nearby[cell] if opening_dates[pair[1]] <= cutoff), None)
        if assignment is None:
            continue
        location, store_id = assignment
        recent = week in current_weeks
        values[store_id, recent] += value
        order_counts[store_id, recent] += int(orders)
        if recent:
            point = current_cells[store_id].setdefault(cell, {"id": cell, "orders": 0, **location})
            point["orders"] += int(orders)

    for store in stores:
        store_id = store["id"]
        store["radius_km"] = RADIUS_KM
        store["online"] = {
            "current_value": float(values[store_id, True]), "prior_value": float(values[store_id, False]),
            "current_orders": order_counts[store_id, True], "prior_orders": order_counts[store_id, False],
            "cells": list(current_cells[store_id].values()),
        }
