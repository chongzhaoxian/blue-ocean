"""Build synthetic competitor opening dates and assortment categories."""

import argparse
import csv
from datetime import date, timedelta
from math import cos, hypot, radians, sin, sqrt
from pathlib import Path

from pyproj import Transformer

from config.constants import AS_OF_WEEK, FIRST_WEEK, RADIUS_KM

from .calendar.build_calendar import iso_monday, write_csv


HERE = Path(__file__).resolve().parent
METRES_PER_KM = 1000
GEOGRAPHIC_CRS = 4326
METRIC_CRS = 32647


def shared_location(
    first: tuple[float, float], second: tuple[float, float], radius: float, second_radius: float,
) -> tuple[float, float]:
    dx, dy = second[0] - first[0], second[1] - first[1]
    separation = hypot(dx, dy)
    if not separation or not abs(radius - second_radius) <= separation <= radius + second_radius:
        raise ValueError('The requested competitor distances do not intersect for these store pins')

    # Intersect the two catchment circles and choose the point to the left of first → second.
    along = (radius ** 2 - second_radius ** 2 + separation ** 2) / (2 * separation)
    across = sqrt(max(0, radius ** 2 - along ** 2))
    return (
        first[0] + (along * dx - across * dy) / separation,
        first[1] + (along * dy + across * dx) / separation,
    )


def build(output: Path, *, evaluation_only: bool = False) -> None:
    to_metric = Transformer.from_crs(GEOGRAPHIC_CRS, METRIC_CRS, always_xy=True)
    to_geographic = Transformer.from_crs(METRIC_CRS, GEOGRAPHIC_CRS, always_xy=True)
    with (HERE / 'syn_stores.csv').open(newline='', encoding='utf-8') as file:
        stores = {row['store_id']: row for row in csv.DictReader(file)}
    points = {
        store_id: to_metric.transform(float(row['lon']), float(row['lat']))
        for store_id, row in stores.items()
    }
    start, end = iso_monday(FIRST_WEEK), iso_monday(AS_OF_WEEK) + timedelta(days=6)
    rows = []
    with (HERE / 'competitor_openings_plan.csv').open(newline='', encoding='utf-8') as file:
        for entry in csv.DictReader(file):
            event_set = entry['event_set']
            if event_set not in {'scenario', 'evaluation_background', 'network_only'}:
                raise ValueError(f'Unknown competitor event set: {event_set}')
            if evaluation_only and event_set == 'network_only':
                continue
            opening = date.fromisoformat(entry['opening_date'])
            store_id, second_store_id = entry['store_id'], entry['second_store_id']
            distance = float(entry['distance_km']) * METRES_PER_KM
            if not start <= opening <= end or not 0 < distance <= RADIUS_KM * METRES_PER_KM:
                raise ValueError(f'Opening date or distance is out of bounds: {entry["competitor_id"]}')
            for anchor in filter(None, (store_id, second_store_id)):
                if opening < date.fromisoformat(stores[anchor]['opened']):
                    raise ValueError(f'Competitor opens before its anchor store: {anchor}')

            east, north = points[store_id]
            if second_store_id:
                second_distance = float(entry['second_distance_km']) * METRES_PER_KM
                if not 0 < second_distance <= RADIUS_KM * METRES_PER_KM:
                    raise ValueError(f'Second distance is out of bounds: {entry["competitor_id"]}')
                east, north = shared_location((east, north), points[second_store_id], distance, second_distance)
            else:
                bearing = radians(float(entry['bearing_degrees']))
                east += distance * sin(bearing)
                north += distance * cos(bearing)
            lon, lat = to_geographic.transform(east, north)
            rows.append((
                entry['competitor_id'], entry['name'], f'{lat:.7f}', f'{lon:.7f}',
                opening, entry['category'],
            ))

    output.parent.mkdir(parents=True, exist_ok=True)
    write_csv(output, ('competitor_id', 'name', 'lat', 'lon', 'opening_date', 'category'), rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True, help='Path to the competitor CSV')
    parser.add_argument('--evaluation-only', action='store_true', help='Export the four fixed evaluation openings')
    args = parser.parse_args()
    build(args.output, evaluation_only=args.evaluation_only)


if __name__ == '__main__':
    main()
