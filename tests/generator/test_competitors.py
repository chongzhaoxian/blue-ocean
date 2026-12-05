"""Check competitor opening dates, world schema and catchment distances."""

import csv
from datetime import date, timedelta

import duckdb
from pyproj import Transformer

from config.constants import AS_OF_WEEK, FIRST_WEEK, RADIUS_KM
from generator.build_competitors import HERE, build
from generator.calendar.build_calendar import iso_monday


def test_competitor_openings_load_and_match_planted_distances(tmp_path):
    output = tmp_path / 'syn_competitors.csv'
    build(output)
    with duckdb.connect() as connection:
        connection.execute((HERE / 'schema/world.sql').read_text())
        connection.execute("""
            INSERT INTO syn_competitors
            SELECT competitor_id, name, lat, lon, strftime(opening_date::DATE, '%G-W%V')
            FROM read_csv(?)
        """, [str(output)])
        rows = connection.execute('SELECT * FROM syn_competitors ORDER BY competitor_id').fetchall()

    with output.open(newline='', encoding='utf-8') as handle:
        reader = csv.DictReader(handle)
        assert reader.fieldnames == ['competitor_id', 'name', 'lat', 'lon', 'opening_date', 'category']
        records = list(reader)
    assert len(records) == len(rows) == 18
    assert len({(row['lat'], row['lon']) for row in records}) == 18
    dates = {date.fromisoformat(row['opening_date']) for row in records}
    assert all(iso_monday(FIRST_WEEK) <= day <= iso_monday(AS_OF_WEEK) + timedelta(days=6) for day in dates)
    assert {day.year for day in dates} == {2024, 2025, 2026}
    assert {'General fashion', 'Menswear specialist', 'Kidswear specialist', 'Womenswear specialist',
            'Sportswear specialist', 'Modestwear specialist', 'Traditional wear specialist',
            'Denim and casualwear specialist'} == {row['category'] for row in records}
    assert all(iso_monday(FIRST_WEEK) <= iso_monday(row[4]) <= iso_monday(AS_OF_WEEK) for row in rows)
    projector = Transformer.from_crs(4326, 32647, always_xy=True)
    with (HERE / 'syn_stores.csv').open(newline='', encoding='utf-8') as file:
        locations = {
            row['store_id']: projector.transform(float(row['lon']), float(row['lat']))
            for row in csv.DictReader(file)
        }
    for _, _, lat, lon, _ in rows:
        east, north = projector.transform(lon, lat)
        assert min(((x - east) ** 2 + (y - north) ** 2) ** 0.5 for x, y in locations.values()) <= RADIUS_KM * 1000

    for week, store, expected_km in [('2026-W18', 'S03', 1.5), ('2026-W18', 'S04', 4), ('2026-W28', 'S05', 3)]:
        rival, = [row for row in rows if row[4] == week]
        east, north = projector.transform(rival[3], rival[2])
        x, y = locations[store]
        distance_km = ((x - east) ** 2 + (y - north) ** 2) ** 0.5 / 1000
        assert abs(distance_km - expected_km) < 0.001


def test_evaluation_export_keeps_only_planned_openings_and_two_background_events(tmp_path):
    output = tmp_path / 'evaluation.csv'
    build(output, evaluation_only=True)
    with output.open(newline='', encoding='utf-8') as handle:
        reader = csv.DictReader(handle)
        assert 'event_set' not in reader.fieldnames
        assert {row['competitor_id']: row['opening_date'] for row in reader} == {
            'C05': '2026-05-02',
            'C06': '2026-06-06',
            'C07': '2026-07-11',
            'C08': '2026-08-22',
        }
