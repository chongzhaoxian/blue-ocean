"""Generate synthetic stockout flags for each active store-day-category."""

import argparse
import calendar
import csv
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from random import Random

from config.constants import CATEGORIES, STOCK_S02

from .calendar.build_calendar import write_csv


def build(sales: Path, seed: int, output: Path) -> None:
    daily_path = output / 'syn_stock_daily.csv'
    weekly_path = output / 'syn_stock.csv'
    if sales.resolve() in {daily_path.resolve(), weekly_path.resolve()}:
        raise ValueError('Use a daily sales input separate from the stockout exports')

    rng = Random(seed)
    daily_probability = STOCK_S02['baseline_oos_days'] / len(calendar.day_name)
    seen = set()
    weekly_counts = Counter()
    output.mkdir(parents=True, exist_ok=True)
    with sales.open(newline='', encoding='utf-8') as source, daily_path.open(
        'w', newline='', encoding='utf-8',
    ) as daily:
        writer = csv.writer(daily, lineterminator='\n')
        writer.writerow(('store_id', 'date', 'category', 'out_of_stock'))
        for row in csv.DictReader(source):
            store, day, category = row['store_id'], date.fromisoformat(row['date']), row['category']
            key = (store, day, category)
            if not store or category not in CATEGORIES or key in seen:
                raise ValueError(f'Invalid or duplicate daily sales key: {key}')
            seen.add(key)
            monday = day - timedelta(days=day.weekday())
            stockout = rng.random() < daily_probability
            writer.writerow((store, day, category, str(stockout).lower()))
            weekly_counts[(store, monday, category)] += stockout

    write_csv(
        weekly_path,
        ('store_id', 'week_start', 'category', 'out_of_stock_days'),
        [(*key, count) for key, count in sorted(weekly_counts.items())],
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sales', type=Path, required=True, help='Daily A–F in-store sales CSV')
    parser.add_argument('--seed', type=int, required=True)
    parser.add_argument('--output', type=Path, required=True, help='Directory for the stockout CSVs')
    args = parser.parse_args()
    build(args.sales, args.seed, args.output)


if __name__ == '__main__':
    main()
