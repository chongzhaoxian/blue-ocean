"""Generate synthetic daily in-store sales for the full Klang Valley roster."""

import argparse
import calendar
import csv
import json
from collections import Counter, defaultdict
from datetime import date, timedelta
from decimal import Decimal
from math import fsum
from pathlib import Path
from random import Random

from .calendar.build_calendar import dates_between, iso_monday, read_events


HERE = Path(__file__).resolve().parent
CENTS_PER_RM = 100


def demand_weights(year, stores, plan, holidays, school_breaks, rng):
    factors = plan['demand_multiplier']
    opening_ramp = plan['opening_ramp']
    noise = plan['demand_noise']
    year_start, year_end = date(year, 1, 1), date(year, 12, 31)

    calendar_weights = {}
    for day in dates_between(year_start, year_end):
        weight = 1.0
        if day.weekday() >= calendar.SATURDAY:
            weight *= factors['weekend']
        if day in holidays:
            weight *= factors['public_holiday']
        if day in school_breaks:
            weight *= factors['school_break']
        if day.day == calendar.monthrange(day.year, day.month)[1]:
            weight *= factors['payday']
        if day.month == 12:
            weight *= factors['year_end']
        calendar_weights[day] = weight

    for store in stores:
        opened = date.fromisoformat(store['opened'])
        store_weight = (
            plan['size_multiplier'][store['size_band']]
            * plan['format_multiplier'][store['store_format']]
        )
        for day in dates_between(max(opened, year_start), year_end):
            ramp_progress = min((day - opened).days / opening_ramp['days'], 1.0)
            initial = opening_ramp['initial_multiplier']
            ramp = initial + (1.0 - initial) * ramp_progress
            day_weight = (
                store_weight * calendar_weights[day] * ramp
                * rng.lognormvariate(0, noise['store_day'])
            )
            for code, category in plan['categories'].items():
                weight = day_weight * category['share'] * rng.lognormvariate(0, noise['category_day'])
                yield store['store_id'], day, code, weight


def build(first_week: str, as_of_week: str, seed: int, output: Path) -> Counter:
    start = iso_monday(first_week)
    end = iso_monday(as_of_week) + timedelta(days=6)
    if end < start:
        raise ValueError('AS_OF_WEEK must be on or after FIRST_WEEK')

    plan = json.loads((HERE / 'in_store_sales_plan.json').read_text(encoding='utf-8'))
    years = range(start.year, end.year + 1)
    annual_targets = plan['annual_in_store_rm']
    if any(str(year) not in annual_targets for year in years):
        raise ValueError('A full-year revenue target is required for each year in the export')
    with (HERE / 'syn_stores.csv').open(encoding='utf-8', newline='') as source:
        stores = list(csv.DictReader(source))
    holidays, school_breaks = read_events(HERE / 'calendar/calendar_events.csv')
    rng = Random(seed)
    totals = Counter()

    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('w', encoding='utf-8', newline='') as handle:
        writer = csv.writer(handle, lineterminator='\n')
        writer.writerow(('store_id', 'date', 'category', 'units', 'value_rm'))
        for year in years:
            target = annual_targets[str(year)] * CENTS_PER_RM
            weights = list(demand_weights(year, stores, plan, holidays, school_breaks, rng))
            # Use the same floating-point summation on all supported Python versions.
            total_weight = fsum(row[3] for row in weights)
            cumulative_weight = allocated = 0
            for store_id, day, code, weight in weights:
                cumulative_weight += weight
                # Round the running allocation so full-year revenue reconciles to the cent.
                cumulative_cents = round(target * cumulative_weight / total_weight)
                cents = cumulative_cents - allocated
                allocated = cumulative_cents
                if not start <= day <= end:
                    continue
                price_cents = plan['categories'][code]['average_price_rm'] * CENTS_PER_RM
                units = max(1, round(cents / price_cents)) if cents else 0
                ringgit, sen = divmod(cents, CENTS_PER_RM)
                writer.writerow((store_id, day, code, units, f'{ringgit}.{sen:02d}'))
                totals[year] += cents
    return totals


def build_detail(source: Path, output: Path, seed: int) -> None:
    if source.resolve() == output.resolve():
        raise ValueError('Use a separate output path for the detailed CSV')

    plan = json.loads((HERE / 'in_store_sales_plan.json').read_text(encoding='utf-8'))
    holidays, _ = read_events(HERE / 'calendar/calendar_events.csv')
    active_dates = {}
    for name, season in plan['seasonal_collections'].items():
        active_dates[name] = {
            day
            for holiday, names in holidays.items() if season['holiday'] in names
            for day in dates_between(
                holiday - timedelta(days=season['days_before']),
                holiday + timedelta(days=season['days_after']),
            )
        }
    assortment = defaultdict(list)
    with (HERE / 'in_store_assortment.csv').open(newline='', encoding='utf-8') as handle:
        for row in csv.DictReader(handle):
            assortment[row['category']].append(row)

    rng = Random(seed)
    output.parent.mkdir(parents=True, exist_ok=True)
    with source.open(newline='', encoding='utf-8') as parent_file, output.open(
        'w', newline='', encoding='utf-8',
    ) as detail_file:
        writer = csv.writer(detail_file, lineterminator='\n')
        writer.writerow((
            'store_id', 'date', 'category', 'audience', 'subcategory', 'collection',
            'units', 'value_rm',
        ))
        for parent in csv.DictReader(parent_file):
            units = int(parent['units'])
            cents = int(Decimal(parent['value_rm']) * CENTS_PER_RM)
            if not units and not cents:
                continue
            if units <= 0 or cents <= 0:
                raise ValueError(f'Invalid sales row: {parent}')
            day = date.fromisoformat(parent['date'])
            items = [
                item for item in assortment[parent['category']]
                if item['collection'] == 'Core' or day in active_dates[item['collection']]
            ]
            counts = Counter(rng.choices(
                range(len(items)), weights=[int(item['unit_weight']) for item in items], k=units,
            ))
            sold = [(items[index], count) for index, count in sorted(counts.items())]
            price_total = sum(int(item['price_weight']) * count for item, count in sold)
            price_to_date = allocated = 0
            for item, count in sold:
                price_to_date += int(item['price_weight']) * count
                cumulative_cents = (cents * price_to_date + price_total // 2) // price_total
                ringgit, sen = divmod(cumulative_cents - allocated, CENTS_PER_RM)
                allocated = cumulative_cents
                writer.writerow((
                    parent['store_id'], day, parent['category'], item['audience'],
                    item['subcategory'], item['collection'], count, f'{ringgit}.{sen:02d}',
                ))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--first-week', required=True)
    parser.add_argument('--as-of-week', required=True)
    parser.add_argument('--seed', type=int, required=True)
    parser.add_argument('--output', type=Path, required=True, help='Path to the daily sales CSV')
    parser.add_argument('--detail-output', type=Path, help='Optional path to the detailed sales CSV')
    args = parser.parse_args()
    if args.detail_output and args.detail_output.resolve() == args.output.resolve():
        parser.error('--detail-output must be different from --output')
    totals = build(args.first_week, args.as_of_week, args.seed, args.output)
    if args.detail_output:
        build_detail(args.output, args.detail_output, args.seed)
    for year, cents in totals.items():
        print(f'{year}: RM{cents / CENTS_PER_RM:,.2f} in-store sales in the export')


if __name__ == '__main__':
    main()
