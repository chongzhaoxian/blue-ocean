"""Check stockout coverage, reproducibility and weekly counts."""

import csv
from collections import Counter
from datetime import date, timedelta

from generator.build_stockouts import build


def test_stockouts_follow_sales_keys_and_roll_up(tmp_path):
    sales = tmp_path / 'sales.csv'
    start = date(2026, 1, 5)
    rows = [
        (store, start + timedelta(days=day), category)
        for store, first_day in [('S01', 0), ('S02', 4)]
        for day in range(first_day, 28)
        for category in 'ABCDEF'
    ]
    with sales.open('w', newline='', encoding='utf-8') as handle:
        writer = csv.writer(handle)
        writer.writerow(('store_id', 'date', 'category', 'units', 'value_rm'))
        writer.writerows((*key, 5, '250.00') for key in rows)

    output = tmp_path / 'output'
    repeated = tmp_path / 'repeated'
    build(sales, seed=1, output=output)
    build(sales, seed=1, output=repeated)
    for filename in ('syn_stock_daily.csv', 'syn_stock.csv'):
        assert (output / filename).read_bytes() == (repeated / filename).read_bytes()

    keys = []
    weekly_counts = Counter()
    with (output / 'syn_stock_daily.csv').open(newline='', encoding='utf-8') as handle:
        for record in csv.DictReader(handle):
            store, day, category = record['store_id'], date.fromisoformat(record['date']), record['category']
            keys.append((store, day, category))
            assert record['out_of_stock'] in {'true', 'false'}
            monday = day - timedelta(days=day.weekday())
            weekly_counts[(store, monday.isoformat(), category)] += record['out_of_stock'] == 'true'
    assert keys == rows
    assert 0 < sum(weekly_counts.values()) < len(keys)
    with (output / 'syn_stock.csv').open(newline='', encoding='utf-8') as handle:
        for record in csv.DictReader(handle):
            key = (record['store_id'], record['week_start'], record['category'])
            assert weekly_counts.pop(key) == int(record['out_of_stock_days'])
    assert not weekly_counts
