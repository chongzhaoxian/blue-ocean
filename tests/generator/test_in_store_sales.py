"""Check sales coverage, revenue targets and reconciliation across both exports."""

import csv
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path

from generator.build_in_store_sales import build, build_detail


ROOT = Path(__file__).resolve().parents[2]


def test_full_network_sales(tmp_path):
    output = tmp_path / 'syn_sales_daily.csv'
    build('2024-W01', '2026-W44', 1, output)
    with (ROOT / 'generator/syn_stores.csv').open() as source:
        openings = {row['store_id']: date.fromisoformat(row['opened']) for row in csv.DictReader(source)}

    start = date(2024, 1, 1)
    end = date(2026, 11, 1)
    categories = set('ABCDEF')
    totals = Counter()
    days = Counter()
    keys = set()
    with output.open() as sales:
        reader = csv.DictReader(sales)
        assert reader.fieldnames == ['store_id', 'date', 'category', 'units', 'value_rm']
        for row in reader:
            store_id, category = row['store_id'], row['category']
            day = date.fromisoformat(row['date'])
            assert max(start, openings[store_id]) <= day <= end
            assert category in categories
            key = (store_id, day, category)
            assert key not in keys
            keys.add(key)
            units, value = int(row['units']), Decimal(row['value_rm'])
            assert units >= 0 and value >= 0
            assert (units == 0) == (value == 0)
            days[store_id] += 1
            totals[day.year] += int(value * 100)

    assert len(openings) == 30
    assert days == {store: ((end - max(start, opened)).days + 1) * 6 for store, opened in openings.items()}
    assert totals[2024] == 56_000_000_00
    assert totals[2025] == 62_000_000_00
    assert 0 < totals[2026] < 68_000_000_00


def test_detailed_sales_reconcile_by_store_date_and_category(tmp_path):
    source = tmp_path / 'sales.csv'
    source.write_text(
        'store_id,date,category,units,value_rm\n'
        'S01,2025-03-30,B,180,20001.53\n'
        'S01,2025-07-01,B,180,19802.03\n'
        'S01,2025-07-01,E,200,17999.73\n'
        'S01,2025-07-01,F,200,9600.00\n'
        'S02,2025-07-01,F,0,0.00\n',
        encoding='utf-8',
    )
    output = tmp_path / 'detail.csv'
    build_detail(source, output, seed=1)
    comparison = tmp_path / 'repeat.csv'
    build_detail(source, comparison, seed=1)
    assert output.read_bytes() == comparison.read_bytes()

    units, revenue = Counter(), Counter()
    keys, raya_dates, sports_audiences, kids_audiences = set(), set(), set(), set()
    with output.open(newline='', encoding='utf-8') as handle:
        for row in csv.DictReader(handle):
            group = (row['store_id'], row['date'], row['category'])
            key = (*group, row['audience'], row['subcategory'], row['collection'])
            assert key not in keys and int(row['units']) > 0
            keys.add(key)
            units[group] += int(row['units'])
            revenue[group] += Decimal(row['value_rm'])
            if row['collection'] == 'Raya':
                raya_dates.add(row['date'])
            if row['category'] == 'E':
                sports_audiences.add(row['audience'])
            if row['category'] == 'F':
                kids_audiences.add(row['audience'])

    with source.open(newline='', encoding='utf-8') as handle:
        for row in csv.DictReader(handle):
            group = (row['store_id'], row['date'], row['category'])
            assert units[group] == int(row['units'])
            assert revenue[group] == Decimal(row['value_rm'])
    assert raya_dates == {'2025-03-30'}
    assert sports_audiences == {'Women', 'Men', 'Girls', 'Boys', 'Unisex'}
    assert {'Girls', 'Boys', 'Unisex kids', 'Baby and toddler'} <= kids_audiences
