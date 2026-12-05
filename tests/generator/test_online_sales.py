"""Validate deterministic online order exports and their weekly rollup."""

import csv
import json
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal

import numpy as np

from generator.build_online_sales import HERE, annual_online_cents, build, daily_budgets


def test_daily_orders_match_grid_and_weekly_rollup(tmp_path):
    build('2026-W36', '2026-W40', 1, tmp_path)
    with (tmp_path / 'syn_delivery_cells.csv').open(newline='') as source:
        cells = {row['cell_id'] for row in csv.DictReader(source)}
    seen = set()
    orders, revenue, by_day = Counter(), Counter(), Counter()
    with (tmp_path / 'syn_online_daily.csv').open(newline='') as source:
        for row in csv.DictReader(source):
            cell, day = row['cell_id'], date.fromisoformat(row['date'])
            assert cell in cells
            assert (cell, day) not in seen
            seen.add((cell, day))
            key = (cell, (day - timedelta(days=day.weekday())).isoformat())
            quantity, value = int(row['orders']), Decimal(row['value_rm'])
            assert quantity >= 0 and value >= 0
            assert (quantity == 0) == (value == 0)
            orders[key] += quantity
            revenue[key] += value
            by_day[day] += value
    assert len(seen) == 35 * len(cells)
    assert by_day[date(2026, 9, 9)] > by_day[date(2026, 9, 8)]
    assert by_day[date(2026, 9, 30)] > max(by_day[date(2026, 9, 29)], by_day[date(2026, 10, 1)])
    with (tmp_path / 'syn_online.csv').open(newline='') as source:
        for row in csv.DictReader(source):
            key = (row['cell_id'], row['week_start'])
            assert orders.pop(key) == int(row['orders'])
            assert revenue.pop(key) == Decimal(row['value_rm'])
    assert not orders and not revenue


def test_full_year_online_targets_match_revenue_shares():
    assert annual_online_cents(2024, 56_000_000) == 988_235_294
    assert annual_online_cents(2025, 62_000_000) == 1_269_879_518
    assert annual_online_cents(2026, 68_000_000) == 1_595_061_728



def test_online_payday_matches_month_end_calendar():
    plan = json.loads((HERE / 'online_sales_plan.json').read_text(encoding='utf-8'))
    plan['demand_multiplier'] = {key: 1 for key in plan['demand_multiplier']}
    plan['demand_multiplier']['payday'] = 2
    plan['demand_noise']['day'] = 0

    budgets = dict(daily_budgets(
        2026, 37_700, np.array([date(2026, 1, 1).toordinal()]),
        np.array([1.0]), plan, {}, {}, 1,
    ))

    assert budgets[date(2026, 2, 28)] == 200
    assert budgets[date(2026, 9, 30)] == 200
    assert budgets[date(2026, 9, 25)] == 100
