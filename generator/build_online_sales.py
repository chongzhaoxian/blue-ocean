"""Generate synthetic daily and weekly online sales for the Klang Valley grid."""

import argparse
import calendar
import csv
import json
from datetime import date, timedelta
from decimal import Decimal
from math import fsum
from pathlib import Path

import numpy as np
from pyproj import Transformer

from config.constants import AS_OF_WEEK, FIRST_WEEK, ONLINE_SHARE

from .build_in_store_sales import CENTS_PER_RM, HERE
from .calendar.build_calendar import (
    dates_between,
    iso_monday,
    read_events,
    read_mega_sale_dates,
    write_csv,
)


def annual_online_cents(year: int, in_store_rm: int) -> int:
    first_year = iso_monday(ONLINE_SHARE['start_week']).year
    share = Decimal(str(ONLINE_SHARE['initial_share'])) + (
        year - first_year
    ) * Decimal(str(ONLINE_SHARE['annual_increase']))
    return round(in_store_rm * CENTS_PER_RM * share / (1 - share))


def delivery_grid(stores: list[dict[str, str]], plan: dict):
    to_grid = Transformer.from_crs(4326, plan['grid_epsg'], always_xy=True)
    from_grid = Transformer.from_crs(plan['grid_epsg'], 4326, always_xy=True)
    east, north = to_grid.transform(
        [float(store['lon']) for store in stores], [float(store['lat']) for store in stores],
    )
    width, radius = plan['cell_size_m'], plan['grid_coverage_m']
    east_index = np.arange(int((min(east) - radius) // width), int((max(east) + radius) // width) + 1)
    north_index = np.arange(int((min(north) - radius) // width), int((max(north) + radius) // width) + 1)
    x, y = (axis.ravel() for axis in np.meshgrid(east_index, north_index))
    center_east, center_north = (x + 0.5) * width, (y + 0.5) * width
    distances = np.hypot(center_east[:, None] - east, center_north[:, None] - north)
    in_range = (distances <= radius).any(axis=1)
    lon, lat = from_grid.transform(center_east[in_range], center_north[in_range])
    cells = [
        (f'KV-{east_id}-{north_id}', f'{latitude:.7f}', f'{longitude:.7f}')
        for east_id, north_id, latitude, longitude in zip(x[in_range], y[in_range], lat, lon)
    ]
    distances = distances[in_range]
    weights = np.where(distances <= radius, np.exp(-distances / plan['distance_decay_m']), 0.0)
    return cells, weights


def daily_budgets(year, target_cents, store_openings, store_weights, plan, holidays, mega_sales, seed):
    days = list(dates_between(date(year, 1, 1), date(year, 12, 31)))
    factors = plan['demand_multiplier']
    rng = np.random.default_rng([seed, year])
    weights = []
    for day in days:
        weight = float(store_weights[store_openings <= day.toordinal()].sum())
        if day.weekday() >= calendar.SATURDAY:
            weight *= factors['weekend']
        if day in holidays:
            weight *= factors['public_holiday']
        if day.day == plan['payday_day_of_month']:
            weight *= factors['payday']
        if (day.month, day.day) in mega_sales:
            weight *= factors['mega_sale']
        weights.append(weight * rng.lognormal(0, plan['demand_noise']['day']))

    total_weight = fsum(weights)
    cumulative_weight = allocated = 0
    for day, weight in zip(days, weights):
        cumulative_weight += weight
        cumulative_cents = round(target_cents * cumulative_weight / total_weight)
        yield day, cumulative_cents - allocated
        allocated = cumulative_cents


def write_sales_rows(writer, cell_ids, day, orders, values) -> None:
    for cell_id, order_count, cents in zip(cell_ids, orders, values):
        ringgit, sen = divmod(cents, CENTS_PER_RM)
        writer.writerow((cell_id, day, order_count, f'{ringgit}.{sen:02d}'))


def build(first_week: str, as_of_week: str, seed: int, output: Path) -> None:
    start = iso_monday(first_week)
    end = iso_monday(as_of_week) + timedelta(days=6)
    if end < start:
        raise ValueError('AS_OF_WEEK must be on or after FIRST_WEEK')

    plan = json.loads((HERE / 'online_sales_plan.json').read_text(encoding='utf-8'))
    retail = json.loads((HERE / 'in_store_sales_plan.json').read_text(encoding='utf-8'))
    years = range(start.year, end.year + 1)
    targets = {
        year: annual_online_cents(year, retail['annual_in_store_rm'][str(year)]) for year in years
    }
    with (HERE / 'syn_stores.csv').open(encoding='utf-8', newline='') as source:
        stores = list(csv.DictReader(source))
    holidays, _ = read_events(HERE / 'calendar/calendar_events.csv')
    mega_sales = read_mega_sale_dates(HERE / 'calendar/mega_sale_dates.csv')
    openings = np.array([date.fromisoformat(store['opened']).toordinal() for store in stores])
    store_weights = np.array([
        retail['size_multiplier'][store['size_band']] * retail['format_multiplier'][store['store_format']]
        for store in stores
    ])
    cells, grid_weights = delivery_grid(stores, plan)
    cell_ids = [cell[0] for cell in cells]
    rng = np.random.default_rng(seed)
    cell_factors = rng.lognormal(0, plan['demand_noise']['cell'], len(cells))
    average_order_cents = plan['average_order_rm'] * CENTS_PER_RM

    output.mkdir(parents=True, exist_ok=True)
    write_csv(output / 'syn_delivery_cells.csv', ('cell_id', 'lat', 'lon'), cells)
    weekly_orders = np.zeros(len(cells), dtype=np.int64)
    weekly_cents = np.zeros(len(cells), dtype=np.int64)
    with (output / 'syn_online_daily.csv').open('w', newline='', encoding='utf-8') as daily_file, (
        output / 'syn_online.csv'
    ).open('w', newline='', encoding='utf-8') as weekly_file:
        daily_writer = csv.writer(daily_file, lineterminator='\n')
        weekly_writer = csv.writer(weekly_file, lineterminator='\n')
        daily_writer.writerow(('cell_id', 'date', 'orders', 'value_rm'))
        weekly_writer.writerow(('cell_id', 'week_start', 'orders', 'value_rm'))
        for year in years:
            budgets = daily_budgets(year, targets[year], openings, store_weights, plan, holidays, mega_sales, seed)
            for day, cents in budgets:
                if not start <= day <= end:
                    continue
                open_weights = store_weights * (openings <= day.toordinal())
                weights = (grid_weights @ open_weights) * cell_factors
                order_total = max(1, round(cents / average_order_cents)) if cents else 0
                if order_total:
                    day_rng = np.random.default_rng([seed, day.toordinal()])
                    orders = day_rng.multinomial(order_total, weights / weights.sum())
                    # Round cumulative revenue, then difference it to allocate exact sen.
                    running_cents = (cents * orders.cumsum() + order_total // 2) // order_total
                    values = np.diff(running_cents, prepend=0)
                else:
                    orders = np.zeros(len(cells), dtype=np.int64)
                    values = orders
                write_sales_rows(daily_writer, cell_ids, day, orders, values)
                weekly_orders += orders
                weekly_cents += values
                if day.weekday() == calendar.SUNDAY:
                    write_sales_rows(weekly_writer, cell_ids, day - timedelta(days=6), weekly_orders, weekly_cents)
                    weekly_orders.fill(0)
                    weekly_cents.fill(0)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--first-week', default=FIRST_WEEK)
    parser.add_argument('--as-of-week', default=AS_OF_WEEK)
    parser.add_argument('--seed', type=int, required=True)
    parser.add_argument('--output', type=Path, required=True, help='Directory for the three CSVs')
    args = parser.parse_args()
    build(args.first_week, args.as_of_week, args.seed, args.output)


if __name__ == '__main__':
    main()
