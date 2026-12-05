"""Build daily calendar CSVs and ISO-week rollups from public and assumed dates."""

import argparse
import calendar
import csv
import json
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent


def iso_monday(week: str) -> date:
    year, number = week.split('-W')
    return date.fromisocalendar(int(year), int(number), 1)


def dates_between(start: date, end: date):
    for offset in range((end - start).days + 1):
        yield start + timedelta(days=offset)


def is_payday(day: date) -> bool:
    """Return the shared month-end payday assumption for a date."""
    return day.day == calendar.monthrange(day.year, day.month)[1]


def read_events(source: Path):
    holidays = defaultdict(list)
    breaks = set()
    with source.open(encoding='utf-8', newline='') as handle:
        for row in csv.DictReader(handle):
            start = date.fromisoformat(row['start_date'])
            end = date.fromisoformat(row['end_date'])
            if row['kind'] == 'public_holiday' and start == end:
                holidays[start].append(row['name'])
            elif row['kind'] == 'school_break' and start <= end:
                breaks.update(dates_between(start, end))
            else:
                raise ValueError(f'Invalid calendar event: {row}')
    return holidays, breaks


def read_mega_sale_dates(source: Path) -> dict[tuple[int, int], str]:
    with source.open(encoding="utf-8", newline="") as handle:
        return {
            (int(row["month"]), int(row["day"])): row["label"]
            for row in csv.DictReader(handle)
        }


def write_csv(path: Path, columns: tuple[str, ...], rows: list[tuple]) -> None:
    with path.open('w', encoding='utf-8', newline='') as handle:
        writer = csv.writer(handle, lineterminator='\n')
        writer.writerow(columns)
        writer.writerows(rows)


def build(first_week: str, as_of_week: str, output: Path) -> None:
    first_monday = iso_monday(first_week)
    last_monday = iso_monday(as_of_week)
    if last_monday < first_monday:
        raise ValueError('AS_OF_WEEK must be on or after FIRST_WEEK')

    holidays, breaks = read_events(HERE / 'calendar_events.csv')
    mega_sale_dates = read_mega_sale_dates(HERE / 'mega_sale_dates.csv')
    public_daily, assumption_daily = [], []
    public_weekly, assumption_weekly = [], []
    for offset in range(0, (last_monday - first_monday).days + 1, 7):
        monday = first_monday + timedelta(days=offset)
        year, week, _ = monday.isocalendar()
        week_holidays, week_holiday_dates = [], []
        week_school_break = week_payday = False
        week_mega_sale = ''
        for day in dates_between(monday, monday + timedelta(days=6)):
            names = holidays.get(day, [])
            school_break = day in breaks
            payday = is_payday(day)
            mega_sale = mega_sale_dates.get((day.month, day.day), '')
            public_daily.append((
                day, monday, year, week, json.dumps(names), str(school_break).lower(),
            ))
            assumption_daily.append((day, str(payday).lower(), mega_sale))
            week_holidays.extend(names)
            week_holiday_dates.extend([day.isoformat()] * len(names))
            week_school_break |= school_break
            week_payday |= payday
            week_mega_sale = week_mega_sale or mega_sale
        public_weekly.append((
            monday, year, week, json.dumps(week_holidays), json.dumps(week_holiday_dates),
            str(week_school_break).lower(),
        ))
        assumption_weekly.append((monday, str(week_payday).lower(), week_mega_sale))

    output.mkdir(parents=True, exist_ok=True)
    write_csv(
        output / 'pub_calendar_daily.csv',
        ('date', 'week_start', 'iso_year', 'iso_week', 'holidays', 'school_holiday'),
        public_daily,
    )
    write_csv(
        output / 'asm_calendar_daily.csv', ('date', 'payday', 'mega_sale'), assumption_daily,
    )
    write_csv(
        output / 'pub_calendar.csv',
        ('week_start', 'iso_year', 'iso_week', 'holidays', 'holiday_dates', 'school_holiday'),
        public_weekly,
    )
    write_csv(
        output / 'asm_calendar.csv', ('week_start', 'payday_in_week', 'mega_sale'),
        assumption_weekly,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--first-week', required=True)
    parser.add_argument('--as-of-week', required=True)
    parser.add_argument('--output', type=Path, required=True, help='Directory for generated CSVs')
    args = parser.parse_args()
    build(args.first_week, args.as_of_week, args.output)


if __name__ == '__main__':
    main()
