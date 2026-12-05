"""Generate reproducible synthetic store reviews from existing event data."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from datetime import date, timedelta
from math import dist
from pathlib import Path
from random import Random

import duckdb
from pyproj import Transformer

from config.constants import AS_OF_WEEK, DATA_DIR, FIRST_WEEK, RADIUS_KM, STOCK_S02

from .build_competitors import GEOGRAPHIC_CRS, METRES_PER_KM, METRIC_CRS
from .calendar.build_calendar import iso_monday, write_csv

HERE = Path(__file__).resolve().parent


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline='', encoding='utf-8') as source:
        return list(csv.DictReader(source))


def campaign_activity(worlds: Path, points: dict, project: Transformer) -> dict:
    online = worlds / 'online'
    with duckdb.connect() as connection:
        activity = connection.execute("""
            SELECT DISTINCT sales.cell_id, sales.date::DATE, campaign.label
            FROM read_csv(?) AS sales
            JOIN read_csv(?, types={'label': 'VARCHAR'}) AS campaign
              ON month(sales.date::DATE) = campaign.month AND day(sales.date::DATE) = campaign.day
            WHERE sales.orders > 0
        """, [str(online / 'syn_online_daily.csv'), str(HERE / 'calendar/mega_sale_dates.csv')]).fetchall()

    nearby = {}
    for cell in read_rows(online / 'syn_delivery_cells.csv'):
        xy = project.transform(float(cell['lon']), float(cell['lat']))
        nearby[cell['cell_id']] = [
            store_id for store_id, store_xy in points.items() if dist(xy, store_xy) <= RADIUS_KM * METRES_PER_KM
        ]
    by_store = defaultdict(set)
    for cell_id, day, label in activity:
        for store_id in nearby[cell_id]:
            by_store[store_id].add((day, label))
    return by_store


def build(worlds: Path, seed: int, output: Path) -> None:
    plan = json.loads((HERE / 'review_templates.json').read_text(encoding='utf-8'))
    templates = plan['templates']
    begin, end = iso_monday(FIRST_WEEK), iso_monday(AS_OF_WEEK) + timedelta(days=6)
    stores = read_rows(HERE / 'syn_stores.csv')
    project = Transformer.from_crs(GEOGRAPHIC_CRS, METRIC_CRS, always_xy=True)
    points = {r['store_id']: project.transform(float(r['lon']), float(r['lat'])) for r in stores}
    rivals = read_rows(worlds / 'competitors/syn_competitors.csv')
    rival_points = {
        rival['competitor_id']: project.transform(float(rival['lon']), float(rival['lat'])) for rival in rivals
    }
    stockouts = defaultdict(list)
    for row in read_rows(worlds / 'stock/syn_stock_daily.csv'):
        if row['out_of_stock'].lower() == 'true':
            stockouts[row['store_id']].append((date.fromisoformat(row['date']), row['category']))
    campaigns = campaign_activity(worlds, points, project)
    rng = Random(seed)
    rows = []

    for store in stores:
        store_id = store['store_id']
        start = max(begin, date.fromisoformat(store['opened']))
        reviews = []

        def add(day: date, theme: str, language: str = 'en', **fields: str) -> None:
            rating, text = rng.choice(templates[theme][language])
            reviews.append((day, rating, language, text.format(store=store['name'], **fields)))

        stock = [(day, code) for day, code in stockouts[store_id] if start <= day <= end]
        if store_id == plan['stock_focus']['store_id']:
            first_week = iso_monday(plan['stock_focus']['first_week'])
            for language, code in zip(('en', 'ms'), STOCK_S02['categories']):
                choices = [day for day, category in stock if category == code and day >= first_week]
                if choices:
                    add(rng.choice(choices), 'stock', language, item=plan['category_items'][code][language])
        elif stock:
            day, code = rng.choice(stock)
            add(day, 'stock', item=plan['category_items'][code]['en'])

        nearby = []
        for rival in rivals:
            rival_id = rival['competitor_id']
            distance = dist(points[store_id], rival_points[rival_id])
            opening = date.fromisoformat(rival['opening_date'])
            if start <= opening <= end and distance <= RADIUS_KM * METRES_PER_KM:
                nearby.append((distance, rival_id, opening, rival['name']))
        if nearby:
            preferred = plan['competitor_focus']['competitor_id'] if store_id == plan['competitor_focus']['store_id'] else None
            _, _, opening, name = min(nearby, key=lambda entry: (entry[1] != preferred, entry[0], entry[1]))
            add(min(opening + timedelta(days=1), end), 'rival', rival=name)

        relevant = sorted((day, label) for day, label in campaigns[store_id] if start <= day <= end)
        if relevant:
            day, label = rng.choice(relevant)
            add(day, 'online', campaign=label)

        parking = plan['parking_burst']
        if store_id == parking['store_id']:
            first, last = iso_monday(parking['first_week']), iso_monday(parking['last_week'])
            used_parking_text = set()
            for offset in range(0, (last - first).days + 1, 7):
                day = first + timedelta(days=offset + 5)
                if start <= day <= end:
                    language = 'ms' if offset == 0 else 'en'
                    options = templates['parking'][language]
                    rating, text = rng.choice(options)
                    if text in used_parking_text:
                        rating, text = next(option for option in options if option[1] not in used_parking_text)
                    used_parking_text.add(text)
                    reviews.append((day, rating, language, text))

        language_counts = Counter(item[2] for item in reviews)
        for language, total in plan['reviews_per_store'].items():
            background = rng.sample(templates['general'][language], total - language_counts[language])
            for rating, text in background:
                day = start + timedelta(days=rng.randrange((end - start).days + 1))
                reviews.append((day, rating, language, text))

        for index, review in enumerate(sorted(reviews), start=1):
            rows.append((f'R-{store_id}-{index:02d}', store_id, *review))

    output.parent.mkdir(parents=True, exist_ok=True)
    write_csv(output, ('review_id', 'store_id', 'review_date', 'rating', 'language', 'text'), rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worlds', type=Path, default=DATA_DIR / 'worlds', help='Directory with stock, competitor and online exports')
    parser.add_argument('--seed', type=int, required=True)
    parser.add_argument('--output', type=Path, required=True, help='Path to the review CSV')
    args = parser.parse_args()
    build(args.worlds, args.seed, args.output)


if __name__ == '__main__':
    main()
